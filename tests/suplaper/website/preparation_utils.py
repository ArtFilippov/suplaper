from collections.abc import Generator, Mapping, Sequence
from contextlib import closing, contextmanager
from datetime import timezone
from io import BytesIO
import json
import os
from pathlib import Path
from socket import socket
import sqlite3
from threading import Thread
from urllib.request import build_opener
from wsgiref.simple_server import make_server

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from suplaper.catalog.endpoint import Endpoint
from suplaper.catalog.scholar import Scholar
from suplaper.clock.system import System
from suplaper.clock.moment import Moment
from suplaper.gui.html import Html
from suplaper.main.__main__ import Json, layout
from suplaper.model import Model
from suplaper.model.echo import Echo
from suplaper.model.fixed import Fixed
from suplaper.storage.sqlite import Sqlite
from suplaper.storage.harvest import Harvest
from suplaper.storage.daily import Daily
from suplaper.storage.edition import Edition
from suplaper.text.abstract import Abstract
from suplaper.text.pdf import Pdf
from suplaper.website.application import Application
from suplaper.website.urlencoded import Urlencoded
from suplaper.website.website import Website
from suplaper.workflow.initial import Initial
from suplaper.workflow.master import Master

from .http_utils import cycle


def echo(directory: Path) -> Model:
    return Echo(
        directory / "inputs.jsonl",
        layout()
    )


def transmit(connection: socket) -> None:
    with closing(
        connection.accept()[0]
    ) as response:
        response.settimeout(10)
        _ = response.recv(65536)
        response.sendall(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n10\r\n%PDF-")


@contextmanager
def interruption() -> Generator[str]:
    with socket() as connection:
        connection.bind(
            (
                "127.0.0.1", 0
            )
        )
        connection.listen()
        connection.settimeout(10)
        thread = Thread(
            target=transmit, args=(connection,)
        )
        thread.start()
        try:
            yield f"http://127.0.0.1:{connection.getsockname()[1]}/pdf"
        finally:
            thread.join(timeout=10)


@contextmanager
def server(website: Website) -> Generator[str]:
    with make_server(
        "127.0.0.1", 0, website
    ) as socket:
        thread = Thread(target=socket.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{socket.server_port}"
        finally:
            socket.shutdown()
            thread.join(timeout=10)


def document(texts: Sequence[str]) -> bytes:
    with PdfWriter() as writer, BytesIO() as stream:
        for text in texts:
            page = writer.add_blank_page(
                width=600, height=800
            )
            page[NameObject("/Resources")] = DictionaryObject(
                {
                    NameObject("/Font"): DictionaryObject(
                        {
                            NameObject("/F1"): DictionaryObject(
                                {
                                    NameObject("/Type"): NameObject("/Font"),
                                    NameObject("/Subtype"): NameObject("/Type1"),
                                    NameObject("/BaseFont"): NameObject("/Helvetica")
                                }
                            )
                        }
                    )
                }
            )
            content = DecodedStreamObject()
            content.set_data(
                f"BT /F1 12 Tf 10 750 Td ({text}) Tj ET".encode("ascii")
            )
            page[NameObject("/Contents")] = content
        writer.write(stream)
        return stream.getvalue()


def unsupported() -> bytes:
    with PdfWriter() as writer, BytesIO() as stream:
        content = DecodedStreamObject()
        content.set_data(b"BT ET")
        content[NameObject("/Filter")] = NameObject("/UnsupportedDecode")
        writer.add_blank_page(
            width=600, height=800
        )[NameObject("/Contents")] = content
        writer.write(stream)
        return stream.getvalue()


@contextmanager
def processing(directory: Path, model: Model, *, queries: Sequence[str] = ("unused",), n: int = 200, instant: str = "") -> Generator[str]:
    schema = layout()
    with closing(
        sqlite3.connect(
            directory / "overview.sqlite3", check_same_thread=False
        )
    ) as database:
        _ = database.execute("PRAGMA foreign_keys = ON")
        storage = Sqlite(
            database,
            Json("utf-8"),
            schema,
            System(timezone.utc)
        )
        storage.prepare()
        gui = Html(
            storage, schema,
            Edition(
                database, schema
            )
        )
        with server(
            Application(
                Master(
                    Initial(
                        Scholar(
                            Endpoint(
                                build_opener(),
                                os.environ.get(
                                    "SEMANTIC_SCHOLAR_API_KEY", ""
                                ),
                                timeout=40.0,
                                pause=float(
                                    os.environ.get(
                                        "SEMANTIC_SCHOLAR_PAUSE", "60"
                                    )
                                )
                            ),
                            Json("utf-8")
                        ),
                        Harvest(database), queries,
                        System(timezone.utc)
                    ),
                    storage, model, gui, n=n,
                    queue=Daily(
                        database, Json("utf-8"),
                        Moment(instant) if instant else System(timezone.utc)
                    ),
                    text=Abstract(
                        Pdf(
                            build_opener(),
                            directory / "overview.pdfs", timeout=40.0
                        )
                    )
                ),
                gui, Urlencoded("utf-8")
            )
        ) as address:
            yield address


def seed(directory: Path, *, pdf: str, abstract: str) -> None:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        _ = database.execute("INSERT INTO collection VALUES (1, '2026-01-01') ON CONFLICT DO NOTHING")
        _ = database.execute(
            "INSERT INTO papers VALUES (?, ?, ?)",
            (
                "article",
                json.dumps(
                    {
                        "paperId": "article",
                        "title": "Prepared article",
                        "abstract": abstract,
                        "openAccessPdf": {"url": pdf}
                    }
                ),
                abstract
            )
        )


def response(directory: Path) -> dict[str, object]:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        row = (
            database.execute("SELECT content FROM rows")
            .fetchone()
        )
        if row is None:
            raise ValueError("Prepared article was not published")
        return json.loads(row[0])


def rejection(directory: Path, values: Mapping[str, object]) -> bool:
    with processing(
        directory,
        Fixed(values)
    ) as address:
        seed(
            directory, pdf="", abstract="Available abstract"
        )
        _ = cycle(address)
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        return database.execute("SELECT (SELECT count(*) FROM analyses), (SELECT count(*) FROM rows), (SELECT count(*) FROM failures), (SELECT content FROM texts)").fetchone() == (0, 0, 1, "Available abstract")
