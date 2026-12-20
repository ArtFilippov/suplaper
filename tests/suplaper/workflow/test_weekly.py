from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
from unittest import TestCase

from ..website.daily_utils import backlog, identities
from ..website.http_utils import cycle, page, require, site
from ..website.preparation_utils import document, seed
from ..website.review_utils import form, invariants, status, submission, values
from ..website.schedule_utils import completion, held, interruption, publication, rewind, snapshot


# Automatic work is observed through HTTP across real process and SQLite restarts.
class TestWeekly(TestCase):
    def test_background_download_keeps_viewing_and_editing_available(self) -> None:
        started = Event()
        release = Event()
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, n=1
            ) as address:
                backlog(
                    path,
                    [
                        (
                            "visible", "2025", 1
                        )
                    ]
                )
                rewind(
                    path,
                    datetime.now(timezone.utc)
                    .isoformat()
                )
                _ = cycle(address)
            with held(
                started, release,
                document(("Full text from background PDF",))
            ) as url:
                seed(
                    path, pdf=url, abstract="Fallback text"
                )
                with site(
                    path, n=1, automatic=True
                ) as address:
                    if not started.wait(10):
                        raise RuntimeError("Automatic processing did not reach the pending PDF")
                    begin = monotonic()
                    visible = identities(
                        page(address)
                    )
                    _ = submission(
                        address, "/save?paperId=visible",
                        values("Manual during download")
                    )
                    edited = form(
                        address, "visible"
                    )
                    busy = status(
                        address, "/cycle", method="POST", body=b""
                    )
                    elapsed = monotonic() - begin
                    release.set()
                    state = completion(
                        path, timeout=15
                    )
                    retained = form(
                        address, "visible"
                    )
        self.assertTrue(
            visible == ["visible"] and edited == retained == values("Manual during download") and busy == 502 and elapsed < 5 and state["rows"] == 2,
            "A background download blocked viewing/editing, accepted an overlapping cycle or overwrote the manual edit"
        )

    def test_live_automatic_initial_and_unlimited_catchup_survive_restart(self) -> None:
        require()
        query = os.environ.get(
            "SUPLAPER_WEEKLY_QUERY", '"diffusion language models" | "Attention Is All You Need for KV Cache in Diffusion LLMs"'
        )
        boundary = f"{datetime.now(timezone.utc).year - 1}-01-01T00:00:00+00:00"
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, n=1, automatic=True
            ) as address:
                initial = completion(path)
                print(
                    f"Live automatic initial: {initial}", flush=True
                )
                identity = publication(address)[0]
                original = invariants(path)
            rewind(
                path, boundary
            )
            with site(
                path, (query,), n=1, automatic=True
            ) as address:
                sleep(0.5)
                start = monotonic()
                _ = submission(
                    address, f"/save?paperId={identity}",
                    values("Manual during collection")
                )
                opened = form(
                    address, identity
                )
                elapsed = monotonic() - start
                updated = completion(
                    path, previous=boundary
                )
                visible = identities(
                    page(address)
                )
                retained = invariants(path)
            with site(
                path, ("(",), timeout=0.000001, n=1, automatic=True
            ) as address:
                sleep(1)
                restarted = snapshot(path)
                edited = form(
                    address, identity
                )
            print(
                f"Live schedule: initial={initial}; catchup from={boundary}, updated={updated}; UI/edit={elapsed:.3f}s; restart={restarted}", flush=True
            )
        checks = {
            "initial limit": 0 < int(initial["papers"]) <= 200,
            "unlimited": int(updated["papers"]) > 200,
            "unique": updated["papers"] == updated["unique"],
            "boundary": updated["boundary"] != boundary,
            "daily": updated["daily"] == initial["daily"],
            "rows": updated["rows"] == initial["rows"] and identity in visible,
            "failures": updated["failures"] == 0,
            "invariants": retained == original,
            "restart": restarted == updated,
            "editing": opened == edited == values("Manual during collection"),
            "responsive": elapsed < 5
        }
        self.assertTrue(
            all(
                checks.values()
            ),
            "Automatic real-source collection lost its boundary, unlimited catchup, uniqueness, final rows, responsive editing or restart progress"
        )

    def test_live_failed_increment_does_not_advance_the_boundary(self) -> None:
        require()
        boundary = "2025-01-01T00:00:00+00:00"
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                backlog(
                    path,
                    [
                        (
                            "retained", "2025", 1
                        )
                    ]
                )
            rewind(
                path, boundary
            )
            with site(
                path, timeout=0.000001, n=1, automatic=True
            ):
                diagnostic = interruption(path)
                state = snapshot(path)
            print(
                f"Live failed increment: {state}; diagnostic={diagnostic.strip()}", flush=True
            )
        self.assertTrue(
            state["boundary"] == boundary and state["papers"] == state["unique"] == 1 and "Background work failed:" in diagnostic,
            "A failed real search advanced the successful boundary or saved a partial update"
        )

    def test_live_failed_initial_does_not_complete_collection(self) -> None:
        require()
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, timeout=0.000001, n=1, automatic=True
            ):
                diagnostic = interruption(path)
                state = snapshot(path)
        self.assertTrue(
            state["boundary"] == state["daily"] == "" and state["papers"] == 0 and "Background work failed:" in diagnostic,
            "A failed automatic initial search persisted articles, completion or a daily success"
        )

    def test_daily_startup_publishes_once_without_browser_command(self) -> None:
        today = (
            datetime.now(timezone.utc)
            .date()
        )
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path):
                backlog(
                    path,
                    [
                        (
                            "first", "2025", 2
                        ),
                        (
                            "waiting", "2024", 1
                        ),
                        (
                            "fresh",
                            today.isoformat(),
                            0
                        )
                    ]
                )
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.execute(
                        "UPDATE collection SET completed = ?",
                        (
                            datetime.now(timezone.utc)
                            .isoformat(),
                        )
                    )
            with site(
                path, n=1, automatic=True
            ) as address:
                _ = completion(
                    path, timeout=15
                )
                first = identities(
                    page(address)
                )
            with site(
                path, n=1, automatic=True
            ) as address:
                sleep(1)
                restarted = identities(
                    page(address)
                )
        self.assertEqual(
            (
                first, restarted
            ),
            (
                ["fresh", "first"],
                ["fresh", "first"]
            ),
            "Automatic daily work failed to publish or repeated its portion after restart"
        )
