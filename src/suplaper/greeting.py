from typing import Protocol


# A greeting represented as text.
class Greeting(Protocol):
    def text(self) -> str: ...
