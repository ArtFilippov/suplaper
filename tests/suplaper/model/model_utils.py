import json

from langchain_core.language_models.fake_chat_models import FakeListChatModel

from suplaper.layout.review import Review
from suplaper.main.model import application
from suplaper.model.article import Article
from suplaper.website.website import Website


def result() -> dict[str, str]:
    return {
        "relevance": "9",
        "affiliations": "",
        "code": "https://example.org/code",
        "advantages": "Устойчивость к JPEG",
        "disadvantages": "Проверены только GAN",
        "datasets": "ProGAN",
        "results": "AP 99%",
        "resources": "",
        "input": "224×224",
        "summary": "Детектор синтетических изображений.",
        "motivation": "Обобщение на новые генераторы."
    }


def website(content: str) -> Website:
    return application(
        Article(
            FakeListChatModel(responses=[content]),
            Review(),
            "AI-generated image detection: GAN, diffusion, robustness and benchmarks."
        )
    )


def document() -> bytes:
    return (
        json.dumps({"text": "First page\nВторая страница: GAN detection"})
        .encode("utf-8")
    )
