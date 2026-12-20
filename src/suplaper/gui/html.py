from dataclasses import dataclass
from html import escape
from typing import override
from urllib.parse import urlsplit

from suplaper.gui import Gui
from suplaper.layout import Layout
from suplaper.storage import Storage


# Server-rendered HTML backed directly by the durable overview.
@dataclass(frozen=True)
class Html(Gui):
    storage: Storage
    layout: Layout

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
            rows.append(f'<tr data-paper-id="{escape(row["paperId"], quote=True)}">{"".join(cells)}</tr>')
        return (
            '<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            '<title>Обзор статей</title></head><body><h1>Обзор статей</h1>'
            '<form method="post" action="/cycle"><button type="submit">Собрать и обработать подборку</button></form>'
            f'<table><thead><tr>{headings}</tr></thead><tbody>{"".join(rows)}</tbody></table>'
            '</body></html>'
        )
