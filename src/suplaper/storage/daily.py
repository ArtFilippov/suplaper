from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from sqlite3 import Connection
from typing import override

from suplaper.clock import Clock
from suplaper.documents import Documents
from suplaper.paper import Paper
from suplaper.storage.queue import Queue


# Independent fresh and historical portions of unfinished SQLite articles.
@dataclass(frozen=True)
class Daily(Queue):
    database: Connection
    documents: Documents
    clock: Clock

    @override
    def pending(self, n: int) -> Sequence[Paper]:
        if n <= 0:
            raise ValueError("Daily portion must be positive")
        today = (
            datetime.fromisoformat(
                self.clock.now()
            ).date()
        )
        with self.database as database:
            return [
                self.documents.paper(row[0].encode("utf-8"))
                for row in database.execute(
                    """
                    WITH candidates AS (
                        SELECT paper_id, metadata,
                            COALESCE(json_extract(metadata, '$.publicationDate'),
                                printf('%04d-01-01', json_extract(metadata, '$.year'))) AS published,
                            COALESCE(json_extract(metadata, '$.citationCount'), 0) AS citations
                        FROM papers WHERE paper_id NOT IN (SELECT paper_id FROM analyses)
                    ), fresh AS (
                        SELECT *, 0 AS queue FROM candidates
                        WHERE published BETWEEN :boundary AND :today
                        ORDER BY published DESC, paper_id LIMIT :n
                    ), older AS (
                        SELECT *, 1 AS queue FROM candidates
                        WHERE published < :boundary
                        ORDER BY citations DESC, published DESC, paper_id LIMIT :n
                    )
                    SELECT metadata FROM (
                        SELECT * FROM fresh UNION ALL SELECT * FROM older
                    ) ORDER BY queue, CASE WHEN queue = 1 THEN citations ELSE 0 END DESC,
                        published DESC, paper_id
                    """,
                    {
                        "boundary": (today - timedelta(days=7)).isoformat(),
                        "today": today.isoformat(),
                        "n": n
                    }
                )
            ]
