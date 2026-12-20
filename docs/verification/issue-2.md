# Проверка issue #2

Дата: 2026-12-20. Источник во всех live-сценариях — настоящий Semantic Scholar.
API-ключ в среде отсутствовал. Подмены источника, файлов, SQLite или сокетов нет.

## Результаты

| Команда | Результат |
| --- | --- |
| `uv run --locked --group dev python quard/check.py` | Exit 0, `PASSED: 0 diagnostics` |
| `uv run --locked --group dev python -m unittest discover -s tests -t . -v` | Exit 0: 2 локальных теста прошли, 3 live-теста явно skipped |
| `SUPLAPER_LIVE=1 uv run --locked --group dev python -m unittest discover -s tests -t . -v` | Последний полный прогон: exit 1, 3 теста прошли, 2 ошибки из-за Semantic Scholar HTTP 429 |
| `SUPLAPER_LIVE=1 uv run --locked --group dev python -m unittest tests.suplaper.website.test_application.TestApplication.test_live_cycle_publishes_empty_analysis -v` | Последний отдельный прогон: exit 1, Semantic Scholar HTTP 429 |
| `SUPLAPER_LIVE=1 uv run --locked --group dev python -m unittest tests.suplaper.website.test_application.TestApplication.test_live_success_is_final_after_restart -v` | Отдельный прогон при реализации: exit 0, 1 тест прошёл; тогда использовался запрос `"Attention Is All You Need"` |
| `git diff --check` | Exit 0 |

Во время реализации были успешные live-прогоны публикации и порядка новых строк,
а также отдельный успешный прогон повторной обработки после перезапуска с запрещающим
новую запись анализа SQLite-триггером. Общий live-набор целиком зелёным не был:
прогоны с HTTP 429 остаются неуспешными. В приложении это HTTP 502 с исходной причиной;
в тестах — исключение с телом ответа, не skip и не успешный результат.

Обычный `/paper/search` вернул HTTP 429. Доступность настоящего `/paper/search/bulk`
подтверждена как прямым HTTP 200, так и успешным циклом через HTTP приложения.
Повторные обращения к bulk также периодически возвращали HTTP 429, включая прогоны
с паузой 5 секунд перед запросом. Для устойчивого повторного live-приёма остаётся
внешний блокер: квота/доступность API; приложение поддерживает `SEMANTIC_SCHOLAR_API_KEY`.

Quard и его политика не изменены. В Pyright добавлена ранее отсутствовавшая область
`tests` с тестовым профилем, который требует установленная политика Quard;
производственная строгая проверка сохранена.

## Успешный HTTP-цикл без PDF

Выполнена команда ниже. Она запускает настоящий процесс приложения с отдельными TOML,
SQLite и TCP-портом во временном каталоге, делает `POST /cycle` с переходом на `GET /`,
затем дополнительно проверяет сохранённые данные. Каталог удаляется после проверки.

```bash
uv run --locked --group dev python -c 'from contextlib import closing; import json; from pathlib import Path; import sqlite3; from tempfile import TemporaryDirectory; from tests.suplaper.website.http_utils import site, cycle
with TemporaryDirectory(prefix="suplaper-issue-2-", dir="/tmp/opencode") as directory:
    with site(Path(directory), "\"Attention Is All You Need for KV Cache in Diffusion LLMs\"") as address:
        content = cycle(address)
        with closing(sqlite3.connect(Path(directory) / "overview.sqlite3")) as database:
            row = database.execute("SELECT p.paper_id, p.metadata, p.abstract, a.result FROM papers p JOIN analyses a USING(paper_id)").fetchone()
            metadata = json.loads(row[1])
            result = json.loads(row[3])
            print(json.dumps({"paperId": row[0], "title": metadata["title"], "pdf": (metadata.get("openAccessPdf") or {}).get("url"), "abstract_characters": len(row[2]), "abstract_preserved": row[2] == metadata["abstract"], "analysis_fields": len(result), "all_analysis_fields_empty": all(value == "" for value in result.values()), "html_columns": content.count("<th>"), "html_cells": content.count("<td>")}, ensure_ascii=False))'
```

Exit 0. Наблюдавшийся результат:

```json
{
  "paperId": "fa67ce14393ce96ece7d7732e90f579e23382b21",
  "title": "Attention Is All You Need for KV Cache in Diffusion LLMs",
  "pdf": "",
  "abstract_characters": 1847,
  "abstract_preserved": true,
  "analysis_fields": 11,
  "all_analysis_fields_empty": true,
  "html_columns": 18,
  "html_cells": 18
}
```

Это зафиксированное наблюдение живого индекса, а не постоянная фикстура источника.
Текущий ответ API может измениться или завершиться ошибкой.

## Соответствие acceptance criteria

- Конфигурация и автоматическая подготовка: `configuration/settings.py`, сборка
  `main/__main__.py`, `Storage.prepare()` до открытия HTTP-сокета.
- Настоящий поиск и обработка: `POST /cycle`, `catalog/scholar.py`, `workflow/master.py`.
- `paperId`, исходные метаданные и полная аннотация: отдельная таблица `papers`;
  успешный live-цикл выше подтвердил публикацию без PDF.
- Один полный текстовый вход: `Master` передаёт `Storage.paper(...).text()` целиком
  в один `Model.analysis(...)`; `Blank` возвращает все 11 пустых полей.
- Структурная проверка: `layout/review.py` требует точный набор полей и строки,
  разрешая пустые значения.
- Успех до публикации и окончательность: отдельные транзакции `Storage.complete()`
  и `Gui.publish()`, проверка `Storage.ready()` до обращения к ML.
- HTML: 18 заданных колонок, время UTC, пустой комментарий, сортировка новых строк сверху.
- Контракты пяти компонентов: `Catalog`, `Storage`, `Model`, `Workflow`, `Gui`;
  браузерный `GET /` обращается к GUI напрямую.
- Проверки используют реальные HTTP, процессы, файлы и SQLite с временными данными;
  внешний сбой явно остаётся ошибкой. Quard проходит без диагностик.
