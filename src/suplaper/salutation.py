from dataclasses import dataclass
from typing import override

from suplaper.greeting import Greeting


# An immutable greeting addressed to a person.
@dataclass(frozen=True)
class Salutation(Greeting):
    name: str

    @override
    def text(self) -> str:
        return f"Hello, {self.name}!"
