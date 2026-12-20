from collections.abc import Mapping
from typing import Protocol

from suplaper.storage.message import Message


# An HTTP query produces a JSON object at the Storage boundary.
class Query(Protocol):
    def __call__(self, identity: str, message: Message) -> Mapping[str, object]: ...
