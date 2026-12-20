"""One-off acceptance probe: real production poll, local transport faults only."""

from concurrent.futures import ProcessPoolExecutor
from collections.abc import Callable
from contextlib import closing, redirect_stderr
from datetime import datetime, timezone
from io import StringIO
import json
from multiprocessing import get_context
from pathlib import Path
from socket import socket
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread, get_ident
from time import monotonic
from types import FrameType
from typing import Any, TypedDict
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request

from suplaper.configuration.settings import Settings
from suplaper.main.__main__ import attempt, background, poll, storage, validate


FAULTS = {
    "read-200": b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n10\r\n{"data":',
    "open-status": b'invalid status\r\n\r\n',
    "read-503": b'HTTP/1.1 503 Unavailable\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n10\r\nbroken',
}


type Trace = Callable[[FrameType, str, Any], Trace | None]


# Committed SQLite state observed independently of the poll connection.
class State(TypedDict):
    boundary: list[str]
    papers: list[str]
    rows: int


def chain(exception: BaseException) -> list[list[str]]:
    result: list[list[str]] = []
    seen: set[int] = set()
    current: BaseException | None = exception
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        result.append([current.__class__.__name__, str(current)])
        current = current.__cause__ or current.__context__
    return result


def detail(exception: BaseException) -> dict[str, object]:
    cause = exception.__cause__
    return {
        "exception": exception.__class__.__name__, "message": str(exception),
        "cause": cause.__class__.__name__ if cause is not None else "",
        "context_is_cause": exception.__context__ is cause,
        "suppress_context": exception.__suppress_context__,
        "chain": chain(exception),
    }


def snapshot(path: Path) -> State:
    with closing(sqlite3.connect(path)) as database:
        return {
            "boundary": [row[0] for row in database.execute("SELECT completed FROM collection")],
            "papers": [row[0] for row in database.execute("SELECT paper_id FROM papers ORDER BY paper_id")],
            "rows": database.execute("SELECT count(*) FROM rows").fetchone()[0],
        }


def probe(case: tuple[str, str]) -> dict[str, object]:
    mode, fault = case
    name = f"{mode}/{fault}"
    stop = Event()
    done = (Event(), Event())
    times: list[float] = []
    identities: list[int] = []
    errors: list[BaseException] = []
    requests: list[tuple[float, str]] = []
    failures: list[str] = []
    diagnostic = StringIO()
    boundary = "2025-01-01T00:00:00+00:00"
    identity = f"recovered-{mode}-{fault}"
    content = json.dumps({"data": [{
        "paperId": identity, "title": "Local transport recovery sentinel",
        "abstract": "Local regression text, not a real scientific article.",
        "publicationDate": datetime.now(timezone.utc).date().isoformat(),
        "year": datetime.now(timezone.utc).year, "citationCount": 0,
        "venue": "Loopback fixture", "openAccessPdf": None,
    }]}).encode()
    success = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: " + str(len(content)).encode() + b"\r\n\r\n" + content

    with TemporaryDirectory(prefix="issue7-poll-") as directory, socket() as origin:
        path = Path(directory) / "overview.sqlite3"
        settings = Settings(
            'queries = ["local transport regression"]\ndatabase = "overview.sqlite3"\nhost = "127.0.0.1"\nport = 0\nn = 1\nweekly_day = "mon"\nweekly_time = "03:00"\ndaily_time = "04:00"\ntimezone = "UTC"\n',
            Path(directory),
        )
        validate(settings)
        with closing(sqlite3.connect(path)) as database:
            storage(database).prepare()
            if mode == "increment":
                with database:
                    _ = database.execute("INSERT INTO collection VALUES (1, ?)", (boundary,))
        before = snapshot(path)
        origin.bind(("127.0.0.1", 0))
        origin.listen()
        origin.settimeout(0.1)

        def transmit() -> None:
            try:
                for response in (FAULTS[fault], success):
                    while not stop.is_set():
                        try:
                            connection = origin.accept()[0]
                            break
                        except TimeoutError:
                            continue
                    else:
                        return
                    with connection:
                        connection.settimeout(3)
                        request = b""
                        while b"\r\n\r\n" not in request:
                            part = connection.recv(65536)
                            if not part:
                                raise RuntimeError("The request headers ended prematurely")
                            request += part
                        requests.append((monotonic(), request.split(b"\r\n", 1)[0].decode()))
                        connection.sendall(response)
            except Exception as exception:
                failures.append(repr(exception))

        def request(url: str, *, headers: dict[str, str]) -> Request:
            parsed = urlsplit(url)
            if parsed.hostname != "api.semanticscholar.org":
                raise RuntimeError("An unexpected source URL escaped the fixture")
            return Request(f"http://127.0.0.1:{origin.getsockname()[1]}{parsed.path}?{parsed.query}", headers=headers)

        def observe(frame: FrameType, event: str, argument: Any) -> Trace:
            if frame.f_code is attempt.__code__ and event == "exception":
                errors.append(argument[1])
            # Pinned 9a5cdd4: line 293 is the real stop.wait(60), before execution.
            if frame.f_code is poll.__code__ and event == "line" and frame.f_lineno == 293:
                times.append(monotonic())
                identities.append(get_ident())
                if len(times) <= 2:
                    done[len(times) - 1].set()
            return observe

        def run() -> None:
            sys.settrace(observe)
            try:
                background(settings, stop, Lock())
            finally:
                sys.settrace(None)

        def checkpoint(index: int, timeout: float) -> State:
            deadline = monotonic() + timeout
            while not done[index].wait(0.05):
                if not worker.is_alive() or monotonic() > deadline:
                    raise RuntimeError(f"{name}: poll did not reach checkpoint {index + 1}; {diagnostic.getvalue()}")
            return snapshot(path)

        server = Thread(target=transmit, name="local-defective-http")
        worker = Thread(target=run, name="single-production-poll")
        with patch("suplaper.catalog.endpoint.Request", request), patch.dict("os.environ", {
            "SEMANTIC_SCHOLAR_API_KEY": "", "SEMANTIC_SCHOLAR_PAUSE": "0",
            "SEMANTIC_SCHOLAR_TIMEOUT": "3", "NO_PROXY": "127.0.0.1",
            "no_proxy": "127.0.0.1", "HTTP_PROXY": "", "HTTPS_PROXY": "",
            "http_proxy": "", "https_proxy": "", "ALL_PROXY": "", "all_proxy": "",
        }), redirect_stderr(diagnostic):
            server.start()
            worker.start()
            try:
                failed = checkpoint(0, 10)
                alive = worker.is_alive()
                recovered = checkpoint(1, 70)
                alive = alive and worker.is_alive()
            finally:
                stop.set()
                worker.join(timeout=5)
                server.join(timeout=5)

        expected = "BadStatusLine" if fault == "open-status" else "IncompleteRead"
        checks = {
            "cursor_unchanged_on_failure": failed["boundary"] == before["boundary"],
            "no_partial_papers": failed["papers"] == before["papers"] == [],
            "cursor_advanced_on_recovery": len(recovered["boundary"]) == 1 and recovered["boundary"] != before["boundary"],
            "sentinel_committed": recovered["papers"] == [identity],
            "initial_published": mode != "initial" or recovered["rows"] == 1,
            "single_thread_survived": alive and len(set(identities)) == 1 and len(times) == 2,
            "real_minute_elapsed": 59.9 <= times[1] - times[0] < 70,
            "two_real_requests": len(requests) == 2 and requests[1][0] - requests[0][0] >= 59.9,
            "context_and_cause": len(errors) == 1 and isinstance(errors[0], ValueError) and errors[0].__cause__ is not None and errors[0].__cause__.__class__.__name__ == expected and errors[0].__context__ is errors[0].__cause__ and errors[0].__suppress_context__,
            "semantic_context": len(errors) == 1 and str(errors[0]).startswith("Semantic Scholar HTTP transport failed:"),
            "error_body_context": fault != "read-503" or ["HTTPError", "HTTP Error 503: Unavailable"] in chain(errors[0]),
            "boundary_diagnostic": diagnostic.getvalue().count("Background work failed: Semantic Scholar HTTP transport failed:") == 1 and "Traceback" not in diagnostic.getvalue(),
            "clean_stop": not worker.is_alive() and not server.is_alive() and not failures,
        }
        if mode == "increment":
            checks["same_catchup_range_retried"] = all(
                parse_qs(urlsplit(line.split()[1]).query)["publicationDateOrYear"][0].startswith("2025-01-01:")
                for _, line in requests
            )
        result: dict[str, object] = {
            "case": name, "checks": checks, "before": before, "failed": failed,
            "recovered": recovered, "wait_seconds": round(times[1] - times[0], 3),
            "request_gap_seconds": round(requests[1][0] - requests[0][0], 3),
            "errors": [detail(exception) for exception in errors], "diagnostic": diagnostic.getvalue().strip(),
        }
        assert all(checks.values()), f"{name}: production poll did not recover: {result}"
        return result


if __name__ == "__main__":
    cases = [(mode, fault) for mode in ("initial", "increment") for fault in FAULTS]
    results: list[dict[str, object]] = []
    with ProcessPoolExecutor(max_workers=6, mp_context=get_context("spawn")) as processes:
        for result in processes.map(probe, cases):
            results.append(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)
    if len(sys.argv) == 2:
        _ = Path(sys.argv[1]).write_text(
            "".join(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n" for result in results),
            encoding="utf-8",
        )
    print("PASS: 6/6 real production-poll transport regressions; no live Semantic Scholar requests", flush=True)
