from dataclasses import dataclass
from datetime import datetime
from typing import override

from suplaper.schedule.journal import Journal
from suplaper.schedule.occurrence import Occurrence
from suplaper.workflow import Workflow


# Missed daily slots coalesce into one current portion, recorded only on success.
@dataclass(frozen=True)
class Scheduled(Workflow):
    origin: Workflow
    occurrence: Occurrence
    journal: Journal
    name: str

    @override
    def run(self) -> None:
        slot = self.occurrence.latest()
        boundary = datetime.fromisoformat(slot)
        if all(datetime.fromisoformat(instant) < boundary for instant in self.journal.history(self.name)):
            self.origin.run()
            self.journal.record(
                self.name, slot
            )
