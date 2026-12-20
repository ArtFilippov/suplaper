from collections.abc import Mapping
from dataclasses import dataclass
import json
from pathlib import Path
from typing import override

from suplaper.layout import Layout
from suplaper.model import Model


# An observable model fake whose result preserves the full input for integration checks.
@dataclass(frozen=True)
class Echo(Model):
    journal: Path
    layout: Layout

    @override
    def analysis(self, text: str) -> Mapping[str, object]:
        with self.journal.open(
            "a", encoding="utf-8"
        ) as stream:
            _ = stream.write(
                json.dumps(text) + "\n"
            )
        return {
            **dict.fromkeys(
                list(
                    self.layout.columns()
                )[6:-1],
                ""
            ),
            "summary": text
        }
