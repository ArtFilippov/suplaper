# #10: свежая независимая приёмка отдельного Storage

После коммита отчёта `d217c10` [#10 закрыт после независимого ACCEPT](https://github.com/ArtFilippov/suplaper/issues/10#issuecomment-7889288773)
командой `gh issue close 10`: CLOSED, `2026-12-20T15:23:19Z`.
Среди #2–10: **9 closed / 0 open**. #1 OPEN до #11/#12.
Ниже — исходный отчёт до закрытия; итоговые ссылки и локальный статус обновлены отдельно.

2026-12-20. Baseline `60ddf4880e1c5571acb3c5a12f78e37b20cc1f45`;
проверен `4e695fe944e04e0355e46171fba0c11bbe5e8ec1`.
Исходное дерево чистое. Один свежий независимый приёмщик, без субагентов.

**ACCEPT #10 — все восемь критериев приняты, блокеров 0.**
На момент записи отчёта issue OPEN; после коммита отчёта пользователь поручил
прокомментировать и закрыть #10. Итоговый tracker/status фиксируется отдельно.

Прочитаны AGENTS.md, CODING_STANDARDS.md, инструкции tracker/domain, GLOSSARY.md,
контракты, deployment, авторские evidence и прежняя независимая приёмка #9.
ADR отсутствуют. Через `gh` самостоятельно прочитаны #10 и #1 с comments:
обе OPEN, comments отсутствуют. Изучен весь diff `60ddf48..HEAD`, включая
composition roots, REST, HTTP-адаптеры, Compose, тесты и оба Docker probe.
Авторский PASS не использовался как замена новым запускам ниже.

## 1. Свежий двухконтейнерный Docker/live

```bash
docker version --format '{{json .}}'
docker compose version
uv run --locked --group dev python docs/verification/issue-10-docker-probe.py \
  /tmp/opencode/issue10-independent-20261220-a91f \
  --port 18761 --proxy --pause 120
```

Все **exit 0**. Engine/CLI `28.5.1`, Desktop `4.48.0`, Compose
`v2.40.2-desktop.1`. Полный probe `result=PASS`, project
`suplaper-issue10-4c4a17b1edae`. Новые config/image/volumes, без resume/seed:
production CLI самостоятельно создал схему, собрал статьи и выполнил daily.

- Ровно **два healthy-контейнера**, Storage и application. Production image
  `sha256:57fa610b75b3c68b81b28804a49fa5bd48806fd5b788ba53f9cb74c01f1db30d`.
  SQLite только в volume Storage; mounts не пересекаются; в application SQLite нет.
  GUI — `127.0.0.1:18761`, у Storage нет опубликованного host port.
- Настоящий Semantic Scholar, production `Blank`, две исходные статьи, два текста,
  два окончательных пустых анализа, две строки, **failures=0**. Пауза 120 s перед
  настоящим запросом. Новых 429/других внешних ошибок в этом прогоне нет.
- Initial boundary `2026-12-20T15:09:32.792459+00:00`, daily
  `2026-12-20T04:00:00+00:00`, одна durable selection, две finished attempts.
- Настоящий PLOS PDF: **2 169 905 bytes / 94 695 characters**. Полный текст всех
  страниц совпал с удалённым `texts`. Другая статья без PDF использовала свою
  настоящую аннотацию, **1 847 characters**. Все 11 полей анализа и comment пусты.
- Через внешний HTTP изменены все **12** полей формы, включая HTML-символы,
  newline и `+%`; другая строка удалена. Исходные metadata/texts/analyses не менялись.
- Завершён PID1 Storage через SIGTERM: тот же container ID,
  **RestartCount 0 → 1**. Application сохранил свой ID и RestartCount 0.
- Затем каждый контейнер отдельно force-recreated. Повторные внешние `/cycle`
  не изменили ни одной из десяти таблиц после ручных действий. Четыре SQL abort-guard
  запрещали повторную подготовку успешного текста и сохранение анализа.
- Общий stop/start сохранил таблицы, PDF, правки, tombstone, boundary, daily и
  состояния попыток. SQLite: `integrity_check=ok`, `foreign_key_check=[]`, WAL.

Изучена корректность probe: он не заменяет источник/ML, не копирует старую БД,
ошибки background/live завершают его неуспехом, проверяет не только health,
но и данные/формы после lifecycle. `--proxy` передаёт стандартное окружение;
`NO_PROXY` включает внутренний Storage. В production сборке `Endpoint` имеет
настоящий HTTPS URL Semantic Scholar, `Pdf` использует фактические metadata;
подмен API, replay и отключения TLS validation нет.

## 2. Монолит на проверяемом HEAD — новый Docker/live

```bash
uv run --locked --group dev python docs/verification/issue-9-docker-probe.py \
  /tmp/opencode/issue10-independent-monolith-20261220-a91f \
  --project suplaper-issue10-monolith-a91f --port 18762 --proxy
```

**Exit 0, PASS**, новый пустой volume и новый настоящий поиск, без resume.
Один image/container; production-only installed package, UID/GID 10001.
Image `sha256:7cba09a3404b3ae6d629fb8b55115e88ac627c9d55214ba450cded08a0756530`.
Initial boundary `2026-12-20T15:16:43.573167+00:00`; две статьи/два текста/два
анализа, failures=0, полный PDF и abstract fallback. Все 12 ручных полей,
удаление, recreate, повторный cycle под finality guards, PID1 restart policy
0→1 и stop/start прошли. Штатный stop **1.546 s**, exit 0, OOM=false.

Обе остановленные live SQLite дополнительно открыты **read-only/immutable**:
все десять табличных digest совпали с соответствующими final snapshots;
integrity/foreign keys проверены заново. Полный PDF извлечён независимо с хоста.
Исходные metadata и оба полных ML-входа монолита и удалённой сборки совпали
побайтно; времена collection/публикации закономерно разные.

## 3. Независимые REST/failure/crash controls

```bash
uv run --locked --group dev python /tmp/opencode/issue10-independent-extra.py \
  /tmp/opencode/issue10-independent-extra-a91f
```

**Exit 0, PASS.** Собственный одноразовый probe приёмщика, сохранён вместе с
изолированными данными и JSON. Это дополнительные локальные проверки на заранее
сохранённых тестовых metadata, **не новый live Scholar**. SQLite, файлы, процессы,
PDF/TCP и HTTP настоящие; Catalog/Search не заменялись. Ключевые наблюдения:

- Через HTTP-адаптер: повторный save не меняет metadata; trigger отвергает запись
  boundary — откатываются и все новые статьи, и граница; клиент получает OSError
  с HTTP 503 и исходной причиной. Затем сохраняются **226 уникальных статей**
  с overlap, без initial-лимита на Storage/еженедельном пути.
- Неполная схема результата отвергнута, `ready` остаётся false; чужой `paperId`
  при retain нарушает настоящий foreign key. Повторные complete/publish не меняют
  исходный результат и ручные поля; repeated delete/publish не возвращает строку.
  После рестарта сохраняются metadata, результат, tombstone, error history и Journal.
- При n=2 зарезервированы fresh-0, fresh-1, older-0, older-1.
  Для fresh-0 trigger отвергает analysis: failure сохранён, попытка finished.
  Fresh-1/older-0 успешны; older-1 удерживается настоящим PDF-сокетом в состоянии
  **started**. Расписание ещё не отмечено успешным.
- Пока PDF удерживается, внешний GUI редактирует fresh-1 и удаляет older-0.
  Добавлены новые более приоритетные fresh/historical кандидаты. Приложение
  завершено **SIGKILL**, Storage — SIGTERM; оба процесса запущены снова с n=4.
- Возобновляется только исходная membership: все четыре attempts становятся finished,
  видимы fresh-1 и older-1. Правки сохранены; older-0 скрыт; единственная прежняя
  failure не повторяется в том же слоте. Guards исключают пересохранение успешных
  texts/analyses. У приложения нет SQLite.
- Повторное чтение того же слота с n=10 пусто. Для следующего явно заданного slot
  очередь снова допускает fresh-0 после ошибки и исключает все успешные analyses.
  Это проверка slot-контракта; системные часы и календарь не подменялись.

## 4. Регрессии, типы и неизменность Web Master

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
uv run --locked --group dev pyright
git diff --exit-code 60ddf48..4e695fe -- src/suplaper/workflow src/suplaper/gui \
  src/suplaper/website/application.py src/suplaper/storage/__init__.py \
  src/suplaper/storage/collection.py src/suplaper/storage/queue.py \
  src/suplaper/storage/overview.py src/suplaper/schedule/journal.py \
  Dockerfile compose.yaml pyproject.toml uv.lock
git diff --check 60ddf48..4e695fe
uv run --locked --group dev python quard/check.py
```

Suite: **exit 0, 92 tests / 434.738 s / 73 passed + 19 explicit live skips**.
Включены remote restart-inflight quota, publication-only recovery и HTTP GUI
persistence. Skips не считаются live PASS; новые настоящие live — разделы 1–2.
Pyright: **exit 0, 0 errors/warnings**. Сравнение Web Master/GUI/контрактов и
монолитного deployment: **exit 0, diff пуст**. Diff-check: exit 0.
Quard перед коммитом отчёта: **exit 0, 0 diagnostics**.
Первый gate: 6.713 s, raw `.quard/reports/20261220T152239Z-daf08bd8/raw/`.
После актуализации acceptance/status обязательный Quard выполнен ещё раз перед коммитом.

Также пуст diff для прежних `catalog`, `text`, `model`, `Sqlite`, `Harvest`,
`Daily`, `Portion`, `Edition`, `Agenda`. REST делегирует им; остальные компоненты
в remote wiring используют только HTTP-адаптеры, SQLite не открывают.
`Review` перенёс прежние 18 labels из composition root без изменения схемы.

## 5. Все критерии #10

| AC | Независимое основание | Verdict |
| --- | --- | --- |
| 1: отдельный Storage и REST существующих операций | Production Docker, REST routes/adapters, CRUD/collection/queue/journal/error controls | PASS |
| 2: прежние Python-контракты; SQLite только в Storage | Пустой diff Protocol, аудит remote wiring, отдельные mounts, отсутствие клиентской SQLite | PASS |
| 3: Web Master неизменен | Пустой diff всего `src/suplaper/workflow/` относительно `60ddf48` | PASS |
| 4: общий Compose двух контейнеров, durable SQLite | Новый build/up, ровно два healthy-сервиса и непересекающиеся volumes | PASS |
| 5: браузерные просмотр/правка/удаление, прежние правила | Новый live HTTP, все 12 полей, PDF/abstract/Blank, обе квоты и порядок очередей | PASS |
| 6: рестарты, результаты/правки/состояния/удаления, без повторного анализа | PID1/recreate/stop-start плюс независимый SIGKILL во время PDF, n=2→4→10, guards, error/journal recovery | PASS |
| 7: внешний live HTTP с настоящими ресурсами; рабочий монолит | Два новых production Docker/live проекта, полный read-only аудит DB/PDF; локальные controls обозначены отдельно | PASS |
| 8: правила проекта и обязательный Quard | Ручной Standards review, Pyright и Quard 0 без изменения проверок/подавлений | PASS |

### Standards и оставшиеся замечания

Новых блокирующих нарушений нет. Прежний неблокирующий тестовый долг
[H2/H3](session-review.md#standards) остаётся: reusable behavioral fakes покрывают
не все порты, а составные end-to-end assertions дают слабую локализацию сбоя.
Новые `test_rest.py:110–128,172–174,245–247` продолжают второй паттерн;
это повод для отдельной задачи о диагностике, не доказанный дефект продукта.

Эвристический smell: монолитный и remote composition roots дублируют сборку
Master/расписания; предлагается отдельная задача согласования wiring при следующих
сервисных границах. Автоматический рефакторинг в приёмку не входит.
Предупреждения pypdf об optional fontTools не подавлялись; полные тексты совпали.
19 широких live-сценариев родителя заново не исполнялись; принятые прежние правила
дополнены свежими offline-регрессиями и двумя узкими полными live-путями.
429 остаётся неуспехом; исторические авторские ошибки не переименованы в PASS.

## 6. Evidence, очистка и передача

Raw команды, reports и остановленные данные новых Docker-проектов:

- `/tmp/opencode/issue10-independent-20261220-a91f/` — `report.json`, `commands.log`,
  `storage-data/`, `application-data/`;
- `/tmp/opencode/issue10-independent-monolith-20261220-a91f/` — `report.json`,
  `commands.log`, `retained-data/`;
- `/tmp/opencode/issue10-independent-extra-a91f/` — `report.json`, contract/inflight
  SQLite, application files/logs. Поле `recovered.membership` содержит исходный
  snapshot перед SIGKILL; отдельный assert проверил все четыре итоговых finished.

Контрольные SHA-256 остановленных артефактов:

| Артефакт | SHA-256 |
| --- | --- |
| Distributed DB | `a0486269dbf6a24a9490366ed2247331172c966850339ec6600f99b14e4f1dfe` |
| Distributed report | `8545520ea101db3dff64e848f176022b41626031b48d7fa2662a5eab5bec860b` |
| Monolith DB | `95dbcc6d4fd7895cebcc40f1581f9ed692f87100d3de671514841754304e672e` |
| Monolith report | `dd5525fd91c3883f6890bc7ae67cffbe0ebdb054495f1d10a10ba54e0abba00b` |
| PDF в обоих live-проектах | `47b47158046e393e82b70ec8d9c608105e90e202e471a5da0891bd167e1bce9b` |
| `/tmp/opencode/issue10-independent-extra.py` | `c780153305bceb0770f5ac2cd1edb0651b752842f69f9b104c8134f178ab7b41` |

Оба probe выполнили только project-specific cleanup. Независимые `docker ps -a`,
`volume ls`, `network ls` с project label и `image ls` с project repository:
**exit 0, пусто** для обоих проектов. Engine и пользовательские данные не менялись.

Перед коммитом проверяются `git status`, `git diff`, `git log --oneline -10`,
staged diff и `git diff --cached --check`; stage только собственного отчёта.
Продуктовый код, tests и исходные авторские артефакты не изменены.
**Spec: 8/8 PASS; открытых code findings 0; ACCEPT #10.**
