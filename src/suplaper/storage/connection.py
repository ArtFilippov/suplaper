from collections.abc import Mapping
from dataclasses import dataclass
from http.client import HTTPException
import json
from typing import override
from urllib.error import HTTPError
from urllib.request import OpenerDirector, Request

from suplaper.storage.exchange import Exchange
from suplaper.storage.message import Message
from suplaper.storage.messages import Messages


# A bounded, non-retrying JSON connection to a separately deployed service.
@dataclass(frozen=True)
class Connection(Exchange):
    address: str
    connection: OpenerDirector
    messages: Messages
    timeout: float

    @override
    def response(self, method: str, path: str, content: Mapping[str, object]) -> Message:
        request = Request(
            self.address.rstrip("/") + path,
            data=json.dumps(dict(content), ensure_ascii=False).encode("utf-8") if method != "GET" else None,
            headers={"Content-Type": "application/json"}, method=method
        )
        try:
            with self.connection.open(
                request, timeout=self.timeout
            ) as response:
                return self.messages(
                    response.read()
                    .decode("utf-8")
                )
        except HTTPError as exception:
            with exception:
                reason = f"Service {self.address} HTTP {exception.code}: {exception.read().decode('utf-8', errors='replace')}"
                if exception.code == 404:
                    raise LookupError(reason) from exception
                if exception.code == 400:
                    raise ValueError(reason) from exception
                raise OSError(reason) from exception
        except (HTTPException, OSError) as exception:
            raise OSError(f"Service {self.address} HTTP transport failed: {exception}") from exception
