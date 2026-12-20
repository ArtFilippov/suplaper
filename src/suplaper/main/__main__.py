import argparse
from contextlib import closing
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import time, timezone, tzinfo
from pathlib import Path
import os
import signal
import sqlite3
import sys
from threading import Event, Lock, Thread
from typing import override
from urllib.request import build_opener
from wsgiref.simple_server import make_server

from suplaper.catalog.endpoint import Endpoint
from suplaper.catalog.scholar import Scholar
from suplaper.clock.system import System
from suplaper.clock import Clock
from suplaper.configuration import Configuration
from suplaper.configuration.settings import Settings
from suplaper.documents import Documents
from suplaper.gui.html import Html
from suplaper.layout import Layout
from suplaper.layout.review import Review
from suplaper.model.blank import Blank
from suplaper.paper import Paper
from suplaper.paper.snapshot import Snapshot
from suplaper.storage.sqlite import Sqlite
from suplaper.storage.daily import Daily
from suplaper.storage.edition import Edition
from suplaper.storage.harvest import Harvest
from suplaper.storage.portion import Portion
from suplaper.storage.queue import Queue
from suplaper.schedule.agenda import Agenda
from suplaper.schedule.calendar import Calendar
from suplaper.schedule.occurrence import Occurrence
from suplaper.schedule.journal import Journal
from suplaper.text.abstract import Abstract
from suplaper.text.pdf import Pdf
from suplaper.website.application import Application
from suplaper.website.urlencoded import Urlencoded
from suplaper.workflow.initial import Initial
from suplaper.workflow.master import Master
from suplaper.workflow.lease import Lease
from suplaper.workflow.plan import Plan
from suplaper.workflow import Workflow
from suplaper.workflow.exclusive import Exclusive
from suplaper.workflow.increment import Increment
from suplaper.workflow.scheduled import Scheduled
from suplaper.workflow.weekly import Weekly
from suplaper.gui import Gui
from suplaper.catalog import Catalog


# The wire encoding of JSON article snapshots at the composition boundary.
@dataclass(frozen=True)
class Json(Documents):
    encoding: str

    @override
    def paper(self, content: bytes) -> Paper:
        return Snapshot(
            str(
                content, self.encoding
            )
        )


def layout() -> Layout:
    return Review(
        {
            "added": "Дата и время добавления в таблицу",
            "title": "Название статьи",
            "pdf": "Ссылка на скачивание PDF",
            "venue": "Название издания или конференции",
            "year": "Год публикации",
            "citations": "Цитирования",
            "relevance": "Релевантность",
            "affiliations": "Аффилиации авторов",
            "code": "Ссылка на код, если есть",
            "advantages": "Достоинства метода",
            "disadvantages": "Недостатки метода",
            "datasets": "Датасеты, на которых проверяли качество",
            "results": "Метрики качества и результаты",
            "resources": "Быстродействие, VRAM, число параметров",
            "input": "Размер входа, например изображения",
            "summary": "Summary: методы и алгоритмы, 1–3 абзаца",
            "motivation": "Мотивация: назначение компонентов и claims авторов",
            "comment": "Комментарий"
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Локальный обзор статей Semantic Scholar")
    _ = parser.add_argument(
        "configuration", type=Path
    )
    _ = parser.add_argument(
        "--manual", action="store_true", help="Disable automatic work (explicit offline/testing mode)"
    )
    arguments = parser.parse_args()
    path: Path = arguments.configuration
    settings = Settings(
        path.read_text(encoding="utf-8"),
        path.resolve().parent
    )
    validate(settings)
    _ = signal.signal(
        signal.SIGTERM, signal.default_int_handler
    )
    try:
        serve(
            settings, automatic=not arguments.manual
        )
    except KeyboardInterrupt:
        pass


def validate(settings: Settings) -> None:
    _ = settings.queries(), settings.database(), settings.host(), settings.port(), settings.n()
    _ = settings.weekday(), settings.time("weekly_time"), settings.time("daily_time"), settings.zone()


def storage(database: sqlite3.Connection) -> Sqlite:
    _ = database.execute("PRAGMA foreign_keys = ON")
    return Sqlite(
        database,
        Json("utf-8"),
        layout(),
        System(timezone.utc)
    )


def gui(database: sqlite3.Connection) -> Gui:
    return Html(
        storage(database),
        layout(),
        Edition(
            database,
            layout()
        )
    )


def catalog() -> Catalog:
    return Scholar(
        Endpoint(
            build_opener(),
            os.environ.get(
                "SEMANTIC_SCHOLAR_API_KEY", ""
            ),
            timeout=float(
                os.environ.get(
                    "SEMANTIC_SCHOLAR_TIMEOUT", "40"
                )
            ),
            pause=float(
                os.environ.get(
                    "SEMANTIC_SCHOLAR_PAUSE", "1"
                )
            )
        ),
        Json("utf-8")
    )


def selection(database: sqlite3.Connection, queries: Sequence[str]) -> Workflow:
    return Initial(
        catalog(),
        Harvest(database),
        queries,
        System(timezone.utc)
    )


def master(database: sqlite3.Connection, settings: Settings) -> Workflow:
    return analysis(
        database,
        settings.database(),
        settings.queries(),
        n=settings.n(),
        queue=Daily(
            database,
            Json("utf-8"),
            System(timezone.utc)
        )
    )


def analysis(database: sqlite3.Connection, path: Path, queries: Sequence[str], *, n: int, queue: Queue) -> Workflow:
    return Master(
        selection(
            database, queries
        ),
        storage(database),
        Blank(
            layout()
        ),
        gui(database),
        n=n,
        queue=queue,
        text=Abstract(
            Pdf(
                build_opener(),
                path.with_suffix(".pdfs"),
                timeout=40.0
            )
        )
    )


def weekly(database: sqlite3.Connection, settings: Settings) -> Workflow:
    return replenishment(
        database,
        settings.queries(),
        calendar(
            (
                settings.weekday(),
            ),
            settings.time("weekly_time"),
            settings.zone()
        )
    )


def calendar(weekdays: Sequence[int], instant: time, zone: tzinfo) -> Occurrence:
    return Calendar(
        weekdays, instant, zone,
        System(timezone.utc)
    )


def replenishment(database: sqlite3.Connection, queries: Sequence[str], occurrence: Occurrence) -> Workflow:
    return Weekly(
        selection(
            database, queries
        ),
        Increment(
            catalog(),
            Harvest(database),
            queries,
            System(timezone.utc)
        ),
        Harvest(database),
        occurrence
    )


def background(settings: Settings, stop: Event, lock: Lock) -> None:
    poll(
        settings.database(),
        settings, stop, lock
    )


def daily(database: sqlite3.Connection, settings: Settings) -> Workflow:
    return portion(
        lambda slot: processing(database, settings, slot, clock=System(timezone.utc)),
        calendar(
            tuple(
                range(7)
            ),
            settings.time("daily_time"),
            settings.zone()
        ),
        Agenda(database),
        path=settings.database()
    )


def processing(database: sqlite3.Connection, settings: Configuration, slot: str, *, clock: Clock) -> Workflow:
    return analysis(
        database,
        settings.database(),
        settings.queries(),
        n=settings.n(),
        queue=Portion(
            Daily(
                database,
                Json("utf-8"),
                clock
            ),
            database,
            Json("utf-8"),
            slot
        )
    )


def portion(origin: Plan, occurrence: Occurrence, journal: Journal, *, path: Path) -> Workflow:
    return Lease(
        Scheduled(
            origin, occurrence, journal, "daily"
        ),
        path.with_suffix(".daily.lock")
    )


def poll(path: Path, settings: Settings, stop: Event, lock: Lock) -> None:
    database = sqlite3.connect(path)
    with closing(database):
        workflows = (
            weekly(
                database, settings
            ),
            daily(
                database, settings
            )
        )
        while not stop.is_set():
            for workflow in workflows:
                if stop.is_set():
                    break
                attempt(
                    workflow, lock
                )
                if not Harvest(database).collected():
                    break
            _ = stop.wait(60)


def attempt(workflow: Workflow, lock: Lock) -> None:
    try:
        Exclusive(
            workflow, lock
        ).run()
    except (OSError, ValueError, sqlite3.Error) as exception:
        print(
            f"Background work failed: {exception}", file=sys.stderr, flush=True
        )


def serve(settings: Settings, *, automatic: bool) -> None:
    http(
        settings.database(),
        settings.host(),
        settings.port(),
        settings, automatic=automatic
    )


def http(path: Path, host: str, port: int, settings: Settings, *, automatic: bool) -> None:
    path.parent.mkdir(
        parents=True, exist_ok=True
    )
    lock = Lock()
    stop = Event()
    thread = Thread(target=lambda: background(settings, stop, lock))
    database = sqlite3.connect(path)
    with closing(database):
        _ = (
            database.execute("PRAGMA journal_mode = WAL")
            .fetchone()
        )
        storage(database).prepare()
        with make_server(
            host, port,
            Application(
                Exclusive(
                    master(
                        database, settings
                    ),
                    lock
                ),
                gui(database),
                Urlencoded("utf-8")
            )
        ) as server:
            print(
                f"http://{settings.host()}:{server.server_port}", flush=True
            )
            if automatic:
                thread.start()
            try:
                server.serve_forever()
            finally:
                stop.set()
                if automatic:
                    thread.join()


if __name__ == "__main__":
    main()
