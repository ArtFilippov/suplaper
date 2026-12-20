from unittest import TestCase

from suplaper.encoding import Encoding
from suplaper.paper.snapshot import Snapshot
from suplaper.storage.candidates import Candidates
from suplaper.storage.pending import Pending

from .queue_utils import exchange, selection


# Standalone selection and durable incremental claims remain different queue contracts.
class TestQueue(TestCase):
    def test_standalone_selection_returns_only_its_portion(self) -> None:
        with selection() as database:
            observed = [paper.identity() for paper in Candidates(exchange(database), Encoding(Snapshot, "utf-8")).pending(1)]
        self.assertEqual(
            observed, ["first"], "Standalone remote selection exceeded its historical quota"
        )

    def test_scheduled_selection_does_not_advance_before_consumption(self) -> None:
        with selection() as database:
            pending = iter(
                Pending(
                    exchange(database),
                    Encoding(
                        Snapshot, "utf-8"
                    ),
                    "2026-12-20T04:00:00+00:00"
                ).pending(2)
            )
            _ = next(pending)
            observed = (
                database.execute("SELECT paper_id, state FROM daily_attempts ORDER BY ordinal")
                .fetchall()
            )
        self.assertEqual(
            observed,
            [
                (
                    "first", "started"
                ),
                (
                    "second", "selected"
                )
            ],
            "Remote iteration advanced a scheduled claim before the consumer finished"
        )
