from contextlib import closing, ExitStack
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from urllib.parse import urlencode, urlsplit

from .daily_utils import backlog, identities
from .distributed_utils import storage
from .http_utils import cycle, page, require, site
from .monolith_utils import extraction, files
from .preparation_utils import document
from .review_utils import finality, form, invariants, status, submission, values
from .schedule_utils import completion, held, rewind


# Remote Storage is exercised through the running application's public HTTP interface.
class TestRest(TestCase):
    def test_remote_storage_restart_preserves_inflight_daily_quota(self) -> None:
        started = Event()
        release = Event()
        with TemporaryDirectory() as directory, TemporaryDirectory() as application, held(
            started, release,
            document(("Remote daily PDF",))
        ) as url:
            path, work = Path(directory), Path(application)
            today = (
                datetime.now(timezone.utc)
                .date()
            )
            day = today - timedelta(days=1)
            with ExitStack() as processes:
                with storage(path) as remote:
                    backlog(
                        path,
                        (
                            (
                                "fresh-first",
                                today.isoformat(),
                                0
                            ),
                            (
                                "fresh-waiting",
                                day.isoformat(),
                                0
                            ),
                            (
                                "older-first", "2025", 2
                            ),
                            (
                                "older-waiting", "2025", 1
                            )
                        )
                    )
                    rewind(
                        path,
                        datetime.now(timezone.utc)
                        .isoformat()
                    )
                    with closing(
                        sqlite3.connect(path / "overview.sqlite3")
                    ) as database, database:
                        _ = database.execute(
                            "UPDATE papers SET metadata = json_set(metadata, '$.openAccessPdf.url', ?) WHERE paper_id = 'fresh-first'", (url,)
                        )
                    address = processes.enter_context(
                        site(
                            work, n=1, automatic=True, storage=remote
                        )
                    )
                    if not started.wait(15):
                        raise RuntimeError("The remote daily slot did not reach its PDF")
                    available = "<table>" in page(address)
                    port = urlsplit(remote).port or 0
                unavailable = status(
                    address, "/", method="GET", body=b""
                )
                with storage(
                    path, port=port
                ):
                    release.set()
                    _ = completion(
                        path, timeout=15,
                        log=str(work / "stderr.log")
                    )
                    published = identities(
                        page(address)
                    )
                    finality(path)
            with storage(path) as remote, site(
                work, n=3, automatic=True, storage=remote
            ) as address:
                _ = completion(
                    path, timeout=15,
                    log=str(work / "stderr.log")
                )
                restored = identities(
                    page(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                attempts = (
                    database.execute("SELECT state FROM daily_attempts ORDER BY ordinal")
                    .fetchall()
                )
        self.assertEqual(
            (
                available, unavailable, published, restored, attempts
            ),
            (
                True, 502,
                [
                    "fresh-first", "older-first"
                ],
                [
                    "fresh-first", "older-first"
                ],
                [
                    ("finished",),
                    ("finished",)
                ]
            ),
            "A Storage restart lost its current claim, enlarged daily quota or stopped the running application"
        )

    def test_remote_publication_failure_retries_without_analysis(self) -> None:
        with TemporaryDirectory() as directory, TemporaryDirectory() as application:
            path, work = Path(directory), Path(application)
            with storage(path) as remote, site(
                work, storage=remote
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "article", "2025", 1
                        ),
                    )
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.executescript("CREATE TRIGGER reject_publish BEFORE INSERT ON rows BEGIN SELECT RAISE(ABORT, 'Publication unavailable'); END;")
                before = identities(
                    cycle(address)
                )
            finality(path)
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                _ = database.execute("DROP TRIGGER reject_publish")
            with storage(path) as remote, site(
                work, storage=remote
            ) as address:
                after = identities(
                    cycle(address)
                )
                blank = form(
                    address, "article"
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                failures = (
                    database.execute("SELECT reason FROM failures")
                    .fetchall()
                )
        self.assertTrue(
            before == [] and after == ["article"] and blank == values("") and len(failures) == 1 and "Publication unavailable" in failures[0][0], "Remote publication failure lost its final analysis, failure history or blank fields during recovery"
        )

    def test_live_remote_storage_preserves_pdf_edits_and_deletion(self) -> None:
        require()
        queries = (
            os.environ.get(
                "SUPLAPER_MONOLITH_QUERY", '"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"'
            ),
        )
        expected = {name: name + ': Storage <>&"\n+%' for name in values("")}
        with TemporaryDirectory() as directory, TemporaryDirectory() as application:
            path, work = Path(directory), Path(application)
            with ExitStack() as processes:
                with storage(path) as remote:
                    address = processes.enter_context(
                        site(
                            work, queries, automatic=True, storage=remote
                        )
                    )
                    initial = completion(
                        path,
                        log=str(work / "stderr.log")
                    )
                    published = identities(
                        page(address)
                    )
                    if len(published) < 2:
                        raise RuntimeError("The real source did not publish two remote articles")
                    blank = all(form(address, identity) == values("") for identity in published)
                    extracted = extraction(
                        path,
                        work=str(work)
                    )
                    original = invariants(path)
                    documents = files(work)
                    _ = submission(
                        address,
                        "/save?" + urlencode({"paperId": published[-1]}),
                        expected
                    )
                    _ = submission(
                        address,
                        "/delete?" + urlencode({"paperId": published[0]}),
                        {}
                    )
                    finality(path)
                    port = urlsplit(remote).port or 0
                with storage(
                    path, port=port
                ):
                    visible = identities(
                        cycle(address)
                    )
                    edited = form(
                        address, published[-1]
                    )
            with storage(path) as remote, site(
                work, queries, automatic=True, storage=remote
            ) as address:
                final = completion(
                    path,
                    log=str(work / "stderr.log")
                )
                restored = form(
                    address, published[-1]
                )
                retained = invariants(path)
                unchanged = files(work) == documents
            print(
                f"Live remote Storage: initial={initial}; PDF characters={extracted}; final={final}; visible={visible}; independent Storage and application restarts", flush=True
            )
        self.assertTrue(
            blank and bool(extracted) and edited == restored == expected and retained == original and visible == published[1:] and initial == final and unchanged, "The real-source distributed application lost PDF text, final analysis, edits, deletion or schedule across Storage and application restarts"
        )
