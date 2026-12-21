from collections.abc import Generator, Sequence
from contextlib import closing, contextmanager
from datetime import timezone
from pathlib import Path
from socket import socket
import sqlite3

from suplaper.clock.moment import Moment
from suplaper.clock.system import System
from suplaper.gui.html import Html
from suplaper.gui.remote import Remote as Published
from suplaper.main.__main__ import Json, collector, commands, layout, repository, transport
from suplaper.main.gui import Cycle, application
from suplaper.main.model import application as inference
from suplaper.main.storage import application as persistence, local
from suplaper.model.model import Model
from suplaper.model.remote import Remote as Inference
from suplaper.storage.daily import Daily
from suplaper.storage.ports import Ports
from suplaper.text.remote import Remote as Prepared
from suplaper.workflow.initial import Initial
from suplaper.workflow.master import Master

from .distributed_utils import server, service


@contextmanager
def distributed(directory: Path, model: Model, queries: Sequence[str], *, n: int, instant: str) -> Generator[str]:
    # Control clocks and ML remain injectable; all five components communicate over real HTTP.
    with closing(
        sqlite3.connect(
            directory / "overview.sqlite3", check_same_thread=False
        )
    ) as database:
        ports = local(database)
        (
            ports.storage()
            .prepare()
        )
        with server(
            persistence(
                Ports(
                    ports.storage(),
                    ports.collection(),
                    ports.overview(),
                    ports.slot,
                    ports.journal(),
                    Daily(
                        database,
                        Json("utf-8"),
                        Moment(instant) if instant else System(timezone.utc)
                    )
                )
            )
        ) as storage, service(
            directory, "collector",
            (
                str(directory / "overview.pdfs"),
            )
        ) as collected, server(
            inference(model)
        ) as analyzed:
            with socket() as connection:
                connection.bind(
                    (
                        "127.0.0.1", 0
                    )
                )
                port = connection.getsockname()[1]
            remote = repository(
                transport(storage),
                Json("utf-8")
            )
            with server(
                application(
                    Html(
                        remote.storage(),
                        layout(),
                        remote.overview()
                    ),
                    Cycle(
                        transport(f"http://127.0.0.1:{port}")
                    )
                )
            ) as gui, server(
                commands(
                    Master(
                        Initial(
                            collector(collected),
                            remote.collection(),
                            queries,
                            System(timezone.utc)
                        ),
                        remote.storage(),
                        Inference(
                            transport(analyzed)
                        ),
                        Published(
                            transport(gui)
                        ),
                        text=Prepared(
                            transport(collected)
                        ),
                        queue=remote.queue(),
                        n=n
                    )
                ),
                port=port
            ):
                yield gui
