import os
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path
import re
from contextlib import closing
import sqlite3
from urllib.parse import urlencode
from tempfile import TemporaryDirectory
from threading import Event, Timer
from unittest import TestCase
from uuid import uuid4

from .http_utils import cycle, failure, page, require, site
from .daily_utils import backlog, identities, persisted
from .initial_utils import dates, expectation, restriction
from .monolith_utils import extraction, files
from .preparation_utils import document, echo, processing, seed
from .review_utils import finality, form, invariants, status, submission, values
from .schedule_utils import completion, held, rewind, snapshot
from .distributed_utils import storage


# The overview observed through a real local HTTP connection.
class TestApplication(TestCase):
    def test_remote_storage_preserves_revision_and_deletion_after_restart(self) -> None:
        expected = values('Удалённое хранилище <>&"\n+%')
        with TemporaryDirectory() as directory, TemporaryDirectory() as application:
            path = Path(directory)
            with storage(path) as remote, site(
                Path(application),
                storage=remote
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "first", "2025", 2
                        ),
                        (
                            "second", "2025", 1
                        )
                    )
                )
                published = identities(
                    cycle(address)
                )
                submission(
                    address, "/save?paperId=first", expected
                )
                submission(
                    address, "/delete?paperId=second", {}
                )
            finality(path)
            with storage(path) as remote, site(
                Path(application),
                storage=remote
            ) as address:
                visible = identities(
                    cycle(address)
                )
                restored = form(
                    address, "first"
                )
            local = Path(application) / "overview.sqlite3"
            absent = not local.exists()
        self.assertEqual(
            (
                set(published),
                visible, restored, absent
            ),
            (
                {
                    "first", "second"
                },
                ["first"],
                expected, True
            ),
            "Remote Storage lost edits, resurrected a row, repeated analysis or created application SQLite"
        )

    def test_live_automatic_monolith_preserves_pdf_edits_and_deletion(self) -> None:
        require()
        queries = (os.environ.get(
            "SUPLAPER_MONOLITH_QUERY",
            '"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"'
        ),
        )
        expected = {name: name + ': Монолит <>&"\n+%' for name in values("")}
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, queries, automatic=True
            ) as address:
                initial = completion(path)
                published = identities(
                    page(address)
                )
                if len(published) < 2:
                    raise RuntimeError("Live automatic collection did not publish two articles")
                blank = all(form(address, identity) == values("") for identity in published)
                durable = persisted(
                    path, published
                )
                extracted = extraction(path)
                original = invariants(path)
                documents = files(path)
                _ = submission(
                    address,
                    "/save?" + urlencode({"paperId": published[-1]}),
                    expected
                )
            finality(path)
            with site(
                path, queries, automatic=True
            ) as address:
                _ = completion(path)
                edited = form(
                    address, published[-1]
                )
                _ = submission(
                    address,
                    "/delete?" + urlencode({"paperId": published[0]}),
                    {}
                )
            with site(
                path, queries, automatic=True
            ) as address:
                _ = completion(path)
                visible = identities(
                    cycle(address)
                )
                retained = invariants(path)
                restored = form(
                    address, published[-1]
                )
                final = snapshot(path)
                unchanged = files(path) == documents
            print(
                f"Live monolith: initial={initial}; PDF characters={extracted}; final={final}; visible={visible}; two automatic restarts", flush=True
            )
        self.assertTrue(
            blank and durable and bool(extracted) and edited == restored == expected and retained == original and visible == published[1:] and initial == final and unchanged,
            "The automatic real-source monolith lost full PDF text, blank analysis, edits, deletion, schedule or durable data across restarts"
        )

    def test_termination_finishes_current_portion_before_restart(self) -> None:
        started = Event()
        release = Event()
        with TemporaryDirectory() as directory, held(
            started, release, document(("Deployment shutdown text",))
        ) as url:
            path = Path(directory)
            with site(path):
                seed(
                    path, pdf=url, abstract=""
                )
                rewind(
                    path,
                    datetime.now(timezone.utc)
                    .isoformat()
                )
            with site(
                path, automatic=True
            ) as address:
                if not started.wait(10):
                    raise RuntimeError("Automatic processing did not reach the PDF socket")
                available = "<table>" in page(address)
                timer = Timer(
                    1, release.set
                )
                timer.start()
            timer.join(timeout=5)
            with site(path) as address:
                restored = identities(
                    page(address)
                )
        self.assertEqual(
            (available, restored),
            (
                True,
                ["article"]
            ),
            "SIGTERM interrupted the current daily portion or lost its publication after restart"
        )

    def test_incomplete_fresh_portion_does_not_enlarge_history(self) -> None:
        today = (
            datetime.now(timezone.utc)
            .date()
        )
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, n=2
            ) as address:
                backlog(
                    path,
                    (
                        (
                            "fresh",
                            today.isoformat(),
                            0
                        ),
                        (
                            "older-first", "2020", 3
                        ),
                        (
                            "older-second", "2021", 2
                        ),
                        (
                            "older-waiting", "2022", 1
                        )
                    )
                )
                published = identities(
                    cycle(address)
                )
        self.assertEqual(
            published, ["fresh", "older-first", "older-second"],
            "An incomplete fresh portion transferred its unused quota to historical articles"
        )

    def test_incomplete_history_does_not_enlarge_fresh_portion(self) -> None:
        today = (
            datetime.now(timezone.utc)
            .date()
        )
        days = {index: (today - timedelta(days=index)).isoformat() for index in range(3)}
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, n=2
            ) as address:
                backlog(
                    path,
                    [
                        ["fresh-first", days[0], 0],
                        ["fresh-second", days[1], 1],
                        ["fresh-waiting", days[2], 999],
                        ["older", "2020", 0]
                    ]
                )
                published = identities(
                    cycle(address)
                )
        self.assertEqual(
            published, ["fresh-first", "fresh-second", "older"],
            "An incomplete historical portion transferred its unused quota to fresh articles"
        )

    def test_two_portions_follow_independent_priorities(self) -> None:
        today = (
            datetime.now(timezone.utc)
            .date()
        )
        days = {index: (today - timedelta(days=index)).isoformat() for index in range(-1, 11)}
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(
                path, n=2
            ) as address:
                backlog(
                    path,
                    [
                        ["older-tie", days[9], 100],
                        ["fresh-boundary", days[7], 999],
                        ["older-cited", days[10], 999],
                        ["fresh-yesterday", days[1], 1],
                        ["older-recent", days[8], 100],
                        ["fresh-today", days[0], 0],
                        ["future", days[-1], 9999]
                    ]
                )
                published = identities(
                    cycle(address)
                )
        self.assertEqual(
            published, ["fresh-today", "fresh-yesterday", "older-cited", "older-recent"],
            "Daily processing did not limit both queues independently or publish in date/citation priority order"
        )

    def test_live_manual_revision_and_deletion_survive_process_restarts(self) -> None:
        require()
        expected = {name: name + ': Ручная правка <>&"\n+%' for name in values("")}
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with processing(
                path, echo(path), queries=(
                    '"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"',
                )
            ) as address:
                identities = re.findall(
                    r'data-paper-id="([^"]+)"',
                    cycle(address)
                )
                if len(identities) < 2:
                    raise RuntimeError("Live source did not publish two articles for manual editing and deletion")
                original = invariants(path)
                inputs = (path / "inputs.jsonl").read_text(encoding="utf-8")
                _ = submission(
                    address,
                    "/save?" + urlencode({"paperId": identities[-1]}),
                    expected
                )
                opened = form(
                    address, identities[-1]
                )
            finality(path)
            with site(
                path, ("(",), timeout=0.000001
            ) as address:
                restarted = form(
                    address, identities[-1]
                )
                _ = cycle(address)
                _ = submission(
                    address,
                    "/delete?" + urlencode({"paperId": identities[0]}),
                    {}
                )
            with site(
                path, ("(",), timeout=0.000001
            ) as address:
                repeated = cycle(address)
                visible = re.findall(
                    r'data-paper-id="([^"]+)"', repeated
                )
                retained = invariants(path)
                edited = form(
                    address, identities[-1]
                )
                _ = submission(
                    address,
                    "/save?" + urlencode({"paperId": identities[-1]}),
                    values("")
                )
                cleared = form(
                    address, identities[-1]
                )
            print(
                f"Live review: paperIds={identities}; published={len(original)}, visible after deletion={visible}; ML inputs={len(inputs.splitlines())}; two process restarts", flush=True
            )
            unchanged = (path / "inputs.jsonl").read_text(encoding="utf-8") == inputs
        self.assertTrue(
            opened == restarted == edited == expected and retained == original and visible == identities[1:] and cleared == values("") and unchanged, "Real-source rows lost manual fields, deletion, original analysis/publication or order after process restarts"
        )

    def test_editing_does_not_run_analysis_or_process_pending_articles(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with processing(
                path,
                echo(path)
            ) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                _ = cycle(address)
                original = (path / "inputs.jsonl").read_text(encoding="utf-8")
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.execute("INSERT INTO papers SELECT 'pending', replace(metadata, 'article', 'pending'), abstract FROM papers WHERE paper_id = 'article'")
                _ = submission(
                    address, "/save?paperId=article",
                    values("Manual text")
                )
                _ = submission(
                    address, "/delete?paperId=article", {}
                )
                inputs = (path / "inputs.jsonl").read_text(encoding="utf-8")
        self.assertEqual(
            inputs, original, "Manual editing or deletion invoked ML or processed pending articles"
        )

    def test_hidden_row_cannot_be_opened_or_restored_by_stale_form(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                _ = cycle(address)
                _ = submission(
                    address, "/delete?paperId=article", {}
                )
                opened = status(
                    address, "/edit?paperId=article", method="GET", body=b""
                )
                saved = status(
                    address, "/save?paperId=article", method="POST",
                    body=bytes(
                        urlencode(
                            values("Stale edit")
                        ),
                        "utf-8"
                    )
                )
                repeated = submission(
                    address, "/delete?paperId=article", {}
                )
        self.assertEqual(
            (opened, saved, 'data-paper-id="article"' in repeated), (404, 404, False),
            "A deleted row remained editable or a stale form/repeated deletion restored it"
        )

    def test_extra_manual_field_does_not_change_metadata(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                before = cycle(address)
                code = status(
                    address, "/save?paperId=article", method="POST",
                    body=urlencode(
                        {
                            **values("Invalid edit"),
                            "added": "2099-01-01"
                        }
                    ).encode()
                )
                after = page(address)
        self.assertEqual(
            (code, after), (400, before), "An extra manual field was accepted or partially changed the overview"
        )

    def test_missing_manual_field_does_not_partially_save(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                before = cycle(address)
                code = status(
                    address, "/save?paperId=article", method="POST",
                    body=urlencode({name: value for name, value in values("Invalid edit").items() if name != "comment"}).encode()
                )
                after = page(address)
        self.assertEqual(
            (code, after), (400, before), "A missing manual field was accepted or partially changed the overview"
        )

    def test_repeated_manual_field_does_not_partially_save(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                before = cycle(address)
                code = status(
                    address, "/save?paperId=article", method="POST",
                    body=bytes(
                        urlencode(
                            values("Invalid edit")
                        ) + "&summary=duplicate", "utf-8"
                    )
                )
                after = page(address)
        self.assertEqual(
            (code, after), (400, before), "Repeated manual fields were accepted or partially changed the overview"
        )

    def test_existing_database_gains_deletion_storage_without_losing_rows(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                before = cycle(address)
            with closing(
                sqlite3.connect(path / "overview.sqlite3")
            ) as database, database:
                _ = database.execute("DROP TABLE deletions")
            with site(path) as address:
                after = page(address)
                deleted = submission(
                    address, "/delete?paperId=article", {}
                )
        self.assertTrue(
            before == after and 'data-paper-id="article"' not in deleted,
            "Preparing an existing database lost its overview or failed to add persistent deletion"
        )

    def test_manual_fields_survive_reopening_and_process_restart(self) -> None:
        expected = {name: '\n' + name + ': Ручная правка <script>" & </textarea>\nвторая строка + %' for name in values("")}
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                _ = cycle(address)
                original = invariants(path)
                saved = submission(
                    address, "/save?paperId=article", expected
                )
                opened = form(
                    address, "article"
                )
            with site(
                path, ("(",), timeout=0.000001
            ) as address:
                restarted = form(
                    address, "article"
                )
                repeated = cycle(address)
                retained = invariants(path)
        self.assertEqual(
            (opened, restarted, repeated == saved, retained, "<script>" in saved),
            (expected, expected, True, original, False),
            "Manual fields were lost, interpreted as HTML, overwritten on restart, or changed original metadata/analysis/publication"
        )

    def test_all_manual_fields_can_be_cleared(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                _ = cycle(address)
                _ = submission(
                    address, "/save?paperId=article",
                    values("Manual text")
                )
                _ = submission(
                    address, "/save?paperId=article",
                    values("")
                )
                cleared = form(
                    address, "article"
                )
        self.assertEqual(
            cleared, values(""), "Empty manual values were rejected or previous values remained"
        )

    def test_deletion_survives_restart_without_losing_article_analysis_or_publication(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                _ = cycle(address)
                original = invariants(path)
                deleted = submission(
                    address, "/delete?paperId=article", {}
                )
            with site(
                path, ("(",), timeout=0.000001
            ) as address:
                repeated = cycle(address)
                retained = invariants(path)
        self.assertTrue(
            original and retained == original and deleted == repeated and 'data-paper-id="article"' not in repeated,
            "Deletion lost the article, successful analysis or publication, or repeated processing restored the hidden row"
        )

    def test_editing_old_row_does_not_change_publication_order(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                _ = cycle(address)
                with closing(
                    sqlite3.connect(path / "overview.sqlite3")
                ) as database, database:
                    _ = database.execute("INSERT INTO papers SELECT 'newer', replace(metadata, 'article', 'newer'), abstract FROM papers WHERE paper_id = 'article'")
                before = cycle(address)
                after = submission(
                    address, "/save?paperId=article",
                    values("Edited older row")
                )
        self.assertEqual(
            (
                re.findall(
                    r'data-paper-id="([^"]+)"', before
                ),
                re.findall(
                    r'data-paper-id="([^"]+)"', after
                )
            ),
            (
                [
                    "newer", "article"
                ],
                [
                    "newer", "article"
                ]
            ),
            "Editing moved the older row ahead of a more recently published overview row"
        )

    def test_edit_form_contains_all_analysis_fields_and_comment(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with site(path) as address:
                seed(
                    path, pdf="", abstract="Available abstract"
                )
                overview = cycle(address)
                content = page(address + "/edit?paperId=article")
        self.assertTrue(
            "Изменить" in overview and "Удалить" in overview and "Сохранить" in content and re.findall(r'<textarea name="([^"]+)"', content) == list(values("")),
            "The overview did not expose editing/deletion and a form for all eleven analysis fields and comment"
        )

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
                "Дата и время добавления в таблицу", "Название статьи", "Ссылка на скачивание PDF", "Название издания или конференции", "Год публикации", "Цитирования", "Релевантность", "Аффилиации авторов", "Ссылка на код, если есть", "Достоинства метода", "Недостатки метода", "Датасеты, на которых проверяли качество", "Метрики качества и результаты", "Быстродействие, VRAM, число параметров", "Размер входа, например изображения", "Summary: методы и алгоритмы, 1–3 абзаца", "Мотивация: назначение компонентов и claims авторов", "Комментарий", "Действия"
            ],
            "The overview does not contain the specified eighteen data columns and row actions in order"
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
            rows and all(re.fullmatch(r'<td>\d{4}-\d{2}-\d{2}T[^<]+</td><td>[^<]+</td>(?:<td>.*?</td>){4}(?:<td></td>){12}<td>.*</td>', row) for row in rows),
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
                        database.execute("SELECT count(*), count(DISTINCT json_extract(metadata, '$.paperId')), (SELECT count(*) FROM texts) FROM papers")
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
