# Проверка #9: готовый к развёртыванию монолит

## Актуальное состояние после запуска Engine

**Независимый ACCEPT, все AC1–9; #9 OPEN, ready to close.**
[Свежая приёмка Docker/live, provenance, команды и evidence](issue-9-docker-independent.md).
Предыдущая авторская проверка:
Сборка текущего checkout, live Semantic Scholar/PDF/abstract/Blank/HTTP, named volume,
recreate, runtime restart policy и graceful stop/start выполнены.
[Новый отчёт, команды, ошибки и границы доказательств](issue-9-docker.md),
[repro probe](issue-9-docker-probe.py), [JSON evidence](issue-9-docker-results.json).

## Первоначальная проверка — исторический отчёт до доступности Engine

Дата: 2026-12-20. Исходный commit: `6c17889`.
Работа выполнена одним агентом, без субагентов и делегирования.
Прочитаны AGENTS.md, CODING_STANDARDS.md, domain.md, GLOSSARY.md и issue-tracker.md;
ADR отсутствуют. #9 и #1 получены через `gh` вместе с comments: оба массива пусты.
Issues не изменялись. Результаты прежних #2–8 не подменяют проверки этой сессии.

### Итог

- **Код и локальный Python runtime: PASS.** Контейнерные артефакты, эксплуатационная
  документация, Python baseline и обработка SIGTERM реализованы. Обязательный Quard
  проходит без диагностик и без изменений checker-конфигурации.
- **Полная live-цепочка в WSL: PASS** во второй отдельной попытке. Настоящий Semantic
  Scholar → настоящий PDF/аннотация → production `Blank` → публикация → правка →
  рестарт → удаление → рестарт → повторный HTTP-цикл и сохранность данных.
  Первая попытка с HTTP 429 была ошибкой и не засчитана.
- **Docker runtime: BLOCKED.** Compose CLI доступен через Windows, engine недоступен.
  Образ не собран, контейнер не запущен. Работа пяти компонентов в образе,
  recreate/volume/restart policy на Docker требуют runtime-приёмки после восстановления
  engine. Статический `compose config` и Python-проверки её не заменяют.
- **Полная приёмка всех критериев #9 пока заблокирована Docker runtime.**

### Изменения

- `Dockerfile`: multi-stage образ Python 3.13, uv 0.13.1, установка из `uv.lock`
  без dev/editable, tzdata/CA certificates, UID/GID 10001, exec entrypoint,
  HTTP-healthcheck. Все пять компонентов собираются обычным production CLI.
- `compose.yaml`: один `monolith`, read-only TOML, named volume `/data` для
  SQLite/WAL/SHM/PDF, loopback-порт, `unless-stopped`, 5 минут на остановку,
  ограниченные JSON-логи. Схема и автосбор не требуют ручного SQL.
- Контейнерный TOML, `.env.example`, allowlist `.dockerignore`, исключение `.env`
  из Git. Ключ и пользовательские данные не входят в build context.
- CLI переводит SIGTERM в штатное завершение с ожиданием текущей фоновой операции.
  HTTP-регрессия до исправления потеряла публикацию; после исправления она сохранена.
- `docs/deployment.md`: конфигурация, команды жизненного цикла, данные, backup/restore,
  systemd/Docker после reboot VDS, SSH-туннель и изолированная Docker-приёмка.
- `docs/contracts.md`: пять компонентов, операции, атомарность, ошибки и окончательность
  анализа зафиксированы как baseline будущих REST-адаптеров.
  `src/suplaper/workflow/master.py` не изменялся относительно `6c17889`.

### Покрытие критериев

| Критерий #9 | Доказательство | Состояние |
| --- | --- | --- |
| Пять компонентов в одном image/container, Python-контракты | Одна сборка production CLI; baseline; полный live-путь в одном процессе | Python PASS; image/container BLOCKED |
| Один Compose, автосоздание DB/таблиц | Единственный сервис; локальные startup HTTP-тесты и live automatic CLI | Python PASS; Compose runtime BLOCKED |
| Persistent SQLite/PDF, initial и расписание | Named volume; live два automatic-рестарта, неизменные boundary/daily, metadata/text/analysis/added и байты PDF | Python PASS; recreate volume BLOCKED |
| Автовозобновление, VDS reboot | `unless-stopped`, SIGTERM; инструкции systemd и проверка restart count | SIGTERM PASS; Docker policy runtime BLOCKED |
| Конфигурация/управление/данные/SSH GUI | `docs/deployment.md`, примеры и ссылки README | Документировано; VDS не требовался |
| Полная локальная WSL live-цепочка | Вторая отдельная попытка нового HTTP-сценария — exit 0 | PASS |
| Реальные ресурсы и отдельные данные | TemporaryDirectory, настоящий TCP/SQLite/файлы, production source и Blank; первый 429 дал ERROR | PASS |
| Baseline для REST без изменения Master | `docs/contracts.md`; diff Master пуст | PASS |
| Правила и Quard | Обязательный gate exit 0, 0 diagnostics | PASS |

Процент покрытия строк/ветвей **не измерялся**. Полный локальный набор:
66 обнаруженных тестов, 48 выполненных успешно, 18 явно пропущенных live.
Отдельно успешно выполнен новый live-сценарий. Старые live-сценарии #3/#5/#8
повторно не запускались: новый сценарий использовал один узкий OR-запрос вместо
полного API-набора. Их независимые блокеры не переоценивались.

### Локальные команды и результаты

Все команды — из `/home/user/mediasrc/suplaper`, кроме явно абсолютного Python.

```bash
gh issue view 9 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
```

Обе exit 0, `comments: []`.

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

Exit 0: `Ran 66 tests in 346.684s`, `OK (skipped=18)`.
Включены HTTP-проверки схемы/таблицы, PDF/fallback, обоих видов очередей,
расписания/DST, ошибок, правок/удаления, SIGKILL и рестартов.

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_termination_finishes_current_portion_before_restart -v
```

Последний целевой запуск: exit 0, 1 тест, 2.180 s.
Настоящий удерживаемый PDF-сокет остаётся занят при SIGTERM; через секунду отдаёт
PDF. Процесс должен дождаться окончания порции; новый процесс видит строку по HTTP.
На исходном CLI тот же тест (тогда временно размещённый в `test_monolith.TestMonolith`)
дал exit 1 / FAIL за 2.221 s: `(True, [])` вместо `(True, ['article'])`.
Тест перенесён в существующий `TestApplication` согласно checker test-placement.

```bash
UV_PROJECT_ENVIRONMENT=/tmp/opencode/issue9-package \
  uv sync --locked --no-dev --no-editable
/tmp/opencode/issue9-package/bin/python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_termination_finishes_current_portion_before_restart -v
/tmp/opencode/issue9-package/bin/python -c "import importlib.metadata, suplaper; print('installed:', suplaper.__file__); print('distributions:', sorted(d.metadata['Name'] for d in importlib.metadata.distributions()))"
```

Все exit 0. Новая изолированная production-установка содержит только `pypdf==6.21.4`
и `suplaper==0.1.0`. HTTP-тест — OK, 2.881 s. Импорт:
`/tmp/opencode/issue9-package/lib/python3.13/site-packages/suplaper/__init__.py`.
Это настоящий Python runtime установленного пакета, **не** Docker image runtime.

```bash
uv run --locked --group dev pyright
uv run --locked --group dev python quard/check.py
git diff --check
git diff -- src/suplaper/workflow/master.py
```

Pyright — exit 0, `0 errors, 0 warnings, 0 informations`.
Quard после исправления размещения и форматирования тестов — exit 0,
`PASSED: 0 diagnostics`, 7.022 s. Промежуточные диагностические прогоны не считались
успехом; checker-код, pins, лимиты и подавления не менялись.
`git diff --check` — exit 0; diff Master пуст.

### Live отдельно

Первая попытка до переноса теста в существующий `TestApplication`:

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_monolith.TestMonolith.test_live_automatic_monolith_preserves_pdf_edits_and_deletion -v
```

Exit 1, 61.640 s, `FAILED (errors=1)`:
`Background work failed: Semantic Scholar HTTP 429: Too Many Requests`.
Ошибку поднял polling completion; она не превращалась в skip или пустую успешную подборку.
До второй попытки прошёл полный offline-набор (~6 минут).

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=120 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_live_automatic_monolith_preserves_pdf_edits_and_deletion -v
```

Exit 0, `Ran 1 test in 131.721s`, `OK`. Стандартный узкий запрос:

```text
"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"
```

Результат до и после двух автоматических перезапусков:

```text
papers=2, unique=2, analyses=2, rows=2, failures=0
boundary=2026-12-20T09:47:09.328821+00:00
daily=2026-12-20T04:00:00+00:00
oldest=2025-08-12
PDF 00490bf4b6773493772569ce0c8a549534fa6fb5: 94695 characters
visible after deletion=['00490bf4b6773493772569ce0c8a549534fa6fb5']
```

Источник не подменялся. PDF скачан production Collector по `openAccessPdf.url`
из настоящих метаданных: PLOS,
`https://journals.plos.org/digitalhealth/article/file?id=10.1371/journal.pdig.0001242&type=printable`.
Извлечённый текст всех страниц независимо сверён с сохранённым полным текстом.
Все 11 полей исходного анализа и комментарий в HTTP-формах были пустыми.
Все редактируемые поля изменены с кириллицей и HTML-символами; они пережили рестарты.
Удалённая строка не вернулась после рестарта и `POST /cycle`.
Сохранённые metadata/abstract/text/result/added и байты PDF не изменились.
SQLite-триггеры запрещали повторную подготовку и анализ успешных статей.
Предупреждения pypdf о необязательном fontTools не помешали извлечению; источник,
PDF-ссылка и данные вручную не менялись.

### Docker / Compose runtime отдельно

Среда: WSL2 Ubuntu, kernel `6.18.58.1-microsoft-standard-WSL2`, обычный UID 1000.
Найдены Windows Docker CLI 28.5.1 и Compose v2.40.2-desktop.1; Linux `docker`
является WSL-wrapper, сообщающим об отключённой integration.

Точные команды диагностики и exit codes:

| Команда | Exit | Результат |
| --- | --- | --- |
| `docker version` | 1 | WSL integration не включена |
| `docker compose version` | 1 | Тот же WSL-wrapper |
| `docker.exe version` | 1 | Client найден; Server отсутствует, pipe `dockerDesktopLinuxEngine` не найден |
| `docker.exe compose version` | 0 | `v2.40.2-desktop.1` |
| `docker.exe --context default version` | 1 | Pipe `docker_engine` тоже отсутствует |
| `docker.exe desktop status` | 1 | Не может получить статус |
| `docker.exe desktop start --timeout 120` | 0 | Сообщает `already running`; последующие version/status всё равно ошибочны |

`wsl.exe --list --verbose` первоначально показал `docker-desktop Stopped`.
Безопасный `wsl.exe --distribution docker-desktop --exec /bin/sh -c 'command -v dockerd; command -v docker; ls /run /var/run'`
нашёл только `/usr/local/bin/docker`, без dockerd/socket. Linux `dockerd`, containerd,
Podman, nerdctl, Buildah, runc, rootlesskit, slirp4netns и fuse-overlayfs не найдены;
`systemctl is-active docker` → `inactive`. `/run/docker.sock` и Docker WSL mount
отсутствуют. User/mount namespaces доступны (`unshare ...` exit 0), но сами по себе
не предоставляют container runtime. Системные службы, пакеты и настройки не менялись.

Проверены существующий Windows Compose и UNC-путь к текущему checkout:

```bash
docker.exe compose -f "$(wslpath -w /home/user/mediasrc/suplaper/compose.yaml)" config --quiet
docker.exe compose -f "$(wslpath -w /home/user/mediasrc/suplaper/compose.yaml)" build
docker.exe compose -f "$(wslpath -w /home/user/mediasrc/suplaper/compose.yaml)" up --build -d
```

- `config --quiet`: exit 0 — **только статическая валидация Compose**.
- `build`: exit 1, `Head ... dockerDesktopLinuxEngine/_ping: ... file specified`.
- `up --build -d`: exit 1, невозможен доступ к image через тот же отсутствующий pipe.
- Запущенных тестовых контейнеров/volumes этой задачи нет; recreate, restart policy,
  healthcheck внутри контейнера, права named volume и reboot VDS **не выполнены**.

Нужен работающий Docker Engine и WSL integration либо восстановленный Desktop engine.
После этого — build/up и изолированная HTTP-приёмка с recreate и проверкой restart count
по `docs/deployment.md`. Python live и упаковка уже проверены, но не закрывают этот блокер.

### Наблюдения

Ранее отмеченный smell: Master перечитывает все статьи для восстановления публикаций.
Кандидат для отдельной будущей задачи — выборка неопубликованных готовых результатов;
baseline в этой работе сохранён без такого рефакторинга.
