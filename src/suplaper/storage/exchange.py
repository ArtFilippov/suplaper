from collections.abc import Mapping
from typing import Protocol

from suplaper.storage.message import Message


# An explicit HTTP request whose failures cannot become successful empty data.
class Exchange(Protocol):
    def response(self, method: str, path: str, content: Mapping[str, object]) -> Message: ...
