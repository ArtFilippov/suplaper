from collections.abc import Mapping
from typing import Protocol


# Visible overview rows whose manual changes leave successful analyses final.
class Overview(Protocol):
    def row(self, identity: str) -> Mapping[str, str]: ...

    def revise(self, identity: str, values: Mapping[str, str]) -> None: ...

    def remove(self, identity: str) -> None: ...
