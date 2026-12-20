import argparse
from collections.abc import Mapping
from datetime import date
import os
from pathlib import Path
from urllib.request import build_opener

from suplaper.catalog import Catalog
from suplaper.catalog.endpoint import Endpoint
from suplaper.catalog.article import Article
from suplaper.catalog.metadata import Metadata
from suplaper.catalog.scholar import Scholar
from suplaper.documents import Documents
from suplaper.encoding import Encoding
from suplaper.paper.snapshot import Snapshot
from suplaper.storage.message import Message
from suplaper.storage.payload import Payload
from suplaper.text import Text
from suplaper.text.abstract import Abstract
from suplaper.text.pdf import Pdf
from suplaper.website import Website
from suplaper.website.hosting_utils import serve
from suplaper.website.rest import Rest
from suplaper.website.query import Query


def results(catalog: Catalog, query: str, start: str, end: str) -> Mapping[str, object]:
    return {"papers": [paper.metadata() for paper in catalog.papers(query, date.fromisoformat(start), date.fromisoformat(end))]}


def queries(catalog: Catalog, text: Text, documents: Documents, metadata: Metadata) -> Mapping[str, Query]:
    def search(identity: str, message: Message) -> Mapping[str, object]:
        return results(
            catalog,
            message.text("query"),
            message.text("start"),
            message.text("end")
        )

    def content(identity: str, message: Message) -> Mapping[str, object]:
        return {"text": text.content(documents.paper(message.text("metadata").encode("utf-8")))}

    def paper(identity: str, message: Message) -> Mapping[str, object]:
        if not identity:
            raise ValueError("Source metadata requires a paperId")
        article = metadata(identity)
        _ = article.identity()
        return {"metadata": article.metadata()}

    def health(identity: str, message: Message) -> Mapping[str, object]:
        return {"status": "ready"}

    return {
        "POST /search": search,
        "POST /text": content,
        "GET /papers": paper,
        "GET /health": health
    }


def application(catalog: Catalog, text: Text, documents: Documents, metadata: Metadata) -> Website:
    return Rest(
        queries(
            catalog, text, documents, metadata
        ),
        {}, lambda content: Payload(content)
    )


def endpoint() -> Endpoint:
    return Endpoint(
        build_opener(),
        os.environ.get(
            "SEMANTIC_SCHOLAR_API_KEY", ""
        ),
        timeout=float(
            os.environ.get(
                "SEMANTIC_SCHOLAR_TIMEOUT", "40"
            )
        ),
        pause=float(
            os.environ.get(
                "SEMANTIC_SCHOLAR_PAUSE", "1"
            )
        ),
    )


def metadata(documents: Documents) -> Metadata:
    return Article(
        build_opener(),
        os.environ.get(
            "SEMANTIC_SCHOLAR_API_KEY", ""
        ),
        timeout=float(
            os.environ.get(
                "SEMANTIC_SCHOLAR_TIMEOUT", "40"
            )
        ),
        pause=float(
            os.environ.get(
                "SEMANTIC_SCHOLAR_PAUSE", "1"
            )
        ),
        documents=documents
    )


def website(path: Path) -> Website:
    documents = Encoding(
        lambda content: Snapshot(content), "utf-8"
    )
    return application(
        Scholar(
            endpoint(),
            documents
        ),
        Abstract(
            Pdf(
                build_opener(),
                path, timeout=40.0
            )
        ),
        documents, metadata(documents)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Collector REST / Semantic Scholar and deterministic PDF text")
    _ = parser.add_argument(
        "directory", type=Path, help="Persistent PDF directory"
    )
    _ = parser.add_argument(
        "--host", default="127.0.0.1"
    )
    _ = parser.add_argument(
        "--port", type=int, default=8002
    )
    arguments = parser.parse_args()
    path: Path = arguments.directory
    serve(
        website(path),
        arguments.host, arguments.port
    )


if __name__ == "__main__":
    main()
