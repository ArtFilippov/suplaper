import argparse
from collections.abc import Iterable, Mapping
from contextlib import closing
from datetime import timezone
from pathlib import Path
import sqlite3
from wsgiref.simple_server import make_server
from wsgiref.types import StartResponse, WSGIEnvironment

from suplaper.clock.system import System
from suplaper.encoding import Encoding
from suplaper.documents import Documents
from suplaper.paper.snapshot import Snapshot
from suplaper.layout.review import Review
from suplaper.storage.sqlite import Sqlite
from suplaper.storage.harvest import Harvest
from suplaper.storage.edition import Edition
from suplaper.storage.daily import Daily
from suplaper.storage.portion import Portion
from suplaper.storage.ports import Ports
from suplaper.schedule.agenda import Agenda
from suplaper.storage.payload import Payload
from suplaper.storage.message import Message
from suplaper.storage.persistence import Persistence
from suplaper.website import Website
from suplaper.website.rest import Rest
from suplaper.website.query import Query
from suplaper.website.command import Command
from suplaper.website.hosting_utils import shutdown


def edition(persistence: Persistence, identity: str) -> Mapping[str, str]:
    return (
        persistence.overview()
        .row(identity)
    )


def entries(persistence: Persistence) -> Iterable[Mapping[str, str]]:
    return (
        persistence.storage()
        .rows()
    )


def queries(persistence: Persistence) -> Mapping[str, Query]:
    def health(identity: str, message: Message) -> Mapping[str, object]:
        return {"rows": list(persistence.storage().rows())}

    def papers(identity: str, message: Message) -> Mapping[str, object]:
        storage = persistence.storage()
        return {"metadata": storage.paper(identity).metadata()} if identity else {"papers": [paper.metadata() for paper in storage.papers()]}

    def analysis(identity: str, message: Message) -> Mapping[str, object]:
        return {"ready": persistence.storage().ready(identity)}

    def rows(identity: str, message: Message) -> Mapping[str, object]:
        return {"row": dict(edition(persistence, identity))} if identity else {"rows": list(entries(persistence))}

    def collected(identity: str, message: Message) -> Mapping[str, object]:
        return {"collected": persistence.collection().collected()}

    def boundary(identity: str, message: Message) -> Mapping[str, object]:
        return {"boundary": persistence.collection().boundary()}

    def schedule(identity: str, message: Message) -> Mapping[str, object]:
        return {"history": list(persistence.journal().history(identity))}

    def failures(identity: str, message: Message) -> Mapping[str, object]:
        return {"failures": list(persistence.storage().failures(identity))}

    def queue(identity: str, message: Message) -> Mapping[str, object]:
        return {"papers": [paper.metadata() for paper in persistence.queue().pending(message.integer("n"))]}

    def slot(identity: str, message: Message) -> Mapping[str, object]:
        if not identity:
            raise ValueError("A scheduled queue requires a slot")
        # A request consumes one claim, without completing its suspended attempt.
        # The next request settles prior durable results/failures before advancing.
        for paper in (
            persistence.slot(identity)
            .pending(
                message.integer("n")
            )
        ):
            metadata = paper.metadata()
            return {"papers": [metadata]}
        return {"papers": []}

    return {
        "GET /health": health,
        "GET /papers": papers,
        "GET /analyses": analysis,
        "GET /rows": rows,
        "GET /collection": collected,
        "GET /boundary": boundary,
        "GET /schedule": schedule,
        "GET /failures": failures,
        "POST /queue": queue,
        "POST /slots": slot
    }


def commands(persistence: Persistence) -> Mapping[str, Command]:
    def prepare(identity: str, message: Message) -> None:
        (
            persistence.storage()
            .prepare()
        )

    def save(identity: str, message: Message) -> None:
        (
            persistence.storage()
            .save(
                documents().paper(
                    message.text("metadata")
                    .encode("utf-8")
                )
            )
        )

    def complete(identity: str, message: Message) -> None:
        (
            persistence.storage()
            .complete(
                identity,
                message.fields("result")
            )
        )

    def publish(identity: str, message: Message) -> None:
        (
            persistence.storage()
            .publish(identity)
        )

    def revise(identity: str, message: Message) -> None:
        (
            persistence.overview()
            .revise(
                identity,
                message.fields("values")
            )
        )

    def remove(identity: str, message: Message) -> None:
        (
            persistence.overview()
            .remove(identity)
        )

    def retain(identity: str, message: Message) -> None:
        (
            persistence.storage()
            .retain(
                identity,
                message.text("text")
            )
        )

    def fail(identity: str, message: Message) -> None:
        (
            persistence.storage()
            .fail(
                identity,
                message.text("reason")
            )
        )

    def collect(identity: str, message: Message) -> None:
        papers = [documents().paper(content.encode("utf-8")) for content in message.strings("papers")]
        (
            persistence.collection()
            .collect(
                papers,
                boundary=message.text("boundary")
            )
        )

    def record(identity: str, message: Message) -> None:
        (
            persistence.journal()
            .record(
                identity,
                message.text("instant")
            )
        )

    return {
        "POST /schema": prepare,
        "POST /papers": save,
        "PUT /analyses": complete,
        "POST /rows": publish,
        "PUT /rows": revise,
        "DELETE /rows": remove,
        "PUT /texts": retain,
        "POST /failures": fail,
        "PUT /collection": collect,
        "PUT /schedule": record
    }


def application(persistence: Persistence) -> Website:
    return Rest(
        queries(persistence),
        commands(persistence),
        lambda content: Payload(content)
    )


def request(path: Path, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
    database = sqlite3.connect(path)
    with closing(database):
        _ = database.execute("PRAGMA foreign_keys = ON")
        return list(
            application(
                local(database)
            )(
                environ, start_response
            )
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Storage REST / SQLite")
    _ = parser.add_argument(
        "database", type=Path
    )
    _ = parser.add_argument(
        "--host", default="127.0.0.1"
    )
    _ = parser.add_argument(
        "--port", type=int, default=8001
    )
    arguments = parser.parse_args()
    path: Path = arguments.database
    serve(
        path, arguments.host, arguments.port
    )


def serve(path: Path, host: str, port: int) -> None:
    path.parent.mkdir(
        parents=True, exist_ok=True
    )
    database = sqlite3.connect(path)
    with closing(database):
        _ = (
            database.execute("PRAGMA journal_mode = WAL")
            .fetchone()
        )
        (
            local(database).storage()
            .prepare()
        )
    with make_server(
        host, port, lambda environ, response: request(path, environ, response)
    ) as server:
        shutdown(server)
        print(
            f"http://{host}:{server.server_port}", flush=True
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def documents() -> Documents:
    return Encoding(
        lambda content: Snapshot(content), "utf-8"
    )


def local(database: sqlite3.Connection) -> Persistence:
    queue = Daily(
        database,
        documents(),
        System(timezone.utc)
    )
    return Ports(
        Sqlite(
            database,
            documents(),
            Review(),
            System(timezone.utc)
        ),
        Harvest(database),
        Edition(
            database,
            Review()
        ),
        lambda slot: Portion(queue, database, documents(), slot),
        Agenda(database),
        Daily(
            database,
            documents(),
            System(timezone.utc)
        )
    )


if __name__ == "__main__":
    main()
