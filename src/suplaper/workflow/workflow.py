from typing import Protocol


# An externally triggered collection, analysis, and publication cycle.
class Workflow(Protocol):
    def run(self) -> None: ...
