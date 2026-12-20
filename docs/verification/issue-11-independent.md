# #11: свежая независимая приёмка Collector и ML service

2026-12-20. Baseline `b97532dc2dbc275c2bf74c943381e69527bdf967`;
реализация `7b97e6e41eafee8fcd0ab00bdda3aeda5205ece8`, проверяемый HEAD
`2dd088706dc40114bcf79b51d482a870cf8ff547` (уточнение provenance авторских проверок).
Исходное дерево чистое. Один независимый приёмщик, без субагентов.

**BLOCKED #11: успешный свежий metadata GET не подтверждён; источник возвращает 429.**
Новый live search уже **успешен**, путь до GUI и дальнейшие failure/lifecycle controls
подтверждены. Полный штатный live-probe всё же завершился exit 1 на metadata GET.
Блокирующих дефектов продуктового кода при чтении и выполненных локальных проверках
не найдено. Код принимается как база продолжения #12 по поручению пользователя;
это не полный ACCEPT #11. Issue остаётся **OPEN**, внешняя приёмка незавершена.

Прочитаны AGENTS.md, CODING_STANDARDS.md, инструкции tracker/domain, GLOSSARY.md,
контракты, deployment, авторский отчёт и инструменты #11, независимые отчёты #9/#10.
ADR отсутствуют. Через `gh issue view ... --json number,title,body,state,labels,comments`
самостоятельно получены #11 и #1: OPEN, comments отсутствовали.
Весь diff `b97532d..HEAD` изучен по Standards и Spec; авторские результаты
не использовались вместо новых запусков.

## 1. Свежий четырёхконтейнерный live

```bash
uv run --locked --group dev python docs/verification/issue-11-docker-probe.py \
  /tmp/opencode/issue11-independent-live-20261220-a \
  --port 18763 --proxy --pause 180
```

**FAIL: RuntimeError / настоящий HTTP 429**, project `suplaper-issue11-5d9186671141`.
Новые config/image/volumes, текущий HEAD, без seed/resume. Engine/CLI `28.5.1`,
Compose `v2.40.2-desktop.1`; build и запуск настоящие.

- Сначала действительно остановлен Collector: GUI доступен, внешний `/cycle` — 502
  с адресом и DNS-причиной; все десять таблиц пусты, нет collection boundary/daily slot.
- После возврата Collector автоматический production initial дошёл до настоящего
  `https://api.semanticscholar.org/graph/v1/paper/search/bulk` после паузы 180 s.
  Источник вернул `Too Many Requests ... apply for a key for higher rate limits`.
  Collector передал HTTP 400 с исходным `Semantic Scholar HTTP 429`, application
  сохранил ошибку фоновой работы. Probe завершился неуспешно.
- Остановленная SQLite независимо открыта read-only/immutable: **все таблицы пусты**,
  `integrity_check=ok`, `foreign_key_check=[]`. Неуспех не продвинул границу.
- Контейнеры, volumes, сеть и image только этого project удалены; raw report/logs/DB
  сохранены в каталоге прогона.

Вторая ограниченная попытка с более коротким настоящим предметным OR-запросом:

```bash
uv run --locked --group dev python docs/verification/issue-11-docker-probe.py \
  /tmp/opencode/issue11-independent-live-20261220-c \
  --port 18763 --proxy --pause 180 \
  --query '"rare disease named entity recognition" | "KV Cache in Diffusion LLMs"'
```

Project `suplaper-issue11-5b97e9c384dc`, **exit 1, но search и automatic daily успешны**:

- Из пустого volume production Collector действительно получил две статьи;
  приложение записало boundary `2026-12-20T16:24:29.994688+00:00` и daily
  `2026-12-20T04:00:00+00:00`, n=1, одну finished attempt, один полный текст,
  один окончательный пустой анализ и одну видимую строку; failures=0.
- Исходные metadata и аннотация не загружались из старой БД. Это новая настоящая
  цепочка search → remote Collector/text → remote ML → Storage → HTTP GUI.
- Затем дополнительный `GET /papers/fa67ce14393ce96ece7d7732e90f579e23382b21`
  через тот же Collector вернул **HTTP 400**. Штатный probe не печатает тело этого
  ответа, поэтому его исходная причина по одному этому прогону **не установлена**.
  Время завершения `2026-12-20T16:30:39Z`, source metadata/later controls в этом
  вызове probe не пройдены. Ошибка не переименована в PASS.

После нового паузированного запроса этого же metadata endpoint тело уже сохранено
и явно показывает 429 (ниже). Изменение query сопровождалось временем/паузой;
причинную связь между короткой query и восстановлением search приёмщик не утверждает.

Технический запуск `...-live-20261220-b` остановился на bootstrap harness;
повтор получил FileExistsError до создания report/project и до API-запроса.
Он не считается дополнительным результатом источника.

### Штатный доступ к API

Проверены окружение и наличие проектного `.env`: `SEMANTIC_SCHOLAR_API_KEY` не задан,
`.env` отсутствует. В обеих live-попытках используется существующий HTTPS proxy
тем же `--proxy`, что в успешных #9/#10; внутренние сервисы включены в NO_PROXY.
Никакой ротации адресов, изменения источника, replay или отключения TLS нет.

Заново выполнен `issue-9-docker-audit.py:tunnel()` — **CONNECT/TLS, API requests=0**:
TLS 1.3, hostname checking и CERT_REQUIRED, peer `*.semanticscholar.org`, issuer
Amazon RSA 2048 S19, expiry `Jun 23 20:52:40 2027 GMT`. Это штатный TLS-туннель,
не подставленный HTTP-источник. Credentials и Config.Env не записывались.

Проверены первичные документы:

- [API overview](https://www.semanticscholar.org/product/api): public endpoints
  доступны без ключа, общая unauthenticated квота 1000 RPS, возможно дополнительное
  throttling; рекомендуемый API key, начальная authenticated квота 1 RPS.
- [Graph OpenAPI](https://api.semanticscholar.org/graph/v1/swagger.json): штатный
  `/paper/search/bulk`, OR/точные фразы, поля, sort и publicationDateOrYear соответствуют
  production запросу; замена на relevance search не нужна для исправления запроса.
- [Status](https://status.api.semanticscholar.org/): All Systems Operational,
  Dec 20 без опубликованных incidents. Это не свидетельствует о доступной нам квоте.

Конкретная причина распределения квоты не установлена. Пауза не гарантирует доступ
к общей квоте; успешный metadata API сам по себе не подтверждает bulk search.
Отдельный новый production Collector после завершения второго поиска:

```bash
uv run --locked --group dev python /tmp/opencode/issue11-independent-metadata.py
```

**FAIL, exit 1**, `/tmp/opencode/issue11-independent-metadata-20261220-b/report.json`:
пауза 180 s, тот же paperId, `2026-12-20T16:36:13Z`, HTTP 400 с телом
`{"error": "Semantic Scholar HTTP 429: ... Too Many Requests ..."}`.
Это независимое фактическое наблюдение 429, не восстановленное предположение о
потерянном теле предыдущего ответа. Запрос не использует Storage или сохранённый ответ.
Предварительный metadata harness a был отменён во время ожидания предыдущего probe,
до запуска Collector и до API-запроса. Новых бесконечных повторов нет.

### Продолжение controls на точных новых live-данных

```bash
uv run --locked --group dev python /tmp/opencode/issue11-independent-continuation.py
```

**Exit 0, PASS_LIVE_DATA_CONTINUATION**, project
`suplaper-issue11-independent-continuation-a`, каталог
`/tmp/opencode/issue11-independent-continuation-20261220-a`.
Собственный harness восстанавливает **точную полную остановленную SQLite прогона c**
в новый изолированный volume. Все десять tabular hashes до controls равны initial c:
сохраняются его новый boundary, первая finished attempt и уже успешный результат.
Четыре finality guards из c также восстановлены. Источник не заменяется; это
продолжение на данных текущего fresh search, не новый поиск и не seed из #10.

Затем исполнен без изменения набор controls `issue-11-docker-probe.py` после его
metadata-запроса: отказ Collector, отказ ML, восстановление, отказ публикации и
публикация при выключенных Collector/ML. Первый успешный текст/анализ остался
неизменным; вторая статья получила полный настоящий PDF и окончательный Blank.
Итог — две статьи/два текста/два анализа/две строки, три ожидаемые ошибки
(Collector, ML, publication), одна finished daily attempt прежнего слота.

Все 12 ручных полей, удаление, PID1 policy Collector/ML/Storage при живом application,
recreate каждого из четырёх сервисов, повторные циклы, общий stop/start, volume/port
isolation, PDF и SQLite integrity/WAL прошли. Final snapshots неизменны после
ручных действий. Resume не объявляется полным успешным запуском исходного live-probe:
его незавершённый metadata GET остаётся внешним блокером AC1.

## 2. Независимый Docker на сохранённых настоящих metadata

```bash
uv run --locked --group dev python docs/verification/issue-11-docker-saved.py \
  /tmp/opencode/issue11-independent-saved-20261220-a \
  /tmp/opencode/issue10-independent-20261220-a91f/storage-data/overview.sqlite3 \
  --port 18764 --proxy
```

**PASS_SAVED_DATA_ONLY**, project `suplaper-issue11-saved-2b7cb8686d0d`.
Вход — остановленная БД прежней **независимой** успешной live-приёмки #10, read-only.
В новый Storage переданы через REST только две исходные статьи и успешная граница;
готовые тексты, анализы, строки и расписание не переносились. Это не новый поиск.

- Четыре production контейнера: Storage/Collector/ML/application. Один новый daily
  n=1 завершил одну историческую попытку; новая строка и один пустой результат.
- Collector остановлен: ожидающая статья получила failure, прежний успешный текст
  и анализ не изменились. Collector восстановлен, ML остановлен: полный текст
  сохранён, ещё один failure, нового успешного анализа нет.
- ML восстановлен по прежнему адресу, application не перезапускался: две статьи,
  два полных текста, два окончательных анализа, две строки, ровно две ошибки.
  Четыре SQL abort-guard установлены **до первого анализа**: повторный успешный
  текст/анализ запрещён и при восстановлении, и при последующих циклах.
- Collector заново скачал настоящий PLOS PDF по исходной ссылке:
  **2 169 905 bytes / 94 695 characters**. Весь извлечённый текст совпал с ML-входом
  Storage; другая статья использовала свою аннотацию, **1 847 characters**.
  Все 11 полей production удалённого Blank пусты.
- Через внешний HTTP сохранены все 12 полей формы с HTML-символами/newline/+%; другая
  строка удалена. `/cycle` при выключенных Collector/ML не изменил ни одной таблицы.
- По отдельности SIGTERM PID1 Collector, ML и Storage: тот же container ID,
  RestartCount 0→1; application сохранял ID и RestartCount 0.
- Каждый из четырёх контейнеров отдельно force-recreated, затем общий stop/start:
  все десять таблиц, PDF, правки, tombstone, boundary, daily/attempt неизменны.
  Ровно четыре healthy-сервиса; непересекающиеся volumes; SQLite только у Storage,
  PDF только у Collector, application без обоих; внутренних host ports нет.
  SQLite integrity `ok`, foreign keys `[]`, WAL.

## 3. Монолит на текущем HEAD

```bash
uv run --locked --group dev python /tmp/opencode/issue11-independent-monolith-saved.py
```

**PASS_MONOLITH_SAVED_DATA_ONLY** в
`/tmp/opencode/issue11-independent-monolith-saved-20261220-b`, project
`suplaper-issue11-independent-monolith-b`. Собственный harness приёмщика использует
production `compose.yaml` и проверенные collection/lifecycle helpers #9.
Новый image/volume; в manual startup внесены только две прежние настоящие metadata
и boundary через production Harvest, затем контейнер переведён в automatic mode.
Новый initial search здесь намеренно не заявляется.

Automatic daily n=5 создал оба текста/пустых анализа/строки, failures=0, две finished
attempts. Полный PDF/abstract совпали с распределённым результатом. Все 12 полей,
удаление, guards, recreate, повторный cycle, PID1 policy 0→1, graceful stop/start,
inodes DB/PDF/lease и integrity прошли; один production-only nonroot контейнер.

Первый собственный harness `...-monolith-saved-20261220-a` проверил ручной путь и
lifecycle, но ошибочно потребовал daily lease у `--manual`: KeyError
`overview.daily.lock`. Это **ошибка harness, не PASS и не дефект продукта**.
Исправлен только временный harness: новый прогон b включил настоящий automatic daily.
Первая остановленная копия и error сохранены; оба project полностью очищены.

Остановленные DB/PDF дополнительно проверены собственным
`/tmp/opencode/issue11-independent-audit.py`: **PASS_READ_ONLY_AUDIT**.
Все десять табличных digest совпали с runtime snapshots; полный PDF извлечён заново
на хосте и равен сохранённому тексту. Optional предупреждения pypdf/fontTools
не подавлялись. Результаты — `/tmp/opencode/issue11-independent-audit.json`.

## 4. Регрессии, контракты и Web Master

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
uv run --locked --group dev pyright
git diff --exit-code 60ddf48 -- src/suplaper/workflow
git diff --exit-code b97532d -- src/suplaper/catalog/__init__.py \
  src/suplaper/text/__init__.py src/suplaper/model/__init__.py \
  Dockerfile compose.yaml pyproject.toml uv.lock
git diff --check b97532d..HEAD
```

Suite: **OK, 98 tests / 516.176 s; 79 passed + 19 explicit live skips**.
Включены remote invalid-schema recovery, publication-only recovery и in-flight daily
quota через все четыре процесса: Storage stop → GUI 502 → recovery; обе очереди n=1,
finished attempts и отсутствие добора после рестарта с n=3 и выключенными Collector/ML.
Пропуски не считаются live-PASS; новые source observations описаны в разделе 1.
Pyright: **exit 0, 0 errors/warnings**.
Workflow diff относительно принятого монолита `60ddf48` — **пуст, exit 0**.
Catalog/Text/Model Protocol, monolith deployment/dependencies — пустой diff.
Также пуст diff для прежних Endpoint/Scholar/Abstract/Pdf/Blank, Daily/Portion,
Harvest/Sqlite, GUI и браузерной Application. Diff-check — exit 0.

Удалённые Catalog/Text/Model меняют только wiring/transport, не правила координации.
Collector материализует все страницы до успешного ответа, fallback остаётся в нём;
HTTP-клиент не подставляет локальную аннотацию при отказе сервиса. ML получает один
полный вход, возвращает одну mapping; Storage сохраняет прежнюю schema validation.
Connection переводит 400/404/остальные ошибки в ValueError/LookupError/OSError,
сохраняет адрес/ответ/cause; скрытых retry нет. Успех отделён от публикации.

Обязательный `uv run --locked --group dev python quard/check.py`:
**exit 0, 0 diagnostics, 14.436 s**;
raw `.quard/reports/20261220T163806Z-a0b6f227/raw/`.
Повторный gate перед коммитом: **exit 0, 0 diagnostics, 10.742 s**;
raw `.quard/reports/20261220T163923Z-c4117acb/raw/`.

## Standards

Новых блокирующих нарушений не найдено. Прежний H2/H3 из
[session-review](session-review.md#standards) остаётся: неполный набор reusable
behavioral fakes и слабая локализация составных end-to-end assertions.
Новые `test_rest.py:113,304,479` продолжают второй паттерн — предложение отдельной
задачи о диагностике, не доказанный дефект продукта. Эвристические smells:
дублирование composition roots и размещение общего HTTP-транспорта в `storage/`;
они уже явно отмечены автором. Приёмщик не выполнял скрытый рефакторинг.
Отдельное замечание к диагностике probe: metadata HTTPError на
`issue-11-docker-probe.py:139` не выводит response body. Предлагается отдельная задача
дополнить error evidence; продуктовая семантика ошибок от этого не меняется.

## Spec: все критерии #11

| AC | Независимое основание | Verdict |
| --- | --- | --- |
| 1: отдельный Collector, поиск/metadata/text REST | Новый успешный search, полный PDF/fallback; metadata GET отдельно воспроизвёл source 429, свежего 200 нет | PARTIAL: metadata live BLOCKED |
| 2: отдельный ML, один вход/все пустые поля | Production remote Blank, две новые успешные обработки и формы | PASS |
| 3: контракты/ошибки; прежний Web Master | Пустой diff Protocol/workflow, transport review, failure/schema/publication controls | PASS |
| 4: общий Compose четырёх контейнеров | Новый build/runtime/lifecycle/topology/volume audit | PASS |
| 5: обзор, поиск, текст, очереди, публикация | Новый search→GUI в c, exact-live-data continuation, полный набор queue/slot/failure HTTP-регрессий | PASS |
| 6: ошибки не успех; окончательность при восстановлении | Остановки Collector/ML, error history, SQL guards до первого анализа, повторная публикация без сервисов | PASS |
| 7: новый внешний HTTP/live путь; реальные ресурсы; монолит | Новый успешный search→Collector/text→ML→Storage→GUI; controls на точной копии новой БД; новый Docker монолит на реальных saved metadata | PASS, составное evidence; исходный probe exit 1 |
| 8: адреса/среда документированы; без LLM | README/contracts/deployment, production wiring/dependencies | PASS |
| 9: правила/Quard | Ручной review, Pyright и Quard exit 0 / 0 diagnostics | PASS |

**8 критериев подтверждены; AC1 частично BLOCKED**: отсутствует собственный успешный
свежий `GET /papers/<paperId>` к настоящему источнику. Авторский прежний metadata 200
не заменяет этого наблюдения. Новая цепочка от поиска до GUI уже подтверждена,
и этот успех не надо снова считать отсутствующим.

После доступности квоты/штатного API key нужно подтвердить metadata GET и повторить
полный live-probe с короткой query из раздела 1 в новом изолированном каталоге,
чтобы получить единый завершённый raw PASS. Текущие 429/HTTP 400 и exit 1 сохраняются
неуспехами; continuation PASS не выдаётся за устранение внешнего блокера.

## Evidence и передача

Raw команды, JSON, logs и остановленные данные — в перечисленных `/tmp/opencode/`
каталогах. Пользовательские volumes/данные не использовались. Product/tests и
авторские артефакты не изменены; push не выполняется. Самостоятельно проверена
очистка containers/volumes/networks/images всех новых Docker project — пусто.

SHA-256 ключевых остановленных артефактов:

| Артефакт | SHA-256 |
| --- | --- |
| Fresh live c DB | `376118f89b2665794cf9201281ede7938b07364d310e0903d8f6421478a255aa` |
| Fresh live c report | `999b9744b7617d18a05bc60747a010c427efc5e9e44e578cbf2745521a2a0a91` |
| Live-data continuation DB | `48fb1f0b3245e37cd45b5789086a202bd6338db5ad150f59014a7697bf4260f4` |
| Live-data continuation report | `80b1a12a48503ceb71fd917ab833faa78e3a89b98069462232bc7043b264f84e` |
| Metadata 429 report | `45c8efc48adc95434bd525b18a5367340978608ac7ecf6315ecf1b588a2a03f8` |
| Monolith b DB | `b34262bb884665bc82dfd6989cedd7516378ca4e6794a2ec7e5c4d6967a95bf0` |
| Полный PDF во всех успешных обработках | `47b47158046e393e82b70ec8d9c608105e90e202e471a5da0891bd167e1bce9b` |
| Собственный continuation harness | `d8a115cbc78dfddc762b58f3a1fe310eb95f2f15c69c6ba3e8794503256743b4` |

Перед коммитом проверяются status/diff/log, staged diff и diff-check; stage только
отчёта и локальных status-ссылок. После коммита — честный комментарий к #11,
**без закрытия**. #1 также остаётся OPEN. Для продолжения #12 продуктовый код
`7b97e6e` принят; **полный verdict #11 — BLOCKED**, незавершённая внешняя приёмка AC1
передаётся явно. Новых блокирующих code findings: Standards 0, Spec 0;
внешний acceptance blocker: 1.
