from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from suplaper.model.fixed import Fixed
from suplaper.website.document import Document

from .http_utils import cycle, require, site
from .preparation_utils import document, echo, interruption, processing, rejection, response, seed, server


# Text preparation failures observed at the application's real HTTP boundary.
class TestWebsite(TestCase):
    def test_live_pdf_and_abstract_reach_overview(self) -> None:
        require()
        query = os.environ.get(
            "SUPLAPER_PDF_QUERY", '"Leveraging large language models for rare disease named entity recognition"'
        )
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with processing(
                path,
                echo(path),
                queries=(query + ' | "Attention Is All You Need for KV Cache in Diffusion LLMs"',)
            ) as address:
                content = cycle(address)
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    entries = (
                        database.execute("SELECT p.paper_id, p.abstract, t.content, r.content FROM papers p JOIN texts t USING (paper_id) JOIN rows r USING (paper_id)")
                        .fetchall()
                    )
                    failures = (
                        database.execute("SELECT count(*) FROM failures")
                        .fetchone()
                    )[0]
                inputs = [json.loads(line) for line in (path / "inputs.jsonl").read_text(encoding="utf-8").splitlines()]
                extracted = [identity for identity, abstract, text, _ in entries if text != abstract and len(text) > len(abstract) and (path / "overview.pdfs" / f"paper-{identity}.pdf").is_file()]
                fallback = [identity for identity, abstract, text, _ in entries if abstract and text == abstract]
                published = all(json.loads(row)["summary"] == text and identity in content for identity, _, text, row in entries)
                retained = sorted(inputs) == sorted(entry[2] for entry in entries)
                print(
                    f"Live text preparation: {len(entries)} published, PDF={extracted}, abstract={fallback}, failures={failures}; lengths={[len(entry[2]) for entry in entries]}", flush=True
                )
        self.assertTrue(
            extracted and fallback and failures == 0 and retained and published,
            "Real Semantic Scholar articles did not reach extraction and abstract fallback with one complete model input and published result each"
        )

    def test_pdf_reaches_one_model_input_without_truncation(self) -> None:
        texts = ("First page " + "complete text " * 4000, "Last page with unique ending")
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with server(
                Document(
                    document(texts)
                )
            ) as source, processing(
                path,
                echo(path)
            ) as address:
                seed(
                    path, pdf=source + "/pdf", abstract="Short abstract must not replace the PDF"
                )
                _ = cycle(address)
                timestamp = (path / "overview.pdfs" / "paper-article.pdf").stat().st_mtime_ns
                _ = cycle(address)
                untouched = timestamp == (path / "overview.pdfs" / "paper-article.pdf").stat().st_mtime_ns
                result = response(path)["summary"]
                inputs = [json.loads(line) for line in (path / "inputs.jsonl").read_text(encoding="utf-8").splitlines()]
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    stored = (
                        database.execute("SELECT content FROM texts")
                        .fetchone()
                    )[0]
                downloaded = (path / "overview.pdfs" / "paper-article.pdf").read_bytes()
        self.assertEqual(
            (
                result, inputs, stored, downloaded, untouched
            ),
            (
                "\n".join(texts),
                [
                    "\n".join(texts)
                ],
                "\n".join(texts),
                document(texts),
                True
            ),
            "The complete multi-page PDF was not downloaded, retained and supplied once in one model input"
        )

    def test_download_failure_uses_abstract(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with server(
                Document(b"unavailable")
            ) as source, processing(
                path,
                echo(path)
            ) as address:
                seed(
                    path, pdf=source + "/missing", abstract="Available abstract after HTTP 404"
                )
                content = cycle(address)
        self.assertIn(
            "Available abstract after HTTP 404", content, "Download failure did not publish the available abstract"
        )

    def test_malformed_pdf_uses_abstract(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with server(
                Document(b"not a PDF")
            ) as source, processing(
                path,
                echo(path)
            ) as address:
                seed(
                    path, pdf=source + "/pdf", abstract="Available abstract after extraction failure"
                )
                content = cycle(address)
        self.assertIn(
            "Available abstract after extraction failure", content, "Malformed PDF did not fall back to the available abstract"
        )

    def test_interrupted_download_uses_abstract(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with interruption() as source, processing(
                path,
                echo(path)
            ) as address:
                seed(
                    path, pdf=source, abstract="Available abstract after interrupted download"
                )
                content = cycle(address)
        self.assertIn(
            "Available abstract after interrupted download", content, "An interrupted PDF download did not fall back to the available abstract"
        )

    def test_interrupted_download_without_abstract_records_failure(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with interruption() as source, processing(
                path,
                echo(path)
            ) as address:
                seed(
                    path, pdf=source, abstract=""
                )
                _ = cycle(address)
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    counts = (
                        database.execute("SELECT (SELECT count(*) FROM papers), (SELECT count(*) FROM analyses), (SELECT count(*) FROM rows), (SELECT reason FROM failures)")
                        .fetchone()
                    )
        self.assertTrue(
            counts[:3] == (1, 0, 0) and "PDF download failed" in counts[3],
            "An interrupted download without an abstract did not retain metadata and a diagnostic failure without publication"
        )

    def test_empty_pdf_uses_abstract(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with server(
                Document(
                    document(("",))
                )
            ) as source, processing(
                path,
                echo(path)
            ) as address:
                seed(
                    path, pdf=source + "/pdf", abstract="Available abstract after empty PDF"
                )
                content = cycle(address)
        self.assertIn(
            "Available abstract after empty PDF", content, "An empty PDF did not fall back to the available abstract"
        )

    def test_missing_result_field_is_not_successful(self) -> None:
        with TemporaryDirectory() as directory:
            rejected = rejection(
                Path(directory),
                dict.fromkeys(
                    (
                        "relevance", "affiliations", "code", "advantages", "disadvantages", "datasets", "results", "resources", "input", "summary"
                    ),
                    ""
                )
            )
        self.assertTrue(
            rejected, "An incomplete model result was accepted or lost its diagnostic and input"
        )

    def test_empty_analysis_publishes_despite_another_article_failure(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.execute("INSERT INTO papers VALUES ('missing', '{\"paperId\":\"missing\",\"abstract\":null}', '')")
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                content = cycle(address)
                result = response(path)
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database:
                    counts = (
                        database.execute("SELECT (SELECT count(*) FROM failures), (SELECT count(*) FROM analyses)")
                        .fetchone()
                    )
        self.assertTrue(
            counts == (1, 1) and "article" in content and all(result[name] == "" for name in ("relevance", "affiliations", "code", "advantages", "disadvantages", "datasets", "results", "resources", "input", "summary", "motivation")),
            "An article failure blocked another article or eleven empty analysis fields were not published"
        )

    def test_extra_result_field_is_not_successful(self) -> None:
        with TemporaryDirectory() as directory:
            rejected = rejection(
                Path(directory),
                {
                    **dict.fromkeys(
                        (
                            "relevance", "affiliations", "code", "advantages", "disadvantages", "datasets", "results", "resources", "input", "summary", "motivation"
                        ),
                        ""
                    ),
                    "unexpected": ""
                }
            )
        self.assertTrue(
            rejected, "An extra model field was accepted or lost its diagnostic and input"
        )

    def test_nested_result_field_is_not_successful(self) -> None:
        with TemporaryDirectory() as directory:
            rejected = rejection(
                Path(directory),
                {
                    **dict.fromkeys(
                        (
                            "relevance", "affiliations", "code", "advantages", "disadvantages", "datasets", "results", "resources", "input", "summary", "motivation"
                        ),
                        ""
                    ),
                    "results": []
                }
            )
        self.assertTrue(
            rejected, "A non-string model field was accepted or lost its diagnostic and input"
        )

    def test_failed_attempt_can_succeed_without_recalculating_success(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with processing(
                path,
                Fixed({})
            ) as address:
                seed(
                    path, pdf="", abstract="Retry input"
                )
                _ = cycle(address)
            with processing(
                path,
                echo(path)
            ) as address:
                original = cycle(address)
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                _ = database.executescript("""
                    CREATE TRIGGER final_text BEFORE UPDATE ON texts
                    BEGIN SELECT RAISE(FAIL, 'Successful text was prepared again'); END;
                    CREATE TRIGGER final_analysis BEFORE INSERT ON analyses
                    BEGIN SELECT RAISE(FAIL, 'Successful analysis was repeated'); END;
                """)
            with processing(
                path,
                Fixed({})
            ) as address:
                content = cycle(address)
            inputs = (
                (path / "inputs.jsonl").read_text(encoding="utf-8")
                .splitlines()
            )
        self.assertTrue(
            "Retry input" in original and content == original and len(inputs) == 1,
            "A failed attempt did not recover or a successful result was prepared and analysed again"
        )

    def test_missing_text_records_failure_without_publication(self) -> None:
        with TemporaryDirectory() as directory:
            with site(
                Path(directory)
            ) as address:
                with closing(
                    sqlite3.connect(
                        Path(directory) / "overview.sqlite3"
                    )
                ) as database, database:
                    _ = database.execute("INSERT INTO collection VALUES (1, '2026-01-01')")
                    _ = database.execute(
                        "INSERT INTO papers VALUES (?, ?, ?)",
                        (
                            "missing",
                            json.dumps(
                                {
                                    "paperId": "missing",
                                    "title": "No available text",
                                    "abstract": None
                                }
                            ),
                            ""
                        )
                    )
                _ = cycle(address)
                with closing(
                    sqlite3.connect(
                        Path(directory) / "overview.sqlite3"
                    )
                ) as database:
                    counts = (
                        database.execute("SELECT (SELECT count(*) FROM papers), (SELECT count(*) FROM analyses), (SELECT count(*) FROM rows), (SELECT reason FROM failures)")
                        .fetchone()
                    )
        self.assertTrue(
            counts[:3] == (1, 0, 0) and "abstract" in counts[3] and "PDF" in counts[3],
            "Missing text did not retain metadata and a diagnostic failure without publishing"
        )
