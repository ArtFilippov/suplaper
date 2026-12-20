from dataclasses import dataclass
from typing import override

from suplaper.documents import Documents
from suplaper.paper import Paper
from suplaper.snapshots import Snapshots


# An article encoding independent of the concrete metadata representation.
@dataclass(frozen=True)
class Encoding(Documents):
    papers: Snapshots
    encoding: str

    @override
    def paper(self, content: bytes) -> Paper:
        return self.papers(
            str(
                content, self.encoding
            )
        )
