from typing import Protocol

from suplaper.paper import Paper


# The complete available article text for one analysis input.
class Text(Protocol):
    def content(self, paper: Paper) -> str: ...
