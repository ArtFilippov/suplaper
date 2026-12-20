from collections.abc import Sequence
from dataclasses import dataclass
from sqlite3 import Connection
from typing import override

from suplaper.schedule.journal import Journal


# Successful scheduled slots persisted in the application's SQLite database.
@dataclass(frozen=True)
class Agenda(Journal):
    database: Connection

    @override
    def history(self, name: str) -> Sequence[str]:
        return [str(row[0]) for row in self.database.execute("SELECT completed FROM schedule WHERE name = ?", (name,))]

    @override
    def record(self, name: str, instant: str) -> None:
        with self.database as database:
            _ = database.execute(
                "INSERT INTO schedule VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET completed = excluded.completed",
                (name, instant)
            )
