from collections.abc import Mapping
from contextlib import closing
from functools import cache
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from suplaper.main.__main__ import transport

from ..website.distributed_utils import storage
from ..website.review_utils import finality, form
from .model_utils import result
from .provider_utils import script
from .recovery_utils import failures, inference, overview, run, seed


@cache
def publication() -> Mapping[str, object]:
    with TemporaryDirectory() as directory:
        path = Path(directory)
        script(
            path, 200,
            json.dumps(
                result()
            )
        )
        with storage(path) as remote, inference(path) as model:
            seed(
                remote, ("failed",)
            )
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                _ = database.executescript("""
                    CREATE TRIGGER reject_publication BEFORE INSERT ON rows
                    BEGIN SELECT RAISE(ABORT, 'Publication unavailable'); END;
                """)
            with overview(
                path, remote, model, "2026-01-02T05:00:00+00:00"
            ) as address:
                before = run(address)
                ready = (
                    transport(remote).response(
                        "GET", "/analyses/failed", {}
                    ).flag("ready")
                )
                errors = failures(remote)
        finality(path)
        with closing(
            sqlite3.connect(path / "overview.sqlite3")
        ) as database, database:
            _ = database.execute("DROP TRIGGER reject_publication")
        transcript = (path / "requests.jsonl").read_text(encoding="utf-8")
        with storage(path) as remote, overview(
            path, remote, model, "2026-01-03T05:00:00+00:00"
        ) as address:
            after = run(address)
            fields = form(
                address, "failed"
            )
            retained = failures(remote)
        unchanged = (path / "requests.jsonl").read_text(encoding="utf-8") == transcript
    return {
        "before": before,
        "ready": ready,
        "errors": errors,
        "after": after,
        "fields": fields,
        "retained": retained,
        "unchanged": unchanged
    }
