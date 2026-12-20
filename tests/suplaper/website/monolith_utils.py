from contextlib import closing
from pathlib import Path
import sqlite3

from pypdf import PdfReader


def extraction(directory: Path, *, work: str = "") -> dict[str, int]:
    with closing(
        sqlite3.connect(directory / "overview.sqlite3")
    ) as database:
        entries = database.execute("""
            SELECT p.paper_id, t.content FROM papers p JOIN texts t USING (paper_id)
            JOIN analyses a USING (paper_id) JOIN rows r USING (paper_id)
            WHERE coalesce(json_extract(p.metadata, '$.openAccessPdf.url'), '') != ''
        """).fetchall()
    lengths: dict[str, int] = {}
    for identity, text in entries:
        path = (Path(work) if work else directory) / "overview.pdfs" / f"paper-{identity}.pdf"
        if path.exists():
            with path.open("rb") as stream:
                content = "\n".join(page.extract_text() for page in PdfReader(stream).pages)
            if content.strip() and content == text:
                lengths[identity] = len(content)
    return lengths


def files(directory: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in (directory / "overview.pdfs").glob("*.pdf")}
