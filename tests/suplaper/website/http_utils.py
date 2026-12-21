from collections.abc import Generator, Sequence
from contextlib import contextmanager, ExitStack
import os
import json
from pathlib import Path
import selectors
import subprocess
import sys
from time import sleep
from unittest import SkipTest
from urllib.request import urlopen
from urllib.error import HTTPError
from socket import socket

from suplaper.layout.review import Review
from suplaper.main.model import application
from suplaper.model.blank import Blank

from .distributed_utils import server, service


@contextmanager
def site(directory: Path, queries: Sequence[str] = ('"Attention Is All You Need for KV Cache in Diffusion LLMs"',), *, timeout: float = 40.0, n: int = 200, automatic: bool = False, abrupt: bool = False, storage: str = "", collector: str = "", model: str = "", separate: bool = False, **environment: str) -> Generator[str]:
    with ExitStack() as processes:
        endpoints = components(processes, directory, storage, collector, model, timeout=timeout) if separate or os.environ.get("SUPLAPER_REMOTE") == "1" else {
            "storage": storage,
            "collector": collector,
            "model": model or processes.enter_context(server(application(Blank(Review())))),
            "gui": "",
            "port": "0"
        }
        with process(
            directory, queries, endpoints, timeout=timeout, n=n, automatic=automatic, abrupt=abrupt, **environment
        ) as address:
            yield address


def components(processes: ExitStack, directory: Path, storage: str, collector: str, model: str, *, timeout: float) -> dict[str, str]:
    endpoints = {
        "storage": storage or processes.enter_context(service(directory, "storage", (str(directory / "overview.sqlite3"),))),
        "collector": collector or processes.enter_context(service(directory, "collector", (str(directory / "overview.pdfs"),), SEMANTIC_SCHOLAR_TIMEOUT=str(timeout))),
        "model": model or processes.enter_context(service(directory, "model", ()))
    }
    with socket() as connection:
        connection.bind(
            (
                "127.0.0.1", 0
            )
        )
        endpoints["port"] = str(
            connection.getsockname()[1]
        )
    endpoints["gui"] = processes.enter_context(
        service(
            directory, "gui",
            (
                "--storage-url", endpoints["storage"], "--master-url", "http://127.0.0.1:" + endpoints["port"]
            )
        )
    )
    return endpoints


@contextmanager
def process(directory: Path, queries: Sequence[str], endpoints: dict[str, str], *, timeout: float, n: int, automatic: bool, abrupt: bool, **environment: str) -> Generator[str]:
    configuration = directory / "config.toml"
    _ = configuration.write_text(
        f'queries = {json.dumps(list(queries))}\ndatabase = "overview.sqlite3"\nhost = "127.0.0.1"\nport = {endpoints["port"]}\nn = {n}\nweekly_day = "mon"\nweekly_time = "03:00"\ndaily_time = "04:00"\ntimezone = "UTC"\n',
        encoding="utf-8",
    )
    arguments = [
        sys.executable, "-m", "suplaper.main",
        str(configuration)
    ]
    if not automatic:
        arguments.append("--manual")
    if endpoints["storage"]:
        arguments.extend(["--storage-url", endpoints["storage"]])
    with (directory / "stderr.log").open(
        "w+", encoding="utf-8"
    ) as log, subprocess.Popen(
        arguments,
        stdout=subprocess.PIPE, stderr=log, text=True,
        env={
            **os.environ,
            "SEMANTIC_SCHOLAR_TIMEOUT": str(timeout),
            "SUPLAPER_COLLECTOR_URL": endpoints["collector"],
            "SUPLAPER_MODEL_URL": endpoints["model"],
            "SUPLAPER_GUI_URL": endpoints["gui"],
            **environment
        }
    ) as process:
        try:
            if process.stdout is None:
                raise RuntimeError("Application stdout is unavailable")
            with selectors.DefaultSelector() as selector:
                _ = selector.register(
                    process.stdout, selectors.EVENT_READ
                )
                if not selector.select(timeout=15):
                    raise RuntimeError("Application did not announce its HTTP address")
            address = (
                process.stdout.readline()
                .strip()
            )
            if not address.startswith("http://127.0.0.1:"):
                _ = process.communicate(timeout=5)
                _ = log.seek(0)
                raise RuntimeError(
                    "Application failed to start: " + log.read()
                )
            yield endpoints["gui"] or address
        finally:
            if abrupt:
                process.kill()
            else:
                process.terminate()
            _ = process.communicate(timeout=10)


def page(address: str) -> str:
    with urlopen(
        address, timeout=60
    ) as response:
        return (
            response.read()
            .decode("utf-8")
        )


def require() -> None:
    if os.environ.get("SUPLAPER_LIVE") != "1":
        raise SkipTest("requires explicit live Semantic Scholar access")


def cycle(address: str) -> str:
    sleep(5)
    try:
        response = urlopen(
            address + "/cycle", data=b"", timeout=900
        )
    except HTTPError as exception:
        with exception:
            raise RuntimeError(f"HTTP {exception.code}: {exception.read().decode('utf-8')}") from exception
    with response:
        return (
            response.read()
            .decode("utf-8")
        )


def failure(address: str) -> str:
    try:
        response = urlopen(
            address + "/cycle", data=b"", timeout=900
        )
    except HTTPError as exception:
        with exception:
            if exception.code != 502:
                raise
            return (
                exception.read()
                .decode("utf-8")
            )
    with response:
        raise RuntimeError("The failed collection unexpectedly succeeded")
