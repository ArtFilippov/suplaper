from typing import Protocol

from suplaper.paper import Paper


# Article discovery in the configured scholarly source.
class Catalog(Protocol):
    def paper(self, query: str) -> Paper: ...
