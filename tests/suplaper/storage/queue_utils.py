from collections.abc import Generator
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from suplaper.main.storage import application, local
from suplaper.storage.exchange import Exchange
from suplaper.storage.local import Local
from suplaper.storage.payload import Payload

from ..website.daily_utils import backlog


@contextmanager
def selection() -> Generator[sqlite3.Connection]:
    with TemporaryDirectory() as directory, closing(
        sqlite3.connect(
            Path(directory) / "overview.sqlite3"
        )
    ) as database:
        (
            local(database).storage()
            .prepare()
        )
        backlog(
            Path(directory),
            (
                (
                    "first", "2025", 2
                ),
                (
                    "second", "2025", 1
                )
            )
        )
        yield database


def exchange(database: sqlite3.Connection) -> Exchange:
    return Local(
        application(
            local(database)
        ),
        Payload
    )
