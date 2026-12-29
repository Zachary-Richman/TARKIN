from collections import deque
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from threading import Thread, Event
from enum import Enum, auto
import json

from execution.executor import Executor
from jobs.lazy_job_batcher import generate_system_batches
from config.config import total_systems


class SchedulerState(Enum):
    IDLE = auto()
    RUNNING = auto()
    STOPPING = auto()
    STOPPED = auto()
    COMPLETED = auto()
    FAILED = auto()


class Scheduler:

    def __init__(
        self,
        executor: Executor,
        repository,
        worker_limit: int,
        star,
        integrator
    ):
        if worker_limit < 1:
            raise ValueError("worker_limit must be at least 1.")

        self.executor = executor
        self.repository = repository
        self.worker_limit = worker_limit

        self.active_jobs = {}
        self.pending_jobs = deque()

        self.thread = None
        self.thread_pool = None

        self.job_source = generate_system_batches(
            1,
            total_systems=total_systems,
            star=star,
            integrator=integrator
        )

        self.state = SchedulerState.IDLE
        self.stop_event = Event()
        self.source_exhausted = False

        # js a public var for live stat tracking
        self.completed_systems = 0

    def run(self):
        self.thread_pool = ThreadPoolExecutor(
            max_workers=self.worker_limit
        )

        try:
            while True:
                self._collect_completed()

                if self.stop_event.is_set():
                    self._dispatch_jobs()

                    if self.active_jobs:
                        self._wait_for_completion()
                        continue

                    self.state = SchedulerState.STOPPED
                    break

                self._dispatch_jobs()

                if (
                    not self.pending_jobs
                    and not self.source_exhausted
                    and len(self.active_jobs) < self.worker_limit
                ):
                    self._generate_next_batch()
                    self._dispatch_jobs()

                if (
                    self.source_exhausted
                    and not self.pending_jobs
                    and not self.active_jobs
                ):
                    self.state = SchedulerState.COMPLETED
                    break

                if self.active_jobs:
                    self._wait_for_completion()

        except Exception:
            self.state = SchedulerState.FAILED
            raise

        finally:
            self.thread_pool.shutdown(wait=True)

    def start(self):
        if self.state != SchedulerState.IDLE:
            return

        self.state = SchedulerState.RUNNING

        self.thread = Thread(
            target=self.run,
            daemon=False
        )

        self.thread.start()

    def stop(self):
        if self.state != SchedulerState.RUNNING:
            return

        self.state = SchedulerState.STOPPING
        self.stop_event.set()

    def _dispatch_jobs(self):
        available_slots = (
            self.worker_limit - len(self.active_jobs)
        )

        while available_slots > 0 and self.pending_jobs:
            payload = self.pending_jobs.popleft()
            job_id = json.loads(payload)["metadata"]["job_id"]

            try:
                self.repository.mark_running(job_id)

                future = self.thread_pool.submit(
                    self.executor.submit,
                    payload
                )

                self.active_jobs[job_id] = future
                available_slots -= 1

            except Exception as error:
                self.repository.mark_failed(job_id, str(error))

    def _collect_completed(self):
        completed_ids = []

        for job_id, future in list(self.active_jobs.items()):
            if not future.done():
                continue

            try:
                result = future.result()
                self.repository.complete_job(job_id, result)

            except Exception as error:
                self.repository.mark_failed(job_id, str(error))

            completed_ids.append(job_id)

        for job_id in completed_ids:
            self.completed_systems += 1
            del self.active_jobs[job_id]

    def _wait_for_completion(self):
        if not self.active_jobs:
            return

        wait(
            list(self.active_jobs.values()),
            timeout=1.0,
            return_when=FIRST_COMPLETED
        )

    def _generate_next_batch(self):
        try:
            batch = next(self.job_source)

        except StopIteration:
            self.source_exhausted = True
            return

        self.repository.write_initial_commits(batch)
        self.pending_jobs.extend(batch)