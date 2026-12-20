from dataclasses import dataclass
from datetime import datetime
from typing import override

from suplaper.schedule.occurrence import Occurrence
from suplaper.storage.collection import Collection
from suplaper.workflow import Workflow


# Initial collection runs immediately; later searches catch up every overdue week.
@dataclass(frozen=True)
class Weekly(Workflow):
    initial: Workflow
    increment: Workflow
    storage: Collection
    occurrence: Occurrence

    @override
    def run(self) -> None:
        if not self.storage.collected():
            self.initial.run()
        elif datetime.fromisoformat(self.storage.boundary()) < datetime.fromisoformat(self.occurrence.latest()):
            self.increment.run()
