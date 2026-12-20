# #12: свежая независимая приёмка пяти сервисов

2026-12-20. Baseline `fe5967073a398fbf8a065585fe7882950d27a12f`;
реализация и проверяемый HEAD `d7f0b0668deed43aaac827eb5f4d02eb87c12a22`.
Принятый монолит — `60ddf48`. Исходное дерево чистое. Один свежий независимый
приёмщик, без субагентов; продуктовый код не менялся.

**BLOCKED: AC5 и AC7 не завершены на настоящем источнике.** Новый собственный
Docker initial получил Semantic Scholar **429** после штатной паузы 180 s.
Это ошибка прогона, не PASS/skip. Продуктовых блокирующих дефектов в изученном коде
и завершённых проверках не обнаружено; полного ACCEPT #12 нет. Issue остаётся OPEN.

#10 CLOSED. Код #11 независимо одобрен как база продолжения, но **#11 OPEN**:
его fresh metadata-критерий не принят. Предыдущий успешный search→GUI в #11 и
частичный авторский search→GUI в #12 не означают завершения их live-приёмки.

Прочитаны AGENTS.md, CODING_STANDARDS.md, инструкции tracker/domain, GLOSSARY,
contracts/deployment, авторский отчёт и все три probes #12, используемые ими probes
#9–11 и независимый отчёт #11. ADR и дополнительные вложенные инструкции для
затронутых документов отсутствуют. Через `gh issue view` самостоятельно прочитаны
#12/#1/#11 с comments; состояние #10 проверено отдельно.

## 1. Spec: все критерии #12

| AC | Независимый результат |
| --- | --- |
| 1. Ровно пять отдельных контейнеров | **PASS.** Новый Docker project: Storage, Collector, ML, Web Master, GUI. Только GUI имеет host port; три volumes имеют разных владельцев, GUI/ML stateless. |
| 2. Прямой GUI, REST publication, правки/удаления через Storage | **PASS.** GUI outage не допускает обходной публикации. При остановленном Web Master формы/удаление работают; его UI routes — 404. Публикация восстанавливается без Collector/ML. |
| 3. Прежний `Gui`, неизменный Web Master | **PASS.** Все пять операций `Gui` реализует HTTP-адаптер; composition root выбирает его по URL. Весь `workflow/` идентичен `60ddf48`, а не только `master.py`; прежние Python-порты не менялись. |
| 4. Один Bash в WSL, общая конфигурация, автоматическая схема | **PASS.** Реальный вызов без аргументов из `/tmp/opencode`: build + пять healthy-контейнеров, HTTP HTML 200 и десять таблиц без SQL-подготовки. |
| 5. Initial global200, unlimited weekly/catchup, две очереди, текст/Blank/publication | **PARTIAL / BLOCKED.** Сохранённые алгоритмы и локальные HTTP/SQL-регрессии проверены; новые PDF/abstract→remote Blank→GUI на saved metadata прошли. Свежий полный global200 oracle, unlimited weekly/catchup и live daily в пятисервисной сборке не подтверждены. |
| 6. Правки/удаления/finality, рестарты и retries | **PASS на изолированных saved metadata.** Все пять PID1/recreate, stop/start, отказы четырёх сервисов, publication-only recovery и SQL finality guards. Дополнительно собственные abandoned-response/concurrent-retry controls. |
| 7. Полный внешний набор с настоящим Scholar | **BLOCKED.** Новый Docker search — настоящий 429; полного remote live-набора с 19 live-сценариями нет. Saved-data и offline-проверки этого не заменяют. |
| 8. Документация, постоянные данные, рабочий монолит | **PASS.** README/contracts/deployment сверены с wiring/Compose; текущий Docker-монолит самостоятельно собран и проверен на новых данных из saved metadata, включая lifecycle. |
| 9. Правила проекта, Quard | **PASS с прежним неблокирующим тестовым долгом.** Pyright 0, Quard exit 0 / 0 diagnostics; оба свежих полных offline-набора 82 passed + 19 skipped. |

## 2. Новый Docker live: BLOCKED, exit 1

```bash
uv run --locked --group dev python docs/verification/issue-12-docker-probe.py \
  /tmp/opencode/issue12-independent-live-20261220-b \
  --proxy --pause 180 --port 18812
```

17:29:28–17:34:02 UTC, project `suplaper-issue12-30de72d2920c`.
Новые config/image/volumes, без seed/resume. Engine `28.5.1`, Compose
`v2.40.2-desktop.1`; build и запуск настоящие.

Сначала действительно остановлен Collector: GUI остаётся доступен, `/cycle` даёт
502 с контекстом недоступного сервиса, collection/daily/данные не продвигаются.
После возврата Collector автоматический production initial обращается к настоящему
`https://api.semanticscholar.org/graph/v1/paper/search/bulk` с прежним узким OR-запросом.
После паузы 180 s ответ источника:

```text
Semantic Scholar HTTP 429:
{"message": "Too Many Requests. Please wait and try again or apply for a key for higher rate limits. https://www.semanticscholar.org/product/api#api-key-form", "code": "429"}
```

Полное тело сохранено в `report.json:source_error`, а не восстановлено по номеру
HTTP-ошибки. Collector возвращает HTTP 400 с этой причиной, Web Master печатает
фоновую ошибку. Probe завершился exit 1; downstream controls и его metadata GET
не достигнуты. Собственный read-only audit остановленной SQLite подтвердил:
**все десять таблиц пусты**, нет boundary/слота/попыток, integrity/FK/WAL исправны.

`--proxy` передаёт существующий сетевой транспорт; адрес источника и ответы не
заменяются. API key в окружении отсутствует, проектного `.env` нет. Источник, лимит
200 и требования сценариев не менялись. После 429 broad search/global200/weekly/daily
заново не запрашивались: источник уже доказанно недоступен для текущего initial.
Авторские неуспешные broad-прогоны сохранены как история в [issue-12.md](issue-12.md).

### Отдельный fresh metadata GET

```bash
uv run --locked --group dev python /tmp/opencode/issue12-independent-metadata.py
```

Одна дополнительная ограниченная попытка после завершения Docker live, отдельный
production Collector и пауза 180 s. PaperId берётся из прежней настоящей metadata;
ответ запрашивается заново у Graph API, не из Storage. **Exit 1 / BLOCKED**,
17:34:02–17:37:04 UTC: `GET /papers/fa67ce14393ce96ece7d7732e90f579e23382b21`
вернул HTTP 400 с сохранённым полным JSON-телом **`Semantic Scholar HTTP 429`**.
Raw: `/tmp/opencode/issue12-independent-metadata-20261220-a/report.json`.
Это не повтор broad search и не новый полный live-прогон. Metadata-блокер #11
самостоятельно воспроизведён; дополнительных source-запросов больше не делалось.

## 3. Пять контейнеров на сохранённых настоящих metadata

```bash
uv run --locked --group dev python docs/verification/issue-12-docker-probe.py \
  /tmp/opencode/issue12-independent-saved-20261220-b \
  --saved /tmp/opencode/issue11-independent-live-20261220-c/storage-data/overview.sqlite3 \
  --proxy --port 18813
```

**Exit 0, PASS_SAVED_DATA_ONLY**, 17:29:28–17:33:57 UTC, project
`suplaper-issue12-0b24ec6c9604`. Исходная БД независимого настоящего поиска #11
открыта read-only. В новую Storage через REST переданы только две metadata и
текущая boundary; тексты/анализы/строки/слоты созданы заново. Это не новый поиск.

- Automatic daily n=1 создал один окончательный Blank и строку, одну finished attempt.
- Последовательные остановки Collector/ML сохранили успешный результат и записали
  ошибки ожидающей статьи. Нет ложного успешного анализа.
- При остановленном GUI анализ ожидающей статьи сохранён, публикация не обошла GUI,
  ошибка записана. Возврат GUI при выключенных Collector/ML опубликовал готовое без
  повторной подготовки текста/анализа.
- Реальный PDF заново скачан по source URL; другая статья использовала полный abstract.
- При остановленном Web Master GUI сохранил все 12 полей и удалил другую строку;
  `/cycle` честно вернул 502. У Web Master `/`, `/edit`, `/save`, `/delete` — 404.
- Остановка Storage дала GUI 502; возврат Storage восстановил обслуживание.
- Для каждого из пяти отдельно: SIGTERM PID1 → тот же container ID с ростом
  RestartCount; затем force-recreate, повторные HTTP-циклы и общий stop/start.
  Все таблицы/PDF после ручных действий неизменны, правки и tombstone сохранены.
- Итог: 2 статьи/2 текста/2 анализа/2 durable rows, 1 видимая строка/1 tombstone,
  4 ожидаемые ошибки, один daily slot/finished attempt. SQLite только у Storage,
  PDF только у Collector, lease у Web Master; volumes не пересекаются.

Собственный `/tmp/opencode/issue12-independent-audit.py` независимо открыл retained
SQLite и заново извлёк PDF на хосте: **exit 0**. Табличные digest совпали с runtime,
integrity `ok`, foreign keys `[]`, WAL. PDF: **2 169 905 bytes / 94 695 characters**,
SHA-256 `47b47158046e393e82b70ec8d9c608105e90e202e471a5da0891bd167e1bce9b`;
весь текст равен сохранённому ML-входу. Полный abstract fallback также совпал.
В отдельной backup-копии четыре намеренных SQL-модификации получили именно ошибки
finality guards, а не случайные UNIQUE-ошибки. Не только наличие триггеров проверено.
Обычные предупреждения pypdf/fontTools не подавлялись.

`issue12-independent-package.py` дополнительно сравнил **все 99 установленных .py**
в работающих GUI обоих Docker projects с checkout: точное равенство. Build-source
hashes всех трёх runtime-прогонов тоже совпали, `source_differences=[]`.

## 4. Собственные дополнительные HTTP-controls

```bash
uv run --locked --group dev python /tmp/opencode/issue12-independent-extra.py
```

**Exit 0, PASS_SAVED_PUBLICATION_CONTROLS**, 17:29:02–17:29:04 UTC.
Собственный harness, пять отдельных production Python-процессов и новая SQLite,
реальные TCP-сокеты. Внесены только прежние настоящие metadata; Blank получен от
production ML, результаты подготовлены для узкой проверки публикации. Подготовка
текста/initial/daily этим отдельным control не заявляется.

- Valid publication отправлена настоящим TCP-клиентом, который закрыл соединение,
  не читая ответ. Commit состоялся; последующий retry не создал дубля.
- Одна строка отредактирована, другая удалена. **16 параллельных REST publication
  retries — 16 × HTTP 200**; все десять таблиц остались равны frozen snapshot.
- Неполный HTTP-запрос удержал настоящий однопоточный Web Master. Пока браузерный
  `/cycle` GUI ожидал его, просмотр и сохранение правок через GUI завершились за
  **0.010 s**. После освобождения сокета цикл завершился без deadlock.
- REST form/revise удалённой строки — 404; stale form не вернул строку.
  Web Master не обслуживает UI routes. Все пять процессов штатно вышли с кодом 0.

## 5. Один Bash WSL и монолит

```bash
uv run --locked --group dev python /tmp/opencode/issue12-independent-launch.py
```

**Exit 0, PASS_STARTUP_ONLY**. Harness действительно вызвал из `/tmp/opencode`:

```bash
COMPOSE_PROJECT_NAME=suplaper-issue12-independent-launch-32c0a9f5 \
SUPLAPER_CONFIG=/tmp/opencode/issue12-independent-launch-20261220-a/config.toml \
SUPLAPER_PORT=18814 SEMANTIC_SCHOLAR_TIMEOUT=0.000001 SEMANTIC_SCHOLAR_PAUSE=0 \
  bash /home/user/mediasrc/suplaper/services.sh
```

Без аргументов: production build, ровно пять healthy-сервисов, GUI 200 HTML и
десять автоматически созданных таблиц. Сверхмалый timeout — явный transport fault
для startup-only контроля, **live_source_success=false**. Это не успешный источник.
`bash -n services.sh` также exit 0. Конфигурация существовала, DB заранее не было.

```bash
uv run --locked --group dev python docs/verification/issue-12-monolith-probe.py \
  /tmp/opencode/issue12-independent-monolith-20261220-b \
  /tmp/opencode/issue11-independent-live-20261220-c/storage-data/overview.sqlite3 --proxy
```

**Exit 0, PASS_MONOLITH_SAVED_DATA_ONLY**, 17:29:28–17:30:56 UTC. Новый образ/volume,
один production-only контейнер, UID/GID 10001, automatic daily n=5. Новые PDF/abstract,
два Blank/строки, failures=0, все 12 полей, удаление, finality guards, recreate,
PID1 restart, graceful stop exit 0, stop/start и сохранность постоянных inode.
Собственный read-only audit подтвердил все десять digest и полный PDF-вход.

### История инфраструктурных и harness-сбоев

Первые три Docker-прогона `...-20261220-a` завершились exit 1 **до источника**:
Docker Hub auth-token fetch получил proxy connect timeout при загрузке metadata
`python:3.13-slim-bookworm`. Это не Scholar 429 и не продуктовый дефект. Повторные
сборки `b` и default Bash прошли; ошибка сохранена в raw a, а не названа PASS.

Первый дополнительный package-audit успел проверить live/saved, но запросил уже
удалённый монолитный контейнер и завершился exit 1. Исправлен только временный
harness: финальная завершённая проверка двух ещё работающих packages прошла.
Её результат не заменяет build/lifecycle/audit самого монолита.

## 6. Регрессии, Standards и обязательный gate

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
SUPLAPER_REMOTE=1 uv run --locked --group dev python -m unittest discover -s tests -t . -v
uv run --locked --group dev pyright
git diff --exit-code 60ddf48 -- src/suplaper/workflow/
git diff --check fe59670..HEAD
uv run --locked --group dev python quard/check.py
```

Оба полных набора запущены заново обычным последовательным `unittest discover`,
без исключения модулей или подмены source:

| Набор | Завершённый результат |
| --- | --- |
| Обычный | **Exit 0, 101 tests / 569.931 s, 82 passed + 19 skipped**. |
| `SUPLAPER_REMOTE=1` | **Exit 0, 101 tests / 894.474 s, 82 passed + 19 skipped**. |

**19 явных live skips в каждом наборе не считаются live-PASS.** Remote-набор
проверяет обе очереди, seven-day/Jan 1, недобор, durable membership через SIGKILL,
ошибки записи/публикации, полный текст, strict schema и ручные действия через HTTP;
низкоуровневые SQL/clock/Results-регрессии не выдаются за новый поиск.

Обязательный **Quard: exit 0, 0 diagnostics, 7.333 s**;
raw `.quard/reports/20261220T174310Z-73713dba/raw/`. Финальные `git diff --check`
и staged diff-check также exit 0. Диагностики не подавлялись, правила не ослаблялись.
Pyright — **exit 0, 0 errors/warnings**. Весь `workflow/` и прежние Python-порты
неизменны относительно `60ddf48`; Dockerfile, monolith Compose, зависимости и Quard
не менялись в #12. Изменение assertion причины публикации проверено: теперь считаются
обе ошибки с исходной причиной, их полные service URL допустимы; counts/finality не ослаблены.

**Standards:** новых блокирующих нарушений при review diff не найдено. `Concurrent`
расширяет настоящую внешнюю WSGI/socketserver-границу; остальные новые объекты реализуют
прежние Protocol. Signal/shutdown находится на ресурсной границе, вне workflow.
Остаточные H2/H3 из [session-review](session-review.md) сохраняются. Неблокирующий
smell: повтор сборки `Html` в `overview`/`publication` и service wiring; предлагаемый
отдельный issue — «Сократить повторение сборки REST-портов и service Compose».
Тикет не создавался, рефакторинг в приёмку не включён.

## 7. Что осталось и состояние issues

Для ACCEPT #12 ещё нужны на той же пятисервисной сборке и настоящем источнике:

1. Единый завершённый fresh Docker-probe: новый search→text→remote Blank→GUI,
   все дальнейшие controls и отдельный успешный metadata GET.
2. Свежий independent global200 oracle по нескольким фразам, union/dedup и
   freshest200 **до записи**, включая запрет 201-й записи; initial не уменьшать.
3. Настоящие unlimited weekly/catchup (>200 кандидатов), live daily с обеими
   очередями и полный remote external набор со всеми live-сценариями.
4. Завершение отдельного metadata-критерия #11; его OPEN-статус не скрывать.

Точные команды полного remote-набора и selection-probe остаются в
[авторском отчёте](issue-12.md#воспроизведение-полного-external-remote-набора).
Отказ API не указывает на доказанный продуктовый дефект, но не позволяет ослабить
AC5/AC7. После разумной ограниченной попытки бесконечных source retries нет.

**GitHub: #12 OPEN, #11 OPEN, #10 CLOSED, #1 OPEN.** Этот отчёт и локальный статус
публикуются отдельным commit, затем объяснение BLOCKED — комментарием #12.
Закрытие и push не выполняются.

## Raw evidence

- `/tmp/opencode/issue12-independent-{live,saved,monolith}-20261220-b/`:
  `report.json`, `commands.log`, новые конфигурации и остановленные данные.
  Runner-команды/exit/timestamps — соседние `issue12-independent-*-b.{json,log}`.
- Ошибки первых builds — одноимённые `...-20261220-a` и runner `.json/.log` без `-b`.
- Startup — `/tmp/opencode/issue12-independent-launch-20261220-a/{report.json,commands.log}`.
- Собственные controls — `/tmp/opencode/issue12-independent-extra-20261220-a/`.
- Metadata — `/tmp/opencode/issue12-independent-metadata-20261220-a/`.
- Read-only audit — `/tmp/opencode/issue12-independent-audit.json`, script `.py`,
  runner `/tmp/opencode/issue12-independent-audit-run.{json,log}`.
- Installed source hashes — `/tmp/opencode/issue12-independent-package.json`.
- Полные suites — `/tmp/opencode/issue12-independent-{local,remote}.{json,log}`.
- Все harness scripts — `/tmp/opencode/issue12-independent-*.py`; runner только
  записывает subprocess command/exit/log, не меняет тесты или окружение источника.

Контейнеры/volumes/сети и уникальные images обоих b projects удалены в finally;
default startup project также удалён. Сохранены только evidence и заранее
существовавший общий image `suplaper-micro:local`. Пользовательские данные не использованы.
