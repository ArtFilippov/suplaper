# Реальный анализ статьи через brail (#13)

ML-сервис принимает один полный доступный текст и возвращает один структурированный
результат. Brail создаёт OAuth-backed Codex-модель **`gpt-6-luna`**, reasoning effort
**`low`**, без автоматических повторов. Промпт, предметная область и схема принадлежат
suplaper. Текст не разбивается на части, отдельные поля не запрашиваются повторно.

## Подготовка и авторизация

```bash
git submodule update --init --recursive
uv sync --locked --group dev
```

`brail/` — редактируемый Git submodule ArtFilippov/brail и editable Python-зависимость.
Общее разрешение зависимостей зафиксировано `uv.lock` suplaper. Docker копирует только
`brail/pyproject.toml`, `brail/README.md` и `brail/src`, устанавливая обычный пакет.
Изменения brail сохраняются отдельным коммитом в его репозитории; затем обновляется
gitlink suplaper. Его собственные проверки запускаются из `brail/`.

Нужна действующая OAuth-авторизация **OpenAI в OpenCode**. Brail читает существующий
`$XDG_DATA_HOME/opencode/auth.json` (по умолчанию `~/.local/share/opencode/auth.json`).
OpenCode отвечает за обновление токенов. Brail не обновляет и не записывает их.
При файловой авторизации оставьте `OPENCODE_AUTH_CONTENT` незаданной: эта переменная
brail имеет приоритет над файлом.

Для всех Compose-вариантов:

```bash
export SUPLAPER_UID=$(id -u)
export SUPLAPER_GID=$(id -g)
export SUPLAPER_OPENCODE_DIRECTORY="${XDG_DATA_HOME:-$HOME/.local/share}/opencode"
```

Сохраните UID/GID владельца OAuth-файла и абсолютный путь в `.env`, если запускаете
Compose из другого окружения. ML работает от этого UID/GID (по умолчанию `1000:1000`).
В монолите и двухконтейнерном варианте это также build args владельца `/data`;
после их изменения нужна пересборка. В четырёх/пятисервисном варианте остальные
контейнеры работают от прежнего `10001:10001`. Каталог с правами `0700` и файл
`0600`, принадлежащие этому пользователю, доступны без расширения прав.

Процесс модели получает **read-only mount каталога** в `/auth/opencode` и `XDG_DATA_HOME=/auth`.
Каталог должен существовать: Compose не создаёт его автоматически. Каталог, а не
один файл, сохраняет видимость атомарной замены `auth.json` OpenCode. Каждый новый
запрос brail перечитывает актуальный файл; перезапуск ML после обновления не нужен.

## Предметная область и результат

Область по умолчанию — **AI-generated image detection**: GAN и diffusion-изображения,
датасеты, бенчмарки и устойчивость детекторов. Видео, аудио и AI-текст исключены.
`SUPLAPER_DOMAIN` задаёт отдельное описание области в окружении процесса модели:
монолита/двухконтейнерного приложения либо независимого ML. Все Compose-варианты
передают её из `.env` именно этому процессу. CLI отдельного ML также принимает
`--domain 'описание'`, перекрывающий окружение. Пустое/пробельное описание выбирает
общую встроенную область из промпта `Article`. Поисковые `queries` TOML относятся
только к Collector; тело `POST /analysis` по-прежнему содержит только `text`.

Ответ `POST /analysis` сохраняет прежний формат `{"result": {...}}` и ровно 11 полей:
`relevance`, `affiliations`, `code`, `advantages`, `disadvantages`, `datasets`,
`results`, `resources`, `input`, `summary`, `motivation`. Все значения — строки.
Модели передаётся strict JSON Schema; suplaper повторно проверяет форму результата
до успешного ответа. `relevance` — строка с числом 0–10 либо `""`.

Содержательные ответы — по-русски; названия, ссылки и обозначения — в оригинале.
Неизвестные сведения — пустые строки. Наличие полей не доказывает фактическую
достоверность извлечённых сведений. Ручные правки и окончательность уже сохранённого
анализа действуют по прежним правилам.

`SUPLAPER_MODEL_TIMEOUT` — тайм-аут модельного запроса (240 секунд по умолчанию).
HTTP-клиенту оставьте больший `SUPLAPER_SERVICE_TIMEOUT` (по умолчанию 300).
Неверный вход/результат возвращает `400`; сетевые ошибки, истёкший токен или ошибка
провайдера — `503`. Готовый анализ при ошибке не создаётся; Web Master сохраняет
неуспешную попытку и позднее повторяет её по обычным правилам.
Неверный тип или повреждённый файл OAuth также возвращает `503`, а не ошибку текста
статьи. [Диагностика, история ошибок и порядок восстановления](recovery.md).

## Пробный анализ без базы

Локально, в первом терминале:

```bash
uv run --locked python -m suplaper.main.model --port 8003
```

Во втором терминале передайте UTF-8 текст, PDF-файл или HTTP(S)-ссылку на PDF:

```bash
uv run --locked python -m suplaper.main.probe article.txt
uv run --locked python -m suplaper.main.probe https://arxiv.org/pdf/1912.11035
```

Для PDF детерминированно извлекаются **все страницы** через pypdf. Весь текст одним
запросом поступает ML. Probe проверяет схему и печатает JSON в stdout; Storage,
Web Master и публикация не запускаются, SQLite не открывается и не создаётся.

В Docker можно запустить только ML, не запуская основную систему:

```bash
docker compose -f compose.micro.yaml build storage
docker compose -f compose.micro.yaml run --detach --no-deps \
  --name suplaper-ml-probe --publish 127.0.0.1:18003:8003 ml

uv run --locked python -m suplaper.main.probe https://arxiv.org/pdf/1912.11035 \
  --url http://127.0.0.1:18003 --timeout 300

docker rm --force suplaper-ml-probe
```

Если сеть требует уже настроенный host proxy, добавьте к `compose run` перед `ml`
`--env HTTP_PROXY --env HTTPS_PROXY --env NO_PROXY=localhost,127.0.0.1`.
Для постоянного Compose используйте такой же environment override, включив имена
внутренних сервисов в `NO_PROXY`.

`GET /health` сообщает только о работающем процессе. **Доступность модели подтверждает
успешный `/analysis`, а не health check.** [Выполненный реальный probe](verification/issue-13.md).

## Проверки и offline-режим

```bash
uv run --locked --group dev python -m unittest tests.suplaper.model.test_model -v
uv run --locked --group dev python docs/verification/issue-13-auth-probe.py suplaper-micro:local
uv run --locked --group dev python -m unittest discover -s tests -t . -v
uv run --locked --group dev python quard/check.py
```

HTTP-тесты используют управляемые ответы chat-модели, настоящие сокеты и файлы.
Проверяются корректный русский результат, пустые сведения, лишнее/пропущенное поле,
нестроковое значение, неверный JSON, массив, выход relevance за диапазон и пустой вход.
Отдельно проверяется CLI-probe без файлов Storage. Auth-probe использует **синтетические**
OAuth-данные в отдельном временном каталоге и контейнер без сети: один экземпляр brail
должен увидеть атомарно заменённый файл через read-only mount при UID/GID владельца.

Для явного ML-offline режима есть `python -m suplaper.main.model --blank`.
Регрессионные Python-фикстуры и исторические Docker-probes #11/#12 выбирают его явно.
Обычный монолит выполняет настоящий анализ внутри процесса; `--manual` отключает
только расписание. Для явного offline ML запустите отдельный сервис с `--blank`
и задайте монолиту `SUPLAPER_MODEL_URL=http://127.0.0.1:8003`.
Ранее успешные результаты `Blank` остаются окончательными: смена модели и темы
не пересчитывает их. [Интеграция #15 и изолированные проверки](integration.md).
