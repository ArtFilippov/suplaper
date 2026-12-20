# Финальная независимая проверка N1–N4 и metadata-критерия #11

2026-12-20. Проверен `7a6ab63bdca232f64f45ee2e9d7863f369a9b327`,
diff исправлений `8a4ffff..7a6ab63`, общая baseline `60ddf48`.
Исходное дерево чистое. Один свежий приёмщик, без субагентов.

**N1–N4 RESOLVED; новых блокирующих code findings нет. #11 и #12 BLOCKED / OPEN:**
единственная новая metadata GET-попытка после штатной паузы 180 s снова получила
настоящий Semantic Scholar 429. Это exit 1, не PASS или skip.

Прочитаны AGENTS.md, CODING_STANDARDS.md, инструкции tracker/domain, GLOSSARY,
контракты, оба исторических independent reports, отчёт исправлений и используемые
probes/fixtures. ADR предметного контекста отсутствуют. Самостоятельно получены
свежие body/comments/state #11/#12/#1 и state #10 через `gh issue view`.
Исторические independent reports сохранены.

## Standards: N1–N4

| Finding | Verdict и проверенное основание |
| --- | --- |
| N1, P2: empty-slot sentinel | **RESOLVED.** `storage/persistence.py:18–20`, `ports.py:36–41`: отдельные `queue()` и `slot(slot)`. `Candidates.pending()` делает одну `/queue`-выборку; `Pending.pending()` обращается только к `/slots/<slot>`, до пустого ответа. В `main/__main__.py:394–404,439–450,503–522` очередь передаётся явно: manual использует standalone, automatic — pinned slot. Storage route возвращает только один claim и не продолжает генератор до обработки клиентом. Проверены `Portion` и обе HTTP-фикстуры; новые queue tests и прежний remote in-flight quota/restart test прошли. |
| N2, P3: новые порты без reusable fakes | **RESOLVED.** `catalog/articles.py:11–19` реализует `Metadata`: выбор по identity и явный `LookupError`. `storage/local.py:15–60` реализует `Exchange` через настоящий `Website` и JSON, переводит 400/404/остальные ошибки в ValueError/LookupError/OSError. Оба используются узкими клиентскими тестами; полный ML-вход наблюдается в настоящем файле, queue — в настоящей временной SQLite. Fakes не подключены к production wiring или live source. |
| N3, P3: составные recovery/live assertions | **RESOLVED.** `website/test_rest.py:109–163,530–618` теперь содержит 7 recovery и 13 live-проверок отдельных результатов; fixture — `rest_utils.py`. Сопоставлены все прежние условия: rejection, обе восстановленные статьи, причины/число ошибок, edits/deletion, Blank, полный PDF, исходные metadata/analysis/text/publication, schedule/boundary и файлы. Отдельные запросы ко всем строкам таблиц сохраняют прежний invariant и не скрывают потерю записей за JOIN. Finality guards сохранены, добавлено сравнение failure history после повторного цикла. Общая live-fixture выполняет один поиск; ошибка кэшируется как ошибка, не успех/skip и не повод повторять запрос для каждой assertion. |
| N4, P3: reflection в monolith probe | **RESOLVED.** `issue-12-monolith-probe.py:82–89` вызывает неизменённый публичный CLI #9 с `--existing`, проверяет subprocess exit, объединяет evidence и сохраняет retained data. `runpy`/`__globals__` удалены. Итог явно `PASS_MONOLITH_SAVED_DATA_ONLY`, `live_search=false`. Прежние collection/lifecycle/finality проверки принадлежат #9 и не вырезаны. Новый Docker-прогон не повторялся: прочитаны код CLI и авторский raw report с этим итогом. |

Новых documented violations или блокирующих smells в исправлениях не найдено.
Прежний H2/H3-долг остальных интерфейсов/составных тестов и дублирование wiring
остаются предложениями отдельных задач из [session-review](session-review.md),
а не основанием расширять текущие исправления.

## Spec: очереди, workflow и реальные ресурсы

Самостоятельно выполнены, все **exit 0**:

```bash
git diff --exit-code 60ddf48 7a6ab63 -- src/suplaper/workflow/
git diff --exit-code 8a4ffff 7a6ab63 -- src/suplaper/catalog/catalog.py \
  src/suplaper/gui/gui.py src/suplaper/model/model.py src/suplaper/storage/storage.py \
  src/suplaper/text/text.py src/suplaper/storage/queue.py \
  docs/verification/issue-9-docker-probe.py compose.micro.yaml compose.yaml \
  Dockerfile pyproject.toml uv.lock
git diff --check 8a4ffff..7a6ab63
```

Workflow целиком идентичен принятому монолиту. REST routes/payloads/statuses прежние;
меняется выбор внутреннего порта, не durable membership, две квоты или finality.
Тесты не ослаблены; настоящие SQLite, файлы и TCP-сокеты в HTTP-проверках сохранены.
Локальные behavioral fakes не выдаются за live-приёмку.

Свежие узкие проверки приёмщика:

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.catalog.test_metadata tests.suplaper.storage.test_exchange \
  tests.suplaper.storage.test_queue -v

SUPLAPER_LIVE=0 SUPLAPER_REMOTE=1 uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_rest.TestRest.test_invalid_remote_analysis_is_not_final \
  tests.suplaper.website.test_rest.TestRest.test_invalid_remote_analysis_is_not_published \
  tests.suplaper.website.test_rest.TestRest.test_invalid_remote_analysis_retains_each_failure \
  tests.suplaper.website.test_rest.TestRest.test_remote_analysis_recovers_without_restarting_application \
  tests.suplaper.website.test_rest.TestRest.test_recovered_analysis_does_not_overwrite_edits \
  tests.suplaper.website.test_rest.TestRest.test_recovered_analysis_does_not_resurrect_deletions \
  tests.suplaper.website.test_rest.TestRest.test_recovered_analysis_is_not_attempted_again \
  tests.suplaper.website.test_rest.TestRest.test_remote_storage_restart_preserves_inflight_daily_quota -v
```

**5 passed / 0.028 s** и **8 passed / 25.825 s**, оба exit 0, без skips.
Вторая команда использует настоящие отдельные сервисы/HTTP, неверный ML-ответ,
восстановление по прежнему адресу, ручные правки/удаление и Storage restart
посреди daily n=1 с последующим n=3 без добора обеих очередей.

Полные suites не повторялись. Прочитаны авторские raw summaries и exit JSON:
local/remote — каждый 120 tests, **93 passed + 27 skips**, exit 0;
окончательный HTTP-модуль — каждый 28 tests, **15 passed + 13 skips**, exit 0.
Это прежние прогоны, не новые собственные результаты и не live PASS.

## Одна новая fresh metadata GET-проверка #11

После source review выполнена ровно одна попытка:

```bash
uv run --locked --group dev python /tmp/opencode/issue12-final-independent-metadata.py
```

**BLOCKED, exit 1**, 18:25:18.870224–18:28:20.438512 UTC.
Отдельный production `suplaper.main.collector`, новый изолированный каталог,
настоящий TCP `GET /papers/fa67ce14393ce96ece7d7732e90f579e23382b21`.
Из прежней read-only SQLite взят только paperId; metadata запрошены заново у Graph API,
Storage/готовые ответы не используются. Collector наследует прежний HTTPS proxy;
локальный клиент соединяется напрямую с loopback. API key отсутствует.
Штатная пауза **180 s**, фактическое ожидание **180.674 s**, timeout источника 40 s.

Collector HTTP **400**, полное тело:

```json
{"error": "Semantic Scholar HTTP 429: {\"message\": \"Too Many Requests. Please wait and try again or apply for a key for higher rate limits. https://www.semanticscholar.org/product/api#api-key-form\", \"code\": \"429\"}"}
```

Raw: `/tmp/opencode/issue12-final-independent-metadata-20261220-a/` — `report.json`,
точные байты `response-body.json`, `collector.log` (один GET, 400, 222 bytes).
В report сохранены command/timestamps/commit/source hashes. Collector завершён;
независимый connect к его порту 43625 вернул ECONNREFUSED.
Broad search/live после 429 не запускались; смены источника, ротации адресов и retry нет.

| Артефакт | SHA-256 |
| --- | --- |
| report.json | `d35119c2eb864aaea4dc88b4438f7b7cf89bb300109d4993684a61c29394f7c0` |
| response-body.json | `4768fbc464dd68d4413ee592b4affd1f6f9078d1d000d361097a29fb741864b1` |
| временный metadata harness | `bebd1b8fda29b482da3fe95a41ceeaee1ad7eb9e58827e7d0acc405c0e447a28` |

## Verdict по issues

| Issue | Итог |
| --- | --- |
| #11 | **BLOCKED / OPEN.** AC1: fresh metadata 200 по-прежнему нет. AC2–9 и успешный fresh search→remote ML→GUI с последующими controls остаются подтверждёнными составным независимым evidence [предыдущей приёмки](issue-11-independent.md#spec-все-критерии-11). Единый новый full probe не добавляется как критерий сверх текста issue; фактический metadata 429 достаточен для сохранения блокера AC1. |
| #12 | **BLOCKED / OPEN.** N1–N4 приняты; AC1–4/6/8 сохраняют прежнее evidence, AC9 дополнен этим review/gate. AC5/AC7 требуют полного настоящего live-набора: fresh пятисервисный путь, global freshest200 oracle до записи, unlimited weekly/catchup, обе live daily очереди и remote external suite. Узкие PASS и metadata-попытка этот остаток не заменяют. |
| #10 | **CLOSED**, прежний ACCEPT сохранён. |
| #1 | **OPEN**, родительская спецификация ожидает завершения #11/#12. |

**Standards: новых блокеров 0, N1–N4 resolved 4/4. Spec: новых code blockers 0;
внешний metadata blocker #11 и незавершённый полный live-набор #12 сохраняются.**

## Финальный gate и публикация

Обязательный `uv run --locked --group dev python quard/check.py`:
**exit 0, 0 diagnostics, 12.812 s**;
raw `.quard/reports/20261220T182954Z-3ee427fd/raw/`.
Изменения приёмщика — только этот отчёт и актуальные
README/session-review status-ссылки. Продуктовый код и тесты не исправлялись.
Перед commit проверяются status/diff/log и staged diff; stage только этих документов,
без push. Итог передаётся комментариями #11/#12; закрытия нет.
