
import sqlite3
from threading import RLock


class Wrapper:

    def __init__(self, path: str, cols: dict[str, str]):
        self.database_path = path
        self.table_cols = cols

        # The scheduler and dashboard may access this connection
        # from different threads. All access is protected by a lock.
        self.connection = sqlite3.connect(
            self.database_path,
            check_same_thread=False,
        )

        self.connection.row_factory = sqlite3.Row
        self.lock = RLock()

    def generate_table(self, table_name: str) -> None:

        if not self.table_cols:
            raise ValueError("Must have at least one column.")

        column_definitions = ", ".join(
            f"{name} {definition}"
            for name, definition in self.table_cols.items()
        )

        query = (
            f"CREATE TABLE IF NOT EXISTS "
            f"{table_name} ({column_definitions})"
        )

        with self.lock:
            self.connection.execute(query)
            self.connection.commit()

    def write_row(self, table_name: str, row: dict) -> None:

        if not row:
            return

        columns = ", ".join(row.keys())
        placeholders = ", ".join(["?"] * len(row))

        query = (
            f"INSERT INTO {table_name} "
            f"({columns}) VALUES ({placeholders})"
        )

        with self.lock:
            self.connection.execute(query, tuple(row.values()))
            self.connection.commit()

    def write_row_batch(self, table_name: str, rows: list[dict]) -> None:

        if not rows:
            return

        # All rows must have the same columns.
        column_order = list(rows[0].keys())

        if any(list(row.keys()) != column_order for row in rows):
            raise ValueError("All rows must have identical column order.")

        columns = ", ".join(column_order)
        placeholders = ", ".join(["?"] * len(column_order))

        query = (
            f"INSERT INTO {table_name} "
            f"({columns}) VALUES ({placeholders})"
        )

        values = [
            tuple(row[column] for column in column_order)
            for row in rows
        ]

        with self.lock:
            with self.connection:
                self.connection.executemany(query, values)

    def execute(self, query: str, parameters: tuple = ()) -> None:

        with self.lock:
            with self.connection:
                self.connection.execute(query, parameters)

    def fetch_all(self, query: str, parameters: tuple = ()) -> list[sqlite3.Row]:

        with self.lock:
            cursor = self.connection.execute(query, parameters)
            rows = cursor.fetchall()
            cursor.close()

        return rows

    def close(self) -> None:

        with self.lock:
            self.connection.close()
