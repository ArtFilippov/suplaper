# Повторная независимая приёмка #3 на 9d89aae

> Исторический отчёт. [Актуальный согласованный подход](issue-3-acceptance-criteria.md)
> снимает требование случайного live-overlap; прежние результаты ниже сохранены.

Дата: 2026-12-20, новые live-попытки 10:38–10:47 UTC.
HEAD: `9d89aae1b008894b8a4e2e322fb08fb8c9a8fe00`.

## Вердикт

- **Код: ACCEPT.** Блокирующих дефектов #3 при независимом чтении не найдено.
- **Live: REJECT.** После трёх новых узких попыток не получены две успешные
  **разные пересекающиеся** выдачи в одном первоначальном сборе. Внешний блокер —
  настоящий Semantic Scholar HTTP 429. Приложение честно возвращает 502.
- Глобальные freshest200 из 842 и положительный sparse2 из прежней приёмки
  самостоятельно перепроверены по raw-артефактам на неизменном коде и принимаются
  как успешные отдельные под-сценарии. Их не требуется объединять в один новый запуск
  с overlap. Недостающее overlap-доказательство при этом не заменено предположением.
- Код приложения не изменён. Коммит не создан: условие успешной приёмки не выполнено.
  Этот отчёт оставлен в рабочей копии. Issues не изменены; субагентов не было.

## Прочитанное и актуальность доказательств

Прочитаны `AGENTS.md`, `CODING_STANDARDS.md`, `docs/agents/domain.md`,
`GLOSSARY.md`, `docs/agents/issue-tracker.md`, README и предыдущие отчёты #3.
ADR отсутствуют. Заново получены #3 и #1 с comments:

```bash
gh issue view 3 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
```

Обе команды exit 0. У #3 один comment с прежним незавершённым live; у #1 comments пусты.
Независимо прочитаны текущие `Initial`, `Scholar`, `Endpoint`, `Snapshot`, `Harvest`,
`Settings`, `Master`, `Sqlite`, `Application`, composition root и HTTP process harness.

До любых изменений выполнены:

```bash
git status --short && git diff && git log --oneline -10
git diff bced5f638d7dd9b9c2ade225f63958ddfe329a05 HEAD --stat
git rev-parse HEAD
git diff --exit-code bced5f638d7dd9b9c2ade225f63958ddfe329a05 HEAD -- src tests quard pyproject.toml uv.lock
git diff --exit-code -- src tests quard pyproject.toml uv.lock
git ls-tree HEAD src tests quard
```

Exit 0. Исходная копия чистая. Между `bced5f6` и HEAD только три файла документации.
Дерево `src`: `febecabe0ceb7b22a02e969042d66186e9644424`;
`tests`: `ad2698335d5ba9b00d6a14a63b3eb908aad2d239`;
Quard: `72e787f65728e5a984b2e74cb2fc22399ae5bfff`.

## Самостоятельная перепроверка прежнего global-6

```bash
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue3_reaudit.py global /tmp/opencode/issue3-fresh-global-6
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue3_supplement.py
```

Обе команды **exit 0**. Это read-only аудит, без новых сетевых запросов и без передачи
сохранённых ответов приложению. SQLite открыта через `mode=ro`.

Аудитор заново разбирает `page-01.json` и `page-02.json`, сверяет их SHA-256 с журналом,
параметры запросов, все raw-строки и записи `source_pages`. Самостоятельный Python oracle
строит union по paperId, календарное окно, Jan 1 fallback, сортировку и срез 200;
отдельный SQL oracle с `row_number()` и `coalesce()` даёт тот же результат.
Сверены точные paperId, порядок, полные метаданные и аннотации с таблицей `papers`,
а также таблица `expected`, созданная до возврата последней страницы источника.
`PRAGMA integrity_check` — `ok`, `foreign_key_check` — пусто.

| Наблюдение | Перепроверенный результат |
| --- | --- |
| Все фразы / окно | q7 и `"diffusion language models"`, обе `2023-12-20:2026-12-20` |
| Страницы / raw / unique / eligible | 2 terminal / 842 / 842 / 842 |
| Пересечение | 0; это не overlap-сценарий |
| Сохранённые статьи | Точные глобальные freshest200, порядок и метаданные совпадают |
| Новейшая дата / cutoff | `2026-12-17` / `2026-10-01` |
| Без точной даты | 6 реальных кандидатов; текущий `Snapshot` совпал с независимым Jan 1 на всех шести |
| Без PDF URL в сохранённых | 186 из 200 |
| Durable completion | `2026-12-20T10:24:36.879922+00:00` |
| Итоговые papers/collection/analyses/rows/texts/failures | `200/1/6/6/6/0` |
| Исторические HTTP | GET 200, POST 303, GET 200, repeat POST 303, CLI-restart POST 303, GET 200 |

Проверены сохранённые SQL-триггеры `complete_source`, `saving_limit`, `exact_selection`,
`complete_selection`, `final_analysis` и соответствующий код наблюдающей обёртки.
Они запрещали запись до полного источника/oracle, 201-ю статью, статью вне среза,
completion до всей подборки и повторную вставку успешного анализа. Исторический POST 303
прошёл с этими ограничениями. Повтор/restart подтверждаются журналом выполненных проверок
и кодом harness; новые исторические снимки состояния задним числом не создавались.

Журнал полностью совпадает с `docs/verification/issue-3-global.jsonl`, включая исходный
заключительный **REJECT за отсутствие overlap**. Его итог не переписан на ACCEPT.

SHA-256:

- global page-01: `25468f17f88cbf130f8858a3ecc01215686b2cab58af24eef8cf9413ba08acc0`;
- global page-02: `0ccdff928be3d6bf4f4898ba477951bfa1e325448bf579384242c1377db5a897`;
- 200 paperId с завершающим `\n` каждый: `c22bbbd6caaacd8a5a36cfbb696b3e25e9525a07adbff355ffffbd4a06193c75`;
- global journal: `77be447560c5fd919836ddcde4a5e412d3a382027be25ffb7a9eff5664f4c51b`.

`issue3_supplement.py` дополнительно подтвердил прежний sparse2:
`2/1/2/2/2/0`, completion `2026-12-20T10:29:14.480745+00:00`, точные метаданные
совпадают с отдельно записанным настоящим q7; все 11 ML-полей пустые, год строк соответствует
метаданным. Журнал заканчивается ACCEPT, collection/restart POST 303, GET 200.
Его SHA-256: `3d0ab9b5033c9033789dfb85eb49accf9591931fd87e175d3f8e5e40d72b3ae3`.

## Новые настоящие HTTP-попытки overlap

`/tmp/opencode/issue3_fresh.py` дополнен отдельным режимом `overlap`.
Прежний `global` сохранён с обоими assertions: `eligible > 200` и обязательный overlap.
В новом узком режиме нет требования >200: проверяется положительный union меньше лимита,
общий paperId **у разных фраз**, его единственная запись, точный oracle, completion,
публикация и repeat/restart. Дополнительный SQLite `BEFORE INSERT` запрещает даже попытку
вставить уже существующий paperId. До этих положительных проверок в новых попытках не дошло.

Метод: настоящий loopback HTTP → production `Application/Master/Initial/Scholar/Endpoint`,
реальный Semantic Scholar, production `Blank`, настоящие файлы, SQLite и TCP-сокеты.
`Settings` читает TOML; каждый запуск начинает с новой изолированной базы; `n=1`.
`Observed.page()` только записывает настоящий ответ и возвращает его неизменённым.
Replay, фикстур и скрытых повторов нет; API-ключ отсутствует.

Точные команды из `/home/user/mediasrc/suplaper`:

```bash
q4='"Attention Is All You Need for KV Cache in Diffusion LLMs"'
q7='"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"'
q8='"Leveraging large language models for rare disease named entity recognition"'

PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py overlap /tmp/opencode/issue3-fresh-overlap-1 --queries "$q7" "$q8"
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py overlap /tmp/opencode/issue3-fresh-overlap-2 --queries "$q7" "$q8"
PYTHONPATH=. SEMANTIC_SCHOLAR_PAUSE=120 uv run --locked --group dev python /tmp/opencode/issue3_fresh.py overlap /tmp/opencode/issue3-fresh-overlap-3 --queries "$q4" "$q7"
```

| Попытка / начало UTC | Ответы источника, время включая паузу | Итог |
| --- | --- | --- |
| overlap-1 / 10:38:06 | q7 → 429, 120.728 s | GET 200, POST 502, exit 1 |
| overlap-2 / 10:41:06 | q7 → 2 статьи, 120.476 s; q8 → 429, 120.722 s | GET 200, POST 502, exit 1 |
| overlap-3 / 10:45:25 | q4 → 429, 120.428 s | GET 200, POST 502, exit 1 |

Пауза 120 секунд применяется перед **каждым** обращением, включая первое.
Всего 4 новых поисковых обращения: 1 успешный ответ и 3 × 429.
Ни одна попытка не объявлена успехом. После каждой `papers/collection/analyses/rows/texts/failures`
остались `0/0/0/0/0/0`. Во второй остались только аудит страницы и 2 raw occurrences;
`expected` и `ready` пусты. Эти утверждения отдельно проверены read-only supplemental audit.

Raw-каталоги: `/tmp/opencode/issue3-fresh-overlap-{1,2,3}/`, в каждом `events.jsonl`,
`overview.sqlite3`, `config.toml`; во втором также `page-01.json`.
SHA-256 второго page-01 совпал с прежним global q7. Это наблюдение настоящего нового ответа,
не его подстановка: обёртка перед записью вызвала `Endpoint.page()`.

SHA-256 новых журналов:

- overlap-1: `2a45523cb749b1565080f6a69c3ff41072d1de3bf88c8ad6eaa631d6deb3c687`;
- overlap-2: `a200b823ff13fd088c6188137c5d8a4e3567d0ab5c4af87ee8916e0924c47f88`;
- overlap-3: `3fcb369e6e7f4092890db66fc9c1a813c110ae909c6fc64cfa128722f0f8dcb2`.

## Достаточность и границы

Критерии всех настроенных фраз/трёхлетнего окна, глобальных 200 **до записи**, sparse без
добора, fallback даты, сохранённого завершения, обработки/публикации и сохранения без PDF
подкреплены самостоятельно проверенными успешными под-сценариями на том же коде.
Ошибки новых источников дополнительно подтвердили отсутствие частичной первоначальной записи.
Для live-критерия union/dedup **не хватает успешных разных пересекающихся выдач**.
Совпадение отдельной статьи между разными запусками не доказывает dedup одного сбора.

Непустой continuation token в принятых raw не встречался; live-переход ко второй странице
одной фразы не заявляется. Код обхода token прочитан. Все шесть year-only кандидатов
оказались вне freshest200; публикация year-only строки в этих данных не заявляется.
Старый empty на прежней версии имеет SQLite `0/1/0/0` и исторический успешный отчёт;
это не новый успешный empty на текущем HEAD. Положительный sparse2 покрывает явный критерий
«меньше 200»; исторический empty не используется как замена отсутствующему overlap.

Повторного широкого сбора и полного offline suite не было: приложение, зависимости и тесты
не менялись. Прежний полный offline gate: 66 tests, 48 PASS, 18 explicit live skips;
этот результат не выдаётся за новый запуск или live-успех.

## Обязательный gate и скрипты

```bash
uv run --locked --group dev python quard/check.py
git diff --check
git diff --no-index --check /dev/null docs/verification/issue-3-reacceptance.md
uv run --locked --group dev python -c 'import subprocess; result=subprocess.run(["git", "diff", "--no-index", "--check", "/dev/null", "docs/verification/issue-3-reacceptance.md"],capture_output=True,text=True); print({"returncode":result.returncode,"stdout":result.stdout,"stderr":result.stderr}); assert result.returncode in (0,1) and not result.stdout and not result.stderr, "New report had whitespace diagnostics"'
git status --short
```

Quard: **exit 0, PASSED: 0 diagnostics, 7.213 s**.
Raw: `.quard/reports/20261220T104907Z-d53f25ae/raw/`;
отчёт `.quard/reports/latest.json`.
`git diff --check`: exit 0. `--no-index` проверяет новый untracked-отчёт:
exit 1 из-за наличия нового файла, stdout/stderr пусты, whitespace-диагностик нет.
Проверяющая это Python-команда: exit 0.
Финальный status: только `?? docs/verification/issue-3-reacceptance.md`.
HEAD остался `9d89aae1b008894b8a4e2e322fb08fb8c9a8fe00`.

Контрольные суммы использованных скриптов (`sha256sum` exit 0):

- `issue3_fresh.py`: `97c0b97c47ddab8e191996c54160ce35bf3b45746a0162270d26f4ddde75f245`;
- `issue3_reaudit.py`: `8e9170c31dda6c35634676638c6f26cbbe73c1513cc8267f07de4d4bc0108010`;
- `issue3_supplement.py`: `78f456df26d826ae21a5ee68325d39c93f1759d4e7297f1ca796e5d8512c5a72`.

Все три находятся в `/tmp/opencode/`. Единственное изменение репозитория — этот отчёт.
