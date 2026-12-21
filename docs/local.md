# Локальный запуск пяти сервисов с brail (#16)

Это согласованное расширение [исходного scope #1](https://github.com/ArtFilippov/suplaper/issues/1):
настоящая модель вместо заглушки, отдельная проверка модели до автообработки и
локальная приёмка восстановления. Используются результаты #13–15; историческая
полная приёмка #12 не является предварительным условием.

## 1. Подготовка checkout и конфигурации

Нужны Git, Python 3.13+, uv, Bash, Docker с Compose v2 и OpenCode на хосте.
Команды выполняются из корня checkout:

```bash
git submodule update --init --recursive
uv sync --locked --group dev
cp config.docker.example.toml config.toml
cp .env.example .env
```

Копирование примеров относится к новой установке. В существующей установке
отредактируйте свои файлы. В `config.toml` задайте `queries`, расписание, часовой
пояс и `n`. Пример содержит три согласованных запроса AI-generated image detection,
synthetic image detection и diffusion-generated image detection.

В `.env` задайте `SUPLAPER_UID`/`SUPLAPER_GID` по `id -u`/`id -g`, абсолютный
`SUPLAPER_OPENCODE_DIRECTORY` и, при необходимости, `SUPLAPER_DOMAIN`. Описание области
передаётся именно ML; поисковые запросы редактируются независимо от него.
[Параметры модели, effort, схемы и тайм-аутов](ml.md#предметная-область-и-результат).

## 2. Авторизация OpenCode на хосте

```bash
opencode auth login
```

Выберите OpenAI и OAuth-вход, если действующей авторизации ещё нет. По умолчанию
используется `~/.local/share/opencode/auth.json`; путь с учётом XDG, UID/GID и
[read-only mount каталога описаны здесь](ml.md#подготовка-и-авторизация).
При истечении авторизации обновите её тем же способом **на хосте** и выполните
пробный анализ. Следующий вызов brail перечитает файл; рестарт ML не нужен.
[Когда повторяется неуспешная попытка статьи](recovery.md#когда-произойдёт-повтор).

## 3. Docker-сборка и отдельный анализ до автообработки

```bash
bash services.sh config --quiet
bash services.sh build storage
bash services.sh run --detach --no-deps --name suplaper-local-probe \
  --publish 127.0.0.1:18003:8003 ml
docker inspect --format '{{.State.Health.Status}}' suplaper-local-probe
```

Дождитесь `healthy`, затем выполните настоящий модельный вызов:

```bash
uv run --locked python -m suplaper.main.probe https://arxiv.org/pdf/1912.11035 \
  --url http://127.0.0.1:18003 --timeout 300
docker rm --force suplaper-local-probe
```

Допустим и свой UTF-8 текст/PDF вместо URL. Проверяется существующая схема 11
строковых полей; используется `gpt-6-luna`, effort `low`. Storage и Web Master
ещё не запущены: успешный пробный результат не попадает в основную базу.
При ошибке устраните её и повторите эту проверку до запуска автоматизации.

## 4. Автоматический запуск и работа

После успешного пробного анализа:

```bash
bash services.sh
bash services.sh ps
bash services.sh logs --tail 100 webmaster collector ml
```

Запускаются ровно пять контейнеров: Storage, Collector, ML service, Web Master и GUI.
SQLite и таблицы создаются автоматически. GUI: **http://127.0.0.1:8000/**,
либо порт `SUPLAPER_PORT`. Первоначальный поиск и первая суточная порция идут
автоматически. Откройте строку и форму «Изменить», чтобы увидеть настоящий анализ.
`healthy` сообщает о процессе, а не об успешном поиске или модельном ответе.
Ошибки Semantic Scholar, включая HTTP 429, видны в логах Web Master; это блокировка
свежей цепочки, даже если GUI и модель по отдельности работают.

```bash
bash services.sh stop
bash services.sh start
bash services.sh ps
bash services.sh down
bash services.sh up -d --wait
```

`stop/start` и `down/up` сохраняют постоянные данные. Для стандартного проекта
`suplaper-micro` это volumes `suplaper-micro_storage`, `suplaper-micro_documents`
и `suplaper-micro_work`. [Содержимое и резервное копирование](deployment.md#постоянные-данные-пяти-сервисов).
`down --volumes` удаляет эти данные. Успешный анализ окончателен; ручные правки и
удаление строки сохраняются. [Ошибки анализа и независимый повтор публикации](recovery.md).

## Воспроизводимая изолированная приёмка

Сначала выполните подготовку и авторизацию выше. Затем, с **новым** каталогом:

```bash
uv run --locked --group dev python docs/verification/issue-16-probe.py \
  /tmp/opencode/issue16-fresh --pause 60
```

Probe сам собирает отдельный образ и выполняет шаги 3–4 через `services.sh`.
В отличие от Compose, локальный Python не загружает `.env`: нестандартный OAuth-путь,
описание области, ключ Semantic Scholar и имеющийся HTTP(S) proxy передавайте через
окружение команды. Внутренние сервисы исключаются из proxy через `NO_PROXY`.
`--source` меняет вход предварительного анализа, `--query` — только живой поиск.

Выполняются два последовательных уникальных Compose project с отдельными volumes:

1. Реальный отдельный анализ без базы; затем новый автоматический поиск Semantic
   Scholar → подготовка текста → brail → сохранение → внешняя форма GUI.
2. Отдельная синтетическая статья через Storage REST: неверная синтетическая OAuth-
   авторизация → сохранённая ошибка → stop/start без повтора суточного слота →
   настоящая авторизация и успешный brail → отказ публикации SQLite-trigger →
   публикация при остановленных ML/Collector → правка → stop/start → удаление →
   пересоздание контейнеров. SQL-guards запрещают повторную запись успешного текста
   и анализа. Эта часть не считается новым поиском Semantic Scholar.

Рабочие данные и OAuth-файл не изменяются. Оба project удаляются вместе с **их**
volumes, evidence остаётся: `report.json`, `commands.log`, `*-containers.log`,
TOML и Compose override. Ошибка источника сохраняется отдельно; диагностика
восстановления продолжается, но общий exit остаётся **1 / BLOCKED**. Exit 0 возможен
только после прохождения свежей цепочки и всех остальных проверок.
[Фактический отчёт #16](verification/issue-16.md).
