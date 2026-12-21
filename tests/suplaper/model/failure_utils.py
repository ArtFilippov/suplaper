from collections.abc import Mapping
from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
from urllib.parse import urlsplit


def credentials(directory: Path, content: object) -> None:
    path = directory / "opencode"
    path.mkdir(
        mode=0o700, exist_ok=True
    )
    temporary = path / "auth.next"
    _ = temporary.write_text(
        json.dumps(content),
        encoding="utf-8"
    )
    temporary.chmod(0o600)
    _ = temporary.replace(path / "auth.json")


def response(address: str) -> Mapping[str, object]:
    with closing(
        HTTPConnection(
            urlsplit(address).netloc,
            timeout=15
        )
    ) as connection:
        connection.request(
            "POST", "/analysis", json.dumps({"text": "Available article text"}),
            {"Content-Type": "application/json"}
        )
        with connection.getresponse() as result:
            return {
                "status": result.status,
                "body": json.loads(
                    result.read()
                    .decode("utf-8")
                )
            }
