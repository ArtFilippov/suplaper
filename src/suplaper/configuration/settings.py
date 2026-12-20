from collections.abc import Sequence
from dataclasses import dataclass
from datetime import time
from pathlib import Path
import tomllib
from typing import override
from zoneinfo import ZoneInfo

from suplaper.configuration import Configuration


# A validated TOML configuration relative to its own directory.
@dataclass(frozen=True)
class Settings(Configuration):
    content: str
    directory: Path

    @override
    def queries(self) -> Sequence[str]:
        document = tomllib.loads(self.content)
        entries: list[object] = document.get(
            "queries", []
        )
        if not isinstance(document.get("queries"), list) or not entries:
            raise ValueError("Configuration queries must be a nonempty list")
        queries: list[str] = []
        for query in entries:
            if not isinstance(query, str) or not query.strip():
                raise ValueError("Configuration queries must contain nonempty strings")
            queries.append(query)
        return queries

    @override
    def database(self) -> Path:
        value: object = (
            tomllib.loads(self.content)
            .get("database")
        )
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Configuration database must be a nonempty path")
        return self.directory / value

    @override
    def host(self) -> str:
        value: object = (
            tomllib.loads(self.content)
            .get("host")
        )
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Configuration host must be a nonempty string")
        return value

    @override
    def weekday(self) -> int:
        value: object = (
            tomllib.loads(self.content)
            .get("weekly_day")
        )
        days = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
        if not isinstance(value, str) or value not in days:
            raise ValueError("Configuration weekly_day must be mon..sun")
        return days.index(value)

    @override
    def zone(self) -> ZoneInfo:
        value: object = (
            tomllib.loads(self.content)
            .get("timezone")
        )
        if not isinstance(value, str) or not value:
            raise ValueError("Configuration timezone must be an IANA zone")
        return ZoneInfo(value)

    @override
    def time(self, name: str) -> time:
        value: object = (
            tomllib.loads(self.content)
            .get(name)
        )
        if not isinstance(value, str) or len(value) != 5 or value[2] != ":":
            raise ValueError(f"Configuration {name} must be HH:MM")
        return time.fromisoformat(value)

    @override
    def port(self) -> int:
        value: object = (
            tomllib.loads(self.content)
            .get("port")
        )
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 65535:
            raise ValueError("Configuration port must be an integer from 0 to 65535")
        return value

    @override
    def n(self) -> int:
        value: object = (
            tomllib.loads(self.content)
            .get("n")
        )
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError("Configuration n must be a positive integer")
        return value
