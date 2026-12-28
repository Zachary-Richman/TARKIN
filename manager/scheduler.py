from collections import deque
from concurrent.futures import wait, FIRST_COMPLETED

from execution.executor import Executor
from manager.jobs.job import Job
from jobs.lazy_job_batcher import generate_system_batches
from config.config import total_systems

from threading import Thread, Event
from enum import Enum, auto

class SchedulerState(Enum):
    IDLE = auto()
    RUNNING = auto()
    STOPPING = auto()
    STOPPED = auto()
    COMPLETED = auto()
    FAILED = auto()

class Scheduler:
    def __init__(self, executor: Executor, worker_limit: int, star, integrator):
        self.executor = executor
        self.worker_limit = worker_limit
        self.active_jobs = {}
        self.pending_jobs = deque()
        self.thread = None  # empty to start
        self.job_source = generate_system_batches(
            1,
            total_systems=total_systems,
            star=star,
            integrator=integrator
        )

        self.state = SchedulerState.IDLE
        self.stop_event = Event()
        self.source_exhausted = False


    def run(self):
        try:
            while True:
                self._collect_completed()

                if self.stop_event.is_set():
                    if not self.active_jobs:
                        self.state = SchedulerState.STOPPED
                        break

                    self._wait_for_completion()
                    continue

                self._dispatch_jobs()

                # Generate more work if capacity is available
                if (
                        not self.pending_jobs
                        and not self.source_exhausted
                        and len(self.active_jobs) < self.worker_limit
                ):
                    self._generate_next_batch()
                    self._dispatch_jobs()

                # Normal completion
                if (
                        self.source_exhausted
                        and not self.pending_jobs
                        and not self.active_jobs
                ):
                    self.state = SchedulerState.COMPLETED
                    break

                # Wait only when jobs are actively running
                if self.active_jobs:
                    self._wait_for_completion()


        except Exception as e:
            self.state = SchedulerState.FAILED
            raise e

    def start(self):
        if self.state == SchedulerState.RUNNING: return
        self.state = SchedulerState.RUNNING

        self.thread = Thread(
            target=self.run,
            daemon=False
        )

        self.thread.start()

    def stop(self):
        if self.state != SchedulerState.RUNNING: return

        self.state = SchedulerState.STOPPING
        self.stop_event.set()


    def _dispatch_jobs(self):
        available_slots = self.worker_limit - len(self.active_jobs)

        while available_slots > 0 and self.pending_jobs:
            job = self.pending_jobs.popleft()

            try:
                future = self.executor.submit(job)

                self.active_jobs[job.job_id] = future
                self.repository.mark_running(job.job_id)

                available_slots -= 1
            except Exception as e:
                self.repository.mark_failed(self, job.job_id, e)

    def _collect_completed(self):

        completed_ids = []

        for job_id, (job, future) in list(self.active_jobs.items()):

            if not future.done():
                continue

            try:
                result = future.result()

                self.repository.save_result(job_id, result)
                self.repository.mark_completed(job_id)

            except Exception as error:
                self.repository.mark_failed(job_id, str(error))

            completed_ids.append(job_id)

        for job_id in completed_ids:
            del self.active_jobs[job_id]  # this way we dont accidentally clear from queue before its operations have finished

    def _wait_for_completion(self):
        if not self.active_jobs: return

        futures = [future for job, future in self.active_jobs.values()]

        wait(
            futures,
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

