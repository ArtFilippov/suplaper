# Issue #7: расписание и еженедельное пополнение

**Независимая приёмка commit `b950bff90ee2f1dd4435c14fda80840c3af8e283`:
код — ACCEPT, live — ACCEPT.** Новый прогон 2026-12-20 подтвердил автоматический
initial, догоняющий сбор 1 → 815 уникальных статей, редактирование и restart.
Прежний блокер 429 снят успешным обращением к настоящему источнику, без подмены
или ослабления проверок. Команды, покрытие и ограничения:
[независимый отчёт](issue-7-independent.md).

Ниже сохранён исторический результат первичной проверки автора.

Проверено 2026-12-20 одним агентом, без запуска других агентов. Прочитаны AGENTS.md,
CODING_STANDARDS.md, инструкции domain/issue tracker, GLOSSARY.md и #7/#1 с comments
(оба обсуждения пусты). ADR-каталога нет. Исходная рабочая копия чистая.
GitHub Issues не изменялись.

**Реализация и offline-проверки завершены. Полная live-приёмка заблокирована настоящим
Semantic Scholar HTTP 429; успешное недельное HTTP 200 обновление в этой сессии не подтверждено.**

## Покрытие критериев

| Критерий | Реализация / свидетельство |
| --- | --- |
| queries, weekly/daily time, timezone, n | TOML: `queries`, `weekly_day` (`mon`…`sun`), `weekly_time`, `daily_time` (`HH:MM`), `timezone` (IANA), положительный integer `n`. Валидация до открытия HTTP. |
| Новая SQLite и автоматический initial | База/схема создаются до открытия сокета; отдельный поток сразу выполняет `Weekly`, затем актуальную суточную порцию. Первый live-прогон дошёл до реальной опубликованной статьи без `/cycle`, затем был остановлен ошибкой 429 при обновлении. |
| Persisted successful boundary | `Collection` / `Harvest`: статьи и `collection.completed` записываются одной транзакцией. Граница снимается в начале поиска, а не после сетевого обхода. Ошибки источника или commit не продвигают её. |
| Weekly incremental и downtime | `Weekly` сравнивает persisted boundary с последним локальным недельным слотом. `Increment` передаёт даты от прежней границы до текущего UTC-дня во все запросы. Все пропущенные недели покрываются одним диапазоном. Нет дополнительной гарантии поздней индексации. |
| Unlimited и отсутствие дублей | `Increment` не применяет `[:200]`; все фразы/страницы объединяются по paperId. Storage-contract проверка: первоначальные 200, обновление 350 с пересечением 100 → 450 уникальных статей после повторного открытия SQLite. Live-сценарий требует >200, но пока блокируется API. |
| Атомарный rollback | Настоящий SQLite-триггер отвергает изменение границы после вставки 250 статей; итог — 0 статей и прежняя граница. Это дополнительная contract-проверка, не имитация live-поиска. |
| Daily через прежние две очереди | `Scheduled` запускает прежний `Master` и `Daily.pending(n)`, Text → Blank → Storage → Gui. Автоматический HTTP-сценарий публикует свежую и историческую статьи при n=1 и не запускает следующую порцию после рестарта. |
| Доступность UI/edit | Настоящий локальный PDF-сокет удерживает фоновое скачивание. В это время GET таблицы, сохранение и открытие формы проходят; второй `/cycle` немедленно получает 502 busy. После отпускания сокета появляется вторая строка, ручные правки сохраняются. |
| Timezone/DST/простой расписания | HTTP-сценарии с `Moment`: Москва 04:00 = 01:00 UTC; New York spring gap 02:30 → 03:30; autumn overlap 01:30 выполняется один раз; локальный понедельник и многонедельный простой дают один актуальный слот. |
| Изоляция offline/live | CLI HTTP-fixture явно добавляет `--manual` для старых сценариев. Автоматические offline-сценарии используют заранее сохранённые статьи с актуальной границей. Источник не подменяется. Везде настоящие временные файлы, SQLite и TCP-сокеты. |
| Python contracts / будущие REST | `Master` не изменялся, остаётся frozen и зависит только от контрактов. Новые `Weekly`, `Scheduled`, `Increment` зависят от узких Protocol; HTTP/SQLite/Thread находятся вне Master. |
| Quard | Обязательная команда проходит с exit 0 и 0 diagnostics. Checkers, policy, исключения и лимиты не менялись. |

Добавлены **11 тестов: 8 offline и 3 opt-in live**. Весь набор — 56 тестов:
41 offline выполняется, 15 live явно skipped без `SUPLAPER_LIVE=1`.
Это поведенческое покрытие; процент строк/ветвей не измерялся.

## Локальные команды и результаты

Первый red-прогон (тогда тест ещё назывался `test_schedule`):

```bash
uv run --locked --group dev python -m unittest tests.suplaper.website.test_schedule -v
```

Exit 1: CLI ещё не поддерживал `--manual`. После реализации и переноса по правилам Quard
автоматический сценарий проходит в `tests.suplaper.workflow.test_weekly`.

Часовой пояс/DST, пропущенные слоты и автоматическая порция:

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.schedule.test_calendar \
  tests.suplaper.workflow.test_weekly.TestWeekly.test_daily_startup_publishes_once_without_browser_command -v
```

Exit 0: `Ran 5 tests in 53.494s`, `OK`.

Доступность GUI при заблокированном скачивании:

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.workflow.test_weekly.TestWeekly.test_background_download_keeps_viewing_and_editing_available -v
```

Exit 0: `Ran 1 test in 6.806s`, `OK`.

Итоговый полный набор, включая все прежние HTTP-регрессии:

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

**Exit 0: `Ran 56 tests in 281.293s`, `OK (skipped=15)`.**
Все 41 offline-тест выполнены. Прежний промежуточный набор из 55 тестов также прошёл:
exit 0, 272.667s, 15 skipped. Дополнительный финальный тест проверяет отзывчивость GUI.

## Live отдельно

Во всех обращениях задано `SEMANTIC_SCHOLAR_PAUSE=60`; фикстуры создают отдельные базы,
файлы и CLI-процессы во временных каталогах. Используются настоящий Semantic Scholar
bulk search и `Blank`, без подмены источника. 429 всегда завершает сценарий ошибкой.

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.workflow.test_weekly.TestWeekly.test_live_automatic_initial_and_unlimited_catchup_survive_restart -v
```

1. **Exit 1**, 122.178s: автоматический initial завершился и через HTTP была открыта
   опубликованная статья `fa67ce14393ce96ece7d7732e90f579e23382b21`.
   После сохранения старой границы и перезапуска начался догоняющий поиск.
   Во время ожидания источника `POST /save → 303`, `GET / → 200`, `GET /edit → 200`.
   Затем источник вернул настоящий HTTP 429. Полный сценарий не засчитан.
2. Повтор после паузы и локальных проверок: **exit 1**, 61.497s — 429 уже на initial.

Последний запуск проверил ошибки и ещё раз попытался выполнить полный сценарий:

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.workflow.test_weekly.TestWeekly.test_live_failed_initial_does_not_complete_collection \
  tests.suplaper.workflow.test_weekly.TestWeekly.test_live_failed_increment_does_not_advance_the_boundary \
  tests.suplaper.workflow.test_weekly.TestWeekly.test_live_automatic_initial_and_unlimited_catchup_survive_restart -v
```

**Exit 1: `Ran 3 tests in 182.470s`, `FAILED (errors=1)`.**

- Deliberate initial timeout: PASS. Нет статей, границы или успешного суточного слота.
- Deliberate incremental timeout: PASS, причина `<urlopen error timed out>`.
  Граница осталась `2025-01-01T00:00:00+00:00`, число статей осталось 1, дубликатов нет.
  Уже сохранённая статья независимо прошла суточную обработку: 1 analysis, 1 row,
  0 failures; это не отметка успешного поиска.
- Полный сценарий: ERROR — настоящий HTTP 429 на initial. Два ожидаемых тайм-аута
  подтверждают сохранность состояния при ошибке, но не заменяют успешную live-выборку.

После этих результатов дальнейшие API-повторы прекращены. Полная live-приёмка требует
успешного повторения первого сценария при доступной квоте. Прежние live-блокеры #3/#5
не перепроверялись отдельными полными наборами и их статус не меняется.

## Запуск, контракты и состояние

```bash
uv run --locked python -m suplaper.main config.toml
uv run --locked python -m suplaper.main config.toml --manual
```

Обязательные новые ключи показаны в `config.example.toml`; существующие конфигурации
нужно дополнить расписанием. Старая SQLite переносится без потери данных: таблица
`collection` сохраняется, `schedule(name, completed)` создаётся автоматически.

- `Collection.collected()`, `boundary()`, `collect(papers, *, boundary)` — отдельный
  контракт хранения сбора; `Harvest` сохраняет статьи и границу атомарно.
- `Occurrence.latest()` — последний наступивший слот UTC; `Calendar` использует
  внедряемый Clock, локальные дни недели, время и часовой пояс.
- `Journal.history(name)`, `record(name, instant)` — успешные слоты; `Agenda` хранит их в SQLite.
- `Weekly` выбирает initial/increment; `Scheduled` запускает существующую суточную
  обработку. Пропущенные суточные слоты объединяются в одну порцию.
- Граница и суточный слот фиксируются только после соответствующего успеха. Успешные
  анализы/публикации, ручные правки и удаления сохраняют прежнюю окончательность.
- Фоновый поток владеет отдельным SQLite-соединением; GUI использует своё, WAL.
  Общий неблокирующий Lock сериализует координацию. HTTP просмотр/редактирование
  не проходят через Master. Ручной `/cycle` остаётся синхронным и не отмечает суточный слот.
- Таймер опрашивается каждые 60 секунд; сообщения ошибок идут в stderr.
  Ctrl+C ждёт текущую операцию и закрытие ресурсов. Контейнерные/REST-сервисы #8–9 не добавлены.

## Архитектурная проверка и замечания

Изменения сверены с #7/#1 и CODING_STANDARDS. Новые прикладные классы frozen,
публичные операции объявлены в Protocol. `Master` не получил SQLite, HTTP, конкретных
реализаций или изменений состояния; будущие REST-адаптеры заменяют подключения в bootstrap.
Перенос операций сбора из общего Storage в отдельный Collection не меняет код Master.

Существующий `Master` перебирает все статьи для идемпотентной публикации. При росте
базы стоит оформить отдельную задачу на узкую выборку готовых к публикации записей;
в этой работе эта оптимизация не выполнялась.

## Обязательный gate

```bash
uv run --locked --group dev python quard/stairfmt.py --fix --project .
uv run --locked --group dev python quard/check.py
git diff --check
```

После финальных изменений Python: `STAIRFMT PASSED`, 0 оставшихся нарушений/пропусков/ошибок;
Quard **exit 0**, `PASSED: 0 diagnostics`, 7.998s.
После документации та же обязательная команда: **exit 0**, `PASSED: 0 diagnostics`, 6.957s.
`git diff --check`: exit 0, вывода нет.

На момент первичной проверки единственный блокер приёмки #7 — успешное полное live-обновление с настоящим API.
429 не принят за успех, не скрыт через skip и не обойдён подменой источника.
