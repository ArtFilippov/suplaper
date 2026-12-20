from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from suplaper.paper.snapshot import Snapshot
from suplaper.storage.harvest import Harvest

from ..website.http_utils import site
from ..website.schedule_utils import snapshot


# Atomic storage-contract checks complement the opt-in real-source HTTP scenarios.
class TestHarvest(TestCase):
    def test_unlimited_overlapping_updates_persist_one_article_per_identity(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    harvest = Harvest(database)
                    for start, end, boundary in ((0, 200, "2026-01-01T00:00:00+00:00"), (100, 450, "2026-02-01T00:00:00+00:00")):
                        harvest.collect(
                            [
                                Snapshot(
                                    json.dumps(
                                        {
                                            "paperId": str(index),
                                            "abstract": "Stored text",
                                            "year": 2026
                                        }
                                    )
                                )
                                for index in range(
                                    start, end
                                )
                            ],
                            boundary=boundary
                        )
            state = snapshot(path)
        self.assertEqual(
            (state["papers"], state["unique"], state["boundary"]), (450, 450, "2026-02-01T00:00:00+00:00"),
            "An incremental commit retained the initial cap, duplicated identities or lost its persisted boundary"
        )

    def test_rejected_boundary_rolls_back_all_new_articles(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    harvest = Harvest(database)
                    harvest.collect(
                        [], boundary="2026-01-01T00:00:00+00:00"
                    )
                    _ = database.executescript("""
                        CREATE TRIGGER reject_boundary BEFORE UPDATE ON collection
                        BEGIN SELECT RAISE(ABORT, 'Boundary rejected'); END;
                    """)
                    try:
                        harvest.collect(
                            [
                                Snapshot(
                                    json.dumps(
                                        {
                                            "paperId": str(index),
                                            "abstract": "Stored text",
                                            "year": 2026
                                        }
                                    )
                                )
                                for index in range(250)
                            ],
                            boundary="2026-02-01T00:00:00+00:00"
                        )
                    except sqlite3.IntegrityError:
                        pass
            state = snapshot(path)
        self.assertEqual(
            (state["papers"], state["boundary"]), (0, "2026-01-01T00:00:00+00:00"),
            "A failed boundary update left partial articles or advanced the successful search boundary"
        )
