import argparse
from collections.abc import Mapping
from io import BytesIO
import json
from pathlib import Path
from urllib.request import build_opener, urlopen

from pypdf import PdfReader

from suplaper.layout.review import Review
from suplaper.model.remote import Remote
from suplaper.storage.connection import Connection
from suplaper.storage.payload import Payload


def text(source: str) -> str:
    if source.startswith(
        (
            "https://", "http://"
        )
    ):
        with urlopen(
            source, timeout=40
        ) as response:
            content = response.read()
    elif Path(source).suffix.lower() == ".pdf":
        content = Path(source).read_bytes()
    else:
        return Path(source).read_text(encoding="utf-8")
    return pdf(content)


def pdf(content: bytes) -> str:
    with BytesIO(content) as stream:
        return pages(stream)


def pages(stream: BytesIO) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(stream).pages)


def analysis(address: str, content: str, *, timeout: float) -> Mapping[str, str]:
    return Review().analysis(
        Remote(
            Connection(
                address, build_opener(), lambda content: Payload(content), timeout=timeout
            )
        ).analysis(content)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="One real ML analysis without Storage or publication")
    _ = parser.add_argument(
        "source", help="UTF-8 text file, PDF file or HTTP(S) PDF URL"
    )
    _ = parser.add_argument(
        "--url", default="http://127.0.0.1:8003"
    )
    _ = parser.add_argument(
        "--timeout", type=float, default=300.0
    )
    arguments = parser.parse_args()
    display(
        arguments.url, arguments.source, timeout=arguments.timeout
    )


def display(address: str, source: str, *, timeout: float) -> None:
    print(
        json.dumps(
            {"result": analysis(address, text(source), timeout=timeout)}, ensure_ascii=False, indent=2
        )
    )


if __name__ == "__main__":
    main()
