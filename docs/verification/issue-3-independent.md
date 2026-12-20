# Независимая перепроверка #3 на bced5f6

> Исторический отчёт. [Актуальный согласованный подход](issue-3-acceptance-criteria.md)
> снимает требование случайного live-overlap; прежние результаты ниже сохранены.

Дата: 2026-12-20, live-запуски 10:05–10:33 UTC.
Проверяемый HEAD: `bced5f638d7dd9b9c2ade225f63958ddfe329a05`.
Исходная рабочая копия чистая. Проверяется только #3; другие issues не принимаются.

## Вердикты

- **Код: ACCEPT.** Блокирующих дефектов #3 при свежем чтении кода не найдено.
  Локальный набор и обязательный Quard проходят. Исправления приложения не понадобились.
- **Полная live-приёмка: REJECT.** Независимо подтверждён глобальный отбор 200 до записи
  из 842 настоящих кандидатов по двум различным фразам, но их фактическое пересечение —
  **0**. Успешный сценарий с **разными пересекающимися** фразами не получен из-за HTTP 429.
  Проверка overlap остаётся обязательной и завершает этот запуск с exit 1.
- Успешный положительный sparse-сбор и restart подтверждены заново. Свежий empty-сбор
  заблокирован 429; его прежний успех не выдан за результат этой сессии.

## Источники и границы

Прочитаны `AGENTS.md`, `CODING_STANDARDS.md`, `docs/agents/domain.md`, `GLOSSARY.md`,
`docs/agents/issue-tracker.md`, README, `docs/verification/issue-3.md` и прежние независимые
артефакты `/tmp/opencode/issue3_acceptance.py`, `/tmp/opencode/issue3-acceptance.md`.
ADR отсутствуют. Через `gh` заново прочитаны #3 и parent #1 вместе с comments:

```bash
gh issue view 3 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
```

Обе команды exit 0. У #3 теперь один комментарий о прежнем code ACCEPT / live blocked429;
у #1 comments пусты. Ни один issue не изменён и не закрыт. Субагентов не было.

Прочитан исходный diff #3 `09b1f7e..7fc2999` и актуальные `Initial`, `Scholar`, `Endpoint`,
`Snapshot`, `Harvest`, `Settings`, `Master`, SQLite, HTTP и composition root.
Изменения контрактов после #3 учтены: сбор сохраняет `boundary` через `Harvest`,
`Master` получает обязательные `queue`, `n`, `text`, HTTP — `Urlencoded`.
Старый приёмочный скрипт без адаптации больше не запускает эту сборку.

## Независимый live-метод

Свежий скрипт: `/tmp/opencode/issue3_fresh.py`.
Каждый запуск имеет отдельный каталог `/tmp/opencode/issue3-fresh-*`, настоящую файловую
SQLite и свободный loopback TCP-порт. Ключ API в среде отсутствует.

Для большого сценария собраны актуальные production `Application`, `Master`, `Initial`,
`Scholar`, `Endpoint`, `Harvest`, `Sqlite`, `Daily`, `Abstract(Pdf(...))`, `Blank`, GUI
и разбор HTTP-форм. `Settings` читает настоящий TOML; `n=1` ограничивает обработку,
но не меняет первоначальный лимит сохранения. Настоящие WSGI HTTP-запросы запускают сбор.
Режим ручной, без фонового расписания. Это проверка #3, не повторная приёмка #6–9.

Наблюдающая обёртка `Observed.page()` ровно один раз вызывает настоящий `Endpoint.page()`
и возвращает **тот же объект ответа без изменения**. Перед возвратом она записывает
метаданные в аудит и `page-NN.json`. Ответы не воспроизводятся и не подставляются обратно
в приложение. Повторного контрольного скачивания для oracle нет.

Эталон не вызывает `Scholar`, `Snapshot.date()` или `Initial`. Из фактически наблюдённых
ответов в порядке появления он самостоятельно строит `paperId` union, календарное окно,
Jan 1 fallback, сортировку и срез:

```python
union = {}
for (metadata,) in entries:  # raw ORDER BY ordinal
    entry = json.loads(metadata)
    value = entry.get("publicationDate")
    published = date.fromisoformat(value) if value else date(int(entry["year"]), 1, 1)
    if start <= published <= end:
        union.setdefault(entry["paperId"], (published.isoformat(), metadata))
expected = sorted(
    ((identity, *value) for identity, value in union.items()),
    key=lambda row: row[1], reverse=True,
)[:200]
```

Эталон рассчитан **до возврата последней страницы** сборщику. На `papers` установлены
настоящие SQLite `BEFORE INSERT` triggers:

- `complete_source`: запрещает любую статью до завершения всех фраз/страниц и oracle;
- `saving_limit`: запрещает 201-ю сохранённую статью;
- `exact_selection`: запрещает paperId вне независимого глобального среза;
- `complete_selection`: запрещает completion до сохранения всего среза.

Таким образом, проверяется не только конечное количество после возможного удаления
лишних кандидатов. Успешный HTTP 303 в большом сценарии достигнут с этими ограничениями.
Два старых кандидата первой узкой фразы не попали в глобальные 200 и не сохранялись.

## Команды полных попыток

Все команды выполнены из `/home/user/mediasrc/suplaper`.
Для краткости здесь введены точные значения повторяющихся shell-аргументов:

```bash
q1='"diffusion language models"'
q2='"diffusion LLMs"'
q3='"masked diffusion"'
q4='"Attention Is All You Need for KV Cache in Diffusion LLMs"'
q5='"diffusion language models" | "diffusion LLMs" | "masked diffusion"'
q6='"Diffusion of Thought"'
q7='"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"'
q8='"Leveraging large language models for rare disease named entity recognition"'

PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=60 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py global /tmp/opencode/issue3-fresh-global-1
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py global /tmp/opencode/issue3-fresh-global-2
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py global /tmp/opencode/issue3-fresh-global-3 --queries "$q4" "$q5"
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py global /tmp/opencode/issue3-fresh-global-4 --queries "$q1" "$q6"
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py global /tmp/opencode/issue3-fresh-global-5 --queries "$q7" "$q8" "$q1"
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py global /tmp/opencode/issue3-fresh-global-6 --queries "$q7" "$q1"
```

Первые две команды используют default `--queries "$q1" "$q2" "$q3"`.
Пауза применяется **перед каждым запросом**, включая первый. Перезапуски полные,
на новых SQLite; частичные ответы не переиспользуются. Скрытых source retries нет.

| Попытка | UTC начала | Реальные ответы | HTTP приложения / результат |
| --- | --- | --- | --- |
| global-1 | 10:05:04 | q1 → 429 после 60.671 s | GET 200, POST 502; exit 1 |
| global-2 | 10:07:09 | q1 → 840 за 121.931 s; q2 → 429 за 120.407 s | POST 502; exit 1 |
| global-3 | 10:13:10 | q4 → 429 за 120.733 s | POST 502; exit 1 |
| global-4 | 10:15:30 | q1 → 840 за 121.957 s; q6 → 429 за 120.707 s | POST 502; exit 1 |
| global-5 | 10:19:57 | q7 → 2 за 120.742 s; q8 → 429 за 120.704 s | POST 502; exit 1 |
| global-6 | 10:24:36 | q7 → 2 за 120.758 s; q1 → 840 за 122.275 s | POST 303, GET 200; repeat/restart 303; **exit 1: overlap = 0** |

В каждой из пяти попыток с source error `papers/collection/analyses/rows/texts/failures`
остались `0/0/0/0/0/0`. Ошибки не преобразованы в skip или пустой успешный результат.
Шестой сценарий сохранил результаты подприёмок, но его общая проверка overlap не снята:
`Real data did not exercise overlapping distinct phrases; global live acceptance remains incomplete`.
Перенос этого заключительного assertion после остальных проверок позволил собрать
дополнительные свидетельства, сохранив итоговый REJECT.

## Настоящий dataset global-6

| Метрика | Фактическое значение |
| --- | --- |
| Фразы конфигурации | q7, затем q1 |
| Окно обеих фраз | `2023-12-20:2026-12-20` |
| Страницы | 2, по одной на фразу; обе terminal, без continuation token |
| Raw occurrences / unique paperId / eligible union | 842 / 842 / 842 |
| Пересечение / повторные occurrences | **0 / 0** |
| Текущие даты кандидатов | `2024-01-01` … `2026-12-17` |
| Сохранено | **200** уникальных paperId |
| Python oracle vs SQLite papers | Точные paperId, порядок и исходные метаданные совпали |
| Даты выбранных | `2026-12-17` … **`2026-10-01`** |
| Без точной даты | 6 кандидатов; 0 в freshest200 |
| Без PDF URL среди сохранённых | **186 / 200** |
| Узкие кандидаты первой фразы вне среза | 2 / 2 |
| Durable completion | `2026-12-20T10:24:36.879922+00:00` |
| После первого HTTP-цикла | papers=200, collection=1, analyses=2, rows=2, texts=2, failures=0 |
| После повторного цикла и CLI-restart | papers=200, collection=1, analyses=6, rows=6, texts=6, failures=0 |

Это полный обход **фактически полученных** двух цепочек страниц. Непустой continuation
token и вторая страница одной фразы в этой сессии не получены; live-пагинация не заявляется.
Числа индекса и paperId наблюдаемые, не фиксированная тестовая квота.

Все шесть реальных year-only записей независимо получили Jan 1; `Snapshot.date()`
сверен с этим эталоном на каждой из них:

| paperId | Независимая дата |
| --- | --- |
| `20a3833265f13a8d447c7ed436c41ad5db3dea45` | 2024-01-01 |
| `3287fd757cdb9ba108ba803223a438f7c2d8c472` | 2025-01-01 |
| `991dd15e6f32e5d4fec68e536cb90a1e58aa41dd` | 2024-01-01 |
| `b04ee64c23a26254b63c4833946becbe36d1ad8e` | 2025-01-01 |
| `cab4f7b64776abd00db7a2695927b92d472b006e` | 2024-01-01 |
| `dfeafe16348ef4328b12ed95b48e58a84b4095a3` | 2025-01-01 |

Их исключение из freshest200 согласуется с октябрьским cutoff. Публикация year-only
статьи в live-обзоре в этой сессии не проверена. Для опубликованных статей год сверяется
с исходными метаданными; все 11 ML-полей пустые, paperId строк уникальны.

### Повторный запуск и новый процесс

В том же HTTP-приложении второй `POST /cycle` не изменил ни статьи, ни completion,
ни успешные анализы/строки/тексты; число source pages осталось 2. Он продолжил обработку
следующей порции, что соответствует текущему поведению после #6.

Затем запущен **новый OS-процесс неизменённого production CLI** через `site(...)`:
`python -m suplaper.main <temporary config.toml> --manual`, с другой поисковой фразой
и `SEMANTIC_SCHOLAR_TIMEOUT=0.000001`. POST вернул 303, GET — 200; papers/completion
и прежний успешный прогресс неизменны. Источник не заменён. Триггер `final_analysis`
запрещал повторную вставку уже успешного анализа. После нового процесса стало 6 строк:
дальнейшая обработка разрешена, первоначальный поиск не повторился.

### Дополнительный независимый SQL-эталон

Без новых сетевых запросов выполнена следующая выборка из audit SQLite и сравнена
с `SELECT paper_id FROM papers ORDER BY rowid` — равенство, exit 0:

```sql
WITH ranked AS (
    SELECT paper_id, metadata, ordinal,
        row_number() OVER (PARTITION BY paper_id ORDER BY ordinal) AS occurrence
    FROM raw
), dated AS (
    SELECT paper_id, ordinal,
        coalesce(json_extract(metadata, '$.publicationDate'),
                 printf('%04d-01-01', json_extract(metadata, '$.year'))) AS published
    FROM ranked WHERE occurrence = 1
)
SELECT paper_id FROM dated
WHERE published BETWEEN '2023-12-20' AND '2026-12-20'
ORDER BY published DESC, ordinal LIMIT 200;
```

## Остальные свежие сценарии

```bash
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py small /tmp/opencode/issue3-fresh-small-1 --query "$q7"
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py empty /tmp/opencode/issue3-fresh-empty-1
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue3_fresh.py local /tmp/opencode/issue3-fresh-local-1
```

- **small: exit 0.** Настоящий штатный CLI: POST 303, GET 200, сохранены 2 статьи,
  collection=1, без добора. Новый процесс с другой фразой и непригодным source timeout
  вернул 303; успешный прогресс сохранён. Итог: 2/1/2/2/2/0 по шести таблицам выше.
- **empty: exit 1.** Новая случайная заведомо узкая фраза
  `"suplaper-acceptance-b34d37643c8a4a0a9b30df7c9e1f3ff3"`; настоящий API вернул 429,
  POST — 502, шесть таблиц пусты. Завершение пустого успешного поиска заново не доказано.
- **local: exit 0.** Три проверки значения `Snapshot`: null/отсутствующая точная дата →
  Jan 1; точная дата имеет приоритет; отображаемый год не меняется. Это локальные
  проверки значений, не выдаваемые за live-поиск.

Итого в этой сессии **12 настоящих поисковых HTTP-обращений: 6 успешных, 6 × 429**.
Перезапуски/repeat после завершения новых поисковых запросов не сделали.

## Артефакты и контрольные суммы

В `/tmp/opencode/issue3-fresh-global-6/` оставлены:
`overview.sqlite3`, исходная конфигурация (после CLI-restart она содержит новую фразу),
`page-01.json`, `page-02.json`, `events.jsonl`, `summary.json`, логи процесса.
Каждый JSON страницы содержит реальные параметры и неизменённый объект ответа Endpoint.
Параметры первоначальной конфигурации также зафиксированы в source pages и events.
Аналогичные events/SQLite оставлены для остальных попыток.
Журнал global-6 также сохранён в Git без изменения:
[`issue-3-global.jsonl`](issue-3-global.jsonl), включая заключительный REJECT.

SHA-256 UTF-8 сериализованного JSON с параметрами и ответом (не wire bytes):

- page-01 / q7: `25468f17f88cbf130f8858a3ecc01215686b2cab58af24eef8cf9413ba08acc0`;
- page-02 / q1: `0ccdff928be3d6bf4f4898ba477951bfa1e325448bf579384242c1377db5a897`;
- 200 сохранённых paperId в порядке вставки, каждый с завершающим `\n`:
  `c22bbbd6caaacd8a5a36cfbb696b3e25e9525a07adbff355ffffbd4a06193c75`.

Этот отчёт сохраняет успешные независимые свидетельства отдельных критериев в Git;
временные raw-артефакты не являются фикстурой или входом приложения.

## Локальный gate

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
uv run --locked --group dev python quard/check.py
git diff --check
```

Unittest: **exit 0, 66 tests in 346.265s, OK (skipped=18)**: 48 выполнены успешно,
18 live явно skipped. Первый запуск той же команды был прерван лимитом инструмента
120 s; завершённый повтор имел лимит 600 s. Skips не считаются live-успехом.
Quard: **exit 0, PASSED: 0 diagnostics, 6.947 s**;
raw: `.quard/reports/20261220T103512Z-b91e0b9a/raw/`, отчёт `.quard/reports/latest.json`.
`git diff --check`: exit 0. Изменения приёмки — только документация и журнал;
commit имеет сообщение `docs: record independent initial collection evidence (#3)`.

## Оставшийся блокер

Не получен успешный настоящий сбор **разных пересекающихся** настроенных фраз.
Запросы q2, q4, q6 и q8 в полных попытках возвращали 429; изменение набора и паузы
60 → 120 секунд не обеспечили полный успешный сценарий. Свежий empty также получил 429.
Live-обход непустого continuation token остаётся непроверенным в этой сессии.

По коду union/dedup и обход token реализованы, а локальные проверки зелёные;
это не заменяет требуемое live-доказательство overlap. Поэтому **#3 в целом не принята**.
Checker-политика, код приложения и GitHub issues не изменялись.
