# #12: исправления Standards N1–N4

2026-12-20. База — `8a4ffffb47da66db1f9cf4e416b8dc57493e1e43`.
Это целевые исправления четырёх documented violations, не новая независимая
приёмка продукта. Product acceptance остаётся **BLOCKED429**, #11/#12 OPEN.
Исторические independent reports и probe #9 не изменялись. Субагентов нет.

## Standards: исправления

| Finding | Изменение |
| --- | --- |
| N1, P2 | `Persistence.queue()` / `Ports.queue()` дают standalone очередь; `slot(slot)` — slot-bound. Новый `storage/candidates.py` делает одну выборку `/queue`; `Pending` только последовательно запрашивает `/slots/<slot>`, без пустого slot и переключения протокола. В composition root очередь передаётся явно; `manual` собирает самостоятельный цикл. Storage REST и remote HTTP-фикстура используют соответствующие операции. |
| N2, P3 | Рядом с портами добавлены `catalog/articles.py:Articles(Metadata)` — поиск статьи по identity в памяти с `LookupError` при отсутствии, и `storage/local.py:Local(Exchange)` — in-process JSON exchange с настоящим `Website` и прежней трансляцией ошибок. Новые узкие клиентские тесты проверяют metadata selection, полный ML-вход и отказ неверного входа. Для очередей используются этот exchange и настоящая временная SQLite. |
| N3, P3 | Два составных сценария `test_rest.py` разнесены: 7 отдельных recovery/schema/history/edit/delete/finality проверок и 13 live-проверок полей, PDF, правок, удаления, metadata, analysis, publication time, текста, daily slot, boundary, failures и файлов. Завершённые наблюдения разделяются через `rest_utils.py`; один live search на общую fixture, включая сохранение ошибки попытки без повторного запроса для каждой assertion. По одной последней assertion с отрицательным сообщением и actual/expected. |
| N4, P3 | `issue-12-monolith-probe.py` больше не использует `runpy` и `__globals__`. После явной сборки/подготовки saved metadata вызывает публичный CLI неизменённого probe #9 с `--existing`, объединяет JSON evidence и сохраняет `retained-final`. Final verdict — только `PASS_MONOLITH_SAVED_DATA_ONLY`. |

Старый H2 debt остальных интерфейсов не расширялся. Дублирование wiring/Compose
остаётся предложением отдельной задачи, как в предыдущих отчётах.
README-команда обновлена на весь `test_rest`, чтобы выполнять все разделённые
live-контракты; `docs/contracts.md` описывает два явных вида очереди.

## Spec: сохранённые границы

```bash
git diff --exit-code 60ddf48 -- src/suplaper/workflow/
git diff --exit-code 8a4ffff -- src/suplaper/catalog/catalog.py \
  src/suplaper/gui/gui.py src/suplaper/model/model.py src/suplaper/storage/storage.py \
  src/suplaper/text/text.py src/suplaper/storage/queue.py \
  docs/verification/issue-9-docker-probe.py compose.micro.yaml compose.yaml \
  Dockerfile pyproject.toml uv.lock
```

Оба exit 0. Все workflow-файлы и обязательные контракты пяти компонентов прежние.
Внешние REST routes/payloads/statuses не менялись; изменён только выбор внутреннего
порта. Scheduled queue не материализует claims заранее: отдельный тест после первого
`next()` видит `first=started`, `second=selected`. Прежние SIGKILL/quota/restart/finality
сценарии сохранены и включены в полные регрессии.

## Проверки

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.catalog.test_metadata tests.suplaper.storage.test_exchange \
  tests.suplaper.storage.test_queue -v
uv run --locked --group dev python -m unittest tests.suplaper.website.test_rest -v
SUPLAPER_REMOTE=1 uv run --locked --group dev python -m unittest tests.suplaper.website.test_rest -v
uv run --locked --group dev python -m unittest discover -s tests -t . -v
SUPLAPER_REMOTE=1 uv run --locked --group dev python -m unittest discover -s tests -t . -v
uv run --locked --group dev pyright
uv run --locked --group dev python quard/check.py
```

- Новые узкие тесты: **5 passed, exit 0**, 0.019 s. Сначала metadata-клиентский тест
  был RED из-за отсутствовавших новых fakes, затем GREEN.
- Финальный `test_rest`: **28 tests / 15 passed + 13 explicit live skips, exit 0**
  в обоих режимах; 73.931 s / 86.805 s. Настоящие SQLite/файлы/сокеты сохранены.
- Полные регрессии: **exit 0, 120 tests / 93 passed + 27 explicit live skips**
  в каждом режиме; локальный — 577.265 s, remote — 910.819 s. Включены все прежние
  SIGKILL, membership/no-refill, finality/error/recovery, HTTP и schedule-сценарии.
  Discovery этих процессов произошёл до последнего разбиения ещё четырёх live
  assertions. После него весь финальный `test_rest` отдельно повторён в обоих
  режимах (28 tests выше); текущий discovery — 124 tests, 31 live-сценарий.
  Новые skips не засчитываются как live PASS; ни один offline contract не удалён.
- Pyright: **0 errors/warnings, exit 0**.
- Quard после исправления диагностик: **exit 0 / 0 diagnostics**;
  raw `.quard/reports/20261220T181011Z-3736c5f3/raw/`. Stairfmt исправил оформление;
  конфигурация/правила не менялись, подавлений нет. Перед commit gate повторён
  на окончательном дереве; `git diff --check` и staged diff-check — exit 0.

### Monolith saved probe после N4

```bash
uv run --locked --group dev python docs/verification/issue-12-monolith-probe.py \
  /tmp/opencode/issue12-standards-monolith-20261220-a \
  /tmp/opencode/issue11-independent-live-20261220-c/storage-data/overview.sqlite3 --proxy
```

**Exit 0, PASS_MONOLITH_SAVED_DATA_ONLY**, 18:06:43–18:09:00 UTC. Новый образ/volume,
сборка рабочего дерева поверх `8a4ffff` с build-source hashes в `report.json`.
Только metadata прежнего настоящего поиска перенесены read-only. PDF скачан заново;
Blank, abstract fallback, правки всех полей, удаление, четыре finality guards,
recreate, повторные циклы, PID1 policy, graceful stop/start, SQLite integrity/FK/WAL
и постоянные данные проверены прежним публичным #9 CLI. Новый search не заявляется.
Контейнеры/сеть/volume/уникальный image очищены.

## Evidence и оставшиеся блокеры

Raw команды, exit codes, stdout/stderr и timestamps:
`/tmp/opencode/issue12-standards-{local,remote,rest-final,rest-remote-final,monolith}.{json,log}`.
Monolith JSON/commands/retained SQLite/PDF:
`/tmp/opencode/issue12-standards-monolith-20261220-a/`.

Запросы поиска/metadata Semantic Scholar в этой сессии не запускались. Fakes
использованы только в новых явно локальных client checks; live source не заменялся.
Acceptance BLOCKED429 и остатки AC5/AC7 из
[независимой приёмки](issue-12-independent.md#7-что-осталось-и-состояние-issues)
сохраняются: полный fresh Docker/global200/weekly/catchup/daily/remote-live и отдельный
fresh metadata-критерий #11. Issues не закрывались и не изменялись; push не выполнялся.
