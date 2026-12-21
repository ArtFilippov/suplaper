from collections.abc import Mapping
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory

from ..website.distributed_utils import service, storage
from .failure_utils import credentials
from .recovery_utils import failures, overview, run, seed


@cache
def authorization() -> Mapping[str, list[str]]:
    with TemporaryDirectory() as directory:
        path = Path(directory)
        credentials(
            path,
            {
                "openai": {
                    "type": "oauth",
                    "expires": 0
                }
            }
        )
        with service(
            path, "model", (), blank=False, XDG_DATA_HOME=directory
        ) as model:
            with storage(path) as remote:
                seed(
                    remote, ("failed",)
                )
                with overview(
                    path, remote, model, "2026-01-02T05:00:00+00:00"
                ) as address:
                    before = run(address)
                    expired = failures(remote)
                    credentials(
                        path,
                        {
                            "openai": {
                                "type": "api",
                                "key": "synthetic"
                            }
                        }
                    )
                    same = run(address)
                    retained = failures(remote)
            with storage(path) as remote, overview(
                path, remote, model, "2026-01-03T05:00:00+00:00"
            ) as address:
                restored = failures(remote)
                after = run(address)
                updated = failures(remote)
    return {
        "before": before,
        "expired": expired,
        "same": same,
        "retained": retained,
        "restored": restored,
        "after": after,
        "updated": updated
    }
