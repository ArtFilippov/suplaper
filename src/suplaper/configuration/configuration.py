from collections.abc import Sequence
from pathlib import Path
from typing import Protocol


# The minimal local deployment and scholarly query settings.
class Configuration(Protocol):
    def queries(self) -> Sequence[str]: ...

    def database(self) -> Path: ...

    def host(self) -> str: ...

    def port(self) -> int: ...
