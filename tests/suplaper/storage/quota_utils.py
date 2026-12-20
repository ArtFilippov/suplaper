from contextlib import closing
from pathlib import Path
import sqlite3

from ..website.daily_utils import backlog
from ..website.http_utils import failure, site
from ..website.schedule_utils import scheduled


def interruption(directory: Path, *, stage: str) -> dict[str, int]:
    with site(directory):
        backlog(
            directory, [(f"older-{index}", "2025", 4 - index) for index in range(4)]
        )
        backlog(
            directory, [(f"fresh-{index}", "2026-01-08", 0) for index in range(3)]
        )
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        if stage == "claim":
            _ = database.executescript("""
                CREATE TRIGGER reject_claim BEFORE UPDATE OF state ON daily_attempts
                WHEN NEW.state = 'started'
                BEGIN SELECT RAISE(ABORT, 'Claim interrupted'); END;
            """)
        else:
            _ = database.executescript(f"""
                CREATE TRIGGER reject_operation BEFORE INSERT ON {'analyses' if stage == 'text' else 'rows'}
                BEGIN SELECT RAISE(ABORT, 'Article operation interrupted'); END;
                CREATE TRIGGER reject_failure BEFORE INSERT ON failures
                BEGIN SELECT RAISE(ABORT, 'Failure history interrupted'); END;
            """)
    with scheduled(
        directory, "2026-01-08T12:00:00+00:00", "UTC", "04:00", n=2
    ) as address:
        diagnostic = failure(address)
        if ("Claim interrupted" if stage == "claim" else "Failure history interrupted") not in diagnostic:
            raise RuntimeError(f"The intended interruption was not reached: {diagnostic}")
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        counts = database.execute("""
            SELECT (SELECT count(*) FROM daily_attempts), (SELECT count(*) FROM texts),
                (SELECT count(*) FROM analyses), (SELECT count(*) FROM failures)
        """).fetchone()
        if stage == "claim":
            _ = database.execute("DROP TRIGGER reject_claim")
        else:
            _ = database.execute("DROP TRIGGER reject_operation")
            _ = database.execute("DROP TRIGGER reject_failure")
    return dict(
        zip(
            (
                "selection", "texts", "analyses", "failures"
            ),
            counts, strict=True
        )
    )
