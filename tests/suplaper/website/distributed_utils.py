from collections.abc import Generator, Sequence
from contextlib import contextmanager
from pathlib import Path
import selectors
import subprocess
import sys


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
def service(directory: Path, name: str, arguments: Sequence[str], *, port: int = 0) -> Generator[str]:
    with (directory / f"{name}.log").open(
        "w+", encoding="utf-8"
    ) as log, subprocess.Popen(
        [
            sys.executable, "-m", "suplaper.main." + name, *arguments, "--port",
            str(port)
        ],
        stdout=subprocess.PIPE, stderr=log, text=True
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
            process.communicate(timeout=10)
