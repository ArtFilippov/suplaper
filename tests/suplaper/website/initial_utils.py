from collections.abc import Sequence
from contextlib import closing
from datetime import date
import json
import os
from pathlib import Path
import sqlite3
from urllib.request import build_opener

from suplaper.catalog.endpoint import Endpoint
from suplaper.catalog.scholar import Scholar
from suplaper.main.__main__ import Json


def expectation(directory: Path, queries: Sequence[str]) -> None:
    catalog = Scholar(
        Endpoint(
            build_opener(),
            os.environ.get(
                "SEMANTIC_SCHOLAR_API_KEY", ""
            ),
            timeout=40.0,
            pause=float(
                os.environ.get(
                    "SEMANTIC_SCHOLAR_PAUSE", "1"
                )
            )
        ),
        Json("utf-8")
    )
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        _ = database.execute("CREATE TABLE expected (paper_id TEXT PRIMARY KEY, metadata TEXT NOT NULL)")
        bounds = (
            database.execute("SELECT min(date('now', '-3 years'), date('now', 'start of month', '-35 months', '-1 day')), date('now')")
            .fetchone()
        )
        for query in queries:
            papers = list(
                catalog.papers(
                    query,
                    date.fromisoformat(bounds[0]),
                    date.fromisoformat(bounds[1])
                )
            )
            _ = database.executemany(
                "INSERT INTO expected VALUES (?, ?) ON CONFLICT DO NOTHING",
                [(paper.identity(), paper.metadata()) for paper in papers]
            )
            print(
                json.dumps(
                    {
                        "query": query,
                        "live_candidates": len(papers)
                    }, ensure_ascii=False
                ), flush=True
            )
        print(
            "Live union (articles, year-only):",
            database.execute("SELECT count(*), count(*) FILTER (WHERE json_extract(metadata, '$.publicationDate') IS NULL) FROM expected")
            .fetchone(), flush=True
        )


def restriction(directory: Path) -> None:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        _ = database.executescript("""
            CREATE VIEW freshest AS
                SELECT coalesce(json_extract(metadata, '$.publicationDate'),
                                printf('%04d-01-01', json_extract(metadata, '$.year'))) AS published
                FROM expected ORDER BY published DESC LIMIT 200;
            CREATE TRIGGER initial_limit BEFORE INSERT ON papers
                WHEN (SELECT count(*) FROM papers) >= 200
                BEGIN SELECT RAISE(ABORT, 'Initial selection exceeded 200 before persistence'); END;
            CREATE TRIGGER initial_freshness BEFORE INSERT ON papers
                WHEN coalesce(json_extract(NEW.metadata, '$.publicationDate'),
                              printf('%04d-01-01', json_extract(NEW.metadata, '$.year')))
                     < (SELECT min(published) FROM freshest)
                BEGIN SELECT RAISE(ABORT, 'An older candidate was persisted before global selection'); END;
        """)


def dates(directory: Path, table: str) -> list[str]:
    if table not in {"papers", "expected"}:
        raise ValueError("Unknown collection table")
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        return [row[0] for row in database.execute(f"""
            SELECT coalesce(json_extract(metadata, '$.publicationDate'),
                            printf('%04d-01-01', json_extract(metadata, '$.year'))) AS published
            FROM {table} ORDER BY published DESC LIMIT 200
        """)]
