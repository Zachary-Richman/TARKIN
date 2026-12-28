import subprocess
from pathlib import Path

from manager.jobs.job_builder import Job

class Executor:
    def __init__(self, executable_path: str):
        self.executable = Path(executable_path)

    def submit(self, job: Job):
        if not self.executable.exists():
            raise FileNotFoundError(self.executable)

        process = subprocess.run(
            [str(self.executable)],  # ensures its a string for the path
            input = job.payload,
             capture_output = True,
            text = True,
            check = False,
        )

        if process.returncode != 0:
            raise RuntimeError(
                f"Job {job.job_id} failed.\n"
                f"Exit code: {process.returncode}\n"
                f"stderr: {process.stderr}"
            )

        if not process.stdout:
            raise RuntimeError(
                f"Job {job.job_id} produced no stdout."
            )

        return process.stdout