# Issue #4: независимая приёмка

Дата: 2026-12-20. Исходный commit: `343f7dbbb72da9f4ea98b0b6f29a1bcb400169f3`.
Рабочее дерево перед проверкой чистое. Прочитаны AGENTS.md, CODING_STANDARDS.md,
docs/agents/domain.md, GLOSSARY.md, docs/agents/issue-tracker.md, #4 и #1
вместе с comments (у обеих пусто). ADR отсутствуют. Проверено изменение
`343f7db^..343f7db`, его зависимости и штатная сборка приложения.

## Вердикт

| Срез | Реализация | Live-приёмка #4 |
| --- | --- | --- |
| Исходный `343f7db` | REJECT: обрыв HTTP-передачи PDF обходит fallback | ACCEPT: оба независимых live-сценария прошли |
| Код с исправлением из этой приёмки | ACCEPT | ACCEPT: полный HTTP-путь PDF + abstract повторно прошёл |

Ограничение повторной проверки: после исправления штатный CLI-сценарий с `Blank`
получил три внешних HTTP 429; его последний успешный прогон относится к исходному
commit. Эти три запуска не засчитаны как успешные. Положительный live-прогон
исправленного кода с наблюдаемой ML-заглушкой `Echo` подтверждён отдельно.

## Найденный и исправленный дефект

`src/suplaper/text/pdf.py`: `copyfileobj` при оборванном chunked-ответе выбрасывает
`http.client.IncompleteRead`, который не является `OSError`/`ValueError`/`PyPdfError`.
Исходный HTTP-путь отвечал 500 даже при наличии аннотации: ни fallback, ни запись
ошибки попытки не выполнялись. Это нарушение критерия перехода к аннотации при
ошибке скачивания и изоляции ошибки одной статьи.

Воспроизведение использовало настоящий TCP-сокет: ответ `200`,
`Transfer-Encoding: chunked`, объявленный chunk размером `10` hex, только пять
байтов `%PDF-`, затем закрытие соединения. Исправление переводит `HTTPException`
при открытии и чтении PDF в контекстный `ValueError` с сохранением причины.
Существующие `Abstract` и `Master` выполняют fallback или фиксируют неудачу.
Неполный временный файл удаляется, в итоговый PDF не переносится.

Добавлены две HTTP-регрессии с реальными сокетами:

- `test_interrupted_download_uses_abstract` — доступная аннотация публикуется;
- `test_interrupted_download_without_abstract_records_failure` — метаданные и
  причина остаются, успешного анализа и строки нет.

## Покрытие каждого критерия

| Критерий #4 | Независимая проверка |
| --- | --- |
| Детерминированный PDF из метаданных без LLM | Проверены `Scholar` → сохранённые метаданные → `Pdf`; urllib и pypdf, без ML при подготовке. Live-статья PLOS по настоящему `openAccessPdf.url` |
| Весь текст сохранён до одного ML-вызова | HTTP-тест двухстраничного PDF с 56 000+ символов сравнивает PDF, SQLite, единственный полный вход `Echo` и результат. Дополнительный ML-наблюдатель читает весь уже закоммиченный текст через отдельное SQLite-соединение непосредственно внутри `analysis` |
| Отсутствие ссылки / ошибка скачивания / ошибка разбора / пустой PDF → abstract | Отсутствующая ссылка подтверждена live и локально; HTTP 404, повреждённый PDF, PDF без текста — локальные HTTP-регрессии; обрыв chunked-передачи воспроизведён и исправлен |
| Нет текста → метаданные и диагностируемая неудача, без анализа/строки | Проверены отсутствие PDF и аннотации, а также обрыв PDF без аннотации; SQL проверяет `papers=1`, `analyses=0`, `rows=0`, содержательную причину в `failures`. Ошибка другой статьи не препятствует публикации |
| Структурная схема определена и проверяется | `Review.analysis` до INSERT требует ровно 11 заданных строковых полей; отсутствующее поле, лишнее поле и вложенный массив отклонены через HTTP |
| Ошибочная структура не успешна; пустые поля допустимы | Для трёх ошибок формы нет `analyses`/`rows`, есть сохранённый текст и неудача. Все 11 пустых полей `Blank` публикуются локально и в успешном независимом CLI live-прогоне |
| Повторная попытка без пересчёта успеха | Ошибка схемы → успех после перезапуска → повторный запуск с запрещающими SQLite-триггерами; один вход ML. Дополнительно повторный PDF-цикл сохраняет mtime файла и прежний результат |
| Реальный источник → HTTP → текст → ML-заглушка → обзор | Два независимых успешных live-сценария исходного commit; повторный успешный PDF + abstract на исправленном коде. Отдельные временные каталоги/SQLite, реальные PDF и TCP-сокеты, без подмены Semantic Scholar |
| Правила проекта и Quard | Ручной standards-review, обязательный Quard exit 0 / 0 diagnostics, `git diff --check` exit 0. Конфигурация проверок и их код не изменены |

Live-результат исходного и исправленного кода одинаков:

- PDF: `00490bf4b6773493772569ce0c8a549534fa6fb5`,
  *Leveraging large language models for rare disease named entity recognition*;
  `https://journals.plos.org/digitalhealth/article/file?id=10.1371/journal.pdig.0001242&type=printable`;
  94 695 символов извлечённого текста.
- Abstract: `fa67ce14393ce96ece7d7732e90f579e23382b21`,
  *Attention Is All You Need for KV Cache in Diffusion LLMs*;
  1 847 символов, PDF-ссылка отсутствует.
- Две строки, ноль неудач; SQLite-тексты, два полных входа ML и `summary` совпали.
  HTTP `POST /cycle` → 303 → `GET /` → 200.

`pypdf` сообщил об отсутствующем необязательном fontTools для CFF-шрифтов, но
извлечение завершилось. Качество декодирования символов не входит в критерии.

## Точные команды и результаты

Все команды выполнены из `/home/user/mediasrc/suplaper`.

### Исходный commit

```bash
git status --short && git diff && git log --oneline -10 && git rev-parse HEAD && git rev-parse 343f7dbbb72da9f4ea98b0b6f29a1bcb400169f3
gh issue view 4 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

Локальный набор: exit 0, `Ran 23 tests in 75.941s`, `OK (skipped=10)`;
13 выполненных проверок, 10 явных live-пропусков.

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 uv run --locked --group dev python -m unittest tests.suplaper.website.test_website.TestWebsite.test_live_pdf_and_abstract_reach_overview -v
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 SUPLAPER_QUERY='"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"' uv run --locked --group dev python -m unittest tests.suplaper.website.test_application.TestApplication.test_live_cycle_publishes_empty_analysis -v
```

Оба exit 0 / `OK`: соответственно 1 тест за 68.089s и 1 тест за 68.162s.
Это новые независимые прогоны, а не пересказ результатов автора.

### Дополнительные пробы

```bash
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue4_acceptance.py
```

Первый запуск: exit 1, 2 теста за 11.037s — проверка сохранения до ML прошла,
обрыв PDF дал HTTP 500 / `IncompleteRead`. После исправления: exit 0, 2 теста
за 11.027s. Финальная версия пробы проверяет сохранение полного двухстраничного
PDF до ML, обрыв HTTP и извлечение при восстановимом дефекте шрифта:
exit 0, `Ran 3 tests in 17.048s`, `OK`.

Исследовательская проба удалённого `/Subtype` у шрифта первоначально ошибочно
ожидала fallback; pypdf восстановил шрифт и извлёк текст. Подготовка первой версии
этого fixture также потребовала заменить `clone_from` на `append`. Это ошибки
пробы, не дефекты приложения; правильное ожидание — сохранить доступный PDF-текст.
Скрипт оставлен в `/tmp/opencode`; это дополнительное свидетельство текущей сессии,
а не часть постоянного набора тестов. Обрыв закреплён регрессиями в репозитории.

### После исправления

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
uv run --locked --group dev python quard/stairfmt.py --fix --project .
```

Тесты: exit 0, `Ran 25 tests in 88.907s`, `OK (skipped=10)`;
15 выполненных проверок. Stairfmt исправил четыре диагностированных нарушения
форматирования в двух изменённых тестовых файлах; после форматирования нарушений нет.

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 SUPLAPER_QUERY='"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"' uv run --locked --group dev python -m unittest tests.suplaper.website.test_website.TestWebsite.test_live_pdf_and_abstract_reach_overview tests.suplaper.website.test_application.TestApplication.test_live_cycle_publishes_empty_analysis -v
```

Общий exit 1, 2 теста за 134.503s: PDF + abstract **прошёл**, CLI **не прошёл**
из-за Semantic Scholar 429 → HTTP приложения 502. Общий запуск не считается зелёным.

Два явных повтора CLI, без скрытых повторов:

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 SUPLAPER_QUERY='"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"' uv run --locked --group dev python -m unittest tests.suplaper.website.test_application.TestApplication.test_live_cycle_publishes_empty_analysis -v
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=120 SUPLAPER_QUERY='"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"' uv run --locked --group dev python -m unittest tests.suplaper.website.test_application.TestApplication.test_live_cycle_publishes_empty_analysis -v
```

Оба exit 1 / Semantic Scholar 429, соответственно 65.958s и 126.003s.
429 — внешний блокер повторного CLI-прогона, не успешная проверка и не дефект #4.

```bash
uv run --locked --group dev python quard/check.py
git diff --check
```

Оба exit 0; Quard: `PASSED: 0 diagnostics`.

## Standards и оставшиеся замечания

Неразрешённых нарушений стандартов в изменении не найдено. Исправление локально
для HTTP-границы `Pdf`, исключение переведено с контекстом и исходной причиной,
ресурсы закрываются детерминированно. Новые тесты имеют одно завершающее утверждение
с отрицательным сообщением, файловая система/SQLite/сокеты не замоканы.

Существующий запах: ML-схема зависит от порядка UI-колонок (`[6:-1]` в `Review`,
`Blank`, `Echo`). Предложение для будущей отдельной задачи — независимый контракт
схемы; в эту приёмку рефакторинг не включён.

Продуктовых блокеров #4 после исправления не осталось. Внешний блокер повторного
CLI live-прогона — квота Semantic Scholar, описанная выше. Субагенты не запускались,
GitHub issues не изменялись, amend/push не выполнялись.
