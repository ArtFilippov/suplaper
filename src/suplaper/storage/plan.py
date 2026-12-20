from typing import Protocol

from suplaper.storage.queue import Queue


# A durable queue bound to a particular scheduled slot.
class Plan(Protocol):
    def __call__(self, slot: str) -> Queue: ...
