# Issue #12 — отдельный GUI и пять сервисов

Авторская реализация поверх `fe59670`, принятый монолит — `60ddf48`.
Дата: 2026-12-20, WSL / Docker Desktop 4.48.0, Engine 28.5.1, Compose 2.40.2.
**Это не независимая приёмка. Issues не закрываются.** #10 CLOSED; #11 остаётся OPEN
с внешним metadata-блокером из [независимой приёмки](issue-11-independent.md).

Прочитаны AGENTS.md, coding standards, issue-tracker/domain instructions, GLOSSARY,
contracts/deployment и acceptance tools #9/#10/#11. ADR отсутствуют. Через `gh issue
view N --json number,title,body,labels,comments` прочитаны #12, #1, #11 с comments.
Субагенты не запускались; независимые review/приёмка принадлежат родительскому агенту.

## Изменения

- `compose.micro.yaml`: ровно `collector`, `storage`, `ml`, `webmaster`, `gui`.
  Один образ, один общий Compose, проект по умолчанию `suplaper-micro`.
- `bash services.sh`: build + запуск всех пяти с health ожиданием; аргументы передаются
  тому же Compose. Работает из другого каталога WSL, сохраняет root/.env и mounts.
- `main/gui.py` обслуживает браузер напрямую: прежний `Html`, HTTP Storage/Overview,
  прежние формы, правки и tombstone. Собственных DB, PDF или volumes у GUI нет.
- `gui/remote.py` реализует неизменённый `Gui` по HTTP. Публикация идёт именно
  Web Master → GUI → Storage. `SUPLAPER_GUI_URL` выбирает адаптер в composition root.
- Web Master обслуживает только JSON `/health` и `/cycle`; UI-маршруты отвечают 404.
  GUI пересылает лишь явную команду `/cycle` через `Workflow`, сохраняя браузерный 303.
  Параллельные GUI-запросы исключают deadlock обратной публикации при ручной команде.
- Storage автоматически создаёт схему, владеет исходными данными и состояниями;
  Collector владеет PDF, Web Master — единственным lease. Общих volumes нет.
- Исправлена остановка посреди HTTP-запроса: WSGI перехватывал KeyboardInterrupt,
  оставляя Collector запущенным. SIGTERM/SIGINT теперь вызывают штатный shutdown из
  отдельного потока: текущий запрос завершается, затем процесс выходит. Эта ресурсная
  граница применена также к Storage и монолиту/Web Master, вне `workflow/`.

`git diff --exit-code 60ddf48 -- src/suplaper/workflow/` — exit 0. Все предметные
алгоритмы прежние: initial global freshest200 после union/dedup, unlimited weekly/catchup,
две независимые суточные очереди и durable membership, PDF/abstract, blank schema,
окончательность успеха, publication-only retry, сохранение правок/удалений.

## Воспроизведение полного external remote-набора

Обычная команда сохраняет монолитные сценарии, `SUPLAPER_REMOTE=1` переключает общие
HTTP-фикстуры на REST, `SUPLAPER_LIVE=1` отдельно разрешает настоящий Semantic Scholar:

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
SUPLAPER_REMOTE=1 uv run --locked --group dev python -m unittest discover -s tests -t . -v
SUPLAPER_REMOTE=1 SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=180 \
  SUPLAPER_SERVICE_TIMEOUT=3600 SUPLAPER_CYCLE_TIMEOUT=7200 \
  uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

`http_utils.site` в remote-режиме запускает пять отдельных production-процессов с
изолированной SQLite и настоящими TCP-сокетами; браузерный адрес — GUI. Явно переданные
Storage/Collector/ML URLs сохраняются для fault-сценариев. `processing` использует пять
настоящих HTTP-границ: production Collector-процесс, REST Storage с внедряемыми часами,
REST ML, GUI и Web Master. `Fixed`/`Echo` для проверок схемы/полного входа остаются
заменяемыми ML-заглушками за HTTP, а не подменой источника. Storage владеет настоящим
соединением; файлы и память не мокируются. Низкоуровневые SQL/calendar/lease/Results
регрессии остаются локальными и не выдаются за live-поиск.

| Предметный сценарий | Проверяемая remote-конфигурация |
| --- | --- |
| Автосхема, startup initial/daily | `test_application.test_startup_*`, `test_weekly.test_daily_startup_*`; Docker-probe ниже. |
| Initial global200 до записи, несколько фраз и freshest union | `test_application.test_live_global_freshest_selection_precedes_persistence`; отдельный selection-probe ниже ограничивает только ML-квоту n=1, а не initial. |
| Пересечение/уникальность, пустой/малый initial, рестарт без добора | `test_application.test_live_union_contains_no_duplicates`, `test_live_empty_search_completes_without_refill`, `test_live_restart_does_not_repeat_initial_search`. |
| Unlimited weekly + catchup, отзывчивые правки | `test_weekly.test_live_automatic_initial_and_unlimited_catchup_survive_restart`. |
| Две очереди, n/семь дней/Jan 1/сортировка/недобор | `test_application.test_two_portions_*`, `test_incomplete_*`; `test_website.test_*portions*`, `test_january_*`, `test_failed_selection_*`, live daily ниже. |
| Полный PDF, fallback, отсутствие текста, строгая схема | `test_website` через remote `processing`; настоящий источник — `test_live_pdf_and_abstract_reach_overview`. |
| Ошибки, publication-only retry, окончательность успеха | `test_master` через `site`/`processing`, `test_rest`, Docker GUI outage ниже. |
| Все поля/экранирование/устаревшие формы/удаление | `test_application`; `test_routes` и `gui.test_remote` проверяют новый GUI REST и перезапуски. |
| SIGKILL, membership без добора, самостоятельные отказы сервисов | `test_portion`/`test_master`/`test_rest` с remote `site`; Docker lifecycle каждого из пяти. |

Индивидуальные live-проверки используют прежние `SUPLAPER_QUERY`, `SUPLAPER_WEEKLY_QUERY`,
`SUPLAPER_DAILY_QUERY`, `SUPLAPER_PDF_QUERY`, `SUPLAPER_RECOVERY_QUERY`,
`SUPLAPER_INITIAL_RECOVERY_QUERY`, `SUPLAPER_MONOLITH_QUERY` там, где они предусмотрены
самими сценариями. Большим выдачам/паузам может требоваться
`SUPLAPER_SERVICE_TIMEOUT` и `SUPLAPER_CYCLE_TIMEOUT` больше 900 s.

### Docker и самостоятельные внешние probes

```bash
# Только новые данные и настоящий Semantic Scholar. В конце — отдельный metadata GET.
uv run --locked --group dev python docs/verification/issue-12-docker-probe.py \
  /tmp/opencode/issue12-fresh --proxy --pause 180

# Отдельный независимый oracle выдачи + initial global200 через пять процессов/HTTP.
SEMANTIC_SCHOLAR_PAUSE=180 uv run --locked --group dev python \
  docs/verification/issue-12-selection-probe.py /tmp/opencode/issue12-selection-fresh

# Регрессия текущей сборки на сохранённых настоящих metadata; НЕ новый поиск.
uv run --locked --group dev python docs/verification/issue-12-docker-probe.py \
  /tmp/opencode/issue12-saved-fresh --saved /absolute/path/prior-live/overview.sqlite3 --proxy

# Монолитный Compose на тех же metadata; новые PDF/тексты/результаты/строки, НЕ новый поиск.
uv run --locked --group dev python docs/verification/issue-12-monolith-probe.py \
  /tmp/opencode/issue12-monolith-fresh /absolute/path/prior-live/overview.sqlite3 --proxy
```

Для сети без прокси уберите `--proxy`. Существующие host HTTP(S)_PROXY используются
только как TLS/сетевой транспорт; адрес источника и ответы не заменяются. API key
не добавлялся. HTTP 429 и любой иной source failure — ошибка, не skip/успех.

Docker-probe записывает hashes каждого production .py, Compose, Dockerfile и uv.lock
перед сборкой: тестировалось рабочее дерево поверх `fe59670`, а не старый HEAD-image.
Логи build содержат новый image ID; эти hashes позволяют сопоставить код с итоговым
коммитом. GUI/ML stateless; три постоянных `/data` копируются после полной остановки.
Собственные project/image/volumes удаляются в finally, тестовые данные/логи остаются.

## История неуспешных проверок

- `issue12-live-a`: exit 1 до обращения к источнику. Probe отправил ручной цикл раньше
  завершения фоновой ошибки Collector; получил «занято», а проверял причину Collector.
  Исправлено явным ожиданием фоновой ошибки; это не наблюдение дефекта продукта/API.
- `issue12-saved-a` и `issue12-live-b`: exit 1 после сохранения двух анализов при
  отключённом GUI. Probe вызвал GUI сразу после `start`, до готовности listener,
  получил reset. Добавлено ожидание health перед следующей операцией. В `live-b`
  настоящий новый search → remote text/Blank → GUI из пустых данных **успешен**,
  boundary `2026-12-20T16:58:09.044237+00:00`, failures=0; это не полный PASS прогона.
- Первый remote-suite прерван с exit 143: fixture зависла на завершении Collector после
  SIGKILL координатора с удерживаемым PDF. Отдельный внешний red-тест воспроизвёл HTTP500
  при SIGTERM в активном Collector, затем green подтвердил полный PDF и exit 0.
  Исправлена production shutdown-граница; fixture дополнительно имеет ограниченный
  force-cleanup для намеренно неосвобождённых тестовых сокетов.
- Промежуточный одиночный `test_website` remote-прогон превысил tool timeout 120 s;
  это не завершённый suite. Итоговые полные прогоны запускаются без такого ограничения.
- `issue12-remote-suite-b`: 101 tests, 81 passed / 19 skipped / 1 failure, exit 1.
  Единственное различие — тест требовал целиком ровно `Publication interrupted`,
  а REST правильно сохраняет также адреса сервисов. Исправлена проверяемая проекция:
  вместо `min(reason)` теперь считаются **обе** записи с исходной причиной; counts,
  paperId, видимые строки и окончательные анализы проверяются по-прежнему.
  Это не удаление диагностики: усиленный тест отдельно прошёл локально и remote,
  затем весь remote-набор повторён успешно (ниже).

Raw history: `/tmp/opencode/issue12-{live-a,live-b,saved-a,remote-suite}*`;
`report.json`/`commands.log` в каталогах Docker-probes и `.log`/`.exit.json` рядом.
Промежуточные успешные controls не превращают незавершённый live-прогон в PASS.

## Завершённые runtime-проверки

### Один Bash-скрипт без аргументов

Фактически выполнено из `/tmp/opencode` (существовала только конфигурация):

```bash
COMPOSE_PROJECT_NAME=suplaper-issue12-launch-0558fd98bb7e \
SUPLAPER_CONFIG=/tmp/opencode/issue12-saved-c/config.toml SUPLAPER_PORT=18766 \
SEMANTIC_SCHOLAR_TIMEOUT=0.000001 SEMANTIC_SCHOLAR_PAUSE=0 \
  bash /home/user/mediasrc/suplaper/services.sh
```

**Exit 0, `PASS_STARTUP_ONLY`**. Default-ветка скрипта сама выполнила build + up -d --wait;
все пять контейнеров healthy, HTML GUI 200, Storage сам создал десять таблиц.
Сверхмалый timeout — явный transport fault для этой startup-проверки, не успешный
источник и не подмена: collection пуста, live_source_success=false. Затем `down --volumes`
удалил только этот project и его данные. Raw command/report:
`/tmp/opencode/issue12-launch/{commands.log,report.json}`,
runner `/tmp/opencode/issue12-launch.{log,exit.json}` и `/tmp/opencode/issue12-launch.py`.
Скрипт также проверен через `bash -n`, `config --quiet`, вызов из другого каталога и
как исполняемый `./services.sh config --quiet` — exit 0.

### Пять контейнеров, сохранённые настоящие metadata

```bash
uv run --locked --group dev python docs/verification/issue-12-docker-probe.py \
  /tmp/opencode/issue12-saved-c \
  --saved /tmp/opencode/issue11-independent-live-20261220-c/storage-data/overview.sqlite3 \
  --proxy --port 18763
```

**Exit 0, `PASS_SAVED_DATA_ONLY`**, 17:04:42–17:08:50 UTC. Источник saved metadata —
настоящий свежий поиск независимой приёмки #11, не fake. Исходная база read-only;
не копировались тексты, анализы или строки. Новый automatic daily n=1 создал один
окончательный пустой анализ/строку. Затем:

- Остановки Collector и ML оставили успешный результат прежним и записали ошибки.
- При остановленном GUI Web Master завершил ожидающий анализ, сохранил ошибку
  публикации и не создал строку обходным путём. После возврата GUI обе статьи
  опубликованы при выключенных Collector/ML, без изменения текстов/анализов.
- Настоящий PDF заново скачан с сохранённой source-ссылки, извлечён полностью и
  дошёл до Storage; другая статья использовала полный abstract fallback.
- При выключенном Web Master GUI сохранил все 12 полей и удалил другую строку;
  его `/cycle` честно вернул 502. UI-маршруты самого Web Master вернули 404.
- Остановка Storage дала GUI 502; возврат Storage восстановил обслуживание.
- PID1 exit/restart policy и независимое recreate **каждого из пяти** сервисов,
  повторные HTTP-циклы и общий stop/start сохранили данные и PDF.
- Итог: 2 статьи, 2 текста, 2 анализа, 2 durable rows / 1 видимая, 1 tombstone,
  4 ожидаемые ошибки, один daily slot/finished attempt. Четыре finality SQL guards
  остались активны. Ровно пять контейнеров, единственный host port у GUI, volumes
  не пересекаются; SQLite/PDF отсутствуют у GUI/Web Master/ML.
- SQLite `integrity_check=ok`, `foreign_key_check=[]`, WAL. После браузерных действий
  все digest таблиц/файлов неизменны через lifecycle. Все ресурсы project удалены.

Raw: `/tmp/opencode/issue12-saved-c/{report.json,commands.log,storage-data,collector-data,webmaster-data}`;
runner `/tmp/opencode/issue12-saved-c.{log,exit.json}`. Предыдущий `saved-b` также
завершился exit 0, но основной результат выше относится к финальному shutdown-коду.

После обобщения GUI-outage control на произвольное число ожидающих статей весь probe
повторён финальным скриптом, с теми же аргументами и каталогом
`/tmp/opencode/issue12-saved-d`: **exit 0, PASS_SAVED_DATA_ONLY**, 17:14:06–17:18:12 UTC.
Итоговые counts, guards, PDF/abstract и все lifecycle-инварианты те же. Raw:
`/tmp/opencode/issue12-saved-d/{report.json,commands.log,storage-data,collector-data,webmaster-data}`.

### Монолитный Compose на финальном коде

```bash
uv run --locked --group dev python docs/verification/issue-12-monolith-probe.py \
  /tmp/opencode/issue12-monolith \
  /tmp/opencode/issue11-independent-live-20261220-c/storage-data/overview.sqlite3 --proxy
```

**Exit 0, `PASS_MONOLITH_SAVED_DATA_ONLY`**, 17:03:19–17:04:45 UTC. Новый образ;
ровно один `monolith`, UID/GID 10001, production-only dependencies. Реальные PDF,
abstract, Blank, оба результата, все поля, удаление, finality guards, recreate,
PID1 restart, graceful stop exit 0, stop/start и неизменность inode постоянных данных.
SQLite integrity/FK/WAL в порядке, failures=0, ресурсы удалены. Нового поиска нет.
Raw: `/tmp/opencode/issue12-monolith/{report.json,commands.log,retained-final}` и
`/tmp/opencode/issue12-monolith.{log,exit.json}`.

Read-only audit обеих остановленных БД и неуспешной live-c:
`uv run --locked --group dev python /tmp/opencode/issue12-audit.py` — **exit 0**,
`/tmp/opencode/issue12-audit.json`. Hashes **всех** записанных production sources
совпали с финальным рабочим деревом (`source_differences=[]`). У live-c все девять
предметных таблиц пусты, успешной границы нет; при 429 данные не продвинулись.

### Новый настоящий источник

```bash
uv run --locked --group dev python docs/verification/issue-12-docker-probe.py \
  /tmp/opencode/issue12-live-c --proxy --pause 180
```

**Exit 1, BLOCKED**: после стандартной паузы 180 s настоящий search вернул
`Semantic Scholar HTTP 429: Too Many Requests... code 429`. Полное тело сохранено в
`/tmp/opencode/issue12-live-c/report.json` (`source_error`), logs/commands и остановленные
данные рядом. Полная цепочка этого прогона и его отдельный metadata GET не пройдены.
Это не отменяет успешный новый search→remote ML→GUI в `live-b`, но тот прогон также
exit 1 из-за исправленной гонки probe, поэтому общего live PASS нет.

Дополнительно выполнены прежние live-сценарии с явным remote-режимом:

```bash
SUPLAPER_REMOTE=1 SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=180 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.workflow.test_weekly.TestWeekly.test_live_automatic_initial_and_unlimited_catchup_survive_restart \
  tests.suplaper.website.test_website.TestWebsite.test_live_daily_portions_follow_available_metadata -v
```

**Exit 1, 2 errors / 372.803 s**: оба остановились на настоящем Semantic Scholar 429
при первоначальном поиске. Raw: `/tmp/opencode/issue12-live-scenarios.{log,exit.json}`.
Новый unlimited catchup и live daily на широкой выдаче этим запуском не подтверждены.

```bash
SEMANTIC_SCHOLAR_PAUSE=180 uv run --locked --group dev python \
  docs/verification/issue-12-selection-probe.py /tmp/opencode/issue12-selection
```

**Exit 1, BLOCKED**: независимый oracle получил одну настоящую статью по первой узкой
фразе; вторая, широкая, вернула Semantic Scholar 429. Полный oracle и последующий
remote global200 ещё не выполнены. Raw:
`/tmp/opencode/issue12-selection/{report.json,overview.sqlite3}` и
`/tmp/opencode/issue12-selection.{log,exit.json}`. Ограничение initial не ослаблялось.

## Проверки кода

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

**Exit 0, 101 discovered / 82 passed / 19 explicit live skips, 564.901 s**.
Raw: `/tmp/opencode/issue12-local-suite-b.{log,exit.json}`. Предыдущий полный прогон
до signal-регрессии: 99 tests / 80 passed / 19 skipped, exit 0; финальный результат
выше включает оба новых GUI-теста и regression SIGTERM.

После адаптации проверки причины публикации отдельно выполнены:

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.workflow.test_master.TestMaster.test_publication_failure_does_not_block_the_remaining_articles -v
SUPLAPER_REMOTE=1 uv run --locked --group dev python -m unittest \
  tests.suplaper.workflow.test_master.TestMaster.test_publication_failure_does_not_block_the_remaining_articles -v
```

Оба **exit 0** (10.526 s / 12.377 s). Production-код после полного локального прогона
не менялся; тест теперь требует исходную причину в каждой из двух ошибок.

Полный финальный remote-набор запущен параллельно по модулям, без исключения тестов:

```bash
SUPLAPER_REMOTE=1 uv run --locked --group dev python \
  /tmp/opencode/issue12-suite.py /tmp/opencode/issue12-remote-final
```

**Exit 0: 101 executed / 82 passed / 19 explicit live skips, все 13 модулей exit 0**.
Runner проверяет равенство числа тестов исходному `unittest discover`, плановое и
реальное число каждого модуля, затем запускает обычный `python -m unittest <module> -v`
с четырьмя workers. Не меняет тесты, окружение источника или критерии ошибок.
Raw: `/tmp/opencode/issue12-remote-final/report.json` и отдельный `.log` каждого модуля;
сам runner сохранён как `/tmp/opencode/issue12-suite.py`. Последовательная команда для
независимой приёмки остаётся `SUPLAPER_REMOTE=1 ... unittest discover -s tests -t . -v`.

```bash
uv run --locked --group dev pyright
uv run --locked --group dev python quard/check.py
git diff --check
git diff --exit-code 60ddf48 -- src/suplaper/workflow/
```

Все **exit 0**. Pyright: 0 errors/warnings. Quard: **0 diagnostics**, зафиксированный raw
`.quard/reports/20261220T171229Z-32b9ac9a/raw/`, 8.772 s. Правила/конфигурация проверок
не ослаблялись, диагностики не подавлялись. Formatter устранял нарушения оформления.

## Итог по критериям #12

| AC | Авторское evidence / остаток |
| --- | --- |
| 1: пять отдельных контейнеров | PASS: default Bash startup, Docker topology, lifecycle каждого из пяти. |
| 2: прямой GUI, REST publication, правки/удаления через Storage | PASS: GUI outage исключает bypass; формы работают при остановленном Web Master; его UI routes 404. |
| 3: адаптер прежнего `Gui`, неизменный Web Master | PASS: полный `Gui` REST roundtrip, wiring; весь `workflow/` идентичен `60ddf48`. |
| 4: один WSL Bash/Compose без подготовки DB | PASS: default-ветка скрипта из другого каталога, автоматическая схема десяти таблиц. |
| 5: initial200, weekly/catchup, очереди, текст, stub | Код сохранён, локальные HTTP/SQL и remote-regressions PASS; новый полный live global200/weekly/daily BLOCKED 429. |
| 6: finality, правки/удаления, рестарты/повторы | PASS на настоящих saved metadata/PDF и SQLite; guards, GUI/Collector/ML/Storage failures, SIGKILL и все пять lifecycle. |
| 7: полный внешний набор с настоящим Scholar | **BLOCKED**: fresh narrow search→GUI был, но единого полного live PASS нет; global oracle, weekly/daily и новый Docker live получили 429. Metadata GET нового полного probe не достигнут; #11 остаётся OPEN. |
| 8: документация, volumes/остановка, рабочий монолит | PASS: README/contracts/deployment, default script и текущий Docker monolith lifecycle. |
| 9: правила/Quard | PASS: Pyright 0, обязательный Quard exit 0 / 0 diagnostics, все offline-тесты обоих режимов проверены. |

**Вердикт автора: реализация готова к свежей независимой приёмке, общий live verdict
BLOCKED.** Нужно при доступной квоте/штатном API-ключе повторить полный remote live-набор,
selection-probe и Docker-probe до единого PASS; сохранённые данные/локальные faults
этого не заменяют. Issues #11/#12 не закрывались; push и субагенты не использовались.

## Остаточные smells

Предшествующие H2/H3 и wiring-smell из [session-review](session-review.md) сохраняются.
Полезный отдельный issue: «Сократить повторение сборки REST-портов и service Compose».
Широкий рефакторинг не включён в #12; контрактная неизменность и внешний HTTP важнее
перестройки уже принятого Web Master. Тикеты на эти smells не создавались.
