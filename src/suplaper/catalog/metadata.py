from typing import Protocol

from suplaper.paper import Paper


# An article's source metadata obtained by its Semantic Scholar identity.
class Metadata(Protocol):
    def __call__(self, identity: str) -> Paper: ...
