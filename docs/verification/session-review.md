# Итоговое ревью сессии

Текущий статус, 2026-12-20: **#11 ACCEPT по уточнённым условиям, issue CLOSED**.
Свежий независимый приёмщик проверил HEAD `202e29a`, source и прежние raw SQLite/PDF/logs;
новые 20 non-live client/queue/HTTP tests прошли без skips. Заказчик разрешил пропустить
дополнительный live metadata GET; endpoint сохранён, прежние 429 остаются неуспехами.
Новых запросов Semantic Scholar нет. [Итоговый отчёт и команды](issue-11-accepted.md).
Acceptance commit `dfe047c`; [комментарий и закрытие](https://github.com/ArtFilippov/suplaper/issues/11#issuecomment-7893206782)
подтверждены через `gh`: CLOSED, `2026-12-20T19:37:24Z`.
**#12 OPEN / BLOCKED:** AC5/AC7 — полный fresh пятисервисный live/global200,
unlimited weekly/catchup, обе live daily очереди и remote external suite.
Metadata gate #11 из текущих препятствий #12 снят. #1 OPEN, #10 CLOSED.
Ниже — исторические статусы на момент соответствующих проверок.

Актуализация 2026-12-20: **финальные исправления `7a6ab63` независимо приняты,
N1–N4 RESOLVED; #11/#12 BLOCKED / OPEN**. Проверен diff `8a4ffff..7a6ab63`:
явные standalone/slot очереди, reusable Metadata/Exchange fakes, разделённые
recovery/live assertions и публичный CLI монолитного probe. Workflow идентичен
`60ddf48`, тесты не ослаблены. Свежие узкие проверки: 5 client/queue + 8 remote HTTP
tests passed, без skips. Одна новая production Collector metadata GET-попытка с
паузой 180 s получила настоящий 429; полное тело сохранено. Дополнительных live
запросов нет. #11 AC1 и #12 AC5/AC7 не завершены; #10 CLOSED, #1 OPEN.
[Финальный независимый отчёт, команды и hashes](issue-12-final-independent.md).

Актуализация 2026-12-20: **#12 BLOCKED после свежей независимой приёмки, issue OPEN**.
Проверены `fe59670..d7f0b06`, весь workflow идентичен `60ddf48`. Новые независимые
проверки пяти контейнеров на saved metadata, lifecycle каждого сервиса, default Bash
WSL, монолита, concurrent publication/abandoned response и retained SQLite/PDF прошли.
Оба полных offline-набора: 101 tests / 82 passed + 19 skipped; Pyright и Quard 0.
Новый Docker initial и отдельный fresh metadata GET после 180 s получили Scholar 429;
полный live-набор, global200, unlimited weekly/catchup и live daily не приняты.
[Независимый отчёт, команды и остатки](issue-12-independent.md). Продуктовых блокеров
не обнаружено; #11 остаётся OPEN с непринятым metadata-критерием, #10 CLOSED, #1 OPEN.

Актуализация 2026-12-20: **#12 реализована, независимая приёмка ещё не проводилась**.
Пять отдельных контейнеров, прямой GUI, HTTP-адаптер прежнего `Gui`, один WSL Bash-скрипт;
`src/suplaper/workflow/` идентичен `60ddf48`. Авторские Docker startup/saved-data controls
для пяти сервисов и текущий Docker-монолит прошли, полный offline-набор в локальном
и remote-режиме — 82 passed / 19 skipped, Pyright и Quard 0. Новый search→remote ML→GUI успешен в одном
из прогонов; полный fresh live, global200, weekly/daily остановлены настоящим API 429.
[Точные команды, source provenance, история ошибок и остатки](issue-12.md).
Это не ACCEPT; #11 и #12 остаются OPEN, приёмку продолжает родительский агент.

Актуализация 2026-12-20: **#11 BLOCKED, issue OPEN** после свежей независимой приёмки
`b97532d..2dd0887`. Код `7b97e6e` принят как база продолжения #12; продуктовых блокеров
не найдено. Новый настоящий search→Collector/text→ML→Storage→GUI успешен; controls на
точной новой live-БД, отдельный saved-data Docker, монолит, 79 passed / 19 skipped,
Pyright и Quard 0 подтверждены. Остаток AC1 — успешный свежий metadata GET:
независимый запрос с паузой 180 s вернул Semantic Scholar 429.
[Отчёт, воспроизведение и hashes](issue-11-independent.md). #11 не закрывается;
полный live-probe завершился exit 1, а continuation не заменяет внешний блокер.

Актуализация после `d217c10`, 2026-12-20: **#10 CLOSED после независимого ACCEPT**.
Проверен `4e695fe` относительно `60ddf48`; все 8 критериев приняты, блокеров 0.
Свежие изолированные Docker/live-прогоны отдельного Storage и монолита, независимые
REST rollback/SIGKILL/quota controls, аудит остановленных DB/PDF и Quard 0:
[отчёт](issue-10-independent.md), [комментарий и закрытие](https://github.com/ArtFilippov/suplaper/issues/10#issuecomment-7889288773).
Среди #2–10: **9 closed / 0 open**. #1 остаётся OPEN до #11/#12.
Неблокирующие H2/H3 и smell дублирования wiring отмечены в отчёте; продуктовый код
приёмщиком не менялся. Предыдущие статусы ниже сохранены как история.

Актуализация после `fd973dd`, 2026-12-20: **#9 CLOSED после ACCEPT**.
Независимый reviewer выполнил полный свежий Docker/live-прогон без resume,
проверил исходные live DB/PDF, forward TLS-прокси, recreate, PID1 policy и stop/start.
Все AC1–9 покрыты; [отчёт и evidence](issue-9-docker-independent.md).
Основной агент [закрыл #9](https://github.com/ArtFilippov/suplaper/issues/9#issuecomment-7888311077).
Итог среди #2–9: **8 closed / 0 open**, блокеров монолитного этапа **0**.
Родитель #1 остаётся OPEN из-за следующего REST-этапа #10–12 вне этой приёмки.
Исторические blocked/failed попытки ниже
сохранены как история и не являются текущим вердиктом.

Актуализация, 2026-12-20: **#3 CLOSED после ACCEPT** на `d65865a` по согласованному
критерию без обязательного случайного live-overlap. Свежий независимый reviewer
подтвердил 4/4 targeted tests, 5/5 мутаций собственным AST-harness и SQL-masking control;
прежние настоящие global-6/sparse2 проверены read-only. [Финальная приёмка](issue-3-final-acceptance.md),
[согласованный критерий](issue-3-acceptance-criteria.md). Во время review GitHub issues не изменялись;
после него основной агент [закрыл #3](https://github.com/ArtFilippov/suplaper/issues/3#issuecomment-7887653750).
На момент предыдущей актуализации оставалась Docker runtime-приёмка #9; теперь ACCEPT выше.
Ниже сохранены исходные команды и результаты reviewer; текущий статус обновлён.

2026-12-20. Baseline `498d00726b7e3ada4bf1ae5d712c30e9b6ff1cb9`,
проверенный HEAD `7f11155`. Исходное дерево чистое. Один свежий reviewer,
без делегирования. Фокус — последние review fixes и остатки прежних findings,
а не повторная приёмка всех сценариев baseline..HEAD.

Прочитаны `AGENTS.md`, `CODING_STANDARDS.md`, domain.md, `GLOSSARY.md`,
issue-tracker.md и Python-контракты; ADR отсутствуют. Последние transport/quota/
overlap evidence и отчёт #9 сопоставлены с кодом. Через `gh` заново получены
body/comments/state всех #1–9, включая прежние ACCEPT. Issues не изменялись.

## Standards

**Блокирующих findings не осталось. Два документированных отклонения остаются
неблокирующим тестовым долгом; это не полный Standards PASS.**

| Initial finding | Resolution / остаточная цена |
| --- | --- |
| H1, P1: `HTTPException` из `Endpoint` убивал production poll | **RESOLVED**, `9a5cdd4`; `catalog/endpoint.py:32–42` переводит ошибки open/read, включая body HTTPError, в контекстный `ValueError` с cause. Он достигает `attempt()`; response закрывается. Независимая приёмка `ebdcdec`: 6/6 настоящих TCP fault-сценариев полного poll, тот же поток восстанавливается после штатных 60 s; отрицательный контроль воспроизвёл прежнюю смерть потока. [Отчёт](issue-7-transport-reacceptance.md), [raw](issue-7-poll-results.jsonl). Это локальная регрессия, не новый live Scholar. |
| H2: нет reusable behavioral fakes для `Catalog` / `Search` | **PARTIAL, residual nonblocking**. Добавлен узкий `catalog/results.py`: `Results(Catalog)` задаёт выдачи разных фраз и фильтрует включительное окно дат. Он используется только в локальных проверках `Initial`, не в runtime-сборке или live HTTP. Остаток долга — reusable `Search` fake для continuation и ошибки поздней страницы; TCP transport fixture его не заменяет. Основная HTTP-приёмка по #1 остаётся с настоящим Scholar. |
| H3: несколько поведений скрыты за `assertTrue(all(checks.values()))` | **RESIDUAL, nonblocking**. `AGENTS.md:40` и Testing Decisions #1 требуют одного поведения. `tests/suplaper/workflow/test_master.py:127–142,236–252`, `test_weekly.py:132–150` объединяют независимо ломающиеся контракты: edits/deletion, failures, quota/boundary, publication/finality, restart/UI. Единственный assert формально есть, но при провале теряются имена ложных checks и expected/actual. Это реальная цена диагностики, не finding по длине теста или числу условий. |

### Residual flags → предлагаемые отдельные issues

Issues здесь только предлагаются, не создаются.

| Flag | Suggested issue title / ограниченный следующий шаг |
| --- | --- |
| H2, документированное отклонение | **«Добавить reusable Search fake для дополнительных локальных contract checks»** — страницы/continuation/ошибки; узкий `Results(Catalog)` уже добавлен, основная live HTTP-приёмка остаётся настоящей. |
| H3, документированное отклонение | **«Разделить recovery/schedule megatests по наблюдаемым контрактам»** — общие fixtures, отдельное поведение и диагностичный завершающий assert; не размножать сетевые запросы ради каждого assert. |
| S1, эвристический smell | **«Отвязать ML-схему от порядка колонок обзора»** — `layout/review.py:20`, `model/blank.py:18`, `model/echo.py:29` используют `[6:-1]`; перестановка UI меняет ML-ключи и валидатор одновременно. Выделить смысловой контракт полей анализа. Текущие 18 колонок корректны; это не доказанный runtime-дефект. |
| S2, эвристический smell | **«Согласовать общий union/dedup для Initial и Increment»** — `workflow/initial.py:40–47`, `increment.py:35–43` повторяют объединение по paperId; изменение политики дублей нужно синхронизировать. При выделении общего поведения сохранить различие initial freshest200 и unlimited increment. Сейчас обе реализации согласованы. |

Числа, имена и Fowler-baseline использованы только как поводы проверить контракт.
S1/S2 — judgement calls, не hard violations. Широкая перестройка тестов/кода
не нужна для закрытия исправленных runtime-дефектов.

## Spec

**Исторический вывод исходного review: оба code findings исправлены;
полная приёмка #2–9 тогда не была завершена. Текущий ACCEPT #9 — выше.**

| Initial finding | Resolution / evidence |
| --- | --- |
| P1 = H1: расписание прекращалось после transport failure | **RESOLVED**, `9a5cdd4` + независимый `ebdcdec` выше. Прежняя успешная live-приёмка #7 (catchup до 815 уникальных статей) остаётся основанием для неизменённого source/schedule-пути. |
| P2: после SIGKILL daily n=2 выбирал новую порцию и давал 3 historical | **RESOLVED**, `7d04167` + независимый `8901997`. `Portion.pending()` атомарно сохраняет membership до обработки, возобновляет только её и учитывает durable result/failure; транзакция не охватывает yield/network. `Plan/Scheduled` используют один pinned slot, `Lease` сериализует claims. Три SIGKILL, n=2→4→1→4 и новые приоритетные кандидаты оставляют первоначальные 2 fresh + 2 historical. Межстадийные отказы, next-day retry, publish-only/no-ML, процессы и UI/SQLite проверены. [Подробности и точные команды](issue-8-daily-quota-independent.md). |

Перепроверены актуальные Endpoint/attempt/poll, Portion/Queue/Daily,
Scheduled/Plan/Lease, wiring manual/automatic и потребление в Master.
На момент исходного review (`7f11155`) diff `ebdcdec..HEAD` для Master, catalog,
initial/harvest, GUI/website, text/model был пуст; `8901997..HEAD` для src/tests тоже.
Поздний `d65865a` добавил только `Results(Catalog)` и локальные тесты, не меняя runtime-путь.
Последний полный offline gate применим к прежней сборке; свежие targeted tests и
mutation controls приведены в финальном отчёте #3.

### Состояние этапа #2–9 по GitHub и evidence

| Issues | State / основание |
| --- | --- |
| #2, #4, #5, #6, #7, #8 | **6 CLOSED**, независимая приёмка завершена. Evidence: [#2](issue-2.md), [#4](issue-4-acceptance.md), [#5](issue-5-independent.md), [#6](issue-6.md), [#7](issue-7-independent.md) + transport reacceptance, [#8](issue-8-independent.md) + [initial reacceptance](issue-8-reacceptance.md) + daily-quota reacceptance. |
| #3 | **CLOSED в GitHub; независимая приёмка ACCEPT**. [Финальный отчёт](issue-3-final-acceptance.md): 4/4 targeted tests, независимо воспроизведённые 5/5 мутаций, защита от SQL-masking; настоящие global freshest200 из 842, Jan 1, отбор до записи, sparse2 и restart заново аудированы. Детерминированные union/dedup и global200-before-limit дополняют настоящий HTTP. Случайный live-overlap не требуется. Исторические 3 × 429 / POST 502 и [журнал](issue-3-overlap-current.jsonl) остаются неуспешными попытками. |
| #9 | **CLOSED после ACCEPT**: после запуска Engine независимо приняты production build, полный новый Docker live, nonroot volume, recreate, PID1 restart policy и graceful stop/start; Quard exit 0. [Текущий отчёт](issue-9-docker-independent.md), [закрытие](https://github.com/ArtFilippov/suplaper/issues/9#issuecomment-7888311077). Исторический missing-Engine BLOCKED сохранён в [исходном отчёте](issue-9.md). |

Итого **8 closed / 0 open среди #2–9**. #1 остаётся открытой родительской
спецификацией из-за REST-этапа #10–12, который не входит в этот счётчик
или текущую приёмку монолита. Все 8 issues монолитного этапа приняты и закрыты;
блокеров этапа нет.

Последняя Docker-попытка из входного handoff: `docker.exe desktop start` →
already running; `docker.exe desktop restart` → timeout 120 s;
`docker.exe version` → отсутствует `dockerDesktopLinuxEngine`.
Это переданное наблюдение, не новый запуск reviewer. Docker здесь повторно не запускался.
Непустой live continuation token в свежей #3-сессии не наблюдался; новый успех
пагинации не заявляется. Это не вводит нового блокера #3; согласованный критерий
описан в актуальном отчёте выше.

## Scope, commits и checks

- Основные review-fix commits: `9a5cdd4` / `ebdcdec` (transport),
  `7d04167` / `8901997` (durable quota); последнее evidence `7f11155` (#3).
- Собственные изменения — этот отчёт и маленькая правка `docs/contracts.md`:
  устаревший `Queue.pending() -> Sequence` заменён актуальным `Iterable`,
  описаны последовательное потребление и automatic durable slot.
- Сохранённый финальный gate из `8901997`, **не новый прогон**:

  ```bash
  SUPLAPER_LIVE=0 uv run --locked --group dev python -m unittest discover -s tests -t . -v
  ```

  Exit 0: **86 discovered, 68 passed, 18 explicit live skips**, 409.929 s.
  Шесть full-poll transport-сценариев из `ebdcdec` — отдельное evidence,
  не прибавка к этим 68. Skips, local faults и read-only audits не считаются live PASS.

Свежие команды reviewer (рабочий каталог `/home/user/mediasrc/suplaper`):

```bash
git status --short && git log --oneline -10
git rev-parse 498d007 && git diff --stat --merge-base 498d007 && git log --oneline 498d007..HEAD
gh issue list --repo ArtFilippov/suplaper --state all --limit 20 --json number,title,state,url
# Выполнено отдельно для каждого N = 1..9:
gh issue view N --repo ArtFilippov/suplaper --json number,title,state,body,comments
git show 9a5cdd4 -- src tests && git show 7d04167 -- src tests && git show 8901997 --stat
git diff ebdcdec..HEAD -- src/suplaper/workflow/master.py src/suplaper/catalog src/suplaper/workflow/initial.py src/suplaper/storage/harvest.py src/suplaper/gui src/suplaper/website src/suplaper/text src/suplaper/model
git diff 8901997..HEAD -- src tests
git diff --check && git ls-files --others --exclude-standard
uv run --locked --group dev python quard/check.py
git status --short && git diff && git log --oneline -10
git diff --cached --check
```

Quard: **exit 0, PASSED: 0 diagnostics, 6.255 s**;
raw `.quard/reports/20261220T121516Z-6a6b5c7b/raw/`.
Git read/diff/tracker-команды выше завершились exit 0; `git diff --check` — exit 0.
Перед коммитом дополнительно проверяется полный staged diff двух документов.
Новых unittest/live/Docker-запусков нет. Issues, amend и push не выполняются.

**Счётчики:** Standards initial 3 → 1 resolved / 2 residual nonblocking,
плюс 2 эвристических smells; Spec initial 2 → 2 resolved / 0 открытых code findings,
на момент исходного review открытым оставалось Docker runtime evidence #9.
Тот исторический внешний blocker снят свежей независимой приёмкой выше.
Наиболее существенное в Standards — остаточный тестовый долг H2/H3.
