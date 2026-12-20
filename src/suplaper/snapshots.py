from typing import Protocol

from suplaper.paper import Paper


# A metadata representation reconstructed at a transport boundary.
class Snapshots(Protocol):
    def __call__(self, content: str) -> Paper: ...
