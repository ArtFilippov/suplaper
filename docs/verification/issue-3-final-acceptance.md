# Финальная независимая приёмка #3

2026-12-20. Проверяемый commit: `d65865a5df2ae521da8c5709610a884cae5fd849`.
Исходная рабочая копия чистая; HEAD совпадал с этим commit.

## Вердикт

**ACCEPT #3 — можно закрыть. Блокеров #3 нет.**

Согласованный пользователем [критерий](issue-3-acceptance-criteria.md) достаточен:
детерминированный overlap проверяет объединение по `paperId`, затем глобальные
freshest200 уникальных статей **до сохранения**; прежняя настоящая HTTP-интеграция
проверяет совместную работу с Semantic Scholar и ML-заглушкой. Проверяемое свойство
не ослаблено: убрана зависимость доказательства dedup от случайного состава индекса,
а не требование самого dedup или лимита. Все критерии не обязаны проходить одним запуском.

Субагентов не было. GitHub #3 остаётся OPEN: закрытие выполняет основной агент.
Docker runtime-приёмка #9 остаётся незавершённой и не блокирует отдельную #3.

## Standards

Прочитаны `AGENTS.md`, `CODING_STANDARDS.md`, `docs/agents/domain.md`, `GLOSSARY.md`,
`docs/agents/issue-tracker.md`; ADR отсутствуют. Исследован полный `git show d65865a`,
новые fake/tests/fixture и текущие `Initial`, `Catalog`, `Scholar`, `Endpoint`, `Harvest`,
`Snapshot`, `Sqlite`, composition root и исторический HTTP-harness.

В проверяемом изменении **0 новых Standards findings**, блокирующих smells нет.
`Results(Catalog)` имеет узкий контракт, plain-text docblock, явные зависимости;
файлы и SQLite настоящие. Общий fixture готовит данные и вызывает публичный `run()`;
в каждом новом тесте один завершающий assert с отрицательным сообщением.
Существующий остаточный долг Search fake / recovery megatests и smells из
[session-review](session-review.md) сохраняется как отдельная неблокирующая работа.

## Spec и scope

Через `gh` заново получены body/state/comments #3 и родительской #1:
у #3 два исторических комментария; у #1 комментариев нет. Согласованное уточнение
приёмки взято из текущего поручения пользователя; GitHub-спецификация не редактировалась.

**0 новых Spec findings.** Commit `d65865a` добавляет `catalog/results.py`, два теста,
fixture и документацию. `Results` подключён только в локальный `workflow/initial_utils.py`.
`main.catalog()` по-прежнему собирает `Scholar(Endpoint(...), Json(...))`; `Initial`
использует тот же `Catalog` в настоящем HTTP-пути. Fake не заменяет Search, endpoint,
production composition root или источник live-проверок.

Diff шести основных runtime-путей относительно исходного live-evidence `bced5f6` пуст.
Отдельно прочитан diff Endpoint/composition root/SQLite после него: исправления #7/#8
касаются HTTP transport failures и durable daily slots; успешный поиск, первоначальные
таблицы, union/sort/cap, ручной HTTP-путь и сохранение `Harvest` не подменены.
Наши изменения — только этот отчёт и актуализация README/session-review.
Дефектов, требующих правок production-кода или тестов, не обнаружено.

## Детерминированное покрытие и независимый отрицательный контроль

`tests/suplaper/workflow/test_initial.py` выполняется через настоящий `Initial` →
`Harvest` → временный файловый `Sqlite`; фиксированы часы, подменены только выдачи `Catalog`.

- Union: разные `alpha`/`beta`, 4 occurrences / 3 paperId. Две версии `shared` различаются
  заголовками. Oracle — явные `beta-only, shared, alpha-only`, а не равенство metadata.
- Global cap: `alpha = 0…299`, `beta = 100…219 + 300…399`:
  **520 occurrences / 400 unique / 120 shared**. Даты строго возрастают с ID,
  вход старые→новые. Oracle — явные ID **399…200** с уникальным вкладом обеих фраз.
  В freshest200 occurrences дубли 210…219 занимают 20 мест; premature cap оставляет
  лишь 190 unique. Expected не вычисляется из production-результата.
- `BEFORE INSERT unique_insertion` запрещает даже попытку повторной вставки, включая
  `ON CONFLICT DO NOTHING`; `initial_limit` запрещает 201-ю вставку. SQL не маскирует дефект.
- `Results` отдельно проверен на включительность обеих границ дат и немедленный `KeyError`
  неизвестной фразы. Новых HTTP-вызовов эти проверки не делают.

Авторский harness перечитан и повторно выполнен: baseline 2/2 PASS, обнаружены 5/5 мутаций.
Дополнительно написан независимый `/tmp/opencode/issue3_final_controls.py`: он меняет AST
копий `Initial` в памяти, проверяет число применённых замен и конкретный тип ошибки,
затем запускает те же два теста с production `Harvest`. Import/syntax errors не принимаются.

| Мутация | Независимый результат |
| --- | --- |
| Убрать dedup | 2 errors: `sqlite3.IntegrityError: Initial selection attempted a duplicate insertion` |
| Cap occurrences перед unique | 1 assertion failure: 190 вместо точных 200 ID |
| Обрезать каждую входную выдачу до 200 | 1 assertion failure: новейший ID 379 вместо 399 |
| Убрать общий cap | 1 error: `sqlite3.IntegrityError: Initial selection exceeded 200 before persistence` |
| Оставить только последнюю фразу | 2 assertion failures: потеря уникального вклада первой фразы |

**Свежий AST-control: baseline 2/2 PASS, мутации 5/5 обнаружены, harness exit 0.**
Контрконтроль: тот же no-dedup mutant с удалённым только `unique_insertion` проходит
малый тест за счёт настоящего SQL `ON CONFLICT`. С установленным guard он падает.
Это непосредственно подтверждает ценность guard и отсутствие ложного PASS в штатном тесте.
Контроль использует реальные временные SQLite connections; файлы `src/tests` не меняются.

Покрытие здесь поведенческое: union по ID, обе фразы, порядок dedup→global freshest200,
ограничение до записи, атомарность `Harvest` и unlimited overlapping updates.
Процент line/branch coverage не измерялся; **5/5 — ограниченный ручной mutation proof**,
а не полный mutation score проекта.

## Самостоятельный аудит прежней настоящей HTTP-интеграции

Перечитаны аудиторы и исходный harness. Raw доступны в
`/tmp/opencode/issue3-fresh-global-6` и `/tmp/opencode/issue3-fresh-small-1`.
Повторные аудиторы открывают базы с `mode=ro`; ответы приложению не передавались.
`Observed.page()` исходного live-harness вызывает настоящий `Endpoint.page()` и
возвращает тот же ответ, записывая аудит/oracle перед возвратом последней страницы.

| Критерий #3 | Независимо подтверждённое evidence |
| --- | --- |
| Все фразы / три года | Две разные фразы; обе `2023-12-20:2026-12-20`, две terminal-страницы, все фактические ответы получены. |
| Globally freshest200 до записи | 842 raw = 842 eligible unique; точные 200 ID, порядок, metadata и abstract совпали с отдельными Python/SQL oracle и таблицей `expected`. Cutoff `2026-10-01`, newest `2026-12-17`. |
| До сохранения / completion | Проверены SQL `complete_source`, `saving_limit`, `exact_selection`, `complete_selection`; исходный POST 303 прошёл с guard до полного источника/oracle, вне-среза/201-й статьи и раннего completion. |
| Jan 1 / год обзора | Все 6 настоящих year-only кандидатов совпали с независимым Jan 1; отображаемый год соответствует metadata. |
| Нет PDF / обработка / публикация | 186 из сохранённых 200 без PDF URL; Blank дал 11 пустых полей; global итог `papers/collection/analyses/rows/texts/failures = 200/1/6/6/6/0`. |
| Durable completion / repeat / restart | Completion `2026-12-20T10:24:36.879922+00:00`; журнал и код CLI-harness подтверждают повторные POST 303 и новый процесс без поиска; прежний успешный прогресс сохранён. |
| Меньше 200, без добора | Sparse2: точные metadata настоящего q7, POST 303 / GET 200 / restart POST 303; итог `2/1/2/2/2/0`. |
| Гарантированный overlap | Два локальных contract tests и mutation controls выше. В global-6 overlap=0; он не доказывает упражнение dedup. |

Global integrity check — `ok`, foreign-key check — пусто. Hashes страниц совпали с
журналом, raw/source_pages/expected с исходными ответами; global JSONL совпал с Git побайтно.
Global-6 по-прежнему заканчивается историческим REJECT за прежнее требование overlap;
успешными признаны конкретные под-сценарии, не весь тот запуск задним числом.
Три последние overlap-попытки по-прежнему **REJECT / source 429 / POST 502**:
новый read-only control подтвердил нулевое частичное состояние и побайтное равенство
журналов с Git. Более ранние три overlap REJECT также проверены supplemental audit.

Непустой continuation token и публикация year-only строки в этих raw не встречались;
новых live-доказательств этих случаев не заявляется. Это прежние оговорённые границы,
а не добавленные требования #3. Новый поиск ради overlap не нужен.

## Точные команды и результаты этой приёмки

Рабочий каталог всех команд: `/home/user/mediasrc/suplaper`.

```bash
git status --short && git rev-parse HEAD && git log --oneline -10 && git show --stat d65865a5df2ae521da8c5709610a884cae5fd849
git show d65865a5df2ae521da8c5709610a884cae5fd849 && git diff --merge-base d65865a5df2ae521da8c5709610a884cae5fd849 && git ls-files --others --exclude-standard
gh issue view 3 --repo ArtFilippov/suplaper --json number,title,body,state,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,state,comments
gh issue view 9 --repo ArtFilippov/suplaper --json number,title,state && gh issue list --repo ArtFilippov/suplaper --state all --limit 20 --json number,state
uv run --locked --group dev python -m unittest tests.suplaper.workflow.test_initial tests.suplaper.storage.test_harvest -v
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue3_dedup_mutations.py
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue3_final_controls.py
PYTHONPATH=.:/tmp/opencode uv run --locked --group dev python -c 'from pathlib import Path; from issue3_reaudit import audit; audit(Path("/tmp/opencode/issue3-fresh-global-6"), "global")'
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue3_supplement.py
git diff --exit-code bced5f638d7dd9b9c2ade225f63958ddfe329a05 -- src/suplaper/workflow/initial.py src/suplaper/catalog/scholar.py src/suplaper/storage/harvest.py src/suplaper/paper/snapshot.py src/suplaper/workflow/master.py src/suplaper/configuration/settings.py
git diff bced5f638d7dd9b9c2ade225f63958ddfe329a05 HEAD -- src/suplaper/catalog/endpoint.py src/suplaper/main/__main__.py src/suplaper/storage/sqlite.py
git diff --exit-code 7eb38a7 d65865a -- quard pyproject.toml uv.lock tests/suplaper/website src/suplaper/main/__main__.py
```

Все команды — **exit 0**. Targeted unittest: **4 tests / 4 PASS / 0 skips, 0.755 s**.
Оба mutation-harness и read-only audits — PASS. Новых Semantic Scholar API SEARCH calls
не было. Полный suite не повторялся: production behavior не менялся; исторические
86 discovered / 68 PASS / 18 explicit live skips не выдаются за результат этой сессии.

## Обязательный gate и commit

```bash
uv run --locked --group dev python quard/check.py
git diff --exit-code d65865a -- src tests quard pyproject.toml uv.lock 'docs/verification/*.jsonl'
git diff --check
git status --short && git diff && git log --oneline -10
git add README.md docs/verification/session-review.md docs/verification/issue-3-final-acceptance.md
git diff --cached --check && git diff --cached --stat && git diff --cached
git commit -m "docs: accept initial collection after fresh independent review (#3)"
git status --short && git log -1 --oneline
```

Quard: **PASSED, 0 diagnostics, exit 0, 7.96 s**;
raw `.quard/reports/20261220T133338Z-9e2f7785/raw/`, report `.quard/reports/latest.json`.
`git diff --check` — exit 0. До commit проверяется весь staged diff трёх указанных
документов; `src/tests`, checker policy и исходные JSONL не меняются.
Commit содержит только отчёт и фактическое состояние приёмки README/session-review;
его hash доступен через `git log -1 -- docs/verification/issue-3-final-acceptance.md`.
Amend/push и операции изменения issues не выполняются.

Контрольные SHA-256:

- Независимый AST/SQL control: `8b7031bcaa9ed5698729324d236c01e1608137988eccafbd124563628193f495`.
- Авторский mutation-harness: `56faca07895ca4e4bd4dc14d4cd7b752c4cd038473fbf1fdad7e5cd478f83d24`.
- Global page-01: `25468f17f88cbf130f8858a3ecc01215686b2cab58af24eef8cf9413ba08acc0`.
- Global page-02: `0ccdff928be3d6bf4f4898ba477951bfa1e325448bf579384242c1377db5a897`.
- Freshest200 ID-list: `c22bbbd6caaacd8a5a36cfbb696b3e25e9525a07adbff355ffffbd4a06193c75`.
- Global journal: `77be447560c5fd919836ddcde4a5e412d3a382027be25ffb7a9eff5664f4c51b`.
- Последний combined overlap journal: `96e02d8372ff126dda9bff678369abe0cf72055d98c4758c7814c89e1adb85a9`.

Evidence commits: `9d89aae` — первоначальный независимый global-6/sparse2,
`bea49f3` — повторный аудит, `7f11155` — последние исторические 429,
`d65865a` — согласованный критерий и детерминированные tests.
Итог: Standards — 0 новых findings; Spec — 0 новых findings; **#3 ACCEPT**.
