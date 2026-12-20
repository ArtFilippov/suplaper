# Приёмка #3: согласованный критерий и готовность к свежему review

2026-12-20, исходный HEAD `7eb38a7`, рабочая копия чистая.
**Готово к отдельной свежей приёмке; #3 ещё не объявлена принятой.**
Пользователь согласовал исправление чрезмерного требования live-overlap.

## Критерий

- Детерминированно проверить объединение разных пересекающихся запросов по `paperId`
  и выбор глобальных freshest200 уникальных кандидатов **после dedup и до сохранения**.
- HTTP-интеграция использует настоящий Semantic Scholar и ML-заглушку. Сохраняются
  прежние успешные независимые свидетельства; fake не выдаётся за настоящий источник.
- Не требовать случайного пересечения выдач текущего живого индекса. Его отсутствие
  не доказывает ошибку dedup; повторные поиски до удачного overlap не нужны для #3.
- Исторические 429 и исходные REJECT остаются неуспехами соответствующих запусков.
  Изменение критерия не превращает их в успешные поиски.

Это уточнение приёмки по прямому согласованию пользователя. Тексты и комментарии
GitHub #3/#1 прочитаны, но не изменены. Issues остаются открытыми.

## Новые детерминированные свидетельства

Граница: `Initial.run()` → `Catalog` / настоящий `Harvest` / файловый `Sqlite`.
Узкий `Results(Catalog)` рядом с контрактом возвращает заданные выдачи по ключу запроса,
учитывает включительное окно дат и не скрывает неизвестный запрос. Это local fake,
не `Search`/HTTP-эмулятор, не replay Semantic Scholar. В рабочую сборку он не подключён.

`tests/suplaper/workflow/test_initial.py`:

| Тест | Заданные данные / проверяемый результат |
| --- | --- |
| `test_distinct_queries_union_by_paper_id_before_persistence` | Разные `alpha`/`beta`, четыре occurrences, три paperId. Две отдельные статьи `shared` имеют различающиеся заголовки при одном paperId. Ожидается явный список `beta-only, shared, alpha-only`, а не сравнение целых объектов/метаданных. |
| `test_global_freshest_200_follow_union_before_limit` | `alpha`: ID 0…299; `beta`: 100…219 и 300…399. Всего 520 occurrences, 120 пересечений, 400 уникальных кандидатов. Дата ID `i` — 2025-01-01 + i дней, вход отсортирован от старых к новым. Ожидается явный диапазон ID 399…200: вклад обеих фраз, ровно 200 уникальных самых свежих. |

Часы фиксированы: `2026-12-20T12:00:00+00:00`; все заданные даты входят в окно.
Oracle задаётся арифметикой независимого примера и литералами: тест не повторяет
production `setdefault`/sort/slice и не вычисляет expected из результата приложения.
В каждом тесте одно поведение и один завершающий assert с отрицательным сообщением.
Общий небольшой fixture только готовит временную базу и выполняет сбор.

В настоящей SQLite **до запуска** установлены `BEFORE INSERT`:

- `unique_insertion` запрещает даже попытку повторной вставки уже сохранённого paperId,
  в том числе с `ON CONFLICT DO NOTHING`: SQL-дедупликация не может скрыть дефект `Initial`;
- `initial_limit` запрещает 201-ю вставку: сохранение всех кандидатов с последующей
  обрезкой не проходит.

## Настоящее HTTP-evidence, сохранённое отдельно

Источники: [independent](issue-3-independent.md), [reacceptance](issue-3-reacceptance.md),
[последующий read-only аудит](issue-3-overlap-current.md). Это прежние фактические
запуски и независимые проверки, не новый live-прогон этой сессии.

| Критерий | Существующее подтверждение |
| --- | --- |
| Все фразы / три календарных года | global-6: две разные фразы, обе с окном `2023-12-20:2026-12-20`; все фактические страницы получены. |
| Глобальные freshest200 до записи | 842 настоящих кандидата; точные 200 ID, порядок, полные метаданные совпали с независимыми Python/SQL oracle. Триггеры запрещали запись до полного источника, старых кандидатов, 201-ю статью и ранний completion. HTTP POST 303. |
| Jan 1 / без PDF | Шесть настоящих year-only кандидатов независимо сверены; 186 из сохранённых 200 не имеют PDF URL. |
| Completion / repeat / restart | Durable completion, повторные HTTP 303 и новый CLI-процесс без нового поиска; прежний успешный прогресс сохранён. |
| Меньше 200 без добора | sparse2: две настоящие статьи, завершение и restart 303; итог `papers/collection/analyses/rows/texts/failures = 2/1/2/2/2/0`. |
| Union/dedup на гарантированном пересечении | Новые локальные contract tests выше; global-6 имел overlap=0 и не используется как доказательство упражнения этого правила. |

Raw `/tmp/opencode/issue3-fresh-global-6` и `issue3-fresh-small-1` доступны.
Изначальные JSONL в Git не редактируются. Live continuation token и публикация year-only
строки в этих данных не наблюдались; новых доказательств этих случаев не заявляется.

## Scope и проверки

Добавлены только узкий fake, два теста и их fixture; runtime-алгоритмы, HTTP-интеграция
и composition root не меняются. Обновлены README/session-review; четырём историческим
отчётам #3 добавлена только короткая ссылка на этот актуальный подход.

Все команды выполнены из `/home/user/mediasrc/suplaper`:

```bash
gh issue view 3 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
uv run --locked --group dev python -m unittest tests.suplaper.workflow.test_initial tests.suplaper.storage.test_harvest -v
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue3_dedup_mutations.py
PYTHONPATH=.:/tmp/opencode uv run --locked --group dev python -c 'from pathlib import Path; from issue3_reaudit import audit; audit(Path("/tmp/opencode/issue3-fresh-global-6"), "global")'
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue3_supplement.py
git diff --exit-code bced5f638d7dd9b9c2ade225f63958ddfe329a05 -- src/suplaper/workflow/initial.py src/suplaper/catalog/scholar.py src/suplaper/storage/harvest.py src/suplaper/paper/snapshot.py src/suplaper/workflow/master.py src/suplaper/configuration/settings.py
uv run --locked --group dev python quard/check.py
git diff --check
```

- Все перечисленные команды — **exit 0**. У #3 два исторических комментария,
  у parent #1 комментариев нет; изменения в tracker не отправлялись.
- Targeted unittest: **4 tests, 4 PASS, 0 skips**, 0.867 s: два новых теста `Initial`
  и существующие атомарность/пересекающиеся обновления `Harvest`.
- Quard: **PASSED, 0 diagnostics, exit 0**, 7.798 s;
  raw `.quard/reports/20261220T132818Z-c5bb654c/raw/`.
  Проверки и конфигурация не ослаблялись. Начальные замечания к размещению fake
  и форматированию устранены: fake расположен рядом с контрактом, utils class-free.
- Read-only global audit: совпали точные 200 из 842, оба oracle, hashes страниц,
  SQL-триггеры, Jan 1, metadata и журнал; итог `200/1/6/6/6/0`.
  Supplemental audit: sparse2 `2/1/2/2/2/0`, metadata и исторический restart совпали;
  три старых overlap-попытки по-прежнему REJECT/429, частичных записей нет.
  Это аудит прежних raw через SQLite `mode=ro`, без передачи ответов приложению.
- Diff шести runtime-путей относительно исходного live-evidence пуст.
  Новых поисковых HTTP-вызовов и полного suite не было. Прежние 68 PASS / 18 live skips
  из `8901997` не выдаются за результат этой сессии.

## Отрицательный контроль тестов

`/tmp/opencode/issue3_dedup_mutations.py` компилирует изменённые копии `Initial` в памяти
и запускает те же два теста. Файлы `src` не изменяются; исходный вариант проходит 2/2.
Ошибки мутантов допускаются только как наблюдаемый `sqlite3.IntegrityError` от триггеров,
либо assertion mismatch, а не import/syntax/infrastructure failure.

| Намеренный дефект | Результат двух тестов |
| --- | --- |
| Убрать dedup, передать occurrences в сохранение | 2 errors: `Initial selection attempted a duplicate insertion`, несмотря на production `ON CONFLICT`. |
| Сначала freshest200 occurrences, потом unique | 1 failure: 190 уникальных вместо ожидаемых 200. |
| Обрезать каждую выдачу до 200 при обходе | 1 failure: неверный состав, новейший ID 379 вместо 399. |
| Убрать общий cap | 1 error: `Initial selection exceeded 200 before persistence`. |
| Оставить только последнюю фразу | 2 failures: пропали уникальные кандидаты первой фразы. |

Контрольный harness — **exit 0, обнаружено 5/5 заданных дефектов**; это ограниченный
ручной mutation proof, не оценка полного mutation/line coverage (coverage не измерялся).
SHA-256 harness: `56faca07895ca4e4bd4dc14d4cd7b752c4cd038473fbf1fdad7e5cd478f83d24`.

Отдельный свежий reviewer должен оценить новый критерий и evidence до ACCEPT/закрытия.
