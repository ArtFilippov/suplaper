# Issue #7: исправление транспортного P1

2026-12-20, исходный HEAD `784d424`, рабочая копия была чистой.
Прочитаны AGENTS.md, CODING_STANDARDS.md, domain.md, GLOSSARY.md,
issue-tracker.md, #7 и #1 с comments. ADR отсутствуют; у #1 comments пусты.
Субагенты не запускались: инструмент делегирования в этой сессии недоступен.

## Изменение

`Endpoint.page()` переводит только `http.client.HTTPException` в контекстный
`ValueError` с `raise ... from exception`. Граница охватывает открытие ответа,
чтение JSON и чтение body в существующей обработке `HTTPError`.
Исключение теперь достигает прежнего обработчика `attempt()`; широкого
перехвата `Exception` нет. Прежняя диагностика HTTP status/body сохранена.

## Регрессия

Настоящий локальный TCP-сокет последовательно отдаёт повреждённый ответ
и корректный JSON. Проверяются оборванный chunked body, неверная status line
и оборванный chunked body ответа 503. Два последовательных вызова production
`attempt()` выполняют настоящий `Initial` → `Scholar` → `Endpoint` → SQLite:
первая попытка сообщает ошибку и не завершает сбор, вторая сохраняет завершение.
Отдельные проверки подтверждают `IncompleteRead`/`BadStatusLine` в `__cause__`
и сохранение прежней диагностики обычного HTTPError.

Тестовая функция через `patch` перенаправляет только конструирование URL
`Request` на loopback; urllib, HTTP parsing, сокеты, файлы и SQLite настоящие.
Это транспортная регрессия, **не live Semantic Scholar**. Она проверяет
production `attempt()`, а не полный `poll()` с минутным ожиданием.
Источник приложения остаётся настоящим Semantic Scholar; live-тесты сохранены.
Каждый новый тест содержит одно завершающее утверждение с отрицательным сообщением.

## Команды и результаты

До исправления, под первоначальным именем тестового модуля:

```bash
uv run --locked --group dev python -m unittest tests.suplaper.workflow.test_transport -v
```

После исправления ошибки маршрутизации в первоначальной fixture: **exit 1**,
6 tests, 5 errors (`IncompleteRead`/`BadStatusLine` выходят за `attempt()`),
1 passed (обычный HTTPError). Первый запуск самой fixture до этой коррекции
дал 6 errors из-за потерянного `Request.timeout`; это не воспроизведение P1.
После исправления production-кода: **exit 0**, 6 passed, 0.033s.
Затем модуль перенесён в `tests/suplaper/catalog/test_endpoint.py` по Quard.

```bash
uv run --locked --group dev python quard/stairfmt.py --fix --project . src/suplaper/catalog/endpoint.py tests/suplaper/catalog
```

**Exit 0**, отформатированы два новых тестовых файла, 0 оставшихся нарушений.
Первый Quard до переноса/форматирования обнаружил 32 диагностики расположения
тестов, fixture-класса, tuple signature и стиля; они устранены в новых файлах.
Настройки и код checkers не изменялись.

```bash
uv run --locked --group dev python -m unittest tests.suplaper.catalog.test_endpoint tests.suplaper.schedule.test_calendar tests.suplaper.storage.test_harvest tests.suplaper.workflow.test_weekly -v
```

**Exit 0**, `Ran 17 tests in 61.007s`, `OK (skipped=3)`:
14 passed, включая 6 новых регрессий, расписание/DST, SQLite rollback,
автоматический daily/restart и доступность GUI/edit при фоновой работе.
Три live-теста skipped без `SUPLAPER_LIVE=1`; новой live-приёмки здесь нет.

Финальный отдельный запуск транспортной регрессии:

```bash
uv run --locked --group dev python -m unittest tests.suplaper.catalog.test_endpoint -v
```

**Exit 0**, `Ran 6 tests in 0.038s`, `OK`.

```bash
uv run --locked --group dev python quard/check.py
```

**Exit 0**, `PASSED: 0 diagnostics`. Повторные запуски после оформления
тестов и добавления отчёта также завершились с exit 0 и 0 diagnostics.

```bash
git diff --check
```

**Exit 0**, без замечаний.

## Оставшаяся проверка

Полный suite и общий final gate отложены до второго исправления по указанию
пользователя; исходные 48 passed в этой сессии не перепроверялись полностью.
Daily-slot квота требует следующего агента. Issues не изменялись и не закрывались.
Последовательное делегирование и свежая независимая live-приёмка здесь не выполнены.
