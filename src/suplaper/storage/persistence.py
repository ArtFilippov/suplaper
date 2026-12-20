from typing import Protocol

from suplaper.storage import Storage
from suplaper.storage.collection import Collection
from suplaper.storage.overview import Overview
from suplaper.storage.queue import Queue
from suplaper.schedule.journal import Journal


# The storage contracts assembled over one durable resource or one remote service.
class Persistence(Protocol):
    def storage(self) -> Storage: ...

    def collection(self) -> Collection: ...

    def overview(self) -> Overview: ...

    def queue(self) -> Queue: ...

    def slot(self, slot: str) -> Queue: ...

    def journal(self) -> Journal: ...
