from collections.abc import Sequence
from dataclasses import dataclass
from sqlite3 import Connection
from typing import override

from suplaper.paper import Paper
from suplaper.storage.collection import Collection


# Articles and their successful search boundary share one SQLite transaction.
@dataclass(frozen=True)
class Harvest(Collection):
    database: Connection

    @override
    def collected(self) -> bool:
        return bool(
            self.database.execute("SELECT 1 FROM collection WHERE singleton = 1")
            .fetchall()
        )

    @override
    def boundary(self) -> str:
        row = (
            self.database.execute("SELECT completed FROM collection WHERE singleton = 1")
            .fetchone()
        )
        if row is None:
            raise ValueError("Initial collection has not succeeded")
        return str(row[0])

    @override
    def collect(self, papers: Sequence[Paper], *, boundary: str) -> None:
        entries = [(
            paper.identity(),
            paper.metadata(),
            paper.text()
        ) for paper in papers]
        with self.database as database:
            _ = database.executemany(
                "INSERT INTO papers VALUES (?, ?, ?) ON CONFLICT(paper_id) DO NOTHING", entries
            )
            _ = database.execute(
                "INSERT INTO collection VALUES (1, ?) ON CONFLICT(singleton) DO UPDATE SET completed = excluded.completed",
                (boundary,)
            )
