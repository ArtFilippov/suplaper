from collections.abc import Generator
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from threading import Event

from .daily_utils import backlog, identities
from .http_utils import failure as rejection, page, site
from .preparation_utils import document
from .schedule_utils import held, rewind, scheduled


def crash(directory: Path, *, n: int = 2, fresh: int = 0) -> list[str]:
    instant = datetime.now(timezone.utc)
    with site(directory):
        backlog(
            directory, [(f"older-{index}", "2025", 4 - index) for index in range(4)]
        )
        backlog(
            directory, [(f"fresh-{index}", instant.date().isoformat(), 0) for index in range(fresh)]
        )
        rewind(
            directory,
            instant.isoformat()
        )
    return interrupt(
        directory, n=n
    )


def interrupt(directory: Path, *, n: int) -> list[str]:
    with suspension(
        directory, n=n
    ) as address:
        return identities(
            page(address)
        )


@contextmanager
def suspension(directory: Path, *, n: int) -> Generator[str]:
    started = Event()
    release = Event()
    with held(
        started, release,
        document(("Interrupted second article",))
    ) as url:
        with closing(
            sqlite3.connect(directory / "overview.sqlite3")
        ) as database, database:
            _ = database.execute(
                "UPDATE papers SET metadata = json_set(metadata, '$.openAccessPdf.url', ?) WHERE paper_id = 'older-1'",
                (url,)
            )
        with site(
            directory, n=n, automatic=True, abrupt=True
        ) as address:
            if not started.wait(15):
                raise RuntimeError("The second daily article did not reach its TCP socket")
            yield address


def mark(directory: Path, *, stage: str) -> None:
    with site(directory):
        backlog(
            directory, [(f"older-{index}", "2025", 4 - index) for index in range(4)]
        )
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        _ = database.executescript("""
            CREATE TRIGGER reject_mark BEFORE UPDATE OF state ON daily_attempts
            WHEN NEW.paper_id = 'older-0' AND NEW.state = 'finished'
            BEGIN SELECT RAISE(ABORT, 'Attempt mark interrupted'); END;
        """)
        if stage != "success":
            _ = database.executescript(f"""
                CREATE TRIGGER reject_operation BEFORE INSERT ON {'analyses' if stage == 'analysis' else 'rows'}
                WHEN NEW.paper_id = 'older-0'
                BEGIN SELECT RAISE(ABORT, 'Article operation interrupted'); END;
            """)
    with scheduled(
        directory, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=2
    ) as address:
        diagnostic = rejection(address)
        if "Attempt mark interrupted" not in diagnostic:
            raise RuntimeError(f"The attempt did not reach its final mark: {diagnostic}")
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        _ = database.execute("DROP TRIGGER reject_mark")
        if stage != "success":
            _ = database.execute("DROP TRIGGER reject_operation")
