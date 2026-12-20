# Независимая приёмка #8

Дата: 2026-12-20. Проверенный исходный commit:
`0467a8223f0c534157738b161e352a1fd860400d`.
В начале рабочее дерево было чистым.

## Вердикт

- **Код исходного commit: REJECT.** Независимый HTTP-сценарий обнаружил
  нарушение PDF fallback при неподдерживаемом фильтре потока.
- **Код с исправлением этого отчёта: ACCEPT.** Регрессия, полный локальный
  набор и Quard проходят. Других блокирующих дефектов при проверке #8 не найдено.
- **Live: REJECT / BLOCKED.** Восстановление статей прошло независимо;
  полный interrupted initial не подтверждён из-за HTTP 429 настоящего API.
  Частичный rollback и результаты автора не заменяют полный успешный прогон.

Работа выполнена одним агентом, без субагентов. Прочитаны AGENTS.md,
CODING_STANDARDS.md, docs/agents/domain.md, GLOSSARY.md,
docs/agents/issue-tracker.md и авторский docs/verification/issue-8.md.
ADR отсутствуют. #8 и #1 получены через `gh` вместе с comments:
оба массива comments пусты. Issues не изменялись.

## Найденный дефект и исправление

В `src/suplaper/text/pdf.py` перехватывался только `PyPdfError`.
Для настоящего PDF с `/Filter /UnsupportedDecode` pypdf выбрасывает
`NotImplementedError`. Исключение доходило до границы статьи в `Master`,
но обходило `Abstract`: доступная аннотация не попадала в анализ.

Независимый HTTP-harness до исправления получил:

```text
visible=[]; analyses=0; rows=0; reason='Unsupported filter /UnsupportedDecode'
AssertionError: Unsupported PDF decoding bypassed the available abstract
```

Исправление переводит также `NotImplementedError` разбора PDF в контекстный
`ValueError` с сохранением cause. Существующий `Abstract` использует аннотацию.
Добавлены генерируемый PDF-fixture и HTTP-регрессия
`TestWebsite.test_unsupported_pdf_encoding_uses_abstract`.

## Покрытие критериев

| Критерий | Код и независимо выполненная проверка | Итог |
| --- | --- | --- |
| Изоляция статьи, durable причина | `Master.run`: граница ошибки вокруг текста, записи результата и публикации, а также отдельная граница retry публикации; `Sqlite.fail` коммитит причину и время. HTTP-тесты отказа публикации, no-text и отказа записи анализа прошли. Дополнительный harness отклонил запись текста первой статьи: вторая опубликована, причина сохранена, после нового CLI первая восстановлена. | PASS |
| PDF fallback / no text | `Pdf` переводит ошибки загрузки и разбора; `Abstract` использует аннотацию или выбрасывает диагностическую ошибку. Пройдены 404, malformed, empty, оборванный chunked download и новый unsupported filter. Дополнительный unsupported PDF без аннотации оставил 0 analyses/0 rows и причину с обоими контекстами. | PASS после fix |
| Invalid schema / следующая суточная очередь | `Review.analysis` проверяет ровно 11 строковых полей; `Daily.pending` исключает только готовые analyses, сохраняет независимые лимиты и приоритеты; `Scheduled` сохраняет завершённый слот. Полный набор отклонил пропуск/лишнее поле/нестроковое значение. Независимый harness с `Fixed({})`, n=1 и часами: после рестарта в тот же слот повтор отсутствует; на следующий день выбран прежний неуспешный кандидат, без добора. | PASS |
| Durable analysis до публикации / retry only publish | `Sqlite.complete` и `publish` используют отдельные транзакции; очередь исключает analyses. HTTP/CLI-тест и live отказали в INSERT rows: пустой успешный результат доступен из другого соединения после остановки процесса; восстановление не вызывает Echo и не переписывает texts/analyses. | PASS |
| Идемпотентность, edits/deletion | PK и `ON CONFLICT DO NOTHING` сохраняют исходную строку и added; `Edition` меняет только строку, deletions скрывает её. Повторы и рестарты в локальном наборе и live сохранили правку, результат и удаление без дублей. | PASS |
| Interrupted initial, общий <=200, boundary | `Initial` объединяет все запросы по paperId, сортирует до среза 200; `Harvest.collect` пишет статьи и boundary одной транзакцией. Локальный rollback-тест прошёл. Во втором live-прогоне отказ commit оставил `(papers, collection)=(0, 0)`, но новый поиск получил 429. Полный путь до 200 и следующего рестарта независимо не завершён. | Код PASS; live BLOCKED |
| Перезапуск всего состояния | Пройден настоящий SIGKILL автоматического CLI во время удерживаемого PDF TCP-сокета: 2 анализа/2 строки/2 ошибки до остановки, 3/3/3 после; незавершённый daily продолжен, boundary, metadata, texts, results, added, edits и deletion сохранены. Отдельно проверены рестарты между анализом, публикацией, правкой и удалением. | PASS |
| HTTP, реальные ресурсы и изоляция | Прочитаны composition root и fixtures: настоящий Semantic Scholar, Fixed/Blank/Echo, реальные pypdf, SQLite, файлы, TCP и CLI, TemporaryDirectory. В offline-сценариях статьи заранее сохранены в изолированную БД; фейкового источника нет. | PASS; квота API ограничила live |
| Стандарты / Quard | Изменение узкое; checker-конфигурация и зависимости не менялись. Финальный обязательный gate прошёл без диагностик. | PASS |

Процент покрытия строк/ветвей не измерялся. Выполнены 47 offline-тестов,
один успешный live-сценарий восстановления и четыре дополнительных HTTP-пробы.
17 live-пропусков полного набора не засчитывались как проверки источника.

## Команды и результаты

Все команды выполнены из `/home/user/mediasrc/suplaper`.

```bash
gh issue view 8 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
```

Обе: exit 0, `comments: []`.

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

- На исходном commit: exit 0, `Ran 63 tests in 335.597s`, `OK (skipped=17)`.
- После исправления и регрессии: exit 0, `Ran 64 tests in 340.297s`,
  `OK (skipped=17)` — 47 выполненных тестов.

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_website.TestWebsite.test_unsupported_pdf_encoding_uses_abstract -v
```

До fix: exit 1, `FAIL`, 6.018 s. После fix: exit 0, `OK`, 6.020 s.
Окончательный минимальный fixture также прошёл в полном наборе.

```bash
PYTHONPATH=. uv run --locked --group dev python /tmp/opencode/issue8-independent-probes.py
```

Временный независимый harness: первоначальный PDF-сценарий exit 1;
окончательный запуск четырёх проб exit 0:

```text
text commit: partial=['second']; failures=[('first', 'Independent text commit failure')]; restarted=['second', 'first']
unsupported PDF: visible=['article']; state=(1, 1, None)
unsupported PDF without text: visible=[]; state=(0, 0, 'Article article has no available abstract; PDF preparation failed: PDF extraction failed: Unsupported filter /UnsupportedDecode')
daily schema: first=[]; same after restart=[]; state=(0, 1, '2026-01-08T04:00:00+00:00'); next=['schema']; failures=[('schema', 'Analysis does not contain exactly the eleven required fields')]
```

`None` в диагностической выборке означает отсутствие записей failures,
а не возвращаемый доменный результат.

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.workflow.test_master.TestMaster.test_live_errors_publication_and_restart_preserve_real_articles -v
```

Exit 0, `Ran 1 test in 86.501s`, `OK`:

```text
papers/texts/analyses/rows/deletions=(2, 2, 2, 2, 1)
schema errors=2; ML retry absent=True
partial=['fa67ce14393ce96ece7d7732e90f579e23382b21']
recovered=['fa67ce14393ce96ece7d7732e90f579e23382b21', '00490bf4b6773493772569ce0c8a549534fa6fb5']
visible=['fa67ce14393ce96ece7d7732e90f579e23382b21']
```

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.workflow.test_master.TestMaster.test_live_interrupted_initial_restarts_with_the_global_limit -v
```

Три отдельных запуска, каждый exit 1 / `FAILED (errors=1)`:

1. 60.908 s: Semantic Scholar HTTP 429 до initial commit.
2. 128.707 s: намеренный отказ `Initial commit interrupted`, durable `(0, 0)`;
   после рестарта поиск вернул Semantic Scholar HTTP 429.
3. 60.972 s: Semantic Scholar HTTP 429 до initial commit.

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_website.TestWebsite.test_live_pdf_and_abstract_reach_overview -v
```

Дополнительный live-сценарий текста: exit 1, 65.674 s,
`FAILED (errors=1)`, Semantic Scholar HTTP 429 до обработки статей.
Все четыре прогона с 429 не засчитаны; скрытых повторов или skip нет.

```bash
uv run --locked --group dev python quard/check.py
git diff --check
```

Первый Quard после добавления регрессии: exit 1, семь диагностик
(форматирование и тип PDF-fixture). Исправлены кодом, без подавлений.
Следующий Quard: exit 0, `PASSED: 0 diagnostics`, 6.195 s.
`git diff --check`: exit 0. Gate повторён перед commit этого отчёта.

## Блокеры и наблюдения

Единственный оставшийся блокер полной live-приёмки — внешний HTTP 429.
Нужен успешный независимый interrupted-initial прогон целиком; дополнительный
live-тест PDF/аннотации также не получил подтверждения в этой сессии.
Авторские успешные прогоны из issue-8.md не перенесены в независимый результат.

Неблокирующий smell: `Master` перечитывает все статьи и проверяет готовность
каждой при каждом цикле. Узкая выборка неопубликованных готовых результатов —
кандидат для отдельной будущей задачи. В рамках приёмки рефакторинг не выполнен.
