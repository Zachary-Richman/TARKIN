import json
from datetime import datetime, timezone

from storage.sqlite3_wrapper import Wrapper as DatabaseWrapper


class Repository:

    def __init__(
        self,
        run_seed: str,
        database_path: str = "./simulations.db"
    ):
        self.database_path = database_path
        self.table_name = "simulations"
        self.run_seed = run_seed

        self.db_cols = {
            "Job_id": "INTEGER PRIMARY KEY",
            "System_id": "INTEGER NOT NULL",
            "Seed": "TEXT NOT NULL",
            "N_planets": "INTEGER NOT NULL",
            "Condition": "TEXT NOT NULL",
            "Job_JSON": "TEXT NOT NULL",
            "Result": "TEXT",
            "Was_stable": "INTEGER",
            "Instability_location": "INTEGER",
            "Failed": "INTEGER NOT NULL DEFAULT 0",
            "Status": "TEXT NOT NULL DEFAULT 'PENDING'",
            "Creation_timestamp": "TEXT NOT NULL",
            "Finalization_timestamp": "TEXT",
        }

        self.db = DatabaseWrapper(
            self.database_path,
            self.db_cols,
        )

        self._create_database()

    def _create_database(self) -> None:
        self.db.generate_table(self.table_name)

    @staticmethod
    def _timestamp() -> str:
        return datetime.now(timezone.utc).isoformat(
            timespec="milliseconds"
        )

    def write_initial_commits(self, jobs: list[str]) -> None:
        """
        Persist a batch of generated JSON job payloads.
        """

        timestamp = self._timestamp()
        rows = []

        for payload in jobs:
            job = json.loads(payload)
            metadata = job["metadata"]

            rows.append({
                "Job_id": metadata["job_id"],
                "System_id": metadata["system_id"],
                "Seed": self.run_seed,
                "N_planets": job["planet_count"],
                "Condition": (
                    "control"
                    if metadata["condition"] == 0
                    else "perturbed"
                ),
                "Job_JSON": payload,
                "Result": None,
                "Was_stable": None,
                "Instability_location": None,
                "Failed": 0,
                "Status": "PENDING",
                "Creation_timestamp": timestamp,
                "Finalization_timestamp": None,
            })

        self.db.write_row_batch(self.table_name, rows)

    def mark_running(self, job_id: int) -> None:
        self.db.execute(
            """
            UPDATE simulations
            SET Status = 'RUNNING'
            WHERE Job_id = ? AND Status = 'PENDING'
            """,
            (job_id,),
        )

    def complete_job(
        self,
        job_id: int,
        result: str,
        was_stable: int | None = None,
        instability_location: int | None = None,
    ) -> None:
        """
        Save the result and mark the job completed.
        """

        self.db.execute(
            """
            UPDATE simulations
            SET
                Result = ?,
                Was_stable = ?,
                Instability_location = ?,
                Status = 'COMPLETED',
                Finalization_timestamp = ?
            WHERE Job_id = ? AND Status = 'RUNNING'
            """,
            (
                result,
                was_stable,
                instability_location,
                self._timestamp(),
                job_id,
            ),
        )

    def mark_failed(self, job_id: int, error: str) -> None:
        self.db.execute(
            """
            UPDATE simulations
            SET
                Result = ?,
                Failed = 1,
                Status = 'FAILED',
                Finalization_timestamp = ?
            WHERE Job_id = ? AND Status = 'RUNNING'
            """,
            (
                error,
                self._timestamp(),
                job_id,
            ),
        )

    def get_pending_jobs(self) -> list:
        return self.db.fetch_all(
            """
            SELECT *
            FROM simulations
            WHERE Status = 'PENDING'
            ORDER BY Job_id
            """
        )

    def get_job(self, job_id: int):
        rows = self.db.fetch_all(
            """
            SELECT *
            FROM simulations
            WHERE Job_id = ?
            """,
            (job_id,),
        )

        return rows[0] if rows else None

    def close(self) -> None:
        self.db.close()
