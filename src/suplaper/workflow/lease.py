from dataclasses import dataclass
from fcntl import flock, LOCK_EX, LOCK_NB
from pathlib import Path
from typing import override

from suplaper.workflow import Workflow


# A process-scoped daily workflow lease, released by the kernel on SIGKILL.
@dataclass(frozen=True)
class Lease(Workflow):
    origin: Workflow
    path: Path

    @override
    def run(self) -> None:
        with self.path.open("a+b") as stream:
            flock(
                stream, LOCK_EX | LOCK_NB
            )
            self.origin.run()
