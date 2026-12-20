from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import override

from suplaper.layout import Layout
from suplaper.paper import Paper


# The ordered, eighteen-column schema of the single literature overview.
@dataclass(frozen=True)
class Review(Layout):
    labels: Mapping[str, str] = field(default_factory=dict[str, str])

    @override
    def columns(self) -> Mapping[str, str]:
        return dict(self.labels) if self.labels else {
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

    @override
    def analysis(self, values: Mapping[str, object]) -> Mapping[str, str]:
        if set(values) != set(list(self.columns())[6:-1]):
            raise ValueError("Analysis does not contain exactly the eleven required fields")
        if any(not isinstance(value, str) for value in values.values()):
            raise ValueError("Analysis fields must be strings; empty strings are allowed")
        return {name: value for name, value in values.items() if isinstance(value, str)}

    @override
    def row(
        self, paper: Paper, result: Mapping[str, object], *, added: str, comment: str
    ) -> Mapping[str, str]:
        return {
            "paperId": paper.identity(),
            "added": added,
            **paper.cells(),
            **self.analysis(result),
            "comment": comment,
        }
