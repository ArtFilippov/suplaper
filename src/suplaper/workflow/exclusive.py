from dataclasses import dataclass
from threading import Lock
from typing import override

from suplaper.workflow import Workflow


# Only one coordinated cycle may run; a busy HTTP command fails immediately.
@dataclass(frozen=True)
class Exclusive(Workflow):
    origin: Workflow
    lock: Lock

    @override
    def run(self) -> None:
        if not self.lock.acquire(blocking=False):
            raise ValueError("Background work is already running; retry later")
        try:
            self.origin.run()
        finally:
            self.lock.release()
