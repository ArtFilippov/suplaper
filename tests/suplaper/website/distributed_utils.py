from collections.abc import Generator, Sequence
from contextlib import contextmanager
from pathlib import Path
import selectors
import subprocess
import sys
import os
from threading import Thread
from wsgiref.simple_server import make_server

from suplaper.website.website import Website
from suplaper.website.concurrent import Concurrent


@contextmanager
def storage(directory: Path, *, port: int = 0) -> Generator[str]:
    with service(
        directory, "storage",
        (
            str(directory / "overview.sqlite3"),
        ),
        port=port
    ) as address:
        yield address


@contextmanager
def service(directory: Path, name: str, arguments: Sequence[str], *, port: int = 0, blank: bool = True, **environment: str) -> Generator[str]:
    options = ["--blank"] if name == "model" and blank else []
    with (directory / f"{name}.log").open(
        "w+", encoding="utf-8"
    ) as log, subprocess.Popen(
        [
            sys.executable, "-m", "suplaper.main." + name, *options, *arguments, "--port",
            str(port)
        ],
        stdout=subprocess.PIPE, stderr=log, text=True,
        env={
            **{name: value for name, value in os.environ.items() if name != "OPENCODE_AUTH_CONTENT"},
            **environment
        }
    ) as process:
        try:
            if process.stdout is None:
                raise RuntimeError(f"{name} stdout is unavailable")
            with selectors.DefaultSelector() as selector:
                selector.register(
                    process.stdout, selectors.EVENT_READ
                )
                if not selector.select(timeout=15):
                    raise RuntimeError(f"{name} did not announce its address")
            address = (
                process.stdout.readline()
                .strip()
            )
            if not address.startswith("http://127.0.0.1:"):
                log.seek(0)
                raise RuntimeError(
                    f"{name} failed to start: " + log.read()
                )
            yield address
        finally:
            process.terminate()
            try:
                process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate(timeout=10)


@contextmanager
def server(website: Website, *, port: int = 0) -> Generator[str]:
    with make_server(
        "127.0.0.1", port, website, server_class=Concurrent
    ) as socket:
        thread = Thread(target=socket.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{socket.server_port}"
        finally:
            socket.shutdown()
            thread.join(timeout=10)
