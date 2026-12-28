from pathlib import Path

from config import config
from config.custom_types import Star, IntegratorConfig

from execution.executor import Executor
from scheduler import Scheduler
from storage.repository import Repository
from dashboard.server import create_server


class Application:

    def __init__(
        self,
        run_id: str,
        worker_limit: int,
        executable_path: str,
        database_path: str,
        timestep: float,
    ):
        self.repository = Repository(
            run_seed=config.seed_generator(run_id),
            database_path=database_path,
        )

        self.executor = Executor(executable_path)

        self.scheduler = Scheduler(
            executor=self.executor,
            repository=self.repository,
            worker_limit=worker_limit,
            star=Star(
                mass=config.m_sun,
                radius=config.r_sun,
            ),
            integrator=IntegratorConfig(
                integrator=config.integrator,
                duration=config.integration_time,
                timestep=timestep,
            ),
        )

    def start(self):
        self.scheduler.start()

    def stop(self):
        self.scheduler.stop()

    def close(self):
        if self.scheduler.thread is not None:
            if self.scheduler.thread.is_alive():
                self.scheduler.stop()
                self.scheduler.thread.join()

        self.repository.close()


def main():  # here we go
    app = Application(
        run_id="001",
        worker_limit=6,
        executable_path="D:/Projects/nbody research/tarkin/cmake-build-debug/orbit_test.exe",
        database_path="./simulation.db",
        timestep=100.0  # temp
    )

    server = create_server(app)

    try:
        server.run(
            debug=True,
            use_reloader=False,  # prevent any accidental reloads from file changes -> crashes
            # also, potentially creates duplicate instances and that could create multiple schedulers which we do NOT want
        )
    finally:
        app.close()


if __name__ == "__main__":
    main()