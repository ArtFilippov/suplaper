from typing import Protocol

from suplaper.storage.message import Message


# The decoding boundary for Storage JSON requests and responses.
class Messages(Protocol):
    def __call__(self, content: str) -> Message: ...
