from collections.abc import Mapping
from dataclasses import dataclass
from typing import override

from suplaper.layout import Layout
from suplaper.model import Model


# The placeholder ML service, with empty but structurally complete results.
@dataclass(frozen=True)
class Blank(Model):
    layout: Layout

    @override
    def analysis(self, text: str) -> Mapping[str, object]:
        if not text.strip():
            raise ValueError("Article has no available abstract to analyse")
        return {name: "" for name in list(self.layout.columns())[6:-1]}
