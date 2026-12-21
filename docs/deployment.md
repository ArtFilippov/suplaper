# Монолит на WSL/VDS и REST-сервисы в WSL

Один образ, один контейнер `monolith`: Collector (Semantic Scholar и PDF), Storage
(SQLite), ML service (brail, `gpt-6-luna` / `low`), Web Master и Python GUI (серверный HTML).
Сборка и все внутренние вызовы — Python; браузер обращается прямо к GUI.
[Baseline контрактов](contracts.md). Конфигурация проверяется до открытия HTTP-сокета.

## Конфигурация

Нужны Docker Engine с Compose v2, доступ по HTTPS к Semantic Scholar и сайтам PDF,
а также [OAuth OpenCode для brail](ml.md#подготовка-и-авторизация).
В WSL включите Docker Desktop → Settings → Resources → WSL integration для своей
дистрибуции либо используйте Docker Engine внутри WSL. Проверка готовности:

```bash
docker version                 # Обязательна секция Server, одной Client недостаточно.
docker compose version
```

Из корня репозитория:

```bash
cp config.docker.example.toml config.toml
cp .env.example .env
chmod 644 config.toml
```

Пример содержит три запроса об обнаружении AI-изображений. Заполните `queries`
своей темой и остальные параметры; `SUPLAPER_DOMAIN` задаёт область анализа отдельно.
Настройте OAuth-каталог и UID/GID в `.env` по руководству ML. Для локального запуска через
Python используйте **config.example.toml**: там `127.0.0.1` и относительная база.
Для Compose используйте **config.docker.example.toml**: там `0.0.0.0:8000` внутри
контейнера и `/data/overview.sqlite3`. Эти три значения оставляйте для Compose;
внешний порт меняется через `SUPLAPER_PORT`, а не `port` в TOML.

| TOML | Значение |
| --- | --- |
| `queries` | Непустой список непустых bulk search фраз. Кавычки внутри строки — точная фраза; `\|` объединяет альтернативы. |
| `database` | Файл SQLite; относительные пути отсчитываются от TOML. Для контейнера — `/data/overview.sqlite3`. |
| `host`, `port` | Адрес HTTP внутри процесса. В контейнере — `0.0.0.0`, `8000`. |
| `n` | Положительная отдельная суточная квота свежих и исторических статей. |
| `weekly_day` | `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun`. |
| `weekly_time`, `daily_time` | Локальные времена `HH:MM`. |
| `timezone` | IANA, например `Europe/Moscow` или `UTC`; образ содержит tzdata. |

`.env` используется Compose и исключён из Git и Docker build context:

| Переменная | По умолчанию в Compose | Значение |
| --- | --- | --- |
| `SEMANTIC_SCHOLAR_API_KEY` | пусто | При наличии — ключ настоящего API. |
| `SEMANTIC_SCHOLAR_PAUSE` | `60` | Секунды перед каждым API-запросом; скрытых повторов внутри поиска нет. |
| `SEMANTIC_SCHOLAR_TIMEOUT` | `40` | Тайм-аут одного API-запроса, секунды. PDF имеет отдельный тайм-аут 40 секунд. |
| `SUPLAPER_PORT` | `8000` | Порт на loopback **хоста**. |
| `SUPLAPER_CONFIG` | `./config.toml` | Путь к существующему TOML на хосте, read-only mount. |

В Python-режиме значения API берутся из окружения процесса, `.env` автоматически
не читается; пауза по умолчанию там 1 секунда. Параметры конфигурации читаются при
старте: после правки TOML нужен restart, после правки `.env` — `up -d`.

## Запуск и управление

```bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 -f monolith
curl --fail-with-body http://127.0.0.1:8000/

docker compose stop           # Штатная остановка.
docker compose start          # Запуск остановленного контейнера.
docker compose restart        # Перезапуск с тем же окружением.
docker compose up -d           # Применение нового .env/Compose, при необходимости пересоздание.
docker compose up --build -d --force-recreate  # Новая версия образа, прежние данные.
docker compose down           # Удаление контейнера/сети; named volume сохраняется.
```

Никаких SQL-команд или подготовки в GUI не нужно. Каталог `/data`, база, таблицы,
первоначальная подборка и расписание инициализируются автоматически. Образ работает
под UID/GID владельца OAuth-файла (`SUPLAPER_UID`/`SUPLAPER_GID`, по умолчанию 1000);
Docker инициализирует named volume из принадлежащего этому UID
каталога. Checkout `src/`, локальная конфигурация, ключи, тесты и dev-зависимости в
финальный образ отдельно не копируются; приложение и `pypdf` установлены из
`uv.lock` без editable-install.

Существующий volume от прежнего UID 10001 сохраняется. При переходе на другой UID
сначала сделайте резервную копию по разделу ниже, затем при остановленном приложении
измените владельца **его прежнего** `/data`, не удаляя базу:

```bash
docker compose stop
docker compose run --rm --no-deps --user 0:0 --entrypoint chown monolith \
  -R "${SUPLAPER_UID:-1000}:${SUPLAPER_GID:-1000}" /data
docker compose up --build -d
```

Переменные в этой shell-команде должны совпадать с `.env`. Для двухконтейнерного
варианта выполните аналогичную операцию для `storage:/data` и `application:/data`
через `-f compose.storage.yaml`. Четырёх/пятисервисные volume сохраняют UID 10001.

Первоначальный сбор выполняется сразу в фоне, затем актуальная суточная порция.
После рестарта сохранённые граница поиска и суточный слот определяют, что продолжать;
догоняющий недельный поиск не ограничен initial-лимитом 200. Правила очередей, DST,
повторов статей и ошибок описаны в [README](../README.md#автоматическая-работа).

Healthcheck запрашивает настоящий `GET /`, требует HTTP 200 и HTML-таблицу.
`healthy` означает доступность GUI/SQLite, **не** успешный сбор: проверьте stderr и
состояние данных. Ошибка Semantic Scholar, включая 429, не завершает initial и не
двигает границу. Планировщик повторяет незавершённую работу на следующем опросе
(60 секунд плюс пауза API). При длительном 429 увеличьте паузу или используйте ключ.

SIGTERM и Ctrl+C закрывают HTTP и дожидаются текущей фоновой операции; Compose даёт
на это 5 минут. Если операция не закончилась, Docker применит SIGKILL: SQLite
откатит незавершённую транзакцию, следующий запуск продолжит незавершённый слот.
Уже закоммиченные результаты, публикации, ошибки и ручные действия сохраняются.

## Постоянные данные и резервная копия

Compose volume `<project>_data` содержит:

- `overview.sqlite3`, при работающей SQLite также `overview.sqlite3-wal` и `-shm`;
- `overview.pdfs/paper-<paperId>.pdf` — скачанные PDF;
- `overview.daily.lock` — файл межпроцессного lease суточного слота; сохраняйте
  вместе со всем `/data`, не заменяя его во время работы.

В SQLite сохраняются исходные статьи, аннотации, выбранные тексты, окончательные
результаты анализа, строки с правками, удаления, ошибки, граница поиска и суточный
слот с зафиксированной выборкой и состояниями попыток. Скачанные PDF не заменяют
сохранённые тексты/результаты. Пересоздание контейнера
не затрагивает volume. Сохраняйте Compose project name и каталог запуска; для другого
каталога явно используйте прежнее `docker compose -p <project> ...`.

Для согласованной копии остановите монолит и архивируйте **весь** `/data`, включая
WAL, если он остался. Каталог для архива на хосте должен существовать:

```bash
docker compose stop
docker compose run --rm -T --no-deps --entrypoint tar monolith \
  -C /data -czf - . > /srv/backups/suplaper-data.tar.gz
docker compose start
```

Восстановление — в пустой volume при остановленном монолите тем же образом и UID:

```bash
docker compose run --rm -T --no-deps --entrypoint tar monolith \
  -C /data -xzf - < /srv/backups/suplaper-data.tar.gz
docker compose up -d
```

Для обычных stop/restart/update не используйте `down -v`: это удаляет данные.

## VDS после reboot и SSH-туннель

На VDS с systemd после установки Docker Engine включите сервисы:

```bash
sudo systemctl enable --now docker.service containerd.service
systemctl is-enabled docker.service
systemctl is-active docker.service
docker compose up --build -d
```

`restart: unless-stopped` возобновляет ранее запущенный контейнер после сбоя
процесса и запуска Docker при reboot VDS. После намеренного `stop`/`down` требуется
явный `start`/`up -d`; после `down` контейнера для автозапуска нет. Сбой healthcheck
сам по себе не перезапускает контейнер.

Compose публикует только `127.0.0.1`. На своём компьютере откройте туннель:

```bash
ssh -N -o ExitOnForwardFailure=yes -L 18000:127.0.0.1:8000 user@vds
```

Откройте `http://127.0.0.1:18000/`. Если на VDS задан другой `SUPLAPER_PORT`, замените
правую `8000`. Браузер работает с GUI: таблица, формы «Изменить», «Сохранить»,
«Удалить». Веб-авторизации, публичного домена и Grist не требуется;
авторизация модели описана в руководстве ML.
[HTTP-интерфейсы](../README.md#http-интерфейс).

## Проверка на изолированных данных

Обычная HTTP-регрессия SIGTERM работает с отдельной временной SQLite и настоящим
удерживаемым PDF-сокетом, без обращения к источнику:

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_termination_finishes_current_portion_before_restart -v
```

Историческая проверка #9 в WSL использует CLI, автоматическую работу и явный `Blank`,
один узкий OR-запрос к настоящему Semantic Scholar, PDF по его метаданным и два
перезапуска процесса. Ручные действия и повторный цикл проверяются по HTTP.
Дополнительно сверяются полный извлечённый PDF-текст, SQLite и неизменность PDF.

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_live_automatic_monolith_preserves_pdf_edits_and_deletion -v
```

`SUPLAPER_MONOLITH_QUERY` заменяет узкий запрос: нужны две публикуемые статьи,
как минимум одна с доступным извлекаемым PDF. Не фиксируются paperId или число
результатов живого индекса. Внешний сбой, отсутствие PDF/двух строк и 429 — ошибка,
не skip или успешная приёмка. Рестарты используют сохранённую границу и слот,
а не повторные поиски. Пользовательская база не используется.

Для Docker runtime выполните тот же путь в отдельном Compose project, например
`SUPLAPER_CONFIG=/absolute/path/test.toml SUPLAPER_PORT=18080 docker compose -p suplaper-acceptance up --build -d`.
Тестовый TOML берётся из контейнерного примера с узким запросом выше. Через HTTP
дождитесь строк, измените одну и удалите другую; `up -d --force-recreate` должен
сохранить правку/удаление, SQLite, PDF и журнал расписания. Проверка restart policy
без команды `docker stop`:

```bash
docker compose -p suplaper-acceptance exec monolith \
  python -c 'import os, signal; os.kill(1, signal.SIGTERM)'
```

PID1 завершится, Docker перезапустит контейнер, GUI вернётся, данные останутся;
`docker inspect --format '{{.RestartCount}}' <container>` покажет увеличение счётчика.
Окружение `SUPLAPER_CONFIG` и
`SUPLAPER_PORT` сохраняйте для всех команд этого проекта. Статический
`compose config` не заменяет build, HTTP, recreate и crash/restart проверки.

Автоматический изолированный acceptance probe из корня checkout:

```bash
uv run --locked --group dev python docs/verification/issue-9-docker-probe.py \
  /tmp/opencode/issue9-fresh
```

Он создаёт отдельные project/image/config/volume, проверяет live-путь, все 12 полей,
удаление, recreate, PID1 exit/restart и stop/start, затем удаляет только свои Docker
ресурсы. JSON/логи и остановленная копия данных остаются в заданном каталоге.
Для сети с уже настроенным HTTP_PROXY/HTTPS_PROXY добавьте `--proxy`: переменные
попадут только в тестовый override. API-сбой завершает probe ошибкой, не skip.
`--port 18080` меняет тестовый порт; каталог для нового прогона должен быть новым.

Текущая [независимая приёмка #9 — ACCEPT, ready to close](verification/issue-9-docker-independent.md).
Авторские Docker-результаты и промежуточные ошибки:
[runtime #9](verification/issue-9-docker.md); прежние Python/WSL-проверки:
[issue #9](verification/issue-9.md).

## Отдельный Storage (#10)

`compose.storage.yaml` — самостоятельный общий Compose для двух контейнеров:

- `storage`: SQLite, транзакции, очереди, состояния, строки и REST на `8001` внутри сети;
- `application`: Collector, brail, неизменённый Web Master и GUI на `8000`.

Один production-образ собирается сервисом `storage` и используется обоими контейнерами.
Браузер по-прежнему обращается непосредственно к GUI; маршруты формы не меняются.

Используйте прежние `config.docker.example.toml` и `.env.example`. `database` в TOML
приложения — `/data/overview.sqlite3`, но в удалённом режиме этот файл приложение
**не открывает и не создаёт**: путь задаёт соседние `overview.pdfs` и `overview.daily.lock`.
Настоящая база отдельно задана командой Storage: `/data/overview.sqlite3` в другом volume.

```bash
docker compose -f compose.storage.yaml config --quiet
docker compose -f compose.storage.yaml up --build -d
docker compose -f compose.storage.yaml ps
docker compose -f compose.storage.yaml logs -f application storage
curl --fail-with-body http://127.0.0.1:8000/

docker compose -f compose.storage.yaml restart storage
docker compose -f compose.storage.yaml up -d --no-deps --force-recreate storage
docker compose -f compose.storage.yaml stop
docker compose -f compose.storage.yaml start
docker compose -f compose.storage.yaml down
```

GUI опубликован только на loopback хоста (`SUPLAPER_PORT`). Storage не публикует
host port; `depends_on: service_healthy` дожидается настоящего чтения SQLite через REST.
Оба сервиса имеют `unless-stopped` и штатный SIGTERM. Healthcheck GUI включает удалённое
чтение строк; успешный healthcheck не означает успешный сбор Semantic Scholar.

При временной недоступности Storage браузер получает `502`, а незавершённый фоновый
цикл не отмечается успешным. Приложение остаётся запущенным: после восстановления
Storage следующие HTTP-запросы снова работают; автоматическая работа проверяется раз
в 60 секунд. HTTP-клиент не делает скрытых повторов. При старте без доступного Storage
приложение завершается с причиной, а Compose применяет restart policy.

### Постоянные данные двухконтейнерного этапа

| Volume | Владелец | Содержимое |
| --- | --- | --- |
| `<project>_storage` | Только Storage | SQLite, WAL/SHM, метаданные, тексты, анализы, ошибки, граница сбора, суточные слоты/попытки, строки, правки и удаления. |
| `<project>_work` | Только application | Скачанные PDF и lease одного координирующего процесса. |

Volumes не разделяются между сервисами. Файловый lease остаётся у одного приложения;
несколько реплик координатора на разных машинах этим этапом не предусмотрены.
Для резервной копии остановите оба сервиса и архивируйте оба `/data`, аналогично монолиту:

```bash
docker compose -f compose.storage.yaml stop
docker compose -f compose.storage.yaml run --rm -T --no-deps --entrypoint tar storage \
  -C /data -czf - . > /srv/backups/suplaper-storage.tar.gz
docker compose -f compose.storage.yaml run --rm -T --no-deps --entrypoint tar application \
  -C /data -czf - . > /srv/backups/suplaper-work.tar.gz
docker compose -f compose.storage.yaml start
```

`down` сохраняет volumes; `down -v` удаляет их. Старый монолитный `<project>_data`
не подключается к этому этапу автоматически. Для переноса остановленной монолитной
базы восстановите согласованную SQLite/WAL/SHM в Storage volume, PDF и lease — в work
volume с владельцем UID/GID 10001. Не запускайте монолит и Storage над одной базой.

### Приёмка двух контейнеров

```bash
uv run --locked --group dev python docs/verification/issue-10-docker-probe.py \
  /tmp/opencode/issue10-fresh --pause 120
```

Каталог должен быть новым. При необходимости передать существующие host proxy добавьте
`--proxy`; внутренний `storage` включён в `NO_PROXY`. `--port 18080` меняет только
локальный порт проверки. Проверка не требует пользовательской базы или SQL-подготовки.

Probe повторяет путь #9: настоящий Semantic Scholar, автоматический initial/daily,
`Blank`, полный PDF и fallback аннотации, все 12 полей формы, удаление, guards против
повторного анализа. Затем отдельно проверяет выход PID1 Storage с автоматическим
рестартом при живом application, пересоздание каждого контейнера, повторные HTTP-циклы,
stop/start, SQLite integrity/WAL, отсутствие SQLite у application и ровно два контейнера.
JSON, команды, логи и остановленные копии обоих volumes остаются в заданном каталоге;
удаляются только Docker-ресурсы созданного probe project.

429, другой API-сбой, отсутствие двух строк/PDF или нарушение инвариантов завершают
probe ошибкой. [Фактические результаты и промежуточные сбои #10](verification/issue-10.md).
Проверка автора не заменяет свежую независимую приёмку и не закрывает issue.
Свежая [независимая приёмка #10 завершена ACCEPT; issue CLOSED](verification/issue-10-independent.md).

## Collector и ML service (#11)

`compose.services.yaml` — один общий Compose для четырёх контейнеров:

| Сервис | Внутренний адрес | Ответственность |
| --- | --- | --- |
| `storage` | `http://storage:8001` | SQLite, транзакции, очереди, состояния, строки. |
| `collector` | `http://collector:8002` | Настоящий Semantic Scholar, метаданные, PDF и полный текст/fallback. |
| `ml` | `http://ml:8003` | Один текст → один структурированный результат через brail. |
| `application` | `http://application:8000` | Прежний Web Master и GUI. |

Скопируйте/заполните прежние `config.docker.example.toml` → `config.toml` и
`.env.example` → `.env`. Один образ собирается Storage; остальные используют его.
Для ML настройте [OAuth OpenCode, UID/GID и read-only каталог](ml.md).
Настоящий API-ключ, `SEMANTIC_SCHOLAR_PAUSE` и `SEMANTIC_SCHOLAR_TIMEOUT` передаются
только Collector. GUI публикуется на loopback хоста; внутренние сервисы host ports
не публикуют. Браузерные маршруты и SSH-туннель прежние.

```bash
docker compose -f compose.services.yaml config --quiet
docker compose -f compose.services.yaml up --build -d
docker compose -f compose.services.yaml ps
docker compose -f compose.services.yaml logs -f application collector ml storage
curl --fail-with-body http://127.0.0.1:8000/

docker compose -f compose.services.yaml restart collector ml
docker compose -f compose.services.yaml up -d --no-deps --force-recreate collector
docker compose -f compose.services.yaml stop
docker compose -f compose.services.yaml start
docker compose -f compose.services.yaml down
```

Все четыре контейнера имеют `unless-stopped` и штатный SIGTERM. `depends_on` при
первом старте дожидается REST health каждого внутреннего сервиса. Health Collector/ML
проверяет процесс, а не доступность Semantic Scholar или успех обработки. Collector
последовательно обслуживает запросы; длительный поиск/подготовка может задержать его
healthcheck. GUI при фоновой работе продолжает обслуживаться отдельно.

### Адреса и тайм-ауты

Для локального запуска отдельными Python-процессами (команды сервисов — в отдельных
терминалах; сначала Storage):

```bash
uv run --locked python -m suplaper.main.storage /absolute/path/storage/overview.sqlite3 --port 8001
uv run --locked python -m suplaper.main.collector /absolute/path/collector/overview.pdfs --port 8002
uv run --locked python -m suplaper.main.model --port 8003

SUPLAPER_COLLECTOR_URL=http://127.0.0.1:8002 \
SUPLAPER_MODEL_URL=http://127.0.0.1:8003 \
SUPLAPER_SERVICE_TIMEOUT=300 \
  uv run --locked python -m suplaper.main config.toml --storage-url http://127.0.0.1:8001
```

Collector/ML по умолчанию слушают `127.0.0.1`; `--host` и `--port` меняют привязку,
`--port 0` выбирает свободный порт и печатает URL. Collector сам создаёт PDF-каталог
при скачивании. `SEMANTIC_SCHOLAR_*` задаются окружению Collector, не клиента.
Для адресов в Compose используйте `environment` override application.

`SUPLAPER_SERVICE_TIMEOUT` — секунды на **один полный HTTP-вызов Collector/ML**,
по умолчанию 300. Поиск возвращает все страницы одной фразы; при большом индексе и
паузе перед каждой страницей увеличьте это значение. API timeout (40 по умолчанию)
относится к одному внешнему запросу источника. PDF timeout остаётся 40 секунд;
Storage HTTP timeout — 40 секунд. Автоповторов внутри адаптеров нет.

Без `SUPLAPER_COLLECTOR_URL`/`SUPLAPER_MODEL_URL` работают локальные реализации;
обычный монолитный CLI и `compose.yaml` остаются прежними. `--manual` отключает только
фоновую работу и совместим со всеми адресами.

Отключённый Collector не завершает initial/weekly и не продвигает границу. Ошибка
удалённой подготовки/ML записывается для статьи; готовый анализ/строка не создаются.
Восстановление по прежнему URL не требует рестарта приложения: следующий ручной цикл
или суточная попытка продолжает неуспешные статьи. Успех окончателен; публикация готового
результата работает даже при отключённых Collector/ML. Правила очередей и состояний
[сохраняются](contracts.md#collector-и-ml-rest-11).

### Постоянные данные четырёхконтейнерного этапа

| Volume | Единственный владелец | Содержимое |
| --- | --- | --- |
| `<project>_storage` | Storage | SQLite, WAL/SHM, метаданные, тексты, анализы, ошибки, слоты, строки, правки/удаления. |
| `<project>_documents` | Collector | `/data/overview.pdfs/paper-<paperId>.pdf`. |
| `<project>_work` | application | `/data/overview.daily.lock`; без SQLite и PDF. |
| — | ML | Постоянное состояние не требуется. |

`database = "/data/overview.sqlite3"` в TOML приложения здесь задаёт только путь lease;
настоящая база задана командой Storage. Volumes не разделяются между сервисами.
Перенос остановленной монолитной базы: SQLite/WAL/SHM → Storage, `overview.pdfs` →
Collector, lease → application, владелец UID/GID 10001. При переносе из #10 PDF
перемещаются из work в documents; исходные volumes автоматически не подключаются.

Для согласованной резервной копии остановите все сервисы, архивируйте три `/data`
той же командой `run --rm -T --no-deps --entrypoint tar <service> -C /data -czf - .`,
как в #10, для `storage`, `collector`, `application`, затем выполните `start`.
`down` сохраняет volumes; `down -v` удаляет их.

### Внешняя live-проверка четырёх контейнеров

```bash
uv run --locked --group dev python docs/verification/issue-11-docker-probe.py \
  /tmp/opencode/issue11-fresh --pause 180
```

Новый изолированный каталог/project/образ/volumes; при существующем host proxy добавьте
`--proxy`. `NO_PROXY` включает все внутренние сервисы. `--port 18080` меняет порт GUI.
`--query '...'` задаёт другой настоящий поисковый запрос вместо узкого OR-запроса по умолчанию.
Источник остаётся настоящим Semantic Scholar; требуется выдача с ожидающей статьёй
после порции n=1, доступным PDF и fallback аннотацией. Нет фиксированных paperId.

Probe проверяет отказ initial при отключённом Collector; настоящий поиск, отдельное
получение метаданных и автоматический daily; ошибки подготовки и ML, восстановление
без пересчёта успеха; отказ публикации и её повтор при выключенных Collector/ML;
все поля формы, удаление, PID1/restart и recreate каждого сервиса, stop/start,
SQLite integrity/WAL, ровно четыре контейнера и непересекающиеся volumes.
Сохраняются JSON-отчёт, команды, логи и остановленные копии данных. Docker-ресурсы
только этого probe удаляются после прогона. 429 и другие внешние ошибки завершают
проверку ошибкой, не skip/успехом. [Фактические результаты #11](verification/issue-11.md).

Отдельная регрессия **после уже выполненного сбора** может использовать остановленную
SQLite предыдущего настоящего live-прогона с двумя историческими статьями (PDF + fallback):

```bash
uv run --locked --group dev python docs/verification/issue-11-docker-saved.py \
  /tmp/opencode/issue11-saved-fresh /absolute/path/prior-live/storage-data/overview.sqlite3 --proxy
```

Исходная SQLite открывается read-only; в новую Storage через REST передаются только
метаданные/граница. Тексты, анализы и строки создаются заново. Probe скачивает настоящий
PDF по сохранённой ссылке, проверяет отказы/восстановление и lifecycle четырёх контейнеров.
Результат `PASS_SAVED_DATA_ONLY` не подтверждает новый поиск/получение метаданных из
Semantic Scholar. [Итоговая независимая приёмка #11 — ACCEPT, issue CLOSED](verification/issue-11-accepted.md):
основной live search→GUI и subsequent controls подтверждены составным evidence;
заказчик разрешил пропустить отдельный дополнительный live metadata GET.
Endpoint сохранён; исторические 429/exit 1 остаются неуспехами. Повтор единого probe
для закрытия #11 не требуется.

## Пять сервисов (#12)

`compose.micro.yaml` — самостоятельный общий Compose ровно для пяти компонентов.
`services.sh` запускает его из любого рабочего каталога WSL; нужен Bash, Docker Engine
с Compose v2 и существующая конфигурация из раздела «Конфигурация» выше.

| Контейнер | Внутренний адрес | Ответственность |
| --- | --- | --- |
| `storage` | `http://storage:8001` | SQLite, схема, очереди, состояния, строки и ручные правки. |
| `collector` | `http://collector:8002` | Настоящий Semantic Scholar, метаданные, PDF, текст/fallback. |
| `ml` | `http://ml:8003` | Заглушка: полный вход → все 11 пустых полей. |
| `webmaster` | `http://webmaster:8000` | Прежняя координация/расписание, только команды и health. |
| `gui` | `http://gui:8000` | Прямой браузерный HTML, REST публикации и формы → Storage. |

```bash
# Один раз: заполните queries и настройки, SQL-подготовка не нужна.
cp config.docker.example.toml config.toml
cp .env.example .env

bash services.sh                 # up --build -d --wait --wait-timeout 180
bash services.sh ps
bash services.sh logs -f webmaster collector gui storage ml
curl --fail-with-body http://127.0.0.1:8000/

bash services.sh stop            # Штатный SIGTERM, до 5 минут на текущую работу.
bash services.sh start
bash services.sh restart gui
bash services.sh up -d --no-deps --force-recreate gui
bash services.sh                 # Пересборка/применение нового .env.
bash services.sh down            # Volumes сохраняются.
```

Без аргументов скрипт собирает один production-образ и запускает все пять сервисов.
С аргументами он передаёт их общему Compose. Проект по умолчанию — `suplaper-micro`,
отдельно от монолита; `bash services.sh -p <name> ...` выбирает другое постоянное имя.
Для согласованного управления всегда используйте прежние имя проекта и `.env`.
`--wait` подтверждает доступность сервисов, а не успешность Semantic Scholar.

TOML принадлежит Web Master: `database = "/data/overview.sqlite3"`, `host = "0.0.0.0"`,
`port = 8000`; путь базы там задаёт **только lease**, настоящая SQLite принадлежит
Storage. GUI не требует TOML. `SUPLAPER_PORT` меняет только loopback-порт GUI хоста.
Другие четыре сервиса не публикуют host ports. Внутренние REST-адреса настроены в Compose;
`depends_on` не образует цикл: Storage → GUI, затем остальные готовые сервисы → Web Master.

Дополнительные настройки пятисервисной сборки:

| Настройка | Значение |
| --- | --- |
| `SUPLAPER_GUI_URL` у Web Master | `http://gui:8000`; HTTP-адаптер прежнего `Gui`. |
| `SUPLAPER_SERVICE_TIMEOUT` | 300 s по умолчанию, полный вызов Collector/ML/GUI. Для многопагинного поиска с паузами увеличьте. |
| `SUPLAPER_CYCLE_TIMEOUT` у GUI | 900 s по умолчанию, ожидание явной команды браузера → Web Master. Для долгого ручного поиска увеличьте. |
| `SEMANTIC_SCHOLAR_*` | Ключ, пауза и API timeout передаются только Collector. |

При локальном запуске Python-процессами к трём командам Storage/Collector/ML из #11 добавьте:

```bash
# Web Master использует host/port из локального TOML (здесь 127.0.0.1:8000).
SUPLAPER_COLLECTOR_URL=http://127.0.0.1:8002 \
SUPLAPER_MODEL_URL=http://127.0.0.1:8003 \
SUPLAPER_GUI_URL=http://127.0.0.1:8004 \
  uv run --locked python -m suplaper.main config.toml --storage-url http://127.0.0.1:8001

uv run --locked python -m suplaper.main.gui \
  --storage-url http://127.0.0.1:8001 --master-url http://127.0.0.1:8000 --port 8004
```

В этом примере браузер открывает `http://127.0.0.1:8004/`. Если Web Master успел
выполнить анализ до старта GUI, ошибка публикации сохраняется и повторяется следующим
циклом без нового анализа. В Compose GUI готов до первого запуска Web Master.
Без `SUPLAPER_GUI_URL` обычные монолитный/двух-/четырёхконтейнерный варианты прежние.
Флаг `--manual` по-прежнему отключает только автоматическую работу Web Master.

### Постоянные данные пяти сервисов

| Volume | Единственный владелец | Содержимое |
| --- | --- | --- |
| `<project>_storage` | Storage | SQLite, WAL/SHM, метаданные/аннотации/тексты, окончательные анализы, ошибки, границы, слоты/попытки, строки, правки и tombstone. |
| `<project>_documents` | Collector | `/data/overview.pdfs/paper-<paperId>.pdf`. |
| `<project>_work` | Web Master | `/data/overview.daily.lock`. |
| — | GUI, ML | Постоянное состояние хранит Storage; собственных volumes нет. |

Общие volumes между сервисами отсутствуют. Все контейнеры имеют `unless-stopped`;
штатная остановка дожидается текущей операции, до лимита Compose. После убийства
процесса или перезапуска Docker продолжаются сохранённые границы/слоты, готовые анализы
не пересчитываются. После намеренного `stop`/`down` требуется `start`/`up`.

Для согласованной резервной копии выполните `bash services.sh stop`, затем архивируйте
три `/data` через `bash services.sh run --rm -T --no-deps --entrypoint tar <service>
-C /data -czf - .` для `storage`, `collector`, `webmaster`; затем `bash services.sh start`.
Сохраняйте WAL/SHM и lease вместе с данными, владельца UID/GID 10001. `down -v` удаляет
эти volumes. Монолитные/предыдущие volumes автоматически не подключаются; перенос
остановленной базы: SQLite/WAL/SHM → Storage, PDF → Collector, lease → Web Master.

### Внешняя проверка пяти сервисов

```bash
uv run --locked --group dev python docs/verification/issue-12-docker-probe.py \
  /tmp/opencode/issue12-fresh --pause 180
```

Новый каталог, изолированные Compose project, образ, volumes и порт `18762`.
`--proxy` передаёт только существующие HTTP(S)_PROXY, `NO_PROXY` включает все пять
сервисов. `--query '...'` меняет настоящий поисковый запрос, `--port 18080` — тестовый
порт GUI. Источник не заменяется; нужны две исторические статьи с PDF + fallback.
Probe использует `services.sh`, сохраняет hashes исходников сборки, JSON/логи и
остановленные данные, удаляет только свои Docker-ресурсы.

Помимо initial/daily/live source проверяются остановки Collector/ML, публикация при
отключённом GUI с повтором без Collector/ML, все поля формы/удаление при отключённом
Web Master, отсутствие его UI-маршрутов, отказ Storage, PID1 policy/recreate каждого
из пяти сервисов, stop/start, SQLite integrity/WAL и разделение volumes/ports.

Для дополнительной регрессии на ранее сохранённых настоящих metadata:

```bash
uv run --locked --group dev python docs/verification/issue-12-docker-probe.py \
  /tmp/opencode/issue12-saved-fresh --saved /absolute/path/prior-live/overview.sqlite3 --proxy
```

Исходная SQLite открывается read-only; в новую Storage через REST загружаются только
метаданные, граница — текущая. PDF, тексты, анализы и строки создаются заново.
`PASS_SAVED_DATA_ONLY` не подтверждает свежий search/metadata GET. Ошибка реального API,
включая 429, завершает live-проверку ошибкой. Полный remote-набор сценариев и фактические
результаты: [отчёт #12](verification/issue-12.md). Независимая приёмка проводится отдельно.

Текущий статус: **#12 OPEN / BLOCKED**, AC5/AC7 ещё требуют полного fresh пятисервисного
live-набора, independent global freshest200 до записи, unlimited weekly/catchup,
обеих live daily очередей и remote external suite. Уточнение metadata gate #11
этот набор не отменяет; [актуальная приёмка #11 и остаток #12](verification/issue-11-accepted.md).
