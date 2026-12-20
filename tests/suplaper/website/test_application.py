import os
from html import unescape
from pathlib import Path
import re
from contextlib import closing
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

from .http_utils import cycle, failure, page, require, site
from .initial_utils import dates, expectation, restriction


# The overview observed through a real local HTTP connection.
class TestApplication(TestCase):
    def test_completed_collection_survives_restart_without_source(self) -> None:
        with TemporaryDirectory() as directory:
            with site(
                Path(directory)
            ):
                with closing(
                    sqlite3.connect(
                        Path(directory) / "overview.sqlite3"
                    )
                ) as database, database:
                    _ = database.execute("INSERT INTO collection VALUES (1, '2026-01-02T03:04:05+00:00')")
            with site(
                Path(directory), ("(",), timeout=0.000001
            ) as address:
                content = cycle(address)
        self.assertNotIn(
            "<td>", content,
            "Restart repeated an already completed empty selection"
        )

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
                (
                    os.environ.get(
                        "SUPLAPER_QUERY", '"Attention Is All You Need for KV Cache in Diffusion LLMs"'
                    ),
                )
            ) as address:
                content = cycle(address)
        rows = re.findall(
            r'<tr data-paper-id="[0-9a-f]{40}">(.*?)</tr>', content
        )
        self.assertTrue(
            rows and all(re.fullmatch(r'<td>\d{4}-\d{2}-\d{2}T[^<]+</td><td>[^<]+</td>(?:<td>.*?</td>){4}(?:<td></td>){12}', row) for row in rows),
            "Live articles were not published with timestamps and eleven empty analysis fields plus comment"
        )

    def test_live_new_publication_precedes_old_row(self) -> None:
        require()
        with TemporaryDirectory() as directory:
            with site(
                Path(directory), ('"diffusion language models"',)
            ) as address:
                timestamps = re.findall(
                    r'data-paper-id="[^"]+"><td>([^<]+)</td>',
                    cycle(address)
                )
        self.assertTrue(
            len(timestamps) > 1 and timestamps == sorted(timestamps, reverse=True),
            "Newly published rows do not precede older rows in the overview"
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

    def test_live_restart_does_not_repeat_initial_search(self) -> None:
        require()
        with TemporaryDirectory() as directory:
            with site(
                Path(directory)
            ) as address:
                original = cycle(address)
            with site(
                Path(directory),
                ('"Deep Residual Learning for Image Recognition"',), timeout=0.000001
            ) as address:
                content = cycle(address)
        self.assertEqual(
            content, original,
            "Restart repeated initial collection after its configuration changed"
        )

    def test_live_global_freshest_selection_precedes_persistence(self) -> None:
        require()
        queries = ('"Attention Is All You Need for KV Cache in Diffusion LLMs"', '"diffusion language models"')
        with TemporaryDirectory() as directory:
            expectation(
                Path(directory), queries
            )
            with site(
                Path(directory), queries
            ) as address:
                restriction(
                    Path(directory)
                )
                _ = cycle(address)
                selected = dates(
                    Path(directory), "papers"
                )
                expected = dates(
                    Path(directory), "expected"
                )
            print(
                f"Global selection: {len(selected)} stored, {len(expected)} expected", flush=True
            )
        self.assertEqual(
            selected, expected,
            "Persisted articles do not match the global freshest union or its saving limit"
        )

    def test_live_union_contains_no_duplicates(self) -> None:
        require()
        query = os.environ.get(
            "SUPLAPER_QUERY", '"Attention Is All You Need for KV Cache in Diffusion LLMs"'
        )
        with TemporaryDirectory() as directory:
            with site(
                Path(directory), (query, query)
            ) as address:
                identities = re.findall(
                    r'data-paper-id="([^"]+)"',
                    cycle(address)
                )
                with closing(
                    sqlite3.connect(
                        Path(directory) / "overview.sqlite3"
                    )
                ) as database:
                    counts = (
                        database.execute("SELECT count(*), count(DISTINCT json_extract(metadata, '$.paperId')), count(*) FILTER (WHERE abstract != '') FROM papers")
                        .fetchone()
                    )
        self.assertTrue(
            0 < counts[0] <= 200 and counts[0] == counts[1] and counts[2] == len(identities) == len(set(identities)),
            "Overlapping live queries did not produce one stored article and overview row per paperId"
        )

    def test_live_source_failure_does_not_complete_collection(self) -> None:
        require()
        with TemporaryDirectory() as directory:
            with site(
                Path(directory), ('"diffusion language models"',), timeout=0.000001
            ) as address:
                content = failure(address)
                with closing(
                    sqlite3.connect(
                        Path(directory) / "overview.sqlite3"
                    )
                ) as database:
                    counts = (
                        database.execute("SELECT (SELECT count(*) FROM papers), (SELECT count(*) FROM collection)")
                        .fetchone()
                    )
        self.assertTrue(
            "Сбой обработки:" in content and counts == (0, 0),
            "A failed real source request persisted articles or marked collection complete"
        )

    def test_live_empty_search_completes_without_refill(self) -> None:
        require()
        with TemporaryDirectory() as directory:
            with site(
                Path(directory), (f'"suplaper-{uuid4().hex}"',)
            ) as address:
                _ = cycle(address)
            with site(
                Path(directory), ("(",), timeout=0.000001
            ) as address:
                content = cycle(address)
                with closing(
                    sqlite3.connect(
                        Path(directory) / "overview.sqlite3"
                    )
                ) as database:
                    counts = (
                        database.execute("SELECT (SELECT count(*) FROM papers), (SELECT count(*) FROM collection)")
                        .fetchone()
                    )
        self.assertTrue(
            counts == (0, 1) and "<td>" not in content,
            "An empty successful search was not durably completed without refill"
        )

    def test_live_collection_failure_rolls_back_selection(self) -> None:
        require()
        with TemporaryDirectory() as directory:
            with site(
                Path(directory)
            ) as address:
                with closing(
                    sqlite3.connect(
                        Path(directory) / "overview.sqlite3"
                    )
                ) as database, database:
                    _ = database.executescript("""
                        CREATE TRIGGER reject_completion BEFORE INSERT ON collection
                        BEGIN SELECT RAISE(ABORT, 'Completion rejected by verification'); END;
                    """)
                content = failure(address)
                with closing(
                    sqlite3.connect(
                        Path(directory) / "overview.sqlite3"
                    )
                ) as database:
                    counts = (
                        database.execute("SELECT (SELECT count(*) FROM papers), (SELECT count(*) FROM collection)")
                        .fetchone()
                    )
        self.assertTrue(
            "Completion rejected by verification" in content and counts == (0, 0),
            f"Rejected completion did not roll back the selection after a successful real search: {content}; counts={counts}"
        )
