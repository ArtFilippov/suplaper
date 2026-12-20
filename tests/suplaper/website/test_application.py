import os
from html import unescape
from pathlib import Path
import re
from contextlib import closing
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from .http_utils import cycle, page, require, site


# The overview observed through a real local HTTP connection.
class TestApplication(TestCase):
    def test_startup_creates_empty_overview(self) -> None:
        with TemporaryDirectory() as directory:
            with site(
                Path(directory)
            ) as address:
                content = page(address)
        self.assertEqual(
            [unescape(value) for value in re.findall(r"<th>(.*?)</th>", content)],
            [
                "Дата и время добавления в таблицу", "Название статьи", "Ссылка на скачивание PDF", "Название издания или конференции", "Год публикации", "Цитирования", "Релевантность", "Аффилиации авторов", "Ссылка на код, если есть", "Достоинства метода", "Недостатки метода", "Датасеты, на которых проверяли качество", "Метрики качества и результаты", "Быстродействие, VRAM, число параметров", "Размер входа, например изображения", "Summary: методы и алгоритмы, 1–3 абзаца", "Мотивация: назначение компонентов и claims авторов", "Комментарий"
            ],
            "The overview does not contain the specified eighteen columns in order"
        )

    def test_startup_creates_database_without_browser_actions(self) -> None:
        with TemporaryDirectory() as directory:
            with site(
                Path(directory)
            ):
                present = (
                    Path(directory)
                    .joinpath("overview.sqlite3")
                    .is_file()
                )
        self.assertTrue(
            present, "Startup did not create its SQLite file"
        )

    def test_live_cycle_publishes_empty_analysis(self) -> None:
        require()
        with TemporaryDirectory() as directory:
            with site(
                Path(directory),
                os.environ.get(
                    "SUPLAPER_QUERY", '"Attention Is All You Need for KV Cache in Diffusion LLMs"'
                )
            ) as address:
                content = cycle(address)
        self.assertTrue(
            content.count("<td>") == 18 and re.search(r'data-paper-id="[0-9a-f]{40}"><td>\d{4}-\d{2}-\d{2}T[^<]+</td><td>[^<]+</td>', content) and re.search(r'(?:<td></td>){12}</tr></tbody>', content), "The live article was not published with a timestamp and eleven empty analysis fields plus comment"
        )

    def test_live_success_is_final_after_restart(self) -> None:
        require()
        with TemporaryDirectory() as directory:
            with site(
                Path(directory)
            ) as address:
                original = cycle(address)
            with closing(
                sqlite3.connect(
                    Path(directory) / "overview.sqlite3"
                )
            ) as database, database:
                _ = database.executescript("""
                    CREATE TRIGGER final_analysis BEFORE INSERT ON analyses
                    BEGIN SELECT RAISE(FAIL, 'A successful analysis was recalculated'); END;
                """)
            with site(
                Path(directory)
            ) as address:
                content = cycle(address)
        self.assertEqual(
            content, original, "Repeated processing changed or recalculated the published row"
        )

    def test_live_new_publication_precedes_old_row(self) -> None:
        require()
        with TemporaryDirectory() as directory:
            with site(
                Path(directory)
            ) as address:
                original = re.findall(
                    r'data-paper-id="([^"]+)"',
                    cycle(address)
                )
            with site(
                Path(directory),
                '"Deep Residual Learning for Image Recognition"'
            ) as address:
                identities = re.findall(
                    r'data-paper-id="([^"]+)"',
                    cycle(address)
                )
        self.assertEqual(
            (
                len(identities),
                identities[1:]
            ),
            (
                2, original
            ),
            "A new publication did not appear before the old row"
        )
