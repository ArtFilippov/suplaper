from dataclasses import dataclass
from datetime import datetime
from typing import override

from suplaper.schedule.journal import Journal
from suplaper.schedule.occurrence import Occurrence
from suplaper.workflow import Workflow
from suplaper.workflow.plan import Plan


# Missed daily slots coalesce; the same pinned slot builds and records the work.
@dataclass(frozen=True)
class Scheduled(Workflow):
    origin: Plan
    occurrence: Occurrence
    journal: Journal
    name: str

    @override
    def run(self) -> None:
        slot = self.occurrence.latest()
        boundary = datetime.fromisoformat(slot)
        if all(datetime.fromisoformat(instant) < boundary for instant in self.journal.history(self.name)):
            (
                self.origin(slot)
                .run()
            )
            self.journal.record(
                self.name, slot
            )
