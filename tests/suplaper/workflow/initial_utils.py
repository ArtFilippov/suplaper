from collections.abc import Mapping, Sequence
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from suplaper.catalog.results import Results
from suplaper.clock.moment import Moment
from suplaper.main.__main__ import Json, layout
from suplaper.paper import Paper
from suplaper.paper.snapshot import Snapshot
from suplaper.storage.harvest import Harvest
from suplaper.storage.sqlite import Sqlite
from suplaper.workflow.initial import Initial


def article(identity: str, published: date, title: str) -> Paper:
    return Snapshot(
        json.dumps(
            {
                "paperId": identity,
                "title": title,
                "year": published.year,
                "publicationDate": published.isoformat(),
                "abstract": "Local selection fixture"
            }
        )
    )


def selection(responses: Mapping[str, Sequence[Paper]]) -> Sequence[Paper]:
    with TemporaryDirectory() as directory, closing(
        sqlite3.connect(
            Path(directory) / "selection.sqlite3"
        )
    ) as database:
        clock = Moment("2026-12-20T12:00:00+00:00")
        storage = Sqlite(
            database,
            Json("utf-8"),
            layout(),
            clock
        )
        storage.prepare()
        _ = database.executescript("""
            CREATE TRIGGER unique_insertion BEFORE INSERT ON papers
                WHEN EXISTS (SELECT 1 FROM papers WHERE paper_id = NEW.paper_id)
                BEGIN SELECT RAISE(ABORT, 'Initial selection attempted a duplicate insertion'); END;
            CREATE TRIGGER initial_limit BEFORE INSERT ON papers
                WHEN (SELECT count(*) FROM papers) >= 200
                BEGIN SELECT RAISE(ABORT, 'Initial selection exceeded 200 before persistence'); END;
        """)
        Initial(
            Results(responses),
            Harvest(database),
            tuple(responses),
            clock
        ).run()
        return storage.papers()
