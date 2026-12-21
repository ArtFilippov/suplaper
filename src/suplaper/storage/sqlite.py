from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
from sqlite3 import Connection
from typing import override

from suplaper.clock import Clock
from suplaper.documents import Documents
from suplaper.layout import Layout
from suplaper.paper import Paper
from suplaper.storage import Storage


# A SQLite-backed overview whose analysis and publication have separate commits.
@dataclass(frozen=True)
class Sqlite(Storage):
    database: Connection
    documents: Documents
    layout: Layout
    clock: Clock

    @override
    def prepare(self) -> None:
        with self.database as database:
            _ = database.executescript("""
                CREATE TABLE IF NOT EXISTS papers (
                    paper_id TEXT PRIMARY KEY,
                    metadata TEXT NOT NULL,
                    abstract TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS analyses (
                    paper_id TEXT PRIMARY KEY REFERENCES papers(paper_id),
                    result TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rows (
                    paper_id TEXT PRIMARY KEY REFERENCES analyses(paper_id),
                    added TEXT NOT NULL,
                    content TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS deletions (
                    paper_id TEXT PRIMARY KEY REFERENCES rows(paper_id)
                );
                CREATE TABLE IF NOT EXISTS collection (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    completed TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS schedule (
                    name TEXT PRIMARY KEY,
                    completed TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS daily_slots (
                    slot TEXT PRIMARY KEY
                );
                CREATE TABLE IF NOT EXISTS daily_attempts (
                    slot TEXT NOT NULL REFERENCES daily_slots(slot),
                    paper_id TEXT NOT NULL REFERENCES papers(paper_id),
                    ordinal INTEGER NOT NULL,
                    failures INTEGER NOT NULL,
                    state TEXT NOT NULL CHECK (state IN ('selected', 'started', 'finished')),
                    PRIMARY KEY (slot, paper_id),
                    UNIQUE (slot, ordinal)
                );
                CREATE TABLE IF NOT EXISTS texts (
                    paper_id TEXT PRIMARY KEY REFERENCES papers(paper_id),
                    content TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS failures (
                    paper_id TEXT NOT NULL REFERENCES papers(paper_id),
                    occurred TEXT NOT NULL,
                    reason TEXT NOT NULL
                );
            """)

    @override
    def save(self, paper: Paper) -> None:
        with self.database as database:
            _ = database.execute(
                "INSERT INTO papers VALUES (?, ?, ?) ON CONFLICT(paper_id) DO NOTHING",
                (
                    paper.identity(),
                    paper.metadata(),
                    paper.text()
                )
            )

    @override
    def paper(self, identity: str) -> Paper:
        with self.database as database:
            row = (
                database.execute(
                    "SELECT metadata FROM papers WHERE paper_id = ?", (identity,)
                ).fetchone()
            )
        if row is None:
            raise ValueError(f"Article {identity} is not stored")
        return self.documents.paper(
            row[0].encode("utf-8")
        )

    @override
    def papers(self) -> Sequence[Paper]:
        with self.database as database:
            return [self.documents.paper(row[0].encode("utf-8")) for row in database.execute("SELECT metadata FROM papers ORDER BY rowid")]

    @override
    def ready(self, identity: str) -> bool:
        with self.database as database:
            return database.execute("SELECT 1 FROM analyses WHERE paper_id = ?", (identity,)).fetchone() is not None

    @override
    def complete(self, identity: str, result: Mapping[str, object]) -> None:
        content = json.dumps(
            self.layout.analysis(result),
            ensure_ascii=False
        )
        with self.database as database:
            _ = database.execute(
                "INSERT INTO analyses VALUES (?, ?) ON CONFLICT(paper_id) DO NOTHING",
                (identity, content),
            )

    @override
    def publish(self, identity: str) -> None:
        with self.database as database:
            row = database.execute(
                "SELECT p.metadata, a.result FROM papers p JOIN analyses a USING (paper_id) WHERE paper_id = ?",
                (identity,),
            ).fetchone()
            if row is None:
                raise ValueError(f"Article {identity} has no successful analysis to publish")
            added = self.clock.now()
            content = self.layout.row(
                self.documents.paper(
                    row[0].encode("utf-8")
                ),
                json.loads(row[1]),
                added=added, comment=""
            )
            _ = database.execute(
                "INSERT INTO rows VALUES (?, ?, ?) ON CONFLICT(paper_id) DO NOTHING",
                (
                    identity, added,
                    json.dumps(
                        content, ensure_ascii=False
                    )
                )
            )

    @override
    def rows(self) -> Sequence[Mapping[str, str]]:
        with self.database as database:
            return [json.loads(row[0]) for row in database.execute("SELECT content FROM rows WHERE paper_id NOT IN (SELECT paper_id FROM deletions) ORDER BY added DESC, rowid DESC")]

    @override
    def retain(self, identity: str, text: str) -> None:
        with self.database as database:
            _ = database.execute(
                "INSERT INTO texts VALUES (?, ?) ON CONFLICT(paper_id) DO UPDATE SET content = excluded.content",
                (identity, text)
            )

    @override
    def fail(self, identity: str, reason: str) -> None:
        with self.database as database:
            _ = database.execute(
                "INSERT INTO failures VALUES (?, ?, ?)",
                (
                    identity,
                    self.clock.now(),
                    reason
                )
            )

    @override
    def failures(self, identity: str) -> Sequence[Mapping[str, str]]:
        with self.database as database:
            return [
                {
                    "paperId": identity,
                    "occurred": occurred,
                    "reason": reason
                }
                for occurred, reason in database.execute(
                    "SELECT occurred, reason FROM failures WHERE paper_id = ? ORDER BY rowid", (identity,)
                )
            ]
