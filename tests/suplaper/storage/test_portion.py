from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from ..website.daily_utils import backlog, finals, identities
from ..website.http_utils import cycle, failure, page, site
from ..website.restart_utils import crash, interrupt, mark, suspension
from ..website.review_utils import form, submission, values
from ..website.schedule_utils import completion, scheduled
from .quota_utils import interruption


# A partially published daily slot keeps its original quota after SIGKILL.
class TestPortion(TestCase):
    def test_selection_precedes_the_first_claim_and_ignores_later_candidates(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            before = interruption(
                path, stage="claim"
            )
            backlog(
                path,
                [
                    (
                        "new-historical", "2025", 999
                    ),
                    (
                        "aaa-fresh", "2026-01-08", 0
                    )
                ]
            )
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=4
            ) as address:
                rows = identities(
                    cycle(address)
                )
        self.assertEqual(
            (
                before, rows
            ),
            (
                {
                    "selection": 4,
                    "texts": 0,
                    "analyses": 0,
                    "failures": 0
                },
                [
                    "fresh-0", "fresh-1", "older-0", "older-1"
                ]
            ),
            "The first claim preceded durable membership or restart replaced it with newer candidates"
        )

    def test_saved_text_without_result_or_failure_resumes_the_same_selection(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            before = interruption(
                path, stage="text"
            )
            backlog(
                path,
                [
                    (
                        "new-historical", "2025", 999
                    ),
                    (
                        "aaa-fresh", "2026-01-08", 0
                    )
                ]
            )
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=1
            ) as address:
                rows = identities(
                    cycle(address)
                )
        self.assertEqual(
            (
                before, rows
            ),
            (
                {
                    "selection": 4,
                    "texts": 1,
                    "analyses": 0,
                    "failures": 0
                },
                [
                    "fresh-0", "fresh-1", "older-0", "older-1"
                ]
            ),
            "A text-only interruption lost an unfinished attempt or changed the reserved membership"
        )

    def test_saved_result_without_publication_or_failure_is_final(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            before = interruption(
                path, stage="result"
            )
            finals(path)
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=4
            ) as address:
                rows = identities(
                    cycle(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                errors = (
                    database.execute("SELECT count(*) FROM failures")
                    .fetchone()
                )[0]
        self.assertEqual(
            (
                before, rows, errors
            ),
            (
                {
                    "selection": 4,
                    "texts": 1,
                    "analyses": 1,
                    "failures": 0
                },
                [
                    "fresh-0", "fresh-1", "older-0", "older-1"
                ],
                0
            ),
            "A result-only interruption repeated successful work, lost publication or refilled its slot"
        )

    def test_both_quotas_and_edits_survive_repeated_kills_and_priority_changes(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            _ = crash(
                path, fresh=3
            )
            finals(path)
            with suspension(
                path, n=4
            ) as address:
                _ = submission(
                    address, "/save?paperId=older-0",
                    values("During blocked PDF")
                )
                backlog(
                    path,
                    [
                        (
                            "new-historical", "2025", 999
                        ),
                        (
                            "aaa-fresh",
                            datetime.now(timezone.utc)
                            .date()
                            .isoformat(),
                            0
                        )
                    ]
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    selected = (
                        database.execute("SELECT paper_id FROM daily_attempts ORDER BY ordinal")
                        .fetchall()
                    )
            with suspension(
                path, n=1
            ):
                pass
            with site(
                path, n=4, automatic=True
            ) as address:
                _ = completion(
                    path, timeout=15
                )
                rows = identities(
                    page(address)
                )
                edited = form(
                    address, "older-0"
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    errors = (
                        database.execute("SELECT count(*) FROM failures")
                        .fetchone()
                    )[0]
        self.assertEqual(
            (
                selected, rows, edited, errors
            ),
            (
                [
                    ("fresh-0",),
                    ("fresh-1",),
                    ("older-0",),
                    ("older-1",)
                ],
                [
                    "fresh-0", "fresh-1", "older-0", "older-1"
                ],
                values("During blocked PDF"),
                0
            ),
            "Repeated kills expanded either quota, repeated successful work or blocked/lost concurrent edits"
        )

    def test_killed_slot_does_not_select_a_replacement_portion(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            before = crash(path)
            with site(
                path, n=2, automatic=True
            ) as address:
                _ = completion(
                    path, timeout=15
                )
                after = identities(
                    page(address)
                )
        self.assertEqual(
            (
                before, after
            ),
            (
                ["older-0"],
                [
                    "older-0", "older-1"
                ]
            ),
            "Restart replaced the interrupted daily selection and exceeded its historical quota"
        )

    def test_repeated_kills_and_a_larger_configuration_do_not_refill_the_slot(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            _ = crash(path)
            _ = interrupt(
                path, n=4
            )
            with site(
                path, n=4, automatic=True
            ) as address:
                _ = completion(
                    path, timeout=15
                )
                rows = identities(
                    page(address)
                )
        self.assertEqual(
            rows, ["older-0", "older-1"],
            "Repeated crashes or a larger configured quota expanded an already selected slot"
        )

    def test_restart_resumes_selected_articles_that_had_not_started(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            _ = crash(
                path, n=3
            )
            with site(
                path, n=3, automatic=True
            ) as address:
                _ = completion(
                    path, timeout=15
                )
                rows = identities(
                    page(address)
                )
        self.assertEqual(
            rows, ["older-0", "older-1", "older-2"],
            "Restart lost the unstarted remainder or replaced it with another historical article"
        )

    def test_restart_does_not_refill_either_independent_queue(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            _ = crash(
                path, fresh=3
            )
            with site(
                path, n=2, automatic=True
            ) as address:
                _ = completion(
                    path, timeout=15
                )
                rows = identities(
                    page(address)
                )
        self.assertEqual(
            rows, ["fresh-0", "fresh-1", "older-0", "older-1"],
            "Restart refilled the completed fresh queue or exceeded the historical quota"
        )

    def test_saved_failure_before_final_mark_waits_until_the_next_slot(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            mark(
                path, stage="analysis"
            )
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=2
            ) as address:
                same = identities(
                    cycle(address)
                )
            with scheduled(
                path, "2026-01-09T12:00:00+00:00", "UTC", "04:00", n=2
            ) as address:
                following = identities(
                    cycle(address)
                )
        self.assertEqual(
            (
                same, following
            ),
            (
                ["older-1"],
                [
                    "older-1", "older-0", "older-2"
                ]
            ),
            "A saved failure was retried or replaced within its slot, or could not retry the next day"
        )

    def test_saved_success_before_final_mark_is_not_analyzed_again(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            mark(
                path, stage="success"
            )
            finals(path)
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=2
            ) as address:
                rows = identities(
                    cycle(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                errors = (
                    database.execute("SELECT count(*) FROM failures")
                    .fetchone()
                )[0]
        self.assertEqual(
            (
                rows, errors
            ),
            (
                [
                    "older-0", "older-1"
                ],
                0
            ),
            "A crash before the final mark repeated a successful analysis or refilled its slot"
        )

    def test_publication_recovery_before_final_mark_does_not_repeat_ml(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            mark(
                path, stage="publication"
            )
            finals(path)
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=2
            ) as address:
                rows = identities(
                    cycle(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                errors = (
                    database.execute("SELECT count(*) FROM failures")
                    .fetchone()
                )[0]
        self.assertEqual(
            (
                rows, errors
            ),
            (
                [
                    "older-0", "older-1"
                ],
                1
            ),
            "Publication recovery repeated ML, lost its original failure or expanded the daily quota"
        )

    def test_selection_failure_rolls_back_the_whole_reservation(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                backlog(
                    path, [(f"older-{index}", "2025", 4 - index) for index in range(4)]
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                _ = database.executescript("""
                    CREATE TRIGGER reject_selection BEFORE INSERT ON daily_attempts
                    WHEN NEW.ordinal = 1
                    BEGIN SELECT RAISE(ABORT, 'Selection interrupted'); END;
                """)
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=2
            ) as address:
                _ = failure(address)
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                before = (
                    database.execute("SELECT (SELECT count(*) FROM daily_slots), count(*) FROM daily_attempts")
                    .fetchone()
                )
                _ = database.execute("DROP TRIGGER reject_selection")
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=2
            ) as address:
                rows = identities(
                    cycle(address)
                )
        self.assertEqual(
            (
                before, rows
            ),
            (
                (
                    0, 0
                ),
                [
                    "older-0", "older-1"
                ]
            ),
            "Selection committed a partial reservation or failed to recover its original quota"
        )

    def test_empty_selection_survives_a_failed_slot_mark_without_refill(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                backlog(
                    path, []
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                _ = database.executescript("""
                    CREATE TRIGGER reject_slot BEFORE INSERT ON schedule
                    BEGIN SELECT RAISE(ABORT, 'Slot mark interrupted'); END;
                """)
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00"
            ) as address:
                _ = failure(address)
            backlog(
                path,
                [
                    (
                        "late", "2025", 1
                    )
                ]
            )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                _ = database.execute("DROP TRIGGER reject_slot")
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00"
            ) as address:
                rows = identities(
                    cycle(address)
                )
        self.assertEqual(
            rows, [], "Restart refilled an empty daily selection after a failed slot mark"
        )
