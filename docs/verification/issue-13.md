# Issue #13 — реальный анализ через brail

Проверено 2026-12-21 в рабочем дереве поверх suplaper
`0ab192e7203405d1f0ad531c9622d8a0fe3b26bd` и brail
`e521f0c5a4b9da1176e1b1c6895f68d9bbd87061`. Проверенная реализация brail
зафиксирована коммитом `f59192544eb70c64a8345fd7c680ae944819fd69`; gitlink suplaper
закрепляет эту ревизию. Коммиты пока локальные: перед переносом на другую машину
нужно опубликовать brail, затем suplaper. Подключение brail внутри монолита относится
к #15, а восстановление после ошибок и итоговая пятисервисная приёмка — к #14/#16.

## Реальный пробный анализ — PASS

Итоговый образ собран командой:

```bash
docker build -t suplaper-issue13:local .
```

Image ID: `sha256:a7f6ef7553b8a94332ac03560834083c50b58fc61cf1fd99ebe6c0e63020b7a7`.
Сборка выполняет `uv sync --locked --no-dev --no-editable` с кодом brail внутри образа.
Контейнер запускался только как ML, без Storage, Web Master, Collector и GUI:

```bash
docker run --detach --name suplaper-issue13-probe --user 1000:1000 \
  --mount "type=bind,source=${XDG_DATA_HOME:-$HOME/.local/share}/opencode,target=/auth/opencode,readonly" \
  --env XDG_DATA_HOME=/auth --env HTTP_PROXY --env HTTPS_PROXY \
  --env NO_PROXY=localhost,127.0.0.1 --publish 127.0.0.1:58745:8003 \
  --entrypoint python suplaper-issue13:local \
  -m suplaper.main.model --host 0.0.0.0 --port 8003

uv run --locked --group dev python -m suplaper.main.probe \
  https://arxiv.org/pdf/1912.11035 --url http://127.0.0.1:58745 --timeout 300
```

Команда завершилась **exit 0**. Модель — `gpt-6-luna`, reasoning effort `low`;
они заданы при создании brail-модели. Это настоящий модельный запрос с действующей
OpenCode OAuth-авторизацией из read-only каталога, не результат health check.

Источник: **CNN-generated images are surprisingly easy to spot... for now**,
arXiv:1912.11035. Все страницы PDF извлечены pypdf в один текст:

- 59 413 символов;
- SHA-256 UTF-8 текста: `91c23bd6cdbb3e1aa00ddc165353974d110df37fb562b38e683c18bb690929bc`;
- начало — название и авторы; конец — последний абзац приложения про learning rate;
- весь текст передан одним запросом, без разбиения или повторных запросов на поля.

[Полный фактический ответ итогового образа](issue-13-result.json) содержит ровно 11
строковых полей и прошёл проверку схемы сервером и отдельным клиентом. `relevance`
равен `"10"`; `resources` остался `""`; описание метода, выводы и мотивация — по-русски,
названия моделей/датасетов и ссылка на код сохранены в оригинале. Это проверка
доступности модели и формы результата, не независимая оценка фактической точности.

Основная база не подключалась. Единственный bind mount — каталог авторизации,
`docker inspect` подтвердил `RW=false` и пользователя `1000:1000`. `docker diff`
показал только созданные Docker точки `/auth` и `/auth/opencode`; файлов базы нет.
CLI отдельно проверен во временном рабочем каталоге: после вызова остался только
исходный `article.txt`, результат был выведен в stdout.

Первоначальная попытка Docker без host proxy получила настоящий HTTP 403 от
внешнего сервиса и была возвращена как HTTP 503 ML. Она **не считалась успехом**.
Повтор с существующим host HTTP(S) proxy завершился успешно. После итоговой
пересборки выполнен ещё один успешный полный анализ; JSON выше относится к нему.
TLS-проверка и источник авторизации не изменялись.

## Read-only авторизация и обновление файла — PASS

```bash
uv run --locked --group dev python docs/verification/issue-13-auth-probe.py \
  suplaper-issue13:local
```

Exit 0:

```json
{"initial_credentials": true, "atomic_replacement_visible": true, "directory_read_only": true, "uid": 1000, "gid": 1000}
```

Это отдельный временный каталог с **синтетическими** OAuth-данными: каталог `0700`,
файл `0600`, UID/GID владельца. Контейнер работает без сети. Один экземпляр
`OpenCodeTokenProvider` сначала читает первый файл, затем после атомарной замены
на хосте читает второй. `statvfs` подтверждает read-only mount. Настоящий OAuth-файл
не изменяется. Обновление токенов по-прежнему выполняет OpenCode.

## Проверки контракта и регрессии — PASS

`tests.suplaper.model.test_model` проверяет через настоящий HTTP-сокет:

- сохранение корректного русского ответа, имён и ссылок;
- допустимость всех пустых строк;
- отказ для пропущенного/лишнего поля и нестрокового значения;
- отказ для Markdown вместо JSON и массива вместо объекта;
- отказ для relevance вне 0–10 и пустого текста;
- отдельный CLI-probe без файлов Storage.

Chat-ответы в этих проверках управляемые; проверка настоящей модели — отдельный
успешный Docker-вызов выше. Существующие проверки подтверждают отсутствие готового
анализа/публикации после ошибки и успешное восстановление следующей попыткой.
Python-фикстуры и исторические Docker-probes #11/#12 явно выбирают `--blank`;
Docker-probes также снимают OAuth mount для offline-режима.

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

**134 теста, 583.632 s, exit 0: 103 passed, 31 skipped**. Пропущены только явно
включаемые live-проверки Semantic Scholar. Их успех не заявляется. Предыдущий
прогон был прерван лимитом инструмента 120 s; полный прогон выше завершён с
достаточным лимитом. Настоящий ML-probe не зависит от Semantic Scholar.

Обе Compose-конфигурации прошли `config --quiet`; изменённые исторические
Docker-probes прошли запуск `--help` (синтаксис/CLI). Их полная live-приёмка
#11/#12 в рамках этой задачи не повторялась.

Обязательная команда из корня каждого репозитория:

```bash
uv run --locked --group dev python quard/check.py
```

**suplaper: exit 0, 0 diagnostics. brail: exit 0, 0 diagnostics.**
В brail добавлены PEP 561 marker и обычные package initializers; сборка OAuth-модели
экспортирована типизированной функцией `brail.main.main.codex`. Прежний промежуточный
alias-модуль заменён этой сборкой; лимиты и правила Quard не ослаблялись.

Инструкции: [настройка и повторение probe](../ml.md).
