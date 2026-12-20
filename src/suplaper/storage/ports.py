from dataclasses import dataclass
from typing import override

from suplaper.schedule.journal import Journal
from suplaper.storage import Storage
from suplaper.storage.collection import Collection
from suplaper.storage.overview import Overview
from suplaper.storage.persistence import Persistence
from suplaper.storage.queue import Queue
from suplaper.storage.plan import Plan


# The storage capabilities belong to one persistence boundary.
@dataclass(frozen=True)
class Ports(Persistence):
    articles: Storage
    harvest: Collection
    edition: Overview
    pending: Plan
    agenda: Journal
    daily: Queue

    @override
    def storage(self) -> Storage:
        return self.articles

    @override
    def collection(self) -> Collection:
        return self.harvest

    @override
    def overview(self) -> Overview:
        return self.edition

    @override
    def queue(self) -> Queue:
        return self.daily

    @override
    def slot(self, slot: str) -> Queue:
        return self.pending(slot)

    @override
    def journal(self) -> Journal:
        return self.agenda
