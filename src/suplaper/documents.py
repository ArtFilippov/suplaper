from typing import Protocol

from suplaper.paper import Paper


# Source documents decoded into immutable article snapshots.
class Documents(Protocol):
    def paper(self, content: bytes) -> Paper: ...
