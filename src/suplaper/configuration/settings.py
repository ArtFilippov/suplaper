from dataclasses import dataclass
from pathlib import Path
import tomllib
from typing import override

from suplaper.configuration import Configuration


# A validated TOML configuration relative to its own directory.
@dataclass(frozen=True)
class Settings(Configuration):
    content: str
    directory: Path

    @override
    def query(self) -> str:
        value: object = (
            tomllib.loads(self.content)
            .get("query")
        )
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Configuration query must be a nonempty string")
        return value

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
    def port(self) -> int:
        value: object = (
            tomllib.loads(self.content)
            .get("port")
        )
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 65535:
            raise ValueError("Configuration port must be an integer from 0 to 65535")
        return value
