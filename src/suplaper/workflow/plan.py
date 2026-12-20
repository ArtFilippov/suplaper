from typing import Protocol

from suplaper.workflow import Workflow


# Work assembled for one pinned scheduled slot.
class Plan(Protocol):
    def __call__(self, slot: str) -> Workflow: ...
