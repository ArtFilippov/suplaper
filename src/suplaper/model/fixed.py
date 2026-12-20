from collections.abc import Mapping
from dataclasses import dataclass
from typing import override

from suplaper.model import Model


# A model fake with a chosen response, including intentionally malformed structures.
@dataclass(frozen=True)
class Fixed(Model):
    values: Mapping[str, object]

    @override
    def analysis(self, text: str) -> Mapping[str, object]:
        return self.values
