from contextlib import closing, ExitStack
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
import socket
import subprocess
import sys
import signal
import json
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from urllib.parse import urlencode, urlsplit

from suplaper.website.document import Document
from suplaper.main.model import application as inference
from suplaper.model.fixed import Fixed
from suplaper.main.__main__ import transport

from .daily_utils import backlog, identities
from .distributed_utils import service, storage
from .http_utils import cycle, failure, page, require, site
from .monolith_utils import extraction, files
from .preparation_utils import document, server
from .review_utils import finality, form, invariants, status, submission, values
from .schedule_utils import completion, held, rewind


# Remote components are exercised through the running application's public HTTP interface.
class TestRest(TestCase):
    def test_collector_sigterm_finishes_its_inflight_text_and_exits(self) -> None:
        started, release = Event(), Event()
        with TemporaryDirectory() as directory, held(
            started, release, document(("Graceful remote PDF",))
        ) as url, (
            (Path(directory) / "collector.log")
            .open("w")
        ) as log:
            process = subprocess.Popen(
                [
                    sys.executable, "-m", "suplaper.main.collector",
                    str(
                        Path(directory) / "pdfs"
                    ),
                    "--port", "0"
                ],
                stdout=subprocess.PIPE, stderr=log, text=True
            )
            try:
                if process.stdout is None:
                    raise RuntimeError("Collector stdout is unavailable")
                address = (
                    process.stdout.readline()
                    .strip()
                )
                with ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(
                        transport(address).response,
                        "POST", "/text",
                        {
                            "metadata": json.dumps(
                                {
                                    "paperId": "signal",
                                    "openAccessPdf": {"url": url}
                                }
                            )
                        }
                    )
                    if not started.wait(10):
                        raise RuntimeError("Collector did not reach its PDF socket")
                    process.send_signal(signal.SIGTERM)
                    release.set()
                    result = (
                        future.result(timeout=10)
                        .text("text")
                    )
                _ = process.communicate(timeout=10)
            finally:
                process.kill()
                _ = process.communicate(timeout=10)
        self.assertTrue(
            result == "Graceful remote PDF" and process.returncode == 0,
            "Collector interrupted its current HTTP text or ignored SIGTERM instead of exiting after completion"
        )

    def test_unavailable_collector_does_not_complete_collection(self) -> None:
        with TemporaryDirectory() as directory, socket.socket() as connection:
            connection.bind(
                (
                    "127.0.0.1", 0
                )
            )
            path = Path(directory)
            with site(
                path, collector=f"http://127.0.0.1:{connection.getsockname()[1]}"
            ) as address:
                reason = failure(address)
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                counts = (
                    database.execute("SELECT (SELECT count(*) FROM collection), (SELECT count(*) FROM papers)")
                    .fetchone()
                )
        self.assertTrue(
            counts == (0, 0) and "Connection refused" in reason,
            "An unavailable Collector became an empty successful initial collection"
        )

    def test_invalid_remote_analysis_recovers_without_restarting_application(self) -> None:
        with TemporaryDirectory() as directory, TemporaryDirectory() as application:
            path, work = Path(directory), Path(application)
            with storage(path) as remote, service(
                work, "collector",
                (
                    str(work / "overview.pdfs"),
                )
            ) as collector, ExitStack() as processes:
                with server(
                    inference(
                        Fixed({"summary": 42})
                    )
                ) as model:
                    address = processes.enter_context(
                        site(
                            work, storage=remote, collector=collector, model=model
                        )
                    )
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
                    before = identities(
                        cycle(address)
                    )
                    port = urlsplit(model).port or 0
                with service(
                    work, "model", (), port=port
                ):
                    after = identities(
                        cycle(address)
                    )
                finality(path)
                _ = submission(
                    address, "/save?paperId=first",
                    values("Manual <>&")
                )
                _ = submission(
                    address, "/delete?paperId=second", {}
                )
                restored = identities(
                    cycle(address)
                )
                edited = form(
                    address, "first"
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                failures = (
                    database.execute("SELECT reason FROM failures")
                    .fetchall()
                )
        self.assertTrue(
            before == [] and after == ["first", "second"] and restored == ["first"] and edited == values("Manual <>&") and len(failures) == 2 and all("non-text" in row[0] for row in failures),
            "Malformed remote ML became success, lost failures or failed to recover while preserving edits and deletion"
        )

    def test_remote_collector_retains_complete_pdf_and_abstract(self) -> None:
        with TemporaryDirectory() as directory, TemporaryDirectory() as documents, server(
            Document(
                document(
                    (
                        "First remote page", "Second remote page"
                    )
                )
            )
        ) as pdf:
            path, work = Path(directory), Path(documents)
            with service(
                work, "collector",
                (
                    str(work / "overview.pdfs"),
                )
            ) as collector, service(
                work, "model", ()
            ) as model, site(
                path, collector=collector, model=model
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "pdf", "2025", 2
                        ),
                        (
                            "fallback", "2025", 1
                        )
                    )
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.execute(
                        "UPDATE papers SET metadata = json_set(metadata, '$.openAccessPdf.url', ?) WHERE paper_id = 'pdf'", (pdf,)
                    )
                    _ = database.execute(
                        "UPDATE papers SET metadata = json_set(metadata, '$.openAccessPdf.url', ?) WHERE paper_id = 'fallback'", (pdf + "/missing",)
                    )
                published = identities(
                    cycle(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                texts = (
                    database.execute("SELECT paper_id, content FROM texts ORDER BY paper_id")
                    .fetchall()
                )
            retained = (work / "overview.pdfs/paper-pdf.pdf").is_file()
        self.assertEqual(
            (
                published, texts, retained
            ),
            (
                [
                    "pdf", "fallback"
                ],
                [
                    (
                        "fallback", "Available text for fallback"
                    ),
                    (
                        "pdf", "First remote page\nSecond remote page"
                    )
                ],
                True
            ),
            "Remote preparation lost full PDF pages, abstract fallback or Collector-owned files"
        )

    def test_unavailable_collector_does_not_prepare_local_fallback(self) -> None:
        with TemporaryDirectory() as directory, socket.socket() as connection:
            connection.bind(
                (
                    "127.0.0.1", 0
                )
            )
            path = Path(directory)
            with site(
                path, collector=f"http://127.0.0.1:{connection.getsockname()[1]}"
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "article", "2025", 1
                        ),
                    )
                )
                published = identities(
                    cycle(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                counts = (
                    database.execute("SELECT (SELECT count(*) FROM failures), (SELECT count(*) FROM texts)")
                    .fetchone()
                )
        self.assertEqual(
            (
                published, counts
            ),
            (
                [],
                (
                    1, 0
                )
            ),
            "An unavailable Collector silently prepared a local fallback or lost the failed attempt"
        )

    def test_remote_blank_remains_final_after_service_stops(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with service(
                path, "model", ()
            ) as model:
                with site(
                    path, model=model
                ) as address:
                    backlog(
                        path,
                        (
                            (
                                "article", "2025", 1
                            ),
                        )
                    )
                    published = identities(
                        cycle(address)
                    )
                    blank = form(
                        address, "article"
                    )
            finality(path)
            with site(
                path, model=model
            ) as address:
                restored = identities(
                    cycle(address)
                )
        self.assertEqual(
            (
                published, blank, restored
            ),
            (
                ["article"],
                values(""),
                ["article"]
            ),
            "Stopping remote ML lost its final blank analysis or caused recomputation"
        )

    def test_unavailable_model_does_not_publish_success(self) -> None:
        with TemporaryDirectory() as directory, socket.socket() as connection:
            connection.bind(
                (
                    "127.0.0.1", 0
                )
            )
            path = Path(directory)
            with site(
                path, model=f"http://127.0.0.1:{connection.getsockname()[1]}"
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "article", "2025", 1
                        ),
                    )
                )
                published = identities(
                    cycle(address)
                )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database:
                failures = (
                    database.execute("SELECT reason FROM failures")
                    .fetchall()
                )
        self.assertTrue(
            published == [] and len(failures) == 1 and "Connection refused" in failures[0][0],
            "An unavailable ML service became a successful analysis or lost its failure"
        )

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
                collector = processes.enter_context(
                    service(
                        work, "collector",
                        (
                            str(work / "overview.pdfs"),
                        )
                    )
                )
                model = processes.enter_context(
                    service(
                        work, "model", ()
                    )
                )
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
                            work, n=1, automatic=True, storage=remote, collector=collector, model=model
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
                work, n=3, automatic=True, storage=remote, collector=collector, model=model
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
            with storage(path) as remote, service(
                work, "collector",
                (
                    str(work / "overview.pdfs"),
                )
            ) as collector, service(
                work, "model", ()
            ) as model, site(
                work, storage=remote, collector=collector, model=model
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
                work, storage=remote, collector=collector, model=model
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
