import argparse
from contextlib import closing
from collections.abc import Mapping, Sequence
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
from wsgiref.simple_server import WSGIServer, make_server

from brail.main.main import codex

from suplaper.catalog.endpoint import Endpoint
from suplaper.catalog.scholar import Scholar
from suplaper.catalog.remote import Remote as Collected
from suplaper.clock.system import System
from suplaper.clock import Clock
from suplaper.configuration import Configuration
from suplaper.configuration.settings import Settings
from suplaper.documents import Documents
from suplaper.paper import Paper
from suplaper.paper.snapshot import Snapshot
from suplaper.gui.html import Html
from suplaper.gui.remote import Remote as Published
from suplaper.layout import Layout
from suplaper.layout.review import Review
from suplaper.model.article import Article
from suplaper.model import Model
from suplaper.model.remote import Remote as Inference
from suplaper.storage.sqlite import Sqlite
from suplaper.storage.daily import Daily
from suplaper.storage.edition import Edition
from suplaper.storage.harvest import Harvest
from suplaper.storage.portion import Portion
from suplaper.storage.queue import Queue
from suplaper.storage.persistence import Persistence
from suplaper.storage.remote import Remote
from suplaper.storage.harvested import Harvested
from suplaper.storage.revision import Revision
from suplaper.storage.pending import Pending
from suplaper.storage.candidates import Candidates
from suplaper.storage.ports import Ports
from suplaper.schedule.history import History
from suplaper.storage.connection import Connection
from suplaper.storage.payload import Payload
from suplaper.storage import Storage
from suplaper.storage.collection import Collection
from suplaper.storage.overview import Overview
from suplaper.storage.exchange import Exchange
from suplaper.schedule.agenda import Agenda
from suplaper.schedule.calendar import Calendar
from suplaper.schedule.occurrence import Occurrence
from suplaper.schedule.journal import Journal
from suplaper.text.abstract import Abstract
from suplaper.text.pdf import Pdf
from suplaper.text import Text
from suplaper.text.remote import Remote as Prepared
from suplaper.website.application import Application
from suplaper.website.urlencoded import Urlencoded
from suplaper.website import Website
from suplaper.website.rest import Rest
from suplaper.website.command import Command
from suplaper.website.hosting_utils import shutdown
from suplaper.storage.message import Message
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
    return Review()


def main() -> None:
    parser = argparse.ArgumentParser(description="Локальный обзор статей Semantic Scholar")
    _ = parser.add_argument(
        "configuration", type=Path
    )
    _ = parser.add_argument(
        "--manual", action="store_true", help="Disable automatic work (explicit offline/testing mode)"
    )
    _ = parser.add_argument(
        "--storage-url", default="", help="Use the separate Storage REST service"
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
        if arguments.storage_url:
            remote(
                settings, arguments.storage_url, automatic=not arguments.manual
            )
        else:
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


def transport(address: str) -> Exchange:
    return Connection(
        address,
        build_opener(),
        lambda content: Payload(content),
        timeout=float(
            os.environ.get(
                "SUPLAPER_SERVICE_TIMEOUT", "300"
            )
        )
    )


def catalog() -> Catalog:
    address = os.environ.get(
        "SUPLAPER_COLLECTOR_URL", ""
    )
    if address:
        return collector(address)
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


def collector(address: str) -> Catalog:
    return Collected(
        transport(address),
        Json("utf-8")
    )


def model() -> Model:
    address = os.environ.get(
        "SUPLAPER_MODEL_URL", ""
    )
    if address:
        return Inference(
            transport(address)
        )
    return Article(
        codex(
            "gpt-6-luna", effort="low",
            timeout=float(
                os.environ.get(
                    "SUPLAPER_MODEL_TIMEOUT", "240"
                )
            )
        ),
        layout(),
        os.environ.get(
            "SUPLAPER_DOMAIN", ""
        )
    )


def preparation(path: Path) -> Text:
    address = os.environ.get(
        "SUPLAPER_COLLECTOR_URL", ""
    )
    return Prepared(transport(address)) if address else Abstract(Pdf(build_opener(), path, timeout=40.0))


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
        model(),
        gui(database),
        n=n, queue=queue,
        text=preparation(
            path.with_suffix(".pdfs")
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


def phrases(settings: Configuration) -> Sequence[str]:
    return settings.queries()


def quota(settings: Configuration) -> int:
    return settings.n()


def documents(settings: Configuration) -> Path:
    return (
        settings.database()
        .with_suffix(".pdfs")
    )


def coordinator(persistence: Persistence, settings: Settings, queue: Queue) -> Workflow:
    return composition(
        persistence.storage(),
        persistence.collection(),
        publication(
            persistence.storage(),
            persistence.overview()
        ),
        queue,
        settings=settings
    )


def composition(storage: Storage, collection: Collection, gui: Gui, queue: Queue, *, settings: Settings) -> Workflow:
    return Master(
        Initial(
            catalog(),
            collection,
            phrases(settings),
            System(timezone.utc)
        ),
        storage,
        model(),
        gui,
        n=quota(settings),
        queue=queue,
        text=preparation(
            documents(settings)
        )
    )


def continuation(persistence: Persistence, settings: Settings, stop: Event, lock: Lock) -> None:
    workflows = (
        recurrence(
            persistence.collection(),
            settings.queries(),
            calendar(
                (
                    settings.weekday(),
                ),
                settings.time("weekly_time"),
                settings.zone()
            )
        ),
        portion(
            lambda slot: coordinator(persistence, settings, persistence.slot(slot)),
            calendar(
                tuple(
                    range(7)
                ),
                settings.time("daily_time"),
                settings.zone()
            ),
            persistence.journal(),
            path=settings.database()
        )
    )
    while not stop.is_set():
        for workflow in workflows:
            if stop.is_set():
                break
            attempt(
                workflow, lock
            )
            try:
                if not (
                    persistence.collection()
                    .collected()
                ):
                    break
            except OSError as exception:
                print(
                    f"Background work failed: {exception}", file=sys.stderr, flush=True
                )
                break
        _ = stop.wait(60)


def overview(storage: Storage, edition: Overview) -> Gui:
    return Html(
        storage,
        layout(),
        edition
    )


def publication(storage: Storage, edition: Overview) -> Gui:
    address = os.environ.get(
        "SUPLAPER_GUI_URL", ""
    )
    if address:
        return Published(
            transport(address)
        )
    return Html(
        storage,
        layout(),
        edition
    )


def browser(persistence: Persistence) -> Gui:
    return overview(
        persistence.storage(),
        persistence.overview()
    )


def repository(exchange: Exchange, documents: Documents) -> Persistence:
    return Ports(
        Remote(
            exchange, documents
        ),
        Harvested(exchange),
        Revision(exchange),
        lambda slot: Pending(exchange, documents, slot),
        History(exchange),
        Candidates(
            exchange, documents
        )
    )


def manual(persistence: Persistence, settings: Settings) -> Workflow:
    return coordinator(
        persistence, settings,
        persistence.queue()
    )


def remote(settings: Settings, address: str, *, automatic: bool) -> None:
    persistence = repository(
        Connection(
            address,
            build_opener(),
            lambda content: Payload(content), timeout=40.0
        ),
        Json("utf-8")
    )
    (
        persistence.storage()
        .prepare()
    )
    path = settings.database()
    path.parent.mkdir(
        parents=True, exist_ok=True
    )
    lock = Lock()
    stop = Event()
    listen(
        settings,
        frontend(
            Exclusive(
                manual(
                    persistence, settings
                ),
                lock
            ),
            browser(persistence),
            Urlencoded("utf-8")
        ),
        Thread(target=lambda: continuation(persistence, settings, stop, lock)),
        stop, automatic=automatic
    )


def frontend(workflow: Workflow, gui: Gui, form: Urlencoded) -> Website:
    if os.environ.get(
        "SUPLAPER_GUI_URL", ""
    ):
        return commands(workflow)
    return Application(
        workflow, gui, form
    )


def operations(workflow: Workflow) -> Mapping[str, Command]:
    def run(identity: str, message: Message) -> None:
        workflow.run()

    return {"POST /cycle": run}


def commands(workflow: Workflow) -> Website:
    return Rest(
        {"GET /health": lambda identity, message: {"status": "ready"}},
        operations(workflow),
        lambda content: Payload(content)
    )


def recurrence(collection: Collection, queries: Sequence[str], occurrence: Occurrence) -> Workflow:
    return Weekly(
        Initial(
            catalog(),
            collection,
            queries,
            System(timezone.utc)
        ),
        Increment(
            catalog(),
            collection,
            queries,
            System(timezone.utc)
        ),
        collection,
        occurrence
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
        listen(
            settings,
            Application(
                Exclusive(
                    master(
                        database, settings
                    ),
                    lock
                ),
                gui(database),
                Urlencoded("utf-8")
            ),
            thread, stop, automatic=automatic
        )


def listen(settings: Configuration, website: Website, thread: Thread, stop: Event, *, automatic: bool) -> None:
    with socket(
        settings.host(),
        settings.port(),
        website
    ) as server:
        shutdown(server)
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


def socket(host: str, port: int, website: Website) -> WSGIServer:
    return make_server(
        host, port, website
    )


if __name__ == "__main__":
    main()
