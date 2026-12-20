# Монолит на WSL и VDS

Один образ, один контейнер `monolith`: Collector (Semantic Scholar и PDF), Storage
(SQLite), ML service (`Blank`), Web Master и Python GUI (серверный HTML).
Сборка и все внутренние вызовы — Python; браузер обращается прямо к GUI.
[Baseline контрактов](contracts.md). Конфигурация проверяется до открытия HTTP-сокета.

## Конфигурация

Нужны Docker Engine с Compose v2 и доступ по HTTPS к Semantic Scholar и сайтам PDF.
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

Заполните `queries` своей темой и остальные параметры. Для локального запуска через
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
под UID/GID 10001; Docker инициализирует named volume из принадлежащего этому UID
каталога. Checkout `src/`, локальная конфигурация, ключи, тесты и dev-зависимости в
финальный образ отдельно не копируются; приложение и `pypdf` установлены из
`uv.lock` без editable-install.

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
«Удалить». Авторизации, публичного домена, Grist и настоящего LLM не требуется.
[HTTP-интерфейсы](../README.md#http-интерфейс).

## Проверка на изолированных данных

Обычная HTTP-регрессия SIGTERM работает с отдельной временной SQLite и настоящим
удерживаемым PDF-сокетом, без обращения к источнику:

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_termination_finishes_current_portion_before_restart -v
```

Полная live-цепочка в WSL использует production CLI, автоматическую работу, `Blank`,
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
