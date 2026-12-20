# Issue #4: детерминированная подготовка текста

Проверено 2026-12-20 поверх `7fc2999`. Прочитаны #4 и родительская #1 вместе
с comments (у обеих пусто), AGENTS.md, CODING_STANDARDS.md, доменные инструкции,
GLOSSARY.md и инструкции трекера. ADR-каталога нет. Issues не изменялись.
Работа и проверка выполнены одним агентом без делегации.

## Покрытие критериев

| Критерий #4 | Реализация и проверка |
| --- | --- |
| PDF по ссылке Semantic Scholar без LLM | `Text` → `Pdf`: urllib, временный файл, сохранение PDF, pypdf; live PDF из метаданных PLOS |
| Сохранение всего текста, один вход/один ML-вызов | SQLite `texts` до ML; HTTP-регрессия с двумя страницами и 56 000+ символов; один полный вход в журнале `Echo`, все поля в одном ответе; live 94 695 символов |
| Fallback на аннотацию | Live: отсутствующая PDF-ссылка; HTTP-регрессии: 404, повреждённый PDF, PDF без текста |
| Нет текста → диагностируемая неудача | Метаданные остаются; запись `failures(paper_id, occurred, reason)`; нет `analyses`/`rows`; ошибка не блокирует другую статью |
| Строгая структурная схема, пустые поля допустимы | Существующая `Review.analysis`: ровно 11 строковых полей; отдельные HTTP-проверки отсутствующего поля, лишнего поля и вложенного массива |
| Ошибочная структура не публикуется; пустая публикуется | Сохранён текст и ошибка, нет успешного результата/строки; обычный `Blank` публикует 11 пустых полей, включая live-процесс |
| Новые попытки без пересчёта успеха | Неудачная попытка → успех → следующий запуск; SQLite-триггеры запрещают повторную запись текста/анализа; полный PDF не скачивается повторно (mtime неизменен), журнал содержит один ML-вход |
| Настоящий источник, HTTP, файлы, SQLite, сокеты | Live: настоящий Semantic Scholar → PDF/аннотация → `Echo` → обзор; дополнительно обычная CLI-сборка с `Blank`; изолированные временные каталоги и базы |
| Правила проекта / Quard | Обязательная команда: exit 0, 0 diagnostics; настройки и код проверяющих инструментов не менялись |

Качество/полнота/достоверность ML-содержимого не проверяются. Проверяется структура
и отсутствие усечения доступного извлечённого текста.

## Локальные проверки (без внешнего источника)

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

Exit 0: `Ran 23 tests in 75.461s`, `OK (skipped=10)` — 13 выполнены, 10 live-сценариев
явно пропущены. Это не результат live-проверок.

HTTP-регрессии подготовки текста используют уже сохранённые статьи и контролируемый
HTTP-ресурс PDF. Сборщик не заменяется; первоначальный сбор этих изолированных баз
уже отмечен завершённым. Это проверки обработки сохранённых данных, а не свидетельство
работоспособности внешнего API. Файлы, SQLite и TCP-сокеты настоящие.

После уточнения проверки единственного отсутствующего поля:

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_website.TestWebsite.test_missing_result_field_is_not_successful -v
```

Exit 0: `Ran 1 test in 5.525s`, `OK`.

После уточнения контекста ошибки отсутствующего текста:

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_website.TestWebsite.test_missing_text_records_failure_without_publication -v
```

Exit 0: `Ran 1 test in 5.305s`, `OK`.

## Live отдельно

### Полный текст и fallback с наблюдаемым ML-контрактом

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_website.TestWebsite.test_live_pdf_and_abstract_reach_overview -v
```

Exit 0: `Ran 1 test in 68.892s`, `OK`.

Один bulk-search-запрос объединяет две точные фразы. Приложение выполняет сбор
по HTTP, сохраняет реальные метаданные, готовит текст и публикует результат `Echo`:

- `00490bf4b6773493772569ce0c8a549534fa6fb5` —
  *Leveraging large language models for rare disease named entity recognition*.
  URL из `openAccessPdf.url`:
  `https://journals.plos.org/digitalhealth/article/file?id=10.1371/journal.pdig.0001242&type=printable`.
  PDF: 2 169 905 байт, 25 страниц, 94 695 символов с межстраничными разделителями.
- `fa67ce14393ce96ece7d7732e90f579e23382b21` —
  *Attention Is All You Need for KV Cache in Diffusion LLMs*.
  PDF URL пустой; использована аннотация 1 847 символов.
- Две опубликованные строки, ноль ошибок попыток. Полный текст в `texts`, входном
  журнале ML и `summary` результата совпал для каждой статьи; входов ровно два.

`pypdf` сообщил о необязательном fontTools для некоторых CFF-шрифтов PDF; извлечение
завершилось. Качество декодирования отдельных символов не входит в критерии задачи.

### Обычный процесс приложения с пустой ML-заглушкой

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  SUPLAPER_QUERY='"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"' \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_live_cycle_publishes_empty_analysis -v
```

Итоговый повтор: exit 0, `Ran 1 test in 68.002s`, `OK`.
Настоящий subprocess CLI, отдельная конфигурация/SQLite, HTTP `POST /cycle` → `303`
→ `GET /` → `200`; в строках одиннадцать пустых ML-полей и пустой комментарий.

### Неуспешные live-попытки

- Первый запуск live-проверки подготовки с кандидатом DRAGIN: exit 1,
  Semantic Scholar HTTP 429 → HTTP приложения 502 (`65.660s`).
- Повтор с DRAGIN: exit 1 (`66.215s`), источник ответил, опубликованы две аннотации,
  но извлечённого PDF не было. Это **не** успешная проверка извлечения.
- Кандидат заменён на статью PLOS с доступным PDF, найденную в настоящей выдаче
  Semantic Scholar. PDF-ссылка не подставлялась вручную в данные приложения.
- Первый запуск обычного CLI live-сценария: exit 1 (`65.985s`), HTTP 429 → 502;
  последующий явный запуск с паузой 60 секунд прошёл, как указано выше.
- При поиске доступного PDF были также два exploratory-запроса, завершившиеся 429.
  Они не засчитывались как проверки. Скрытых повторов и превращения ошибок в skips нет.

## Обязательный статический gate

```bash
uv run --locked --group dev python quard/check.py
```

Exit 0: `PASSED: 0 diagnostics`. Quard, линтеры, ограничения и исключения не ослаблялись.
`git diff --check` также прошёл.

## Изменения интерфейсов и хранения

- Новый `Text.content(paper: Paper) -> str`: весь доступный текст либо `ValueError`/
  `OSError`; `Abstract` добавляет fallback к `Pdf`.
- `Master` требует keyword-only зависимость `text: Text`.
- `Storage.retain(identity: str, text: str) -> None` сохраняет подготовленный вход;
  `Storage.fail(identity: str, reason: str) -> None` добавляет диагностируемую неудачу.
- Две добавочные таблицы `texts` и `failures` создаются через `CREATE TABLE IF NOT EXISTS`;
  существующие статьи и успешные результаты остаются совместимыми.
- PDF лежат рядом с SQLite: `overview.pdfs/paper-<paperId>.pdf`.
- `Model.analysis(text)`, результат из 11 строк, `Catalog`, HTTP-маршруты и GUI-контракт
  не изменились. `Blank` остаётся штатной ML-реализацией; `Echo`/`Fixed` и `Document` —
  заменяемые поведенческие fakes рядом с соответствующими контрактами.
- Зафиксирован pypdf 6.21.4 в uv.lock.

## Блокеры и замечания

Нерешённых блокеров #4 после итоговых прогонов нет. Внешняя квота Semantic Scholar
нестабильна даже с паузами; любой будущий 429 остаётся ошибкой проверки. Live-приёмка
#3 для выдачи >200 здесь не повторялась и её статус не изменялся.

Существующий запах для отдельной будущей задачи: набор ML-полей определяется срезом
порядка колонок UI в `Review`. Здесь сохранена существующая схема и добавлены проверки
её строгой структуры; независимую от UI схему можно обсудить отдельно.
