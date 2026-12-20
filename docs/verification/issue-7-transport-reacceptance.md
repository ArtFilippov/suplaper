# Issue #7: независимая повторная приёмка transport fix

2026-12-20. Проверен `9a5cdd4f24951104cde3eb3a367c29f7c41503cb`.
Исходная рабочая копия чистая. **ACCEPT #7 после исправления.**

## Контекст и решение

Прочитаны AGENTS.md, CODING_STANDARDS.md, docs/agents/domain.md,
GLOSSARY.md, docs/agents/issue-tracker.md, #7 и #1 с comments,
issue-7-transport-fix.md и прежняя независимая приёмка issue-7-independent.md.
ADR отсутствуют; #1 без comments. У #7 прочитаны как прежний live ACCEPT,
так и повторное открытие из-за смерти фонового потока.
Проверка выполнена самостоятельно, без субагентов.

Исходные live-доказательства достаточны вместе с узким исправлением и новой
транспортной регрессией: настоящий Semantic Scholar ранее дал 815 уникальных
статей, сохранённый cursor после catchup/restart, доступные UI/edit;
timezone/DST и rollback также уже проверены. См. команды и результаты в
[первоначальном отчёте](issue-7-independent.md).

В `9a5cdd4` единственное production-изменение относительно `784d424` —
нормализация `HTTPException` в `Endpoint.page()`. Успешный поиск, пагинация,
границы дат, транзакция сохранения, расписание и UI этим commit не меняются.
Дополнительно просмотрен diff этих путей от прежней приёмки `b950bff`:
изменение CLI в `main` добавило обработку SIGTERM/KeyboardInterrupt,
но `background/poll/attempt` не менялись. Новый вызов внешнего API не нужен
для проверки найденного дефекта и не выполнялся.

## Что проверено заново

Сохранены воспроизводимый одноразовый probe
[issue-7-poll-probe.py](issue-7-poll-probe.py) и полный успешный вывод шести
сценариев [issue-7-poll-results.jsonl](issue-7-poll-results.jsonl).
Probe находится среди evidence и не увеличивает время обычного unittest suite.

Это **локальная transport-fault regression, не live Semantic Scholar**.
Синтетическая статья — только sentinel проверки сохранения/публикации.

- Для каждого сценария запущен один настоящий production-поток
  `background(settings, Event(), Lock())` → `poll()` → `Weekly` →
  `Initial`/`Increment` → `Scholar` → `Endpoint`, с production-сборкой daily,
  настоящими System/Calendar, SQLite, файлами, urllib и TCP-сокетами.
- Шесть изолированных тестовых процессов выполняются параллельно; это процессы
  probe, не агенты. В каждом один poll-поток, никто его не перезапускает.
- Единственная подмена поведения — конструирование `Request`, перенаправляющее
  исходный URL с прежними path/query на локальный HTTP-сокет. Переменные среды
  отключают proxy, API key и паузу источника, задают timeout 3 s. Любой другой
  hostname отвергается. Готовые ответы `page()`, workflows и `attempt()`
  не подменяются.
- Наблюдающий `sys.settrace` фиксирует исключение, пришедшее в `attempt`, и
  прохождение строки 293 `poll()` перед настоящим `stop.wait(60)`.
  Trace не меняет frame/locals, возвраты, исключения, clock, stop или wait.
- Независимое SQLite-соединение читает committed cursor и статьи после первого
  прохода и после второго. После наблюдения второго прохода основной поток
  probe вызывает обычный `stop.set()` и дожидается завершения потоков.
- Каждому сценарию сервер сначала возвращает повреждённый ответ, затем
  корректный JSON с sentinel. Между запросами действительно проходит минута.

| Сценарий | Ошибка | Cursor после fail | Интервал циклов / TCP-запросов, s | Следующий цикл |
| --- | --- | --- | --- | --- |
| initial/read-200 | `IncompleteRead`, обрыв chunked 200 body | отсутствует | 60.005 / 60.003 | sentinel сохранён, опубликована 1 строка |
| initial/open-status | `BadStatusLine` при open | отсутствует | 60.005 / 60.002 | sentinel сохранён, опубликована 1 строка |
| initial/read-503 | `IncompleteRead`, обрыв chunked HTTPError body | отсутствует | 60.007 / 60.004 | sentinel сохранён, опубликована 1 строка |
| increment/read-200 | `IncompleteRead`, обрыв chunked 200 body | `2025-01-01T00:00:00+00:00` | 60.003 / 60.004 | sentinel и новая граница сохранены |
| increment/open-status | `BadStatusLine` при open | `2025-01-01T00:00:00+00:00` | 60.004 / 60.003 | sentinel и новая граница сохранены |
| increment/read-503 | `IncompleteRead`, обрыв chunked HTTPError body | `2025-01-01T00:00:00+00:00` | 60.004 / 60.003 | sentinel и новая граница сохранены |

Во всех шести случаях:

- fail не сохраняет частичные статьи и не продвигает cursor;
- контекстный `ValueError` имеет исходный `IncompleteRead`/`BadStatusLine`
  в `__cause__`, тот же объект в `__context__`, `__suppress_context__ == True`;
- сообщение содержит `Semantic Scholar HTTP transport failed:`;
- для 503 сохранена полная цепочка
  `ValueError → IncompleteRead → IncompleteRead → HTTPError(503)`;
- stderr содержит одно `Background work failed: ...`, без thread traceback;
- тот же единственный поток выполняет следующий проход после реального
  минутного ожидания и успешно сохраняет результат; завершение штатное;
- в increment оба настоящих HTTP-запроса используют диапазон от 2025-01-01.

В increment fixture первый daily-проход работает с пустой базой и записывает
свой слот; поэтому немедленная публикация sentinel во втором проходе там
не является ожиданием. Это не проверка daily quota или её повторных попыток.

## Команды и результаты

Все команды выполнялись из `/home/user/mediasrc/suplaper`.

Перед началом, exit 0; status/diff пусты, HEAD `9a5cdd4`:

```bash
git status --short && git diff && git log --oneline -10
gh issue view 7 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
git show --stat 9a5cdd4 && git show 9a5cdd4 -- src tests
```

Транспортные тесты автора:

```bash
uv run --locked --group dev python -m unittest tests.suplaper.catalog.test_endpoint -v
```

**Exit 0: `Ran 6 tests in 0.033s`, `OK`.** Включает сохранение status/body/cause
обычного HTTPError. Эти тесты сами по себе не доказывают продолжение `poll()`.

Новая независимая проверка полного poll:

```bash
uv run --locked --group dev python docs/verification/issue-7-poll-probe.py docs/verification/issue-7-poll-results.jsonl
```

**Exit 0**, все checks во всех шести JSONL-записях `true`:

```text
PASS: 6/6 real production-poll transport regressions; no live Semantic Scholar requests
```

Отрицательный контроль тем же probe на настоящем родительском исходном коде:

```bash
git worktree add --detach /tmp/opencode/issue7-before 784d424
PYTHONPATH=/tmp/opencode/issue7-before/src uv run --locked --group dev python docs/verification/issue-7-poll-probe.py
git worktree remove /tmp/opencode/issue7-before
```

Создание и удаление временного worktree: **exit 0**. Сам probe: ожидаемый
**exit 1**, первый выведенный failure — `initial/read-200`:

```text
RuntimeError: initial/read-200: poll did not reach checkpoint 1; Exception in thread single-production-poll:
...
File "/tmp/opencode/issue7-before/src/suplaper/catalog/endpoint.py", line 39, in page
    return json.load(response)
...
http.client.IncompleteRead: IncompleteRead(0 bytes read)
```

Поток умер до первого ожидания, следующий настоящий цикл не наступил.
Это подтверждает чувствительность probe к исходному дефекту; production-код
для отрицательного контроля вручную не мутировался.

Первый черновой запуск probe из `/tmp/opencode/issue7_poll_acceptance.py`
завершился exit 1 из-за неверного ожидания fixture: `HTTPError` искался сразу
в `IncompleteRead.__context__`. В действительности http.client добавляет
ещё один `IncompleteRead`; HTTPError сохранён глубже. Наблюдение исправлено
на обход полной цепочки, production-код не менялся. Финальный запуск всех
шести сценариев выше прошёл. Черновой exit 1 не является дефектом приложения.

Обязательный gate:

```bash
uv run --locked --group dev python quard/check.py
git diff --check
```

Quard: **exit 0, `PASSED: 0 diagnostics`**, первоначально 7.217 s;
после оформления evidence обязательный gate выполнен повторно перед commit.
`git diff --check`: **exit 0**.

## Итог

Standards: блокирующих нарушений в исправлении не найдено.
Spec: отсутствовавшее доказательство продолжения production poll получено.
**ACCEPT #7; блокеров этой повторной приёмки нет.** Дополнительные исправления
production-кода не потребовались. Полный suite не запускался: новое изменение
узкое, шесть целевых тестов и шесть full-poll transport-сценариев достаточны
вместе с сохранённой прежней live-приёмкой.

Daily-quota P2 остаётся для следующего агента #8; здесь он не исправлялся
и не принимался. Issues не изменялись и не закрывались; amend/push не выполнялись.
