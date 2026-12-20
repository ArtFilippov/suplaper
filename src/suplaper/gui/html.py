from collections.abc import Mapping
from dataclasses import dataclass
from html import escape
from typing import override
from urllib.parse import quote, urlsplit

from suplaper.gui import Gui
from suplaper.layout import Layout
from suplaper.storage import Storage
from suplaper.storage.overview import Overview


# Server-rendered HTML backed directly by the durable overview.
@dataclass(frozen=True)
class Html(Gui):
    storage: Storage
    layout: Layout
    overview: Overview

    @override
    def publish(self, identity: str) -> None:
        self.storage.publish(identity)

    @override
    def page(self) -> str:
        headings = "".join(f"<th>{escape(label)}</th>" for label in self.layout.columns().values())
        rows: list[str] = []
        for row in self.storage.rows():
            cells: list[str] = []
            for name in self.layout.columns():
                value = escape(
                    row[name], quote=True
                )
                if name == "pdf" and urlsplit(row[name]).scheme in {"https", "http"}:
                    value = f'<a href="{value}">PDF</a>'
                cells.append(f"<td>{value}</td>")
            identity = quote(
                row["paperId"], safe=""
            )
            cells.append(
                '<td><form method="get" action="/edit">'
                f'<input type="hidden" name="paperId" value="{escape(row["paperId"], quote=True)}">'
                '<button type="submit">Изменить</button></form>'
                f'<form method="post" action="/delete?paperId={identity}">'
                '<button type="submit">Удалить</button></form></td>'
            )
            rows.append(f'<tr data-paper-id="{escape(row["paperId"], quote=True)}">{"".join(cells)}</tr>')
        return (
            '<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            '<title>Обзор статей</title></head><body><h1>Обзор статей</h1>'
            '<form method="post" action="/cycle"><button type="submit">Собрать и обработать подборку</button></form>'
            f'<table><thead><tr>{headings}<th>Действия</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
            '</body></html>'
        )

    @override
    def form(self, identity: str) -> str:
        row = self.overview.row(identity)
        fields = "".join(f'<label>{escape(label)}<textarea name="{name}" rows="4">\n{escape(row[name])}</textarea></label>' for name, label in list(self.layout.columns().items())[6:])
        return (
            '<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            '<title>Изменить строку обзора</title></head><body>'
            f'<h1>{escape(row["title"])}</h1>'
            f'<form method="post" action="/save?paperId={quote(identity, safe="")}">'
            f'{fields}<button type="submit">Сохранить</button></form>'
            '<a href="/">Обзор</a></body></html>'
        )

    @override
    def revise(self, identity: str, values: Mapping[str, str]) -> None:
        self.overview.revise(
            identity, values
        )

    @override
    def remove(self, identity: str) -> None:
        self.overview.remove(identity)
