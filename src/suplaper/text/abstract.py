from dataclasses import dataclass
from typing import override

from suplaper.paper import Paper
from suplaper.text import Text


# An article's abstract is the explicit fallback when its PDF cannot supply text.
@dataclass(frozen=True)
class Abstract(Text):
    pdf: Text

    @override
    def content(self, paper: Paper) -> str:
        try:
            return self.pdf.content(paper)
        except (OSError, ValueError) as exception:
            text = paper.text()
            if not text.strip():
                raise ValueError(f"Article {paper.identity()} has no available abstract; PDF preparation failed: {exception}") from exception
            return text
