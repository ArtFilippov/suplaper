import argparse
from collections.abc import Mapping
import os

from brail.main.main import codex

from suplaper.layout.review import Review
from suplaper.model import Model
from suplaper.model.blank import Blank
from suplaper.model.article import Article
from suplaper.storage.message import Message
from suplaper.storage.payload import Payload
from suplaper.website import Website
from suplaper.website.hosting_utils import serve
from suplaper.website.query import Query
from suplaper.website.rest import Rest


def queries(model: Model) -> Mapping[str, Query]:
    def analysis(identity: str, message: Message) -> Mapping[str, object]:
        return {"result": dict(Review().analysis(model.analysis(message.text("text"))))}

    def health(identity: str, message: Message) -> Mapping[str, object]:
        return {"status": "ready"}

    return {
        "POST /analysis": analysis,
        "GET /health": health
    }


def application(model: Model) -> Website:
    return Rest(
        queries(model),
        {}, lambda content: Payload(content)
    )


def model(domain: str) -> Model:
    return Article(
        codex(
            "gpt-6-luna", effort="low",
            timeout=float(
                os.environ.get(
                    "SUPLAPER_MODEL_TIMEOUT", "240"
                )
            )
        ),
        Review(),
        domain
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="ML REST / structured article analysis via brail")
    _ = parser.add_argument(
        "--host", default="127.0.0.1"
    )
    _ = parser.add_argument(
        "--port", type=int, default=8003
    )
    _ = parser.add_argument(
        "--blank", action="store_true", help="Use the explicit offline ML stub"
    )
    description = os.environ.get("SUPLAPER_DOMAIN", "").strip() or (
        "AI-generated image detection: обнаружение изображений, созданных GAN и diffusion-моделями; "
        "соответствующие датасеты, бенчмарки и устойчивость детекторов. "
        "Детекция видео, аудио и AI-текста не входит в область."
    )
    _ = parser.add_argument(
        "--domain", default=description
    )
    arguments = parser.parse_args()
    origin = Blank(Review()) if arguments.blank else model(arguments.domain)
    serve(
        application(origin),
        arguments.host, arguments.port
    )


if __name__ == "__main__":
    main()
