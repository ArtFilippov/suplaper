from collections.abc import Generator, Sequence
from contextlib import closing, contextmanager, redirect_stderr
from io import StringIO
from pathlib import Path
from socket import socket
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from unittest.mock import patch
from urllib.request import ProxyHandler, Request, build_opener

from suplaper.catalog.endpoint import Endpoint
from suplaper.catalog.scholar import Scholar
from suplaper.clock.moment import Moment
from suplaper.main.__main__ import Json, attempt, storage
from suplaper.storage.harvest import Harvest
from suplaper.workflow.initial import Initial


def transmit(origin: socket, responses: Sequence[bytes], stop: Event) -> None:
    for content in responses:
        while not stop.is_set():
            try:
                response = origin.accept()[0]
                break
            except TimeoutError:
                continue
        else:
            return
        with closing(response):
            response.settimeout(3)
            _ = response.recv(65536)
            response.sendall(content)


@contextmanager
def endpoint(responses: Sequence[bytes]) -> Generator[Endpoint]:
    stop = Event()
    with socket() as origin:
        origin.bind(
            (
                "127.0.0.1", 0
            )
        )
        origin.listen()
        origin.settimeout(0.1)

        def request(url: str, *, headers: dict[str, str]) -> Request:
            return Request(
                f"http://127.0.0.1:{origin.getsockname()[1]}/search", headers=headers
            )

        thread = Thread(
            target=transmit,
            args=(
                origin, responses, stop
            )
        )
        thread.start()
        try:
            with patch(
                "suplaper.catalog.endpoint.Request", request
            ):
                yield Endpoint(
                    build_opener(
                        ProxyHandler({})
                    ),
                    "", timeout=3.0, pause=0.0
                )
        finally:
            stop.set()
            thread.join(timeout=3)


def recovery(content: bytes) -> bool:
    with TemporaryDirectory() as directory, closing(
        sqlite3.connect(
            Path(directory) / "overview.sqlite3"
        )
    ) as database, endpoint(
        (
            content, b'HTTP/1.1 200 OK\r\nContent-Length: 11\r\nConnection: close\r\n\r\n{"data":[]}'
        )
    ) as source:
        storage(database).prepare()
        workflow = Initial(
            Scholar(
                source,
                Json("utf-8")
            ),
            Harvest(database),
            ("transport regression",),
            Moment("2026-01-08T12:00:00+00:00")
        )
        lock = Lock()
        states: list[bool] = []
        with redirect_stderr(
            StringIO()
        ) as diagnostic:
            for _ in range(2):
                attempt(
                    workflow, lock
                )
                states.append(
                    Harvest(database).collected()
                )
        return states == [False, True] and "Background work failed: Semantic Scholar HTTP" in diagnostic.getvalue()


def failure(content: bytes) -> ValueError:
    with endpoint((content,)) as source:
        try:
            _ = source.page({"query": "transport regression"})
        except ValueError as exception:
            return exception
    raise RuntimeError("The broken HTTP response did not raise a contextual error")
