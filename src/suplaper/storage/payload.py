from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
from typing import override

from suplaper.storage.message import Message


type Value = dict[str, Value] | list[Value] | str | int | float | bool | None


# Storage payloads reject malformed JSON shapes before reaching domain operations.
@dataclass(frozen=True)
class Payload(Message):
    content: str

    @override
    def value(self, name: str) -> Value:
        document: Value = json.loads(self.content)
        if not isinstance(document, dict) or name not in document:
            raise ValueError(f"Storage JSON has no {name}")
        return document[name]

    @override
    def text(self, name: str) -> str:
        value = self.value(name)
        if not isinstance(
            value, str
        ):
            raise ValueError(f"Storage {name} is not text")
        return value

    @override
    def integer(self, name: str) -> int:
        value = self.value(name)
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"Storage {name} is not an integer")
        return value

    @override
    def flag(self, name: str) -> bool:
        value = self.value(name)
        if not isinstance(
            value, bool
        ):
            raise ValueError(f"Storage {name} is not a boolean")
        return value

    @override
    def strings(self, name: str) -> Sequence[str]:
        values = self.value(name)
        if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
            raise ValueError(f"Storage {name} is not a list of strings")
        return [value for value in values if isinstance(value, str)]

    @override
    def fields(self, name: str) -> Mapping[str, str]:
        value = self.value(name)
        if not isinstance(value, dict) or any(not isinstance(field, str) for field in value.values()):
            raise ValueError(f"Storage {name} contains a non-text object")
        return {name: field for name, field in value.items() if isinstance(field, str)}

    @override
    def rows(self, name: str) -> Sequence[Mapping[str, str]]:
        values = self.value(name)
        if not isinstance(
            values, list
        ):
            raise ValueError(f"Storage {name} is not a list of rows")
        rows: list[Mapping[str, str]] = []
        for value in values:
            if not isinstance(value, dict) or any(not isinstance(field, str) for field in value.values()):
                raise ValueError(f"Storage {name} contains a non-text row")
            rows.append({name: field for name, field in value.items() if isinstance(field, str)})
        return rows
