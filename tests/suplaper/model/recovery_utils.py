from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from datetime import time
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import build_opener, urlopen
from zoneinfo import ZoneInfo

from langchain_openai import ChatOpenAI

from suplaper.clock.moment import Moment
from suplaper.gui.html import Html
from suplaper.layout.review import Review
from suplaper.main.__main__ import Json, portion, repository, transport
from suplaper.main.model import application
from suplaper.model.article import Article
from suplaper.model.remote import Remote
from suplaper.schedule.calendar import Calendar
from suplaper.text.abstract import Abstract
from suplaper.text.pdf import Pdf
from suplaper.website.application import Application
from suplaper.website.urlencoded import Urlencoded
from suplaper.workflow.master import Master
from suplaper.workflow.initial import Initial
from suplaper.catalog.scholar import Scholar
from suplaper.catalog.endpoint import Endpoint

from ..website.daily_utils import identities
from ..website.distributed_utils import server, storage
from ..website.review_utils import form, submission, values
from .model_utils import result
from .provider_utils import request, script


@contextmanager
def overview(directory: Path, remote: str, model: str, instant: str) -> Generator[str]:
    persistence = repository(
        transport(remote),
        Json("utf-8")
    )
    catalog = Scholar(
        Endpoint(
            build_opener(),
            "", timeout=1.0, pause=0.0
        ),
        Json("utf-8")
    )
    collection = Initial(
        catalog,
        persistence.collection(),
        ("unused",),
        Moment(instant)
    )
    gui = Html(
        persistence.storage(),
        Review(),
        persistence.overview()
    )
    with server(
        Application(
            portion(
                lambda slot: Master( collection, persistence.storage(), Remote(transport(model)), gui, text=Abstract(Pdf(build_opener(), directory / "pdfs", timeout=1.0)), n=2, queue=persistence.slot(slot) ),
                Calendar(
                    tuple(
                        range(7)
                    ),
                    time(4),
                    ZoneInfo("UTC"),
                    Moment(instant)
                ),
                persistence.journal(),
                path=directory / "overview.sqlite3"
            ),
            gui,
            Urlencoded("utf-8")
        )
    ) as address:
        yield address


def seed(remote: str, entries: Sequence[str]) -> None:
    _ = transport(remote).response(
        "PUT", "/collection",
        {
            "papers": [
                json.dumps(
                    {
                        "paperId": identity,
                        "title": identity,
                        "year": 2025,
                        "publicationDate": "2025-01-01",
                        "citationCount": len(entries) - priority,
                        "abstract": f"Available text for {identity} " + "complete text\n" * 10000
                    }
                )
                for priority, identity in enumerate(entries)
            ],
            "boundary": "2026-01-02T00:00:00+00:00"
        }
    )


def run(address: str) -> list[str]:
    with urlopen(
        address + "/cycle", data=b"", timeout=30
    ) as response:
        return identities(
            response.read()
            .decode("utf-8")
        )


def failures(remote: str) -> list[str]:
    return [entry["reason"] for entry in transport(remote).response("GET", "/failures/failed", {}).rows("failures")]


@contextmanager
def inference(directory: Path) -> Generator[str]:
    with server(lambda environ, start_response: request(directory, environ, start_response)) as provider, server(
        application(
            Article(
                ChatOpenAI(
                    model="gpt-6-luna", api_key=lambda: "synthetic", base_url=provider, max_retries=0, timeout=5.0
                ),
                Review(),
                "AI-generated image detection"
            )
        )
    ) as address:
        yield address


@cache
def recovery(code: int, content: str) -> Mapping[str, object]:
    with TemporaryDirectory() as directory:
        path = Path(directory)
        script(
            path, code, content
        )
        with inference(path) as model:
            with storage(path) as remote:
                seed(
                    remote,
                    (
                        "failed", "survivor", "waiting"
                    )
                )
                with overview(
                    path, remote, model, "2026-01-02T05:00:00+00:00"
                ) as address:
                    before = run(address)
                    rejected = (
                        transport(remote).response(
                            "GET", "/analyses/failed", {}
                        ).flag("ready")
                    )
                    errors = failures(remote)
                    script(
                        path, 200,
                        json.dumps(
                            result()
                        )
                    )
                    same = run(address)
                    _ = submission(
                        address, "/save?paperId=survivor",
                        values("Manual <>&")
                    )
                inputs = (path / "requests.jsonl").read_text(encoding="utf-8")
            with storage(path) as remote:
                retained = failures(remote)
                with overview(
                    path, remote, model, "2026-01-03T05:00:00+00:00"
                ) as address:
                    after = run(address)
                    edited = form(
                        address, "survivor"
                    )
                    _ = submission(
                        address, "/delete?paperId=failed", {}
                    )
            transcript = (path / "requests.jsonl").read_text(encoding="utf-8")
        with storage(path) as remote, overview(
            path, remote, model, "2026-01-04T05:00:00+00:00"
        ) as address:
            restored = run(address)
            final = failures(remote)
        unchanged = (path / "requests.jsonl").read_text(encoding="utf-8") == transcript
    return {
        "before": before,
        "rejected": rejected,
        "errors": errors,
        "same": same,
        "inputs": [json.loads(line)["messages"][-1]["content"] for line in inputs.splitlines()],
        "retained": retained,
        "after": after,
        "edited": edited,
        "restored": restored,
        "final": final,
        "unchanged": unchanged
    }
