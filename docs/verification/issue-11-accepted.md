# #11: независимая итоговая приёмка — ACCEPT

2026-12-20. Проверен чистый HEAD `202e29a85820e9af3911b1a871c54a595a0229d8`;
монолитная baseline `60ddf48`, реализация #11 `7b97e6e` + `2dd0887`,
актуальные исправления `7a6ab63`. Один свежий приёмщик, без субагентов.
**Все критерии #11 приняты с согласованным waiver; issue CLOSED.**
Acceptance commit `dfe047c94782368067812608436885624bb2f3d9`;
[комментарий приёмки](https://github.com/ArtFilippov/suplaper/issues/11#issuecomment-7893206782).
`gh issue close 11 --repo ArtFilippov/suplaper` завершился exit 0;
последующий `gh issue view 11 --repo ArtFilippov/suplaper --json number,state,closedAt,url`
подтвердил **CLOSED**, `closedAt=2026-12-20T19:37:24Z`.

## Условия и проверенное основание

Через `gh issue view 11/12/1 --repo ArtFilippov/suplaper --json number,title,state,body,comments`
заново прочитаны body/comments. Применено [уточнение заказчика](https://github.com/ArtFilippov/suplaper/issues/11#issuecomment-7893118252):
отдельный успешный live `GET /papers/<paperId>` не обязателен для #11, поскольку
основной цикл получает metadata из поиска. Endpoint сохранён. Исторические 429 и
exit 1 остаются неуспехами; новый общий live/global200 для #11 не требуется.

Прочитаны AGENTS.md, CODING_STANDARDS.md, tracker/domain instructions, GLOSSARY,
contracts/deployment, исходники, probes и [прежняя независимая приёмка](issue-11-independent.md).
ADR отсутствуют. Самостоятельно изучены raw JSON/commands.log и остановленные SQLite/PDF:

| AC #11 | Основание приёмки |
| --- | --- |
| 1: отдельный Collector, search/metadata/text REST | Production `main/collector.py`, `catalog/article.py`, прежние `Scholar` и `Abstract(Pdf)`; raw live c содержит `/search` 200 и `/text` 200, локальная metadata-регрессия прошла. Дополнительный live metadata GET пропущен по waiver. |
| 2: отдельный ML, один полный вход/один пустой результат | `main/model.py`, `model/remote.py`; raw `/analysis` 200, сохранены ровно 11 пустых полей; новый client test сравнил весь вход. |
| 3: прежние контракты, ошибки и Web Master | Пустой diff всего workflow и Catalog/Text/Model относительно `60ddf48`; ошибки HTTP не становятся пустым успехом, скрытых retries нет. |
| 4: четыре контейнера | `compose.services.yaml`: Storage/Collector/ML/application с GUI+Web Master; raw topology, health, раздельные volumes/ports и lifecycle четырёх сервисов. |
| 5: обзор, поиск, текст, очереди, публикация | Прежний независимый fresh search из пустой БД → полный abstract → remote ML → Storage → HTTP GUI; controls на точной копии новой live-БД. Актуальные standalone/slot очереди и обе daily-квоты дополнительно проверены заново. |
| 6: ошибки и окончательность | Raw Collector/ML/publication outages; публикация без Collector/ML; четыре finality guards, все 12 ручных полей, tombstone, recreate/stop/start. Новые HTTP recovery/finality tests прошли. |
| 7: настоящий источник/ресурсы и рабочий монолит | Составное независимое evidence выше; настоящий PDF скачан в прежнем continuation. Монолитный saved-data Docker после fixes принят отдельно; сейчас его retained DB/PDF сверены заново. |
| 8: настройки, без LLM | README/contracts/deployment и production wiring; monolith Compose/Dockerfile/dependencies неизменны. |
| 9: правила/Quard | Новых блокирующих Standards/Spec findings нет; Quard gate ниже. Прежний неблокирующий H2/H3-долг остаётся в session-review. |

## Прежние raw evidence, проверенные сейчас

Все пути ниже относительно `/tmp/opencode/`; это **не новые live-прогоны**:

- `issue11-independent-live-20261220-c/{report.json,commands.log,storage-data/overview.sqlite3}`:
  две новые статьи, один готовый анализ/текст/строка, failures=0, finished daily n=1;
  boundary `2026-12-20T16:24:29.994688+00:00`. Probe завершился exit 1 на лишнем metadata GET.
- `issue11-independent-continuation-20261220-a/`: все десять начальных table hashes
  совпадают с live c; `PASS_LIVE_DATA_CONTINUATION`, не новый search. В конце два анализа,
  два текста/две durable rows, одно удаление, три ожидаемые ошибки; lifecycle не изменил таблицы.
- `issue12-standards-monolith-20261220-a/`: `PASS_MONOLITH_SAVED_DATA_ONLY`,
  не fresh search. 104/105 build-source hashes совпали с HEAD; отличается только remote
  `storage/pending.py`, который монолитный путь не использует и который покрыт новыми регрессиями.
- `issue12-final-independent-metadata-20261220-a/response-body.json`: настоящий 429
  сохранён; SHA-256 `4768fbc464dd68d4413ee592b4affd1f6f9078d1d000d361097a29fb741864b1`.

Новый read-only аудит подтвердил hashes всех таблиц трёх SQLite, integrity/FK,
WAL header/runtime evidence, четыре guards и полный abstract **1 847 characters**.
Заново извлечён **весь** сохранённый PDF: **2 169 905 bytes / 94 695 characters**,
равен ML-входу в SQLite; SHA-256 `47b47158046e393e82b70ec8d9c608105e90e202e471a5da0891bd167e1bce9b`.
PDF сейчас не скачивался. Live c DB SHA-256 `376118f89b2665794cf9201281ede7938b07364d310e0903d8f6421478a255aa`;
continuation DB `48fb1f0b3245e37cd45b5789086a202bd6338db5ad150f59014a7697bf4260f4`.

## Собственные новые команды и результаты

```bash
uv run --locked --group dev python /tmp/opencode/issue11-accepted-audit.py
uv run --locked --group dev python /tmp/opencode/issue11-accepted-regression.py
git diff --exit-code 60ddf48 -- src/suplaper/workflow/ src/suplaper/catalog/catalog.py src/suplaper/text/text.py src/suplaper/model/model.py compose.yaml Dockerfile pyproject.toml uv.lock
git diff --exit-code 2dd0887 -- compose.services.yaml src/suplaper/main/collector.py src/suplaper/main/model.py src/suplaper/catalog/remote.py src/suplaper/text/remote.py src/suplaper/model/remote.py src/suplaper/catalog/endpoint.py src/suplaper/catalog/scholar.py src/suplaper/text/abstract.py src/suplaper/text/pdf.py src/suplaper/model/blank.py
uv run --locked --group dev python quard/check.py
```

- Audit: **exit 0, PASS_READ_ONLY_REAUDIT_PRIOR_EVIDENCE**,
  `issue11-accepted-audit.json`. Первые два запуска harness завершились exit 1:
  сначала неверно проверялся PRAGMA journal_mode у immutable connection, затем
  требовалось совпадение также неиспользуемого монолитом Pending. Это ошибки/чрезмерные
  требования audit harness, не продуктовые FAIL; итог явно фиксирует различие Pending.
- Regression: **20 passed / 73.321 s, exit 0, без skips**: 5 client/queue и все
  15 non-live Collector/ML HTTP-сценариев. Реальные SQLite/files/TCP, production процессы,
  local PDF/404, schema recovery, отказы, finality, publication-only и restart обеих квот n=1→3.
  Точная развёрнутая unittest-команда/environment — `issue11-accepted-regression.json`,
  stdout/stderr — `issue11-accepted-regression.log`. `SUPLAPER_LIVE=0`, `SUPLAPER_REMOTE=0`;
  явно заданные удалённые сервисы по HTTP сохраняются, GUI остаётся в application (#11).
- Оба git diff — **exit 0**, пустые. Fixes N1–N4 изучены; текущий Pending запрашивает
  по одному claim конкретного слота, Candidates получает одну standalone выборку.
- Quard: **exit 0, 0 diagnostics / 11.297 s**;
  raw `.quard/reports/20261220T193626Z-9129599f/raw/`.

Новых запросов Semantic Scholar — **0**. Полные suites не повторялись; прочитаны
прежние raw local/remote summaries **93 passed + 27 skips**, не live PASS.

## Остаток #12

**#12 OPEN / BLOCKED, AC5/AC7 сохранены:** полный fresh пятисервисный live-путь,
independent global freshest200 oracle по нескольким фразам до записи, настоящий
unlimited weekly/catchup, обе live daily очереди и полный remote external набор.
Дополнительный metadata gate #11 больше не является препятствием #12.
#1 остаётся OPEN. Продуктовый код, тесты и исторические отчёты не изменены.
