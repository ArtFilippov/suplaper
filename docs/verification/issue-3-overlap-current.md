# Независимая приёмка оставшегося overlap-критерия #3

> Исторический отчёт. [Актуальный согласованный подход](issue-3-acceptance-criteria.md)
> снимает требование случайного live-overlap; прежние результаты ниже сохранены.

Дата: 2026-12-20, live-попытки 12:03–12:09 UTC.
Проверяемый HEAD: `89019979df86d64167839a5f2fd89282dccdb0ae`.
Исходная рабочая копия чистая.

## Вердикт

**#3: REJECT — внешний блокер Semantic Scholar HTTP 429.** Все три экономные
попытки остановились на первой фразе; успешного настоящего overlap не получено.
429 не засчитан как успех. По прочитанному коду блокирующих дефектов #3 не найдено.

Прежние global200 из 842, Jan 1, отбор до записи, completion/restart и sparse2
самостоятельно перепроверены по raw и SQLite и приняты как отдельные доказательства.
Для завершения #3 достаточно дополнить их успешным live-сценарием разных
пересекающихся фраз с единственной записью общего paperId. Требования выполнить
все критерии одновременно в одном новом сборе нет. Единственный оставшийся блокер
этой приёмки — отсутствие такого успешного overlap.

Код приложения не менялся. Отчёт и настоящий журнал сохраняются отдельным коммитом
даже при блокировке. GitHub issues не изменялись и не закрывались; субагентов не было.

## Прочитанное и актуальность прежних доказательств

Прочитаны `AGENTS.md`, `CODING_STANDARDS.md`, `docs/agents/domain.md`, `GLOSSARY.md`,
`docs/agents/issue-tracker.md`, `issue-3-independent.md`, `issue-3-reacceptance.md`,
текущие `Initial`, `Scholar`, `Endpoint`, `Harvest`, `Master`, SQLite, composition root,
HTTP harness и приёмочные скрипты. ADR отсутствуют. #3 и #1 с comments получены заново:

```bash
gh issue view 3 --json number,title,body,labels,comments && gh issue view 1 --json number,title,body,labels,comments
```

Exit 0. У #3 один прежний comment с незавершённой live-приёмкой; у #1 comments пусты.
Перед работой выполнены, exit 0:

```bash
git status --short && git diff && git log --oneline -10
git diff bced5f638d7dd9b9c2ade225f63958ddfe329a05 HEAD -- src && git rev-parse HEAD
git diff --exit-code bced5f638d7dd9b9c2ade225f63958ddfe329a05 HEAD -- src/suplaper/workflow/initial.py src/suplaper/catalog/scholar.py src/suplaper/storage/harvest.py src/suplaper/paper/snapshot.py src/suplaper/workflow/master.py src/suplaper/configuration/settings.py
```

Последняя команда не вывела diff. Проверены изменения #7/#8 относительно `bced5f6`:

- `Endpoint` переводит `HTTPException` в `ValueError`, сохраняя цепочку исключения;
  успешный `json.load()` и HTTP 429 не превращены в другой результат.
- `Initial` по-прежнему объединяет все выдачи через `setdefault(paper.identity(), paper)`,
  сортирует общий union по дате и передаёт `[:200]` в `Harvest.collect()`.
- Суточные `Portion`, `Lease`, `Plan`, изменённый `Scheduled` и две новые SQLite-таблицы
  относятся к выбору/возобновлению попыток. Они не меняют первоначальный union/dedup.
  `Master` и ручной HTTP-путь сохраняют первоначальный сбор перед обработкой.
- В `Daily` удалена обёртка транзакции вокруг чтения, сама выборка не изменена.
  Первоначальные таблицы и запись `Harvest` не изменены.

Таким образом, прежние под-сценарии остаются применимыми к проверяемому HEAD.

## Самостоятельная перепроверка raw global и sparse

Все команды выполнялись из `/home/user/mediasrc/suplaper`:

```bash
PYTHONPATH=.:/tmp/opencode uv run --locked --group dev python -c 'from pathlib import Path; from issue3_reaudit import audit; audit(Path("/tmp/opencode/issue3-fresh-global-6"), "global")'
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue3_supplement.py
PYTHONPATH=.:/tmp/opencode uv run --locked --group dev python /tmp/opencode/issue3_current_audit.py
```

Все **exit 0**. Это read-only аудит: SQLite открыта с `mode=ro`, сохранённые ответы
не передавались приложению, новых сетевых запросов эти команды не делали.
Функция прежнего аудитора вызвана напрямую: его CLI требует полного равенства дерева
с `bced5f6`, тогда как актуальность изменённых #7/#8 проверена отдельно выше.

Повторно сверены SHA-256 страниц с исходным журналом, параметры всех фраз/страниц,
raw/source_pages, независимые Python и SQL oracle, точные paperId/порядок/метаданные/
аннотации в `papers`, таблица `expected`, созданная до возврата источника, и триггеры.
`integrity_check = ok`, `foreign_key_check` пуст.

| Под-сценарий | Перепроверенный результат |
| --- | --- |
| global-6 | 2 terminal-страницы; 842 raw = 842 unique = 842 eligible; overlap 0 |
| Глобальный отбор | Точные freshest200, порядок и метаданные совпали с обоими oracle |
| Даты | Новейшая `2026-12-17`, cutoff `2026-10-01`; 6 year-only кандидатов → Jan 1 |
| Без PDF URL | 186 из 200 сохранённых статей |
| До записи | `complete_source`, `saving_limit`, `exact_selection`, `complete_selection` присутствуют; исходный HTTP POST 303 прошёл с ними |
| completion/repeat/restart | Исходные HTTP 303/200 и сохранённый completion сверены; повторного анализа успешных статей не было |
| Итог global papers/collection/analyses/rows/texts/failures | `200/1/6/6/6/0` |
| sparse2 | `2/1/2/2/2/0`, исходный collection/restart 303, GET 200, без добора |

Исходный global-журнал совпал с Git побайтно и по-прежнему заканчивается REJECT
за отсутствие overlap. Исторический результат не переписан на ACCEPT.
Sparse-метаданные сверены с отдельно наблюдённым настоящим q7; все 11 ML-полей пустые,
год в обзоре соответствует метаданным. Журналы и код harness подтверждают исторические
repeat/restart; это не выдаётся за новый restart прежней базы.

Непустой continuation token и публикация year-only статьи в прежнем global не встречались;
нового live-доказательства этих случаев здесь не заявляется. Положительный sparse2
покрывает критерий «меньше 200». Эти границы не вводят нового блокера сверх overlap.

## Новый настоящий overlap: метод и команды

Новый `/tmp/opencode/issue3_overlap.py` использует проверенный `observed_site()`
из `issue3_fresh.py`: loopback HTTP → production `Application/Master/Initial/Scholar/Endpoint`,
настоящий Semantic Scholar, production `Blank`, настоящие файлы, SQLite и TCP-сокеты.
Каждая попытка создаёт отдельную базу; TOML читается `Settings`, `n=1`, режим ручной.
API-ключ отсутствует. `Observed.page()` вызывает настоящий Endpoint один раз и возвращает
тот же объект ответа. Raw-наблюдение разрешено только в этом проходе; replay/фикстур нет.

Новый сценарий допускает любой положительный union, включая >200, и проверяет точный
независимый union/date-sort `[:200]`. Обязателен общий paperId **разных фраз**, входящий
в сохранённый срез, с ровно одной записью. `BEFORE INSERT unique_insertion` запрещает
даже попытку повторной вставки, включая вставку с `ON CONFLICT DO NOTHING`.
Сохранены ограничения до полного источника/oracle, максимум 200 и точный срез.
Положительные проверки overlap, публикации, repeat и CLI-restart в новых попытках
не достигнуты из-за ошибки источника.

```bash
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_overlap.py /tmp/opencode/issue3-overlap-current-1 --queries '"diffusion language models"' '"diffusion language models" | "Diffusion of Thought"'
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_overlap.py /tmp/opencode/issue3-overlap-current-2 --queries '"diffusion language models" | "Diffusion of Thought"' '"diffusion language models"'
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_overlap.py /tmp/opencode/issue3-overlap-current-3 --queries '"diffusion language models" + reasoning' '"diffusion language models"'
```

Вторая попытка меняет порядок superset/q1. Третья — содержательный subquery:
в прежнем raw найдены, например, `ELF-R: Extending Continuous Diffusion Language Models
to Reasoning` и `Adaptive Test-Time Compute Allocation for Block Diffusion Language
Models in Complex Reasoning`. Это основание выбора фразы, не доказательство overlap.
Прежние q7/q8 в новых HTTP-попытках не использовались.

| Попытка / начало UTC | Первый реальный запрос | Время с паузой | Итог |
| --- | --- | --- | --- |
| current-1 / 12:03:23.977 | q1 | 120.665 s | source 429, GET 200 → POST 502, exit 1 |
| current-2 / 12:05:31.663 | q1 OR Diffusion of Thought | 120.440 s | source 429, GET 200 → POST 502, exit 1 |
| current-3 / 12:07:48.130 | q1 AND reasoning | 120.656 s | source 429, GET 200 → POST 502, exit 1 |

Всего **3 настоящих поисковых HTTP-обращения: 0 успешных, 3 × 429**.
Перед каждым, включая первый, Endpoint ждёт 120 секунд. Скрытых source retries нет.
Вторая фраза каждой попытки не запрашивалась после ошибки первой.
Все шесть production-таблиц после каждой попытки: **`0/0/0/0/0/0`**.
`raw/source_pages/expected/ready/daily_slots/daily_attempts` также пусты.
Отдельный read-only аудит проверил эти числа, SQL-триггеры, целостность SQLite,
параметры, фактический 429 и распространение в HTTP 502; audit PASS не означает live ACCEPT.

## Артефакты и контрольные суммы

В `/tmp/opencode/issue3-overlap-current-{1,2,3}/` оставлены `events.jsonl`,
`overview.sqlite3`, `config.toml`. Успешных page JSON нет, поскольку ответов с данными нет.
[`issue-3-overlap-current.jsonl`](issue-3-overlap-current.jsonl) — побайтная конкатенация
трёх новых журналов в порядке попыток. Полный read-only результат:
`/tmp/opencode/issue3-current-audit.json`.
Побайтное равенство объединённого журнала проверено аудитором; его SHA-256:
`96e02d8372ff126dda9bff678369abe0cf72055d98c4758c7814c89e1adb85a9`.

SHA-256 новых журналов:

- current-1: `1281b7728328479340978393db79858fae1b4202acb9d5deb1c83d079d153279`;
- current-2: `a383576583baef7607b9d8854ff479fe3604d96d07b6c604e52417466a327507`;
- current-3: `b9be5ad9dc6ccc70ab916243c7ecd870074c5587bbc47c0b96baaec75bcb3d82`.

Прежние global page-01/page-02:
`25468f17f88cbf130f8858a3ecc01215686b2cab58af24eef8cf9413ba08acc0` /
`0ccdff928be3d6bf4f4898ba477951bfa1e325448bf579384242c1377db5a897`.
Прежний freshest200 ID-list:
`c22bbbd6caaacd8a5a36cfbb696b3e25e9525a07adbff355ffffbd4a06193c75`.

SHA-256 скриптов в `/tmp/opencode/`:

- `issue3_overlap.py`: `e14589f65aa5905dccedd927d825dd1aa51a37b45383767eb997408a89071b55`;
- `issue3_current_audit.py`: `787ce260dae5283de4c072f2a89622013f6137943b4561a9a08220e6b6596dbb`;
- `issue3_fresh.py`: `97c0b97c47ddab8e191996c54160ce35bf3b45746a0162270d26f4ddde75f245`;
- `issue3_reaudit.py`: `8e9170c31dda6c35634676638c6f26cbbe73c1513cc8267f07de4d4bc0108010`;
- `issue3_supplement.py`: `78f456df26d826ae21a5ee68325d39c93f1759d4e7297f1ca796e5d8512c5a72`.

## Gate и коммит

Полный suite не повторялся. Обязательные команды:

```bash
uv run --locked --group dev python quard/check.py
git status --short && git diff && git log --oneline -10
git add docs/verification/issue-3-overlap-current.md docs/verification/issue-3-overlap-current.jsonl
git diff --cached --check
git diff --cached --stat && git diff --cached
git commit -m "docs: record fresh overlap acceptance blocked by 429 (#3)"
git status --short && git log -1 --oneline
```

Quard: **exit 0, PASSED: 0 diagnostics, 6.122 s**.
Raw: `.quard/reports/20261220T121202Z-be0c78fd/raw/`, отчёт `.quard/reports/latest.json`.
`git diff --cached --check`: exit 0. Перед коммитом staged только два указанных файла.
В коммит входят только этот отчёт и новый журнал; amend/push не выполняются.
