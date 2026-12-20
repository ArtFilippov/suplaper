from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from typing import override
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import OpenerDirector, Request

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from suplaper.paper import Paper
from suplaper.text import Text


# A downloaded PDF and its deterministic, page-ordered text, without an ML dependency.
@dataclass(frozen=True)
class Pdf(Text):
    connection: OpenerDirector
    directory: Path
    timeout: float

    @override
    def content(self, paper: Paper) -> str:
        url = paper.cells()["pdf"]
        if not url:
            raise ValueError("PDF URL is absent")
        self.directory.mkdir(
            parents=True, exist_ok=True
        )
        path = self.directory / f"paper-{quote(paper.identity(), safe='')}.pdf"
        try:
            response = self.connection.open(
                Request(
                    url, headers={"User-Agent": "suplaper/0.1"}
                ),
                timeout=self.timeout
            )
            with response, TemporaryDirectory(dir=self.directory) as directory:
                staging = Path(directory) / "download.pdf"
                with staging.open("wb") as stream:
                    copyfileobj(
                        response, stream
                    )
                _ = staging.replace(path)
        except HTTPError as exception:
            with exception:
                raise ValueError(f"PDF download HTTP {exception.code}: {url}") from exception
        except HTTPException as exception:
            raise ValueError(f"PDF download failed: {url}: {exception}") from exception
        try:
            with path.open("rb") as stream:
                text = "\n".join(page.extract_text() for page in PdfReader(stream).pages)
        except (PyPdfError, NotImplementedError) as exception:
            raise ValueError(f"PDF extraction failed: {exception}") from exception
        if not text.strip():
            raise ValueError("PDF contains no extractable text")
        return text
