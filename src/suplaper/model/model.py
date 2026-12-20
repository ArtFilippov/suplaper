from collections.abc import Mapping
from typing import Protocol


# One complete text input and one structured analysis result.
class Model(Protocol):
    def analysis(self, text: str) -> Mapping[str, object]: ...
