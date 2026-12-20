from collections.abc import Mapping
from contextlib import closing
from html import unescape
from http.client import HTTPConnection
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlencode, urlsplit

from .http_utils import page


def values(text: str) -> dict[str, str]:
    return dict.fromkeys(
        (
            "relevance", "affiliations", "code", "advantages", "disadvantages", "datasets", "results", "resources", "input", "summary", "motivation", "comment"
        ),
        text
    )


def submission(address: str, action: str, fields: Mapping[str, str]) -> str:
    with closing(
        HTTPConnection(
            urlsplit(address).netloc,
            timeout=60
        )
    ) as connection:
        connection.request(
            "POST", action, urlencode(fields).encode("utf-8"),
            {"Content-Type": "application/x-www-form-urlencoded"}
        )
        with connection.getresponse() as response:
            content = (
                response.read()
                .decode("utf-8")
            )
            if response.status != 303 or response.getheader("Location") != "/":
                raise RuntimeError(f"Submission did not redirect to the overview: {response.status} {content}")
    return page(address)


def form(address: str, identity: str) -> dict[str, str]:
    return {
        name: unescape(value) for name, value in re.findall(
            r'<textarea name="([^"]+)"[^>]*>\n(.*?)</textarea>',
            page(address + "/edit?" + urlencode({"paperId": identity})),
            flags=re.DOTALL
        )
    }


def invariants(directory: Path) -> list[object]:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        return (
            database.execute("SELECT p.paper_id, p.metadata, p.abstract, a.result, r.added, t.content FROM papers p JOIN analyses a USING (paper_id) JOIN rows r USING (paper_id) JOIN texts t USING (paper_id) ORDER BY p.paper_id")
            .fetchall()
        )


def finality(directory: Path) -> None:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database, database:
        _ = database.executescript("""
            CREATE TRIGGER final_text BEFORE UPDATE ON texts
            BEGIN SELECT RAISE(FAIL, 'Successful text was prepared again'); END;
            CREATE TRIGGER final_analysis BEFORE INSERT ON analyses
            BEGIN SELECT RAISE(FAIL, 'Successful analysis was repeated'); END;
        """)


def status(address: str, action: str, *, method: str, body: bytes) -> int:
    with closing(
        HTTPConnection(
            urlsplit(address).netloc,
            timeout=60
        )
    ) as connection:
        connection.request(
            method, action, body, {"Content-Type": "application/x-www-form-urlencoded"}
        )
        with connection.getresponse() as response:
            _ = response.read()
            return response.status
