from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase

from suplaper.main.__main__ import layout
from suplaper.model.blank import Blank
from suplaper.model.fixed import Fixed

from ..website.daily_utils import backlog, finals, identities
from ..website.http_utils import cycle, failure, page, require, site
from ..website.preparation_utils import document, echo, processing, seed
from ..website.review_utils import form, invariants, submission, values
from ..website.schedule_utils import completion, held, rewind, scheduled, snapshot


# Recovery is observed through HTTP with faults in real SQLite transactions.
class TestMaster(TestCase):
    def test_failure_history_outage_does_not_report_a_successful_cycle(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with processing(
                path,
                Fixed({})
            ) as address:
                seed(
                    path, pdf="", abstract="Available text"
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.executescript("""
                        CREATE TRIGGER reject_failure BEFORE INSERT ON failures
                        BEGIN SELECT RAISE(ABORT, 'Failure history unavailable'); END;
                    """)
                diagnostic = failure(address)
        self.assertIn(
            "Failure history unavailable", diagnostic,
            "A failure-history outage was hidden or reported as a successful cycle"
        )

    def test_killed_background_cycle_resumes_without_losing_durable_changes(self) -> None:
        started = Event()
        release = Event()
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, n=3
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "edited", "2025", 3
                        ),
                        (
                            "deleted", "2025", 2
                        ),
                        (
                            "failed", "2025", 1
                        )
                    )
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.execute("UPDATE papers SET metadata = json_set(metadata, '$.abstract', ''), abstract = '' WHERE paper_id = 'failed'")
                _ = cycle(address)
                _ = submission(
                    address, "/save?paperId=edited",
                    values("Before SIGKILL")
                )
                _ = submission(
                    address, "/delete?paperId=deleted", {}
                )
                original = invariants(path)
            rewind(
                path,
                datetime.now(timezone.utc)
                .isoformat()
            )
            with held(
                started, release,
                document(("Interrupted download",))
            ) as url:
                seed(
                    path, pdf=url, abstract="Recovery after SIGKILL"
                )
                with site(
                    path, n=3, automatic=True, abrupt=True
                ) as address:
                    if not started.wait(15):
                        raise RuntimeError("The background cycle did not reach the interruption point")
                    before = snapshot(path)
                    edited = form(
                        address, "edited"
                    )
            with site(
                path, n=3, automatic=True
            ) as address:
                after = completion(
                    path, timeout=15
                )
                visible = identities(
                    page(address)
                )
                manual = form(
                    address, "edited"
                )
                retained = invariants(path)[1:]
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    recovered = (
                        database.execute("SELECT t.content, a.result FROM texts t JOIN analyses a USING (paper_id) WHERE paper_id = 'article'")
                        .fetchone()
                    )
                    failures = (
                        database.execute("SELECT paper_id, reason FROM failures ORDER BY rowid")
                        .fetchall()
                    )
        checks = {
            "interruption": before["analyses"] == before["rows"] == 2 and before["daily"] == "",
            "resume": after["analyses"] == after["rows"] == 3 and after["boundary"] == before["boundary"],
            "errors": before["failures"] == after["failures"] == 2,
            "reasons": all(entry[0] == "failed" and "no available abstract" in entry[1] for entry in failures),
            "deletion": visible == ["edited", "article"],
            "editing": manual == edited == values("Before SIGKILL"),
            "durability": retained == original,
            "recovery": recovered[0] == "Recovery after SIGKILL" and set(json.loads(recovered[1]).values()) == {""}
        }
        self.assertTrue(
            all(
                checks.values()
            ),
            "A killed cycle lost committed data, errors, edits/deletion, advanced collection or failed to resume its unfinished article and daily slot"
        )

    def test_live_errors_publication_and_restart_preserve_real_articles(self) -> None:
        require()
        query = os.environ.get(
            "SUPLAPER_RECOVERY_QUERY",
            '"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"'
        )
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with processing(
                path,
                Fixed({}),
                queries=(query,)
            ) as address:
                rejected = identities(
                    cycle(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                papers = (
                    database.execute("SELECT paper_id FROM texts ORDER BY paper_id")
                    .fetchall()
                )
                if len(papers) < 2:
                    raise RuntimeError("Live source did not supply two texts for recovery")
                identity = papers[0][0]
                before = (
                    database.execute("SELECT paper_id, occurred, reason FROM failures ORDER BY rowid")
                    .fetchall()
                )
                _ = database.executescript(f"""
                    CREATE TRIGGER reject_publication BEFORE INSERT ON rows
                    WHEN NEW.paper_id = '{identity}'
                    BEGIN SELECT RAISE(ABORT, 'Live publication interrupted'); END;
                """)
            with site(
                path, ("(",), timeout=0.000001
            ) as address:
                partial = identities(
                    cycle(address)
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    durable = (
                        database.execute(
                            "SELECT result FROM analyses WHERE paper_id = ?", (identity,)
                        ).fetchone()
                    )
                    _ = database.execute("DROP TRIGGER reject_publication")
                edited = partial[0]
                _ = submission(
                    address, f"/save?paperId={edited}",
                    values("Live manual edit")
                )
            finals(path)
            with processing(
                path,
                echo(path)
            ) as address:
                recovered = identities(
                    cycle(address)
                )
                original = invariants(path)
                manual = form(
                    address, edited
                )
                _ = submission(
                    address, f"/delete?paperId={identity}", {}
                )
            with site(
                path, ("(",), timeout=0.000001
            ) as address:
                repeated = identities(
                    cycle(address)
                )
                retained = invariants(path)
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    after = (
                        database.execute("SELECT paper_id, occurred, reason FROM failures ORDER BY rowid")
                        .fetchall()
                    )
                    counts = (
                        database.execute("SELECT (SELECT count(*) FROM papers), (SELECT count(*) FROM texts), (SELECT count(*) FROM analyses), (SELECT count(*) FROM rows), (SELECT count(*) FROM deletions)")
                        .fetchone()
                    )
            untouched = not (path / "inputs.jsonl").exists()
            print(
                f"Live recovery: papers/texts/analyses/rows/deletions={counts}; schema errors={len(before)}; partial={partial}; recovered={recovered}; visible={repeated}; ML retry absent={untouched}", flush=True
            )
        checks = {
            "schema rejection": not rejected and all("eleven required fields" in entry[2] for entry in before),
            "durable data": len(before) == counts[0] == counts[1] == counts[2] == counts[3],
            "partial publication": len(partial) == counts[0] - 1,
            "recovery": set(recovered) == {paper[0] for paper in papers},
            "deletion": counts[4] == 1 and repeated == partial,
            "preservation": retained == original and before == after[:-1],
            "manual edit": manual == values("Live manual edit"),
            "publication failure": after[-1][0] == identity and after[-1][2] == "Live publication interrupted",
            "final empty result": set(json.loads(durable[0]).values()) == {""} and untouched
        }
        self.assertTrue(
            all(
                checks.values()
            ),
            "Real-source failures blocked other articles, lost durable data/edits/deletion or caused successful empty analyses to run again after publication failure/restart"
        )

    def test_live_interrupted_initial_restarts_with_the_global_limit(self) -> None:
        require()
        query = os.environ.get(
            "SUPLAPER_INITIAL_RECOVERY_QUERY", '"diffusion language models"'
        )
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, (query,), n=1
            ) as address:
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.executescript("""
                        CREATE TRIGGER initial_limit BEFORE INSERT ON papers
                        WHEN (SELECT count(*) FROM papers) >= 200
                        BEGIN SELECT RAISE(ABORT, 'Initial selection exceeded 200'); END;
                        CREATE TRIGGER reject_initial BEFORE INSERT ON collection
                        BEGIN SELECT RAISE(ABORT, 'Initial commit interrupted'); END;
                    """)
                diagnostic = failure(address)
                if "Initial commit interrupted" not in diagnostic:
                    raise RuntimeError(f"Live source did not reach initial commit: {diagnostic}")
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                interrupted = (
                    database.execute("SELECT (SELECT count(*) FROM papers), (SELECT count(*) FROM collection)")
                    .fetchone()
                )
                _ = database.execute("DROP TRIGGER reject_initial")
            print(
                f"Live initial interrupted: papers/boundaries={interrupted}; diagnostic={diagnostic}", flush=True
            )
            with site(
                path, (query,), n=1
            ) as address:
                _ = cycle(address)
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    completed = (
                        database.execute("SELECT count(*), count(DISTINCT paper_id), (SELECT completed FROM collection) FROM papers")
                        .fetchone()
                    )
            with site(
                path, ("(",), timeout=0.000001, n=1
            ) as address:
                _ = cycle(address)
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    restarted = (
                        database.execute("SELECT count(*), count(DISTINCT paper_id), (SELECT completed FROM collection) FROM papers")
                        .fetchone()
                    )
            print(
                f"Live initial recovery: interrupted={interrupted}; completed={completed}; restart={restarted}", flush=True
            )
        self.assertTrue(
            interrupted == (0, 0) and completed == restarted and completed[0] == completed[1] == 200 and completed[2],
            "An interrupted real initial search advanced its boundary, exceeded the global limit or failed to recover durably after restart"
        )

    def test_publication_failure_does_not_block_the_remaining_articles(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with processing(
                path,
                Blank(
                    layout()
                ),
                n=2, instant="2026-01-08T12:00:00+00:00"
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "first", "2025", 2
                        ),
                        (
                            "second", "2025", 1
                        )
                    )
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.executescript("""
                        CREATE TRIGGER reject_publication BEFORE INSERT ON rows
                        WHEN NEW.paper_id = 'first'
                        BEGIN SELECT RAISE(ABORT, 'Publication interrupted'); END;
                    """)
                visible = identities(
                    cycle(address)
                )
                backlog(
                    path,
                    (
                        (
                            "third", "2025", 0
                        ),
                    )
                )
                repeated = identities(
                    cycle(address)
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    state = (
                        database.execute("SELECT (SELECT count(*) FROM analyses), count(*), min(paper_id), count(*) FILTER (WHERE instr(reason, 'Publication interrupted') > 0) FROM failures")
                        .fetchone()
                    )
        self.assertEqual(
            (
                visible, repeated, state
            ),
            (
                ["second"],
                [
                    "second", "third"
                ],
                (
                    3, 2, "first", 2
                )
            ),
            "A new or retried publication failure blocked another article, lost the durable result or omitted its reason"
        )

    def test_publication_retry_preserves_final_analysis_edits_and_deletion(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, n=2
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "first", "2025", 2
                        ),
                        (
                            "second", "2025", 1
                        )
                    )
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.executescript("""
                        CREATE TRIGGER reject_publication BEFORE INSERT ON rows
                        WHEN NEW.paper_id = 'first'
                        BEGIN SELECT RAISE(ABORT, 'Publication interrupted'); END;
                    """)
                _ = cycle(address)
                _ = submission(
                    address, "/save?paperId=second",
                    values("Manual edit")
                )
            finals(path)
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                retained = (
                    database.execute("SELECT result FROM analyses WHERE paper_id = 'first'")
                    .fetchone()
                )
                _ = database.execute("DROP TRIGGER reject_publication")
            with site(
                path, ("(",), timeout=0.000001, n=1
            ) as address:
                visible = identities(
                    cycle(address)
                )
                original = invariants(path)
                edited = form(
                    address, "second"
                )
                _ = submission(
                    address, "/delete?paperId=first", {}
                )
            with site(
                path, ("(",), timeout=0.000001, n=1
            ) as address:
                restarted = identities(
                    cycle(address)
                )
                unchanged = invariants(path)
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    state = (
                        database.execute("SELECT (SELECT count(*) FROM failures), (SELECT result FROM analyses WHERE paper_id = 'first')")
                        .fetchone()
                    )
        self.assertTrue(
            visible == ["second", "first"] and restarted == ["second"] and edited == values("Manual edit") and original == unchanged and retained == (state[1],) and state[0] == 1,
            "Publication retry recalculated a final result, lost edits/deletion, duplicated rows or changed the failure history across process restarts"
        )

    def test_analysis_write_failure_retries_in_the_next_daily_portion(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                backlog(
                    path,
                    (
                        (
                            "first", "2025", 3
                        ),
                        (
                            "second", "2025", 2
                        ),
                        (
                            "waiting", "2025", 1
                        )
                    )
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.executescript("""
                        CREATE TRIGGER reject_analysis BEFORE INSERT ON analyses
                        WHEN NEW.paper_id = 'first'
                        BEGIN SELECT RAISE(ABORT, 'Analysis commit interrupted'); END;
                    """)
            with scheduled(
                path, "2026-01-08T12:00:00+00:00", "UTC", "04:00"
            ) as address:
                first = identities(
                    cycle(address)
                )
                same = identities(
                    cycle(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                before = (
                    database.execute("SELECT (SELECT count(*) FROM analyses), (SELECT count(*) FROM texts), (SELECT reason FROM failures), (SELECT completed FROM schedule)")
                    .fetchone()
                )
                _ = database.execute("DROP TRIGGER reject_analysis")
            finals(path)
            with scheduled(
                path, "2026-01-09T12:00:00+00:00", "UTC", "04:00"
            ) as address:
                following = identities(
                    cycle(address)
                )
            with scheduled(
                path, "2026-01-10T12:00:00+00:00", "UTC", "04:00"
            ) as address:
                last = identities(
                    cycle(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                failures = (
                    database.execute("SELECT paper_id, reason FROM failures")
                    .fetchall()
                )
        self.assertEqual(
            (
                first, same, following, last, before, failures
            ),
            (
                [],
                [],
                ["first"],
                [
                    "first", "second"
                ],
                (
                    0, 1, "Analysis commit interrupted", "2026-01-08T04:00:00+00:00"
                ),
                [
                    (
                        "first", "Analysis commit interrupted"
                    )
                ]
            ),
            "An interrupted analysis became successful, consumed extra quota or failed to retry with its saved text/error at the next daily slot"
        )
