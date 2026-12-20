# #9: Docker runtime выполнен

Актуальное решение: [свежий независимый ACCEPT, #9 ready to close](issue-9-docker-independent.md).
Ниже сохранён авторский отчёт и результаты до этой приёмки.

Дата: 2026-12-20. Checkout: `56cfb6daf1800853a01eeadb65cb63f5294278b7`.
Один агент, без делегирования. Повторно прочитаны правила, glossary, deployment,
contracts и README; `gh issue view 9/1 ... --json number,title,body,labels,comments`
получил соответственно два комментария и пустой массив. Issues не изменялись.

**Результат по совокупности проверок: Docker runtime PASS, передано на fresh acceptance.**
Реальный live-сбор и проверки жизненного цикла разделены ниже. Промежуточные ошибки
не объявлены успешными прогонами. Production-код, Dockerfile, Compose и зависимости
не менялись. Engine и его настройки не менялись.

## Среда и сборка

- Linux `docker` теперь работает непосредственно из WSL: Client/Engine `28.5.1`,
  Server Docker Desktop `4.48.0`, `linux/amd64`; Compose `v2.40.2-desktop.1`.
- Первый `build` действительно скачал base images, выполнил apt/user creation и
  `uv sync --locked --no-dev --no-editable`: установлены только `pypdf==6.21.4`
  и `suplaper==0.1.0`. Последующие сборки этого checkout использовали BuildKit cache.
- Python `3.13.18`, UID/GID `10001`, production CLI PID1. Импорт из
  `/app/.venv/lib/python3.13/site-packages/suplaper/__init__.py`; `/app/src` отсутствует.
- Один сервис `monolith`, один application image, один работающий контейнер.
  Отдельные project/image/volume, `127.0.0.1:18749 → 8000`, TOML read-only.
  Override менял только уникальное имя image и окружение прокси, не исходники/wiring.
- При прямом запросе из контейнера API ответил `403 Forbidden`. В WSL уже настроен
  HTTPS-прокси; его передача **только тестовому сервису** позволила production
  `urllib` обратиться к настоящему Semantic Scholar и PLOS. Ключ API не использовался.
  Credentials не включены в evidence; финальный probe запрашивает только разрешённые
  поля `docker inspect`, никогда `Config.Env`. Неотфильтрованные временные логи удалены.

## Live в Docker — отдельно от сохранённых данных

Production automatic startup на пустом named volume, без SQL/bootstrap через GUI:

```text
papers=2, unique=2, texts=2, analyses=2, rows=2, failures=0
oldest=2025-08-12, newest=2025-10-16
boundary=2026-12-20T13:57:17.868777+00:00
daily=2026-12-20T04:00:00+00:00
daily_slots=1, daily_attempts=2, both finished
```

Один узкий OR-запрос, не подмена источника:

```text
"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"
```

| Статья | Сохранённый ML-вход | Результат |
| --- | --- | --- |
| `00490bf4b6773493772569ce0c8a549534fa6fb5` | Все страницы настоящего PLOS PDF, 94 695 символов; аннотация отдельно — 1 621 | Production Blank: 11 пустых строк, публикация |
| `fa67ce14393ce96ece7d7732e90f579e23382b21` | Настоящая аннотация, 1 847 символов; `openAccessPdf.url` пуст | Production Blank: 11 пустых строк, публикация |

PDF скачан из `openAccessPdf.url` настоящего ответа:
`https://journals.plos.org/digitalhealth/article/file?id=10.1371/journal.pdig.0001242&type=printable`.
Независимый проход `PdfReader` по всем страницам полностью совпал с
сохранённым `texts.content`. Размер PDF — 2 169 905 байт, SHA-256:
`47b47158046e393e82b70ec8d9c608105e90e202e471a5da0891bd167e1bce9b`.

Через настоящий HTTP: обе формы сначала пусты; у PLOS-строки изменены **все 12**
полей на разные значения с кириллицей, `<>&"`, newline и `+%`. Вторая строка удалена.
GET формы проверил точное восстановление значений; POST вернули `303 Location: /`.
Проверены recreate, повторный `/cycle`, автоматический restart PID1 и сохранность.
Исходные metadata/abstract/text/analysis/added, boundary и daily не изменились.
Видима только PLOS-строка; обе исходные статьи, два результата, две публикации и
одна deletion сохранены. Четыре SQLite-триггера запрещали новую подготовку текста
и запись анализа успешных статей; `failures` осталась пустой.

## Docker lifecycle на тех же сохранённых live-данных

Live-прогон `f47b` уже проверил recreate, repeat cycle, рост RestartCount и штатный
stop, но завершился **exit 1** на ошибке probe: у установленного Compose команда
`start` не принимает `--wait`. Исправлен только probe: `start`, затем опрос inspect/HTTP.
Чтобы не тратить API-квоту на повторный поиск, дальнейшие проверки использовали
сохранённую после stop копию **того же** `/data`. Это не новый live-сбор и не fake
статей: перед продолжением сравнены все таблицы и PDF с live snapshot.

Финальный прогон `b69d` — **exit 0**:

- Сборка того же production checkout, восстановление изолированной копии в новый
  named volume; краткоживущий `compose run --rm` использован только для загрузки
  архива, до запуска монолита. В рабочем состоянии ровно один сервис/container/image.
- `up --force-recreate`: ID `2a97e288d350… → f7e78e277aeb…`, image неизменен:
  `sha256:d147f45c0bfefbb8b60d06762746a1df94acea2a09cd6d2d085a284bec4f9ec0`.
  Named volume `suplaper-issue9-20261220-b69d_data` тот же, TOML read-only.
- Самостоятельный выход PID1 через `docker exec ... os.kill(1, signal.SIGTERM)`:
  тот же ID `f7e78e277aeb…`, `RestartCount 0 → 1`, снова `running/healthy`, HTTP 200.
  Docker events: `die(exitCode=0) → start`, без daemon stop/kill между ними.
  Runtime policy — `unless-stopped`, `MaximumRetryCount=0`.
- `compose stop`: SIGTERM (`signal=15` в events), `exitCode=0`, `OOMKilled=false`,
  1.625 s при разрешённых 300 s. Явно остановленный контейнер остался остановлен;
  `compose start` вернул GUI и `healthy`.
- После каждого шага и `/cycle` совпали хеши всех **10 таблиц** и PDF; правки
  сохранились, удалённая строка не вернулась, новых failures/ML-результатов нет.
  `PRAGMA integrity_check = ok`, `foreign_key_check = []`, journal mode `wal`.
- `/data` содержит DB, PDF, WAL/SHM и `overview.daily.lock`. До recreate WAL был
  366 712 байт, SHM 32 768; после штатного checkpoint WAL может быть пуст/отсутствовать.
  В финальном volume inode DB `8409`, PDF directory `8399`, lock `8393` не изменились
  через recreate/restart/stop/start. Все принадлежат UID/GID 10001.

Первоначальный `os.kill(1, 9)` из того же PID namespace оказался no-op для namespace
init: процесс остался жив, RestartCount не вырос; это **не** засчитано как restart.
Проверка выше использует установленный production SIGTERM handler. Насильственный
SIGKILL/recovery остаётся покрыт прежними WSL-регрессиями #8; здесь он не заявлен.
Reboot VDS/Engine не выполнялся: для #9 проверены runtime policy и существующая
инструкция systemd, VDS не требуется.

## Точные команды и воспроизведение

Все команды выполнялись из корня checkout. Первый build/up:

```bash
export SUPLAPER_CONFIG=/tmp/opencode/issue9-docker/config.toml
export SUPLAPER_PORT=18749 SEMANTIC_SCHOLAR_PAUSE=120
docker compose -p suplaper-issue9-20261220-c14e \
  -f compose.yaml -f /tmp/opencode/issue9-docker/override.yaml config --quiet
docker compose -p suplaper-issue9-20261220-c14e \
  -f compose.yaml -f /tmp/opencode/issue9-docker/override.yaml build --progress plain
docker compose -p suplaper-issue9-20261220-c14e \
  -f compose.yaml -f /tmp/opencode/issue9-docker/override.yaml up -d --no-build
```

Все три exit 0. Немедленный curl до готовности сокета дал connection reset;
следующий GET и healthcheck — 200/HTML. Автосбор этого первого контейнера дал 403,
поэтому initial не был засчитан. Скрипт хранит исключения и не превращает их в skip.

| Project suffix | Каталог под `/tmp/opencode/` | Результат команды probe |
| --- | --- | --- |
| `c14e` | `issue9-docker` | exit 1: API 403, без прокси |
| `d25f` | `issue9-docker-proxy` | live/PDF/edit/delete/recreate PASS; exit 1: no-op SIGKILL, RestartCount=0 |
| `e36a` | `issue9-docker-final` | exit 1: новый API 429 — FAIL, не skip |
| `f47b` | `issue9-docker-retry` | live/recreate/PID1 restart/stop PASS; exit 1: неподдерживаемый флаг probe |
| `a58c` | `issue9-docker-continuation` | exit 0: lifecycle на сохранённых live-данных |
| `b69d` | `issue9-docker-proof` | exit 0: lifecycle и безопасный полный command log |

Между `e36a` и `f47b` выдержаны явные 120 s, затем ещё 120 s production-паузы
перед единственным поиском. Всего четыре поисковых обращения: 403, success, 429,
success. Продолжения `a58c`/`b69d` источник не вызывали.

```bash
# Live-прогон f47b; тогда probe ещё содержал неподдерживаемый start --wait.
sleep 120
uv run --locked --group dev python docs/verification/issue-9-docker-probe.py \
  /tmp/opencode/issue9-docker-retry --project suplaper-issue9-20261220-f47b --proxy

# Финальный успешный runtime-прогон, без нового поиска.
uv run --locked --group dev python docs/verification/issue-9-docker-probe.py \
  /tmp/opencode/issue9-docker-proof --project suplaper-issue9-20261220-b69d \
  --proxy --resume /tmp/opencode/issue9-docker-retry

# Для fresh acceptance — новая пустая база, исправленный полный сценарий.
uv run --locked --group dev python docs/verification/issue-9-docker-probe.py \
  /tmp/opencode/issue9-fresh --proxy
```

Последняя команда — инструкция для нового прогона, не утверждение, что вся новая
версия probe уже прошла fresh live одним вызовом. `--proxy` передаёт существующие
HTTP_PROXY/HTTPS_PROXY только в тестовый Compose; без прокси опустите этот флаг.
Скрипт сам создаёт config/override, делает build/up, HTTP-сценарий и specific-project
cleanup в `finally`. Имена проекта/image уникальны; порт заменяется через `--port`.

Постоянное evidence: [probe](issue-9-docker-probe.py), [сводка JSON](issue-9-docker-results.json).
Полные snapshots: `issue9-docker-retry/report.json` и `issue9-docker-proof/report.json`
под `/tmp/opencode/`. Безопасный build/inspect/events/HTTP diagnostic log:
`/tmp/opencode/issue9-docker-proof/commands.log`. Полная DB/PDF/lock:
`/tmp/opencode/issue9-docker-retry/failed-data/` и
`/tmp/opencode/issue9-docker-proof/retained-data/`. Это evidence, не запущенный сборщик.

## Локальная SIGTERM-регрессия и Quard — отдельно

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_termination_finishes_current_portion_before_restart -v
uv run --locked --group dev python quard/check.py
git diff --check
git diff 56cfb6d -- src Dockerfile compose.yaml uv.lock pyproject.toml
git diff 6c17889 -- src/suplaper/workflow/master.py
```

Целевая WSL-регрессия: **exit 0**, `Ran 1 test in 5.749s`, `OK`. Это настоящий
удерживаемый локальный PDF-сокет, SQLite и процесс: SIGTERM дожидается публикации
текущей порции. Это fixture, не новый live Semantic Scholar и не Docker-проверка.
Quard: **exit 0, 0 diagnostics**. Полный suite не повторялся: production changes нет.
Оба production/Master diff пусты; diff check чист.

## Покрытие AC #9

| AC | Доказательство | Состояние |
| --- | --- | --- |
| 1: 5 компонентов, один image/container, Python contracts | Production image/CLI, Blank, Collector → SQLite → Master → HTML; topology; contracts.md | PASS |
| 2: общий Compose, автоматические DB/таблицы | Live startup на пустом named volume, HTTP без ручного bootstrap | PASS |
| 3: persistence, initial, schedule | Автосбор + завершённый daily slot/attempts; recreate и хеши DB/PDF/lock; прежняя приёмка расписания #7/#8 | PASS |
| 4: autostart, Docker после VDS reboot | Runtime unless-stopped, RestartCount 0→1, HTTP recovery; systemd-инструкции deployment.md | PASS |
| 5: config/lifecycle/data/SSH | deployment.md и README; CLI-команды проверены | PASS |
| 6: полный реальный WSL-путь | Новый Docker live-путь выше + прежний принятый WSL-путь | PASS |
| 7: реальные ресурсы/изоляция/честные ошибки | SQLite/PDF/TCP, отдельные volumes; 403/429 явно FAIL | PASS |
| 8: baseline REST без изменения Master | contracts.md; diff Master пуст | PASS |
| 9: правила/Quard | Обязательный gate exit 0, 0 diagnostics | PASS |

## Очистка

Каждый из шести проектов удалён строго своим `compose -p ... down --volumes
--remove-orphans`, затем удалён только его уникальный image tag. Project-filtered
проверки containers/volumes/networks вернули пустые строки, `image_removed=true`.
Финальные `docker ps -a`, `docker volume ls`, Compose-labelled networks и image list
пусты. Пользовательских ресурсов в начале не было; global prune/cleanup не было.
Engine не перезапускался, image не пушился, фонового live-сбора не осталось.
Незавершённых runtime-блокеров нет; issue #9 остаётся OPEN для свежего приёмщика.
