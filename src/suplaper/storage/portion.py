from collections.abc import Iterable
from dataclasses import dataclass
from sqlite3 import Connection
from typing import override

from suplaper.documents import Documents
from suplaper.paper import Paper
from suplaper.storage.queue import Queue


# A durable slot selection and its attempts, consumed under one workflow lease.
# Saved results/failures settle an attempt even if SIGKILL precedes its final mark.
@dataclass(frozen=True)
class Portion(Queue):
    origin: Queue
    database: Connection
    documents: Documents
    slot: str

    @override
    def pending(self, n: int) -> Iterable[Paper]:
        with self.database as database:
            _ = database.execute("BEGIN IMMEDIATE")
            if database.execute(
                "INSERT INTO daily_slots VALUES (?) ON CONFLICT DO NOTHING", (self.slot,)
            ).rowcount:
                _ = database.executemany(
                    """INSERT INTO daily_attempts VALUES (?, ?, ?,
                        (SELECT coalesce(max(rowid), 0) FROM failures), 'selected')""",
                    [(self.slot, paper.identity(), ordinal) for ordinal, paper in enumerate(self.origin.pending(n))]
                )
        for identity, in self.database.execute(
            "SELECT paper_id FROM daily_attempts WHERE slot = ? ORDER BY ordinal", (self.slot,)
        ).fetchall():
            with self.database as database:
                row = database.execute(
                    """
                    UPDATE daily_attempts SET state = 'started'
                    WHERE slot = ? AND paper_id = ? AND state != 'finished'
                        AND paper_id NOT IN (SELECT paper_id FROM analyses)
                        AND NOT EXISTS (SELECT 1 FROM failures
                            WHERE failures.paper_id = daily_attempts.paper_id
                                AND failures.rowid > daily_attempts.failures)
                    RETURNING (SELECT metadata FROM papers WHERE papers.paper_id = daily_attempts.paper_id)
                    """,
                    (self.slot, identity)
                ).fetchone()
            if row is not None:
                yield self.documents.paper(
                    row[0].encode("utf-8")
                )
            with self.database as database:
                _ = database.execute(
                    "UPDATE daily_attempts SET state = 'finished' WHERE slot = ? AND paper_id = ?",
                    (self.slot, identity)
                )
