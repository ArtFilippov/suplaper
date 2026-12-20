from typing import Protocol


# Publication and browser-facing HTML of the literature overview.
class Gui(Protocol):
    def publish(self, identity: str) -> None: ...

    def page(self) -> str: ...
