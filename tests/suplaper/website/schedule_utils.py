from collections.abc import Generator, Sequence
from contextlib import closing, contextmanager
from datetime import time
from pathlib import Path
import os
from socket import socket
import sqlite3
from threading import Event, Thread
from time import monotonic, sleep
from zoneinfo import ZoneInfo

from suplaper.clock.moment import Moment
from suplaper.configuration.settings import Settings
from suplaper.main.__main__ import gui, portion, processing
from suplaper.layout.review import Review
from suplaper.model.blank import Blank
from suplaper.main.model import application
from suplaper.schedule.agenda import Agenda
from suplaper.schedule.calendar import Calendar
from suplaper.website.application import Application
from suplaper.website.urlencoded import Urlencoded

from .daily_utils import identities
from .http_utils import page
from .preparation_utils import server


def publication(address: str) -> list[str]:
    deadline = monotonic() + 15
    while monotonic() < deadline:
        rows = identities(
            page(address)
        )
        if rows:
            return rows
        sleep(0.1)
    raise RuntimeError("Automatic daily processing did not publish its portion")


def snapshot(directory: Path) -> dict[str, str | int]:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        row = database.execute("""
            SELECT (SELECT count(*) FROM papers),
                (SELECT count(DISTINCT json_extract(metadata, '$.paperId')) FROM papers),
                (SELECT count(*) FROM analyses), (SELECT count(*) FROM rows),
                (SELECT count(*) FROM failures),
                coalesce((SELECT completed FROM collection), ''),
                coalesce((SELECT completed FROM schedule WHERE name = 'daily'), ''),
                coalesce((SELECT min(coalesce(json_extract(metadata, '$.publicationDate'),
                    printf('%04d-01-01', json_extract(metadata, '$.year')))) FROM papers), '')
        """).fetchone()
    return dict(
        zip(
            (
                "papers", "unique", "analyses", "rows", "failures", "boundary", "daily", "oldest"
            ),
            row, strict=True
        )
    )


def completion(directory: Path, *, previous: str = "", timeout: float = 900, log: str = "stderr.log") -> dict[str, str | int]:
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        diagnostic = (directory / log).read_text(encoding="utf-8")
        if "Background work failed:" in diagnostic:
            raise RuntimeError(diagnostic)
        state = snapshot(directory)
        if state["boundary"] and state["boundary"] != previous and state["daily"]:
            return state
        sleep(1)
    raise RuntimeError("Automatic collection and daily processing did not complete")


def interruption(directory: Path) -> str:
    deadline = monotonic() + 180
    while monotonic() < deadline:
        diagnostic = (directory / "stderr.log").read_text(encoding="utf-8")
        if "429" in diagnostic:
            raise RuntimeError(diagnostic)
        if "Background work failed:" in diagnostic:
            return diagnostic
        sleep(1)
    raise RuntimeError("The deliberately interrupted search did not report its failure")


@contextmanager
def scheduled(directory: Path, instant: str, zone: str, at: str, *, weekdays: Sequence[int] = (0, 1, 2, 3, 4, 5, 6), n: int = 1) -> Generator[str]:
    settings = Settings(
        f'queries = ["unused"]\ndatabase = "overview.sqlite3"\nn = {n}\n', directory
    )
    database = sqlite3.connect(
        directory / "overview.sqlite3", check_same_thread=False
    )
    with closing(database), inference(), server(
        Application(
            portion(
                lambda slot: processing(database, settings, slot, clock=Moment(instant)),
                Calendar(
                    weekdays,
                    time.fromisoformat(at),
                    ZoneInfo(zone),
                    Moment(instant)
                ),
                Agenda(database),
                path=directory / "overview.sqlite3"
            ),
            gui(database),
            Urlencoded("utf-8")
        )
    ) as address:
        yield address


@contextmanager
def inference() -> Generator[None]:
    with server(
        application(
            Blank(
                Review()
            )
        )
    ) as address:
        previous = os.environ.get(
            "SUPLAPER_MODEL_URL", ""
        )
        os.environ["SUPLAPER_MODEL_URL"] = address
        try:
            yield
        finally:
            if previous:
                os.environ["SUPLAPER_MODEL_URL"] = previous
            else:
                _ = os.environ.pop("SUPLAPER_MODEL_URL")


def rewind(directory: Path, boundary: str) -> None:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        _ = database.execute(
            "UPDATE collection SET completed = ?", (boundary,)
        )


def transmit(connection: socket, started: Event, release: Event, content: bytes) -> None:
    with closing(
        connection.accept()[0]
    ) as response:
        response.settimeout(10)
        _ = response.recv(65536)
        started.set()
        if not release.wait(90):
            raise RuntimeError("The background download was not released")
        response.sendall(
            f"HTTP/1.1 200 OK\r\nContent-Type: application/pdf\r\nContent-Length: {len(content)}\r\nConnection: close\r\n\r\n".encode() + content
        )


@contextmanager
def held(started: Event, release: Event, content: bytes) -> Generator[str]:
    with socket() as connection:
        connection.bind(
            (
                "127.0.0.1", 0
            )
        )
        connection.listen()
        connection.settimeout(15)
        thread = Thread(target=lambda: transmit(connection, started, release, content))
        thread.start()
        try:
            yield f"http://127.0.0.1:{connection.getsockname()[1]}/pdf"
        finally:
            release.set()
            thread.join(timeout=15)
