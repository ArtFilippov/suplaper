from collections.abc import Iterable
from http import HTTPStatus
import json
from pathlib import Path
from wsgiref.types import StartResponse, WSGIEnvironment

from suplaper.storage.payload import Payload

from .model_utils import result


def script(directory: Path, code: int, content: str) -> None:
    _ = (directory / "response.json").write_text(
        json.dumps(
            {
                "status": code,
                "content": content
            }
        ),
        encoding="utf-8"
    )


def request(directory: Path, environ: WSGIEnvironment, start: StartResponse) -> Iterable[bytes]:
    content = (
        environ["wsgi.input"].read(
            int(environ["CONTENT_LENGTH"])
        ).decode("utf-8")
    )
    with (directory / "requests.jsonl").open(
        "a", encoding="utf-8"
    ) as stream:
        _ = stream.write(content + "\n")
    messages = Payload(content).rows("messages")
    response = Payload(
        (directory / "response.json").read_text(encoding="utf-8")
    )
    code = response.integer("status") if "failed" in messages[-1]["content"] else 200
    text = response.text("content") if "failed" in messages[-1]["content"] else json.dumps(result())
    body = {
        "error": {
            "message": text,
            "type": "invalid_request_error",
            "code": "fixture"
        }
    } if code != 200 else {
        "id": "fixture",
        "object": "chat.completion",
        "created": 0,
        "model": "gpt-6-luna",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": text
                },
                "finish_reason": "stop"
            }
        ]
    }
    payload = (
        json.dumps(body)
        .encode("utf-8")
    )
    _ = start(
        f"{code} {HTTPStatus(code).phrase}",
        [
            (
                "Content-Type", "application/json"
            ),
            (
                "Content-Length",
                str(
                    len(payload)
                )
            )
        ]
    )
    return [payload]
