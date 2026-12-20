from collections.abc import Sequence
from contextlib import closing
from datetime import date, timedelta
import json
from pathlib import Path
import re
import sqlite3


def backlog(directory: Path, entries: Sequence[Sequence[str | int]]) -> None:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        _ = database.execute("INSERT INTO collection VALUES (1, '2026-01-01') ON CONFLICT DO NOTHING")
        for identity, publication, citations in entries:
            date = str(publication)
            _ = database.execute(
                "INSERT INTO papers VALUES (?, ?, ?)",
                (
                    identity,
                    json.dumps(
                        {
                            "paperId": identity,
                            "title": identity,
                            "year": int(date[:4]),
                            "publicationDate": date if len(date) > 4 else None,
                            "citationCount": citations,
                            "abstract": f"Available text for {identity}"
                        }
                    ),
                    f"Available text for {identity}"
                )
            )


def identities(content: str) -> list[str]:
    return re.findall(
        r'data-paper-id="([^"]+)"', content
    )[::-1]


def finals(directory: Path) -> None:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        _ = database.executescript("""
            CREATE TRIGGER final_text BEFORE UPDATE ON texts
            WHEN EXISTS (SELECT 1 FROM analyses WHERE paper_id = OLD.paper_id)
            BEGIN SELECT RAISE(ABORT, 'Successful text was prepared again'); END;
            CREATE TRIGGER final_analysis BEFORE INSERT ON analyses
            WHEN EXISTS (SELECT 1 FROM analyses WHERE paper_id = NEW.paper_id)
            BEGIN SELECT RAISE(ABORT, 'Successful analysis was repeated'); END;
        """)


def expectation(directory: Path, today: date, n: int, completed: Sequence[str]) -> list[str]:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        entries: list[dict[str, object]] = [json.loads(row[0]) for row in database.execute("SELECT metadata FROM papers")]
    dates = calendar(directory)
    boundary = today - timedelta(days=7)
    citations = {str(entry["paperId"]): int(str(entry.get("citationCount") or 0)) for entry in entries}
    fresh = sorted(
        (identity for identity in dates if identity not in completed and boundary <= dates[identity] <= today),
        key=lambda identity: (-dates[identity].toordinal(), identity)
    )[:n]
    older = sorted(
        (identity for identity in dates if identity not in completed and dates[identity] < boundary),
        key=lambda identity: (-citations[identity], -dates[identity].toordinal(), identity)
    )[:n]
    return fresh + older


def calendar(directory: Path) -> dict[str, date]:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        entries: list[dict[str, object]] = [json.loads(row[0]) for row in database.execute("SELECT metadata FROM papers")]
    return {
        str(entry["paperId"]): date.fromisoformat(str(entry.get("publicationDate") or f"{entry['year']}-01-01"))
        for entry in entries
    }


def persisted(directory: Path, expected: Sequence[str]) -> bool:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        entries = (
            database.execute("SELECT p.paper_id, t.content, a.result FROM papers p JOIN texts t USING (paper_id) JOIN analyses a USING (paper_id) JOIN rows r USING (paper_id) ORDER BY r.rowid")
            .fetchall()
        )
        counts = (
            database.execute("SELECT (SELECT count(*) FROM texts), (SELECT count(*) FROM analyses), (SELECT count(*) FROM rows), (SELECT count(*) FROM failures)")
            .fetchone()
        )
    return (
        [entry[0] for entry in entries] == list(expected)
        and counts == (
            len(expected),
            len(expected),
            len(expected),
            0
        )
        and all(entry[1] and len(json.loads(entry[2])) == 11 and set(json.loads(entry[2]).values()) == {""} for entry in entries)
    )
