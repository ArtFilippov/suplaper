from collections.abc import Mapping
from dataclasses import dataclass
import json
from sqlite3 import Connection
from typing import override

from suplaper.layout import Layout
from suplaper.storage.overview import Overview


# A SQLite edition of published rows, independent of original analyses.
@dataclass(frozen=True)
class Edition(Overview):
    database: Connection
    layout: Layout

    @override
    def row(self, identity: str) -> Mapping[str, str]:
        with self.database as database:
            row = database.execute(
                "SELECT content FROM rows WHERE paper_id = ? AND paper_id NOT IN (SELECT paper_id FROM deletions)",
                (identity,)
            ).fetchone()
        if row is None:
            raise LookupError(f"Overview row {identity} is not visible")
        return json.loads(row[0])

    @override
    def revise(self, identity: str, values: Mapping[str, str]) -> None:
        if "comment" not in values:
            raise ValueError("An overview revision must contain a comment")
        content = {
            **self.layout.analysis({name: value for name, value in values.items() if name != "comment"}),
            "comment": values["comment"]
        }
        with self.database as database:
            _ = database.execute(
                "UPDATE rows SET content = json_patch(content, ?) WHERE paper_id = ? AND paper_id NOT IN (SELECT paper_id FROM deletions)",
                (
                    json.dumps(
                        content, ensure_ascii=False
                    ),
                    identity
                )
            )
            if database.execute("SELECT changes()").fetchone()[0] != 1:
                raise LookupError(f"Overview row {identity} is not visible")

    @override
    def remove(self, identity: str) -> None:
        with self.database as database:
            _ = database.execute(
                "INSERT INTO deletions SELECT paper_id FROM rows WHERE paper_id = ? ON CONFLICT DO NOTHING",
                (identity,)
            )
