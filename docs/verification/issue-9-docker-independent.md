# #9: свежая независимая приёмка Docker-монолита

После этой приёмки основной агент [закрыл #9](https://github.com/ArtFilippov/suplaper/issues/9#issuecomment-7888311077):
**8 closed / 0 open среди #2–9**, блокеров монолитного этапа нет. Ниже — исходный отчёт приёмки.

2026-12-20. Проверен `85055e0297bd77e0c9459a3f324db7617ade2d9f`.
Исходное дерево чистое. Один свежий приёмщик, без других агентов.

**ACCEPT #9 — ready to close. Все AC1–9 покрыты; блокеров нет.**
Issue остаётся OPEN: закрытие выполняет основной агент. Исторические 403/429,
ошибки прежнего probe и отсутствие Engine остаются неуспешными попытками.

Прочитаны AGENTS, CODING_STANDARDS, domain, GLOSSARY, issue tracker;
ADR отсутствуют. Через `gh` получены body/comments #9 (2 comments) и #1 (0).
Сопоставлены Dockerfile/Compose, deployment/contracts, production wiring,
probe, [отчёт автора](issue-9-docker.md), его JSON и реальные сохранённые DB/PDF.

```bash
gh issue view 9 --repo ArtFilippov/suplaper --json number,title,state,body,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,state,body,comments
```

Обе команды exit 0. Issues не изменялись.

## 1. Свежий Docker **и live**, без resume

```bash
docker version --format '{{json .}}'
docker compose version
uv run --locked --group dev python docs/verification/issue-9-docker-probe.py \
  /tmp/opencode/issue9-independent-20261220-7c91 \
  --project suplaper-issue9-independent-7c91 --port 18759 --proxy
```

Все **exit 0**. Linux CLI/Engine `28.5.1`, Docker Desktop `4.48.0`,
Compose `v2.40.2-desktop.1`; Engine уже работал, настройки не менялись.
Полный probe завершился `result=PASS`, затем project-specific cleanup.

- Сборка production image действительно выполнила
  `uv sync --locked --no-dev --no-editable`: Python `3.13.18`,
  только `pypdf==6.21.4` и `suplaper==0.1.0`. Base/user-creation layers из cache;
  установка приложения выполнена заново, это не только `compose config`.
- Image `sha256:fb8f927a8771f2db40a9564f76a42042053d4c2943ba7fd97a70a6fc645c9589`.
  В рабочем состоянии **1 service / 1 container / 1 application image**.
  PID1: `python -m suplaper.main /config/config.toml`, без `--manual`.
  Импорт из `/app/.venv/lib/python3.13/site-packages`, `/app/src` отсутствует.
- Новый named volume создан обычным `compose up`; SQL/bootstrap/import перед ним
  не было. Override меняет только уникальный image tag и proxy environment.
  **Само приложение** создало 10 таблиц, initial collection и daily membership.
  Пользователь процесса и файлы `/data`: UID/GID **10001**, включая DB/WAL/SHM,
  PDF directory и lock. Успешная запись в совершенно новый volume подтверждает
  Docker volume copy-up permissions, а не только чтение ранее готовой базы.
- Один узкий OR-запрос, стандартные системные часы, пауза **120 s**:
  настоящий Semantic Scholar → две исходные статьи → PDF/abstract → production
  `Blank` → две строки; `failures=0`. Никаких подмен дат/статей/ML-сборки.
  Boundary `2026-12-20T14:10:36.017357+00:00`, daily
  `2026-12-20T04:00:00+00:00`, один slot, две finished attempts.
- `00490bf4b6773493772569ce0c8a549534fa6fb5`: настоящий PLOS PDF из
  `openAccessPdf.url`, **2 169 905 bytes / 94 695 characters**. Независимое
  извлечение всех страниц совпало с сохранённым полным ML-входом.
  PDF SHA-256 `47b47158046e393e82b70ec8d9c608105e90e202e471a5da0891bd167e1bce9b`.
- `fa67ce14393ce96ece7d7732e90f579e23382b21`: PDF URL отсутствует,
  настоящая аннотация **1 847 characters** стала ML-входом. Все 11 исходных
  полей Blank и исходный комментарий пусты.
- Через настоящий HTTP изменены все **12** редактируемых полей PLOS-строки,
  включая кириллицу, HTML-символы, newline и `+%`; GET формы восстановил их точно.
  Другая строка удалена. Save/delete/cycle: `303 Location: /`.
- `up --force-recreate`: ID `d124f830a320… → f810b8ab4652…`, тот же image,
  тот же named volume, TOML read-only; `127.0.0.1:18759 → 8000`.
  Данные, PDF, правки и tombstone пережили смену контейнера.
- `POST /cycle` не изменил ни одну из **10 таблиц**. Анализ и texts защищены
  четырьмя abort-триггерами; лишняя попытка записи создала бы failure и провалила
  сравнение. Это наблюдение дополнено аудитом Master: подготовка текста и ML
  вызываются только для статей без успешного результата.
- `docker exec ... os.kill(1, signal.SIGTERM)` завершил только PID1;
  **тот же container ID**, `RestartCount 0 → 1`, снова running/healthy и HTTP 200.
  Events: `die(exitCode=0) → start`, без daemon stop/kill между ними.
  Реальная policy `unless-stopped`, `MaximumRetryCount=0`.
- `compose stop`: **1.598 s**, SIGTERM (`signal=15`), exit **0**, OOM=false,
  timeout 300 s. Явно остановленный контейнер остался остановлен;
  `compose start` вернул healthy/HTTP. После явного start Engine сбросил
  RestartCount в 0; доказательство policy относится к предшествующему 0→1.
- После recreate/restart/stop/start неизменны все таблицы и PDF,
  boundary/daily/membership/results/added, 12 правок и удаление. DB/PDF-directory/
  lock сохранили inode; WAL checkpoint закономерно изменил служебные WAL/SHM.
  `integrity_check=ok`, `foreign_key_check=[]`, journal `wal`.

Это **новый live-сбор на пустом volume**: `--resume` и `compose run` не использовались.
Reboot Engine/VDS и SIGKILL контейнера не выполнялись. Runtime policy проверена
выходом PID1; in-flight SIGTERM отдельно проверен ниже. Полное расписание, DST,
catchup и crash/daily-quota покрывает прежняя независимая приёмка
[#7](issue-7-independent.md), [transport fix](issue-7-transport-reacceptance.md),
[#8](issue-8-daily-quota-independent.md). Эти проверки не объявляются новыми Docker-тестами.

## 2. Независимый аудит real-live provenance и прокси

```bash
uv run --locked --group dev python docs/verification/issue-9-docker-audit.py \
  /tmp/opencode/issue9-docker-retry /tmp/opencode/issue9-independent-20261220-7c91 \
  --output docs/verification/issue-9-docker-independent-results.json
```

**Exit 0, PASS**. [Воспроизводимый аудит](issue-9-docker-audit.py),
[сохранённый JSON: хеши, источники, initial/runtime/events/TLS/cleanup](issue-9-docker-independent-results.json).
SQLite открыта read-only/immutable **после остановки**; WAL в обеих копиях отсутствует.

- Прежняя `f47b/failed-data` действительно совпадает по всем 10 таблицам с её
  `report.json:edited_deleted` и с committed `issue-9-docker-results.json`.
  SHA-256 прежней DB: `07c7a02f00257747caf100c8cd45b91f595cf9fcb3741c81e78d16cc2cf2a51c`.
  PDF заново извлечён и сверен с `texts`, а не только проверено имя файла.
  Исходные metadata, DOI/ArXiv, abstracts, texts и PDF побайтно совпали с новым
  live-сбором. Новые boundary/added закономерно отличаются: старые не подменялись.
- Аудит production composition: `build_opener()` → настоящий `Endpoint.page()`
  с жёстко заданным `https://api.semanticscholar.org/graph/v1/paper/search/bulk`;
  `Scholar` разбирает фактический JSON. PDF берётся из фактических metadata.
  В image/probe нет fake/replay source, alternate API URL, monkeypatch или
  отключения TLS validation. `--proxy` передаёт стандартные HTTP(S)_PROXY,
  а не заменяет Python-контракты. NO_PROXY ограничен localhost/127.0.0.1.
- Дополнительно выполнен **HTTP CONNECT → TLS handshake без GET/API-запроса**
  через тот же настроенный authenticated HTTP-прокси (port 3128).
  Default SSL context: CERT_REQUIRED и hostname checking включены.
  Peer: `*.semanticscholar.org`, SAN покрывает API, issuer
  **Amazon RSA 2048 S19**, TLS **1.3**, certificate expiry
  `Jun 23 20:52:40 2027 GMT`. Это forward TLS-туннель к настоящему API,
  не локальный fixture/replay или HTTP-ответ самого прокси.
  Credentials и Config.Env в evidence не записывались.
- Старый полный `f47b` остаётся **exit 1** из-за неподдерживаемого `start --wait`;
  последующий авторский `b69d --resume` — lifecycle на настоящих сохранённых
  данных, не fresh search. Старые 403/429 остаются FAIL. Новый полный прогон
  исправленного probe выше сам завершился exit 0 и не зависит от resume.

Первая черновая попытка нового read-only аудита дала exit 1 из-за предположения
о порядке колонок `rows`. Исправлен только audit: явный SELECT по именам;
последующие проверки прошли. DB/статьи/приложение не изменялись.
Предупреждения pypdf о необязательном fontTools не повлияли на точное совпадение текста.

## 3. Покрытие AC #9

| AC | Основание | Verdict |
| --- | --- | --- |
| 1: пять компонентов, один image/container, Python contracts | Свежие production build/topology/live HTTP; wiring и contracts.md | PASS |
| 2: общий Compose, автоматические DB/таблицы | Свежий пустой volume, production automatic startup без seed/ручного SQL | PASS |
| 3: persistence, initial и schedule | Новый live initial/daily; 10 таблиц/PDF/edits/deletion через recreate; прежние #7/#8 для catchup/DST/durable quota | PASS |
| 4: autostart, Docker после VDS reboot | Фактическая policy и PID1 0→1/recovery; инструкции systemd, явный stop соблюдён | PASS |
| 5: config/lifecycle/data/SSH | deployment.md: параметры, команды, backup/restore, loopback и SSH tunnel; уточнён persistent lock | PASS |
| 6: настоящий полный WSL-путь | Полный новый Docker live плюс прежний WSL ACCEPT; PDF/abstract/Blank/publish/edit/delete/restart | PASS |
| 7: реальные ресурсы и изоляция | SQLite/файлы/TCP/Docker, отдельные project/port/volume; API failures явно не PASS | PASS |
| 8: REST baseline, Master неизменен | Python protocols/composition и contracts.md; diff Master от `6c17889` пуст | PASS |
| 9: правила/Quard | Обязательный свежий gate exit 0, 0 diagnostics; suppression/config изменений нет | PASS |

## 4. Локальная SIGTERM-регрессия и Quard — отдельно

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_termination_finishes_current_portion_before_restart -v
uv run --locked --group dev python quard/check.py
git diff --check
git diff 56cfb6d -- src Dockerfile compose.yaml uv.lock pyproject.toml
git diff 6c17889 -- src/suplaper/workflow/master.py
```

SIGTERM: **exit 0, 1 test / 2.177 s / OK**. Это локальный удерживаемый настоящий
PDF-сокет, SQLite и процесс: текущая порция допубликовывается при SIGTERM.
Это не дополнительный live Semantic Scholar и не Docker busy-worker тест.
Quard: **exit 0, PASSED: 0 diagnostics**. Diff-check exit 0; оба code diff пусты.
Первый свежий gate: 11.6 s, raw `.quard/reports/20261220T141706Z-9a995fb7/raw/`;
после финального оформления audit/report gate выполнен снова перед commit.
Полный suite не повторялся: production/tests не менялись.

Standards: новых блокирующих нарушений нет. Прежний неблокирующий тестовый долг
H2/H3 и smells остаются в [session review](session-review.md#standards);
широкого рефакторинга здесь нет. Spec: все AC покрыты, открытых findings нет.
Маленькое уточнение deployment перечисляет `overview.daily.lock` и durable membership.

## 5. Evidence, очистка и передача

Полный raw report, command log и остановленная DB/PDF находятся в
`/tmp/opencode/issue9-independent-20261220-7c91/{report.json,commands.log,retained-data/}`.
Их SHA-256 сохранены в committed JSON; probe и audit воспроизводимы из checkout.
Raw source `f47b` остался нетронутым. Для нового live-прогона выбирайте новый
каталог/project/port; audit выше воспроизводит проверку именно сохранённых артефактов.

Probe выполнил только свой `compose -p suplaper-issue9-independent-7c91 ... down
--volumes --remove-orphans` и удаление своего image tag. После него отдельно:

```bash
docker ps -a --filter label=com.docker.compose.project=suplaper-issue9-independent-7c91 --format '{{.ID}}'
docker volume ls --filter label=com.docker.compose.project=suplaper-issue9-independent-7c91 --format '{{.Name}}'
docker network ls --filter label=com.docker.compose.project=suplaper-issue9-independent-7c91 --format '{{.Name}}'
docker image ls suplaper-issue9-independent-7c91 --format '{{.Repository}}:{{.Tag}}'
```

Все **exit 0, пусто**. Engine не перезапускался; пользовательские ресурсы и
глобальная очистка не затрагивались. До commit просмотрены status/diff/log;
amend/push и операции изменения GitHub issues не выполнялись.

**Передача: ACCEPT, #9 ready to close; acceptance blockers = 0.**
