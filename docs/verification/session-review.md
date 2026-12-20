# Итоговое ревью сессии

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
| H2: нет reusable behavioral fakes для `Catalog` / `Search` | **RESIDUAL, nonblocking**. `CODING_STANDARDS.md:35` прямо требует fake рядом с интерфейсом. У `catalog/catalog.py:9–10`, `search.py:6–7` есть только production-реализации Scholar/Endpoint; TCP transport fixture не заменяет reusable контрактные fakes. Цена: нет общего локального способа задавать пересечения выдач, continuation и ошибку поздней страницы для клиентов этих контрактов. Основная HTTP-приёмка по #1 обязана использовать настоящий Scholar; её нельзя заменить fake и объявить live PASS. Дополнительные локальные contract checks не противоречат этому требованию. |
| H3: несколько поведений скрыты за `assertTrue(all(checks.values()))` | **RESIDUAL, nonblocking**. `AGENTS.md:40` и Testing Decisions #1 требуют одного поведения. `tests/suplaper/workflow/test_master.py:127–142,236–252`, `test_weekly.py:132–150` объединяют независимо ломающиеся контракты: edits/deletion, failures, quota/boundary, publication/finality, restart/UI. Единственный assert формально есть, но при провале теряются имена ложных checks и expected/actual. Это реальная цена диагностики, не finding по длине теста или числу условий. |

### Residual flags → предлагаемые отдельные issues

Issues здесь только предлагаются, не создаются.

| Flag | Suggested issue title / ограниченный следующий шаг |
| --- | --- |
| H2, документированное отклонение | **«Добавить reusable Catalog/Search fakes для дополнительных локальных contract checks»** — реалистичные страницы/диапазоны/ошибки; основная live HTTP-приёмка остаётся настоящей. |
| H3, документированное отклонение | **«Разделить recovery/schedule megatests по наблюдаемым контрактам»** — общие fixtures, отдельное поведение и диагностичный завершающий assert; не размножать сетевые запросы ради каждого assert. |
| S1, эвристический smell | **«Отвязать ML-схему от порядка колонок обзора»** — `layout/review.py:20`, `model/blank.py:18`, `model/echo.py:29` используют `[6:-1]`; перестановка UI меняет ML-ключи и валидатор одновременно. Выделить смысловой контракт полей анализа. Текущие 18 колонок корректны; это не доказанный runtime-дефект. |
| S2, эвристический smell | **«Согласовать общий union/dedup для Initial и Increment»** — `workflow/initial.py:40–47`, `increment.py:35–43` повторяют объединение по paperId; изменение политики дублей нужно синхронизировать. При выделении общего поведения сохранить различие initial freshest200 и unlimited increment. Сейчас обе реализации согласованы. |

Числа, имена и Fowler-baseline использованы только как поводы проверить контракт.
S1/S2 — judgement calls, не hard violations. Широкая перестройка тестов/кода
не нужна для закрытия исправленных runtime-дефектов.

## Spec

**Оба исходных code findings исправлены; полная приёмка #2–9 не завершена.**

| Initial finding | Resolution / evidence |
| --- | --- |
| P1 = H1: расписание прекращалось после transport failure | **RESOLVED**, `9a5cdd4` + независимый `ebdcdec` выше. Прежняя успешная live-приёмка #7 (catchup до 815 уникальных статей) остаётся основанием для неизменённого source/schedule-пути. |
| P2: после SIGKILL daily n=2 выбирал новую порцию и давал 3 historical | **RESOLVED**, `7d04167` + независимый `8901997`. `Portion.pending()` атомарно сохраняет membership до обработки, возобновляет только её и учитывает durable result/failure; транзакция не охватывает yield/network. `Plan/Scheduled` используют один pinned slot, `Lease` сериализует claims. Три SIGKILL, n=2→4→1→4 и новые приоритетные кандидаты оставляют первоначальные 2 fresh + 2 historical. Межстадийные отказы, next-day retry, publish-only/no-ML, процессы и UI/SQLite проверены. [Подробности и точные команды](issue-8-daily-quota-independent.md). |

Перепроверены актуальные Endpoint/attempt/poll, Portion/Queue/Daily,
Scheduled/Plan/Lease, wiring manual/automatic и потребление в Master.
Diff `ebdcdec..HEAD` для Master, catalog, initial/harvest, GUI/website,
text/model пуст; `8901997..HEAD` для src/tests также пуст. Таким образом,
последний полный offline gate и независимые узкие доказательства применимы.
Новых code concerns, требующих targeted tests, не найдено.

### Состояние этапа #2–9 по GitHub и evidence

| Issues | State / основание |
| --- | --- |
| #2, #4, #5, #6, #7, #8 | **6 CLOSED**, независимая приёмка завершена. Evidence: [#2](issue-2.md), [#4](issue-4-acceptance.md), [#5](issue-5-independent.md), [#6](issue-6.md), [#7](issue-7-independent.md) + transport reacceptance, [#8](issue-8-independent.md) + [initial reacceptance](issue-8-reacceptance.md) + daily-quota reacceptance. |
| #3 | **OPEN**: code ACCEPT; глобальные freshest200 из 842 настоящих кандидатов, Jan 1, отбор до записи, sparse2 и restart независимо аудированы. В global overlap=0. Последние 3 отдельные overlap-попытки: **0 успешных source requests, 3 × HTTP 429**, приложение POST 502; live dedup разных пересекающихся фраз не доказан. [Актуальный отчёт](issue-3-overlap-current.md), [журнал](issue-3-overlap-current.jsonl), commit `7f11155`. |
| #9 | **OPEN**: code/config/contracts и полный WSL HTTP live ACCEPT (`bced5f6`), **Docker runtime BLOCKED**. `compose config` exit 0 — только статическая проверка; build/up exit 1 из-за отсутствующего `dockerDesktopLinuxEngine`. Не приняты image/container HTTP, volume/recreate и restart policy. [Отчёт](issue-9.md). |

Итого **6 closed / 2 open среди #2–9**. #1 остаётся открытой родительской
спецификацией; #10–12 не входят в этот счётчик или текущую приёмку монолита.
Предлагаемые шаги — дополнить live overlap в существующей #3 и выполнить
Docker runtime acceptance в существующей #9, когда внешние зависимости доступны.

Последняя Docker-попытка из входного handoff: `docker.exe desktop start` →
already running; `docker.exe desktop restart` → timeout 120 s;
`docker.exe version` → отсутствует `dockerDesktopLinuxEngine`.
Это переданное наблюдение, не новый запуск reviewer. Docker здесь повторно не запускался.
Непустой live continuation token в свежей #3-сессии не наблюдался; новый успех
пагинации не заявляется. Это не добавляет нового блокера сверх принятого overlap gap.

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
но 2 внешних acceptance blockers (#3, #9). Наиболее существенное в Standards —
тестовый долг H2/H3; в Spec — недостающие live-overlap и Docker runtime evidence.
