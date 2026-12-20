from collections.abc import Callable, Mapping
from contextlib import closing, ExitStack
from functools import cache
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from urllib.parse import urlencode, urlsplit

from suplaper.main.model import application as inference
from suplaper.model.fixed import Fixed

from .daily_utils import backlog, identities
from .distributed_utils import service, storage
from .http_utils import cycle, page, require, site
from .monolith_utils import extraction, files
from .preparation_utils import server
from .review_utils import finality, form, submission, values
from .schedule_utils import completion


def records(directory: Path, query: str) -> list[list[str]]:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        return [list(row) for row in database.execute(query).fetchall()]


@cache
def recovery() -> Mapping[str, object]:
    # One completed real-resource scenario supplies separate, read-only contract observations.
    with TemporaryDirectory() as directory, TemporaryDirectory() as application:
        path, work = Path(directory), Path(application)
        with storage(path) as remote, service(
            work, "collector",
            (
                str(work / "overview.pdfs"),
            )
        ) as collector, ExitStack() as processes:
            with server(
                inference(
                    Fixed({"summary": 42})
                )
            ) as model:
                address = processes.enter_context(
                    site(
                        work, storage=remote, collector=collector, model=model
                    )
                )
                backlog(
                    path,
                    (
                        (
                            "first", "2025", 2
                        ),
                        (
                            "second", "2025", 1
                        )
                    )
                )
                before = identities(
                    cycle(address)
                )
                rejected = records(
                    path, "SELECT paper_id FROM analyses"
                )
                failures = records(
                    path, "SELECT paper_id, reason FROM failures ORDER BY paper_id"
                )
                port = urlsplit(model).port or 0
            with service(
                work, "model", (), port=port
            ):
                after = identities(
                    cycle(address)
                )
            finality(path)
            _ = submission(
                address, "/save?paperId=first",
                values("Manual <>&")
            )
            _ = submission(
                address, "/delete?paperId=second", {}
            )
            restored = identities(
                cycle(address)
            )
            edited = form(
                address, "first"
            )
            repeated = records(
                path, "SELECT paper_id, reason FROM failures ORDER BY paper_id"
            )
    return {
        "before": before,
        "rejected": rejected,
        "after": after,
        "restored": restored,
        "edited": edited,
        "failures": failures,
        "repeated": repeated,
        "schema": [(identity, "non-text" in reason) for identity, reason in failures]
    }


@cache
def observation() -> Callable[[], Mapping[str, object]]:
    # A failed shared source attempt must not trigger another search for every assertion.
    try:
        result = collection()
    except Exception as exception:
        failure = exception

        def reject() -> Mapping[str, object]:
            raise failure

        return reject
    return lambda: result


def live() -> Mapping[str, object]:
    require()
    return observation()()


def collection() -> Mapping[str, object]:
    # Live assertions share one source search; disabled runs never create data or open a socket.
    queries = (
        os.environ.get(
            "SUPLAPER_MONOLITH_QUERY", '"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"'
        ),
    )
    expected = {name: name + ': Storage <>&"\n+%' for name in values("")}
    sources = {
        "metadata": "SELECT paper_id, metadata, abstract FROM papers ORDER BY paper_id",
        "analyses": "SELECT paper_id, result FROM analyses ORDER BY paper_id",
        "publication": "SELECT paper_id, added FROM rows ORDER BY paper_id"
    }
    texts = "SELECT paper_id, content FROM texts ORDER BY paper_id"
    with TemporaryDirectory() as directory, TemporaryDirectory() as application:
        path, work = Path(directory), Path(application)
        with ExitStack() as processes:
            with storage(path) as remote:
                address = processes.enter_context(
                    site(
                        work, queries, automatic=True, storage=remote
                    )
                )
                initial = completion(
                    path,
                    log=str(work / "stderr.log")
                )
                published = identities(
                    page(address)
                )
                if len(published) < 2:
                    raise RuntimeError("The real source did not publish two remote articles")
                blank = {identity: form(address, identity) for identity in published}
                extracted = extraction(
                    path,
                    work=str(work)
                )
                original = {name: records(path, query) for name, query in sources.items()}
                prepared = records(
                    path, texts
                )
                documents = files(work)
                _ = submission(
                    address,
                    "/save?" + urlencode({"paperId": published[-1]}),
                    expected
                )
                _ = submission(
                    address,
                    "/delete?" + urlencode({"paperId": published[0]}),
                    {}
                )
                finality(path)
                port = urlsplit(remote).port or 0
            with storage(
                path, port=port
            ):
                visible = identities(
                    cycle(address)
                )
                edited = form(
                    address, published[-1]
                )
        with storage(path) as remote, site(
            work, queries, automatic=True, storage=remote
        ) as address:
            final = completion(
                path,
                log=str(work / "stderr.log")
            )
            restored = form(
                address, published[-1]
            )
            retained = {name + "_after": records(path, query) for name, query in sources.items()}
            inputs = records(
                path, texts
            )
            saved = files(work)
        print(
            f"Live remote Storage: initial={initial}; PDF characters={extracted}; final={final}; visible={visible}; independent Storage and application restarts", flush=True
        )
    return {
        "blank": blank,
        "empty": {identity: values("") for identity in published},
        "extracted": extracted,
        "edited": edited,
        "restored": restored,
        "expected": expected,
        **original,
        **retained,
        "inputs": inputs,
        "prepared": prepared,
        "visible": visible,
        "remaining": published[1:],
        "daily": initial["daily"],
        "daily_after": final["daily"],
        "boundary": initial["boundary"],
        "boundary_after": final["boundary"],
        "failures": initial["failures"],
        "failures_after": final["failures"],
        "documents": documents,
        "saved": saved
    }
