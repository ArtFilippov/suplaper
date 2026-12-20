import argparse
from collections.abc import Mapping
import os
from dataclasses import dataclass
from typing import override
from urllib.request import build_opener

from suplaper.encoding import Encoding
from suplaper.gui import Gui
from suplaper.gui.html import Html
from suplaper.layout.review import Review
from suplaper.paper.snapshot import Snapshot
from suplaper.storage.connection import Connection
from suplaper.storage.exchange import Exchange
from suplaper.storage.message import Message
from suplaper.storage.payload import Payload
from suplaper.storage.remote import Remote
from suplaper.storage.revision import Revision
from suplaper.website import Website
from suplaper.website.application import Application
from suplaper.website.command import Command
from suplaper.website.concurrent import Concurrent
from suplaper.website.hosting_utils import serve
from suplaper.website.query import Query
from suplaper.website.rest import Rest
from suplaper.website.routes import Routes
from suplaper.website.urlencoded import Urlencoded
from suplaper.workflow import Workflow


# A browser's explicit processing command goes to the coordinator, never its views.
@dataclass(frozen=True)
class Cycle(Workflow):
    exchange: Exchange

    @override
    def run(self) -> None:
        _ = self.exchange.response(
            "POST", "/cycle", {}
        )


def queries(gui: Gui) -> Mapping[str, Query]:
    def page(identity: str, message: Message) -> Mapping[str, object]:
        return {"html": gui.page()}

    def form(identity: str, message: Message) -> Mapping[str, object]:
        return {"html": gui.form(identity)}

    return {
        "GET /page": page,
        "GET /forms": form,
        "GET /health": page
    }


def commands(gui: Gui) -> Mapping[str, Command]:
    def publish(identity: str, message: Message) -> None:
        gui.publish(identity)

    def revise(identity: str, message: Message) -> None:
        gui.revise(
            identity,
            message.fields("values")
        )

    def remove(identity: str, message: Message) -> None:
        gui.remove(identity)

    return {
        "POST /publications": publish,
        "PUT /revisions": revise,
        "DELETE /rows": remove
    }


def application(gui: Gui, workflow: Workflow) -> Website:
    return Routes(
        Application(
            workflow, gui,
            Urlencoded("utf-8")
        ),
        Rest(
            queries(gui),
            commands(gui),
            lambda content: Payload(content)
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Independent HTML GUI and publication REST")
    _ = parser.add_argument(
        "--storage-url", required=True
    )
    _ = parser.add_argument(
        "--master-url", required=True
    )
    _ = parser.add_argument(
        "--host", default="127.0.0.1"
    )
    _ = parser.add_argument(
        "--port", type=int, default=8000
    )
    arguments = parser.parse_args()
    hosting(
        arguments.storage_url, arguments.master_url, arguments.host, arguments.port
    )


def hosting(address: str, master: str, host: str, port: int) -> None:
    exchange = Connection(
        address,
        build_opener(),
        lambda content: Payload(content), timeout=40.0
    )
    storage = Remote(
        exchange,
        Encoding(
            lambda content: Snapshot(content), "utf-8"
        )
    )
    storage.prepare()
    serve(
        application(
            Html(
                storage,
                Review(),
                Revision(exchange)
            ),
            Cycle(
                Connection(
                    master,
                    build_opener(),
                    lambda content: Payload(content),
                    timeout=float(
                        os.environ.get(
                            "SUPLAPER_CYCLE_TIMEOUT", "900"
                        )
                    )
                )
            )
        ),
        host, port, factory=Concurrent
    )


if __name__ == "__main__":
    main()
