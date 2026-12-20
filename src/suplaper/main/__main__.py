import argparse
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import timezone
from pathlib import Path
import os
import sqlite3
from typing import override
from urllib.request import build_opener
from wsgiref.simple_server import make_server

from suplaper.catalog.endpoint import Endpoint
from suplaper.catalog.scholar import Scholar
from suplaper.clock.system import System
from suplaper.configuration.settings import Settings
from suplaper.documents import Documents
from suplaper.gui.html import Html
from suplaper.layout import Layout
from suplaper.layout.review import Review
from suplaper.model.blank import Blank
from suplaper.paper import Paper
from suplaper.paper.snapshot import Snapshot
from suplaper.storage.sqlite import Sqlite
from suplaper.storage.daily import Daily
from suplaper.storage.edition import Edition
from suplaper.text.abstract import Abstract
from suplaper.text.pdf import Pdf
from suplaper.website.application import Application
from suplaper.website.urlencoded import Urlencoded
from suplaper.workflow.initial import Initial
from suplaper.workflow.master import Master


# The wire encoding of JSON article snapshots at the composition boundary.
@dataclass(frozen=True)
class Json(Documents):
    encoding: str

    @override
    def paper(self, content: bytes) -> Paper:
        return Snapshot(
            str(
                content, self.encoding
            )
        )


def layout() -> Layout:
    return Review(
        {
            "added": "Дата и время добавления в таблицу",
            "title": "Название статьи",
            "pdf": "Ссылка на скачивание PDF",
            "venue": "Название издания или конференции",
            "year": "Год публикации",
            "citations": "Цитирования",
            "relevance": "Релевантность",
            "affiliations": "Аффилиации авторов",
            "code": "Ссылка на код, если есть",
            "advantages": "Достоинства метода",
            "disadvantages": "Недостатки метода",
            "datasets": "Датасеты, на которых проверяли качество",
            "results": "Метрики качества и результаты",
            "resources": "Быстродействие, VRAM, число параметров",
            "input": "Размер входа, например изображения",
            "summary": "Summary: методы и алгоритмы, 1–3 абзаца",
            "motivation": "Мотивация: назначение компонентов и claims авторов",
            "comment": "Комментарий"
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Локальный обзор статей Semantic Scholar")
    _ = parser.add_argument(
        "configuration", type=Path
    )
    path: Path = parser.parse_args().configuration
    settings = Settings(
        path.read_text(encoding="utf-8"),
        path.resolve().parent
    )
    serve(
        settings.database(),
        settings.queries(),
        settings.host(),
        settings.port(),
        n=settings.n()
    )


def serve(path: Path, queries: Sequence[str], host: str, port: int, *, n: int) -> None:
    path.parent.mkdir(
        parents=True, exist_ok=True
    )
    schema = layout()
    documents = Json("utf-8")
    database = sqlite3.connect(path)
    with closing(database):
        _ = database.execute("PRAGMA foreign_keys = ON")
        storage = Sqlite(
            database, documents, schema,
            System(timezone.utc)
        )
        storage.prepare()
        gui = Html(
            storage, schema,
            Edition(
                database, schema
            )
        )
        workflow = Master(
            Initial(
                Scholar(
                    Endpoint(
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
                        )
                    ),
                    documents
                ),
                storage, queries,
                System(timezone.utc)
            ),
            storage,
            Blank(schema),
            gui,
            n=n,
            queue=Daily(
                database, documents, System(timezone.utc)
            ),
            text=Abstract(
                Pdf(
                    build_opener(),
                    path.with_suffix(".pdfs"), timeout=40.0
                )
            )
        )
        with make_server(
            host,
            port,
            Application(
                workflow, gui, Urlencoded("utf-8")
            )
        ) as server:
            print(
                f"http://{host}:{server.server_port}", flush=True
            )
            server.serve_forever()


if __name__ == "__main__":
    main()
