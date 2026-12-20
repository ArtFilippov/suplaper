from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
import selectors
import subprocess
import sys


@contextmanager
def storage(directory: Path, *, port: int = 0) -> Generator[str]:
    with (directory / "storage.log").open(
        "w+", encoding="utf-8"
    ) as log, subprocess.Popen(
        [
            sys.executable, "-m", "suplaper.main.storage",
            str(directory / "overview.sqlite3"),
            "--port",
            str(port)
        ],
        stdout=subprocess.PIPE, stderr=log, text=True
    ) as process:
        try:
            if process.stdout is None:
                raise RuntimeError("Storage stdout is unavailable")
            with selectors.DefaultSelector() as selector:
                selector.register(
                    process.stdout, selectors.EVENT_READ
                )
                if not selector.select(timeout=15):
                    raise RuntimeError("Storage did not announce its address")
            address = (
                process.stdout.readline()
                .strip()
            )
            if not address.startswith("http://127.0.0.1:"):
                log.seek(0)
                raise RuntimeError(
                    "Storage failed to start: " + log.read()
                )
            yield address
        finally:
            process.terminate()
            process.communicate(timeout=10)
