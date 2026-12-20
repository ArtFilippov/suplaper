from typing import Protocol

from suplaper.storage.message import Message


# An HTTP command commits a Storage operation before responding.
class Command(Protocol):
    def __call__(self, identity: str, message: Message) -> None: ...
