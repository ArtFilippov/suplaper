# #10 — отдельный Storage: авторская проверка

Текущий статус после `d217c10`: **#10 CLOSED после свежего независимого ACCEPT**.
[Независимые проверки](issue-10-independent.md),
[комментарий и закрытие](https://github.com/ArtFilippov/suplaper/issues/10#issuecomment-7889288773).
Ниже сохранён исходный авторский отчёт до приёмки.

Дата: 2026-12-20. Baseline: `60ddf48`. **Реализация и авторские проверки завершены;
свежая независимая приёмка ещё требуется. Issue не закрыт.**

Прочитаны #10 и #1 с comments (comments отсутствуют), AGENTS.md, доменные инструкции,
GLOSSARY.md, контракты и существующие средства приёмки #9. ADR в `docs/adr/` нет.

## Реализация

- `python -m suplaper.main.storage <database>`: отдельный Storage REST, автоматическая
  схема, WAL и настоящие SQLite-соединения с foreign keys для каждого запроса.
- HTTP-адаптеры прежних `Storage`, `Collection`, `Queue`, `Overview`, `Journal`;
  минимальные [маршруты и гарантии commit](../contracts.md#storage-rest-10).
- `--storage-url` меняет wiring приложения. Код `src/suplaper/workflow/`, включая
  Master, Initial, Increment, Weekly, Scheduled и Lease, не меняется относительно baseline.
  Браузерные GUI/формы также используют прежний код.
- `compose.storage.yaml`: ровно `storage` и `application`, один production-образ,
  SQLite только в volume Storage, PDF/lease только в отдельном volume application.
  Старый монолитный Compose и CLI остаются доступны.
- Суточный адаптер передаёт по одной статье, сохраняя семантику `Portion.pending`:
  состав слота фиксируется до обработки, результаты/ошибки позволяют продолжить после
  обрыва, увеличение n после рестарта не добирает новую порцию.
- Документация запуска, постоянных данных, резервной копии и приёмки обновлена.

## Проверки и фактические результаты

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

**PASS**, exit 0: 92 теста, 430.591 s; 73 прошли, 19 live-сценариев явно skipped
без `SUPLAPER_LIVE=1`. Первоначальный запуск с timeout инструмента 120 s был прерван;
успешный полный прогон использовал timeout 900 s. Прерывание не считалось успехом.

В полный набор входят новые внешние HTTP-регрессии:

- `TestApplication.test_remote_storage_preserves_revision_and_deletion_after_restart`:
  отдельные процессы/каталоги, все поля формы, удаление, рестарт, отсутствие SQLite у клиента;
- `TestRest.test_remote_storage_restart_preserves_inflight_daily_quota`:
  Storage останавливается при удерживаемом настоящем PDF-сокете; живое приложение
  возвращает 502 на чтение, затем продолжает работу с тем же Storage URL; обе квоты
  по n=1 и два состояния `finished` сохраняются после рестарта с n=3;
- `TestRest.test_remote_publication_failure_retries_without_analysis`:
  настоящий SQLite-trigger отвергает публикацию, анализ и ошибка сохраняются;
  после рестарта повторяется только публикация, а guards запрещают повторный ML-вход/анализ.

Эти offline-проверки работают с уже сохранёнными изолированными статьями; они не
подменяют источник и не заявляются как live-проверки Semantic Scholar.

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=60 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_live_remote_storage_preserves_pdf_edits_and_deletion -v
```

**PASS**, exit 0, 75.339 s. После переноса теста в отдельный файл его текущая команда:

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=120 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_rest.TestRest.test_live_remote_storage_preserves_pdf_edits_and_deletion -v
```

Настоящий Semantic Scholar вернул две статьи; автоматический initial/daily завершён,
два успешных пустых анализа, две строки, ноль ошибок. Из реального PDF извлечены
**94 695 символов**, совпадающих с полным сохранённым входом. Все 12 полей формы,
удаление, неизменность исходных данных/анализа, расписание, PDF и рестарты проверены.
Предупреждения pypdf об optional fontTools не подавлялись; извлечённый текст совпал.

```bash
uv run --locked --group dev python docs/verification/issue-10-docker-probe.py \
  /tmp/opencode/issue10-docker-pass --proxy --pause 120
```

**PASS**, exit 0; project `suplaper-issue10-f3e52c9cf9a4`.
Образ собран из текущего рабочего дерева поверх baseline (до коммита этой реализации).
Отчёт, команды, логи и остановленные копии данных:
`/tmp/opencode/issue10-docker-pass/`.

- Настоящий API, production `Blank`, две статьи/два текста/два окончательных анализа;
  PDF 94 695 символов и настоящий fallback аннотации. Нет fake-источника.
- Начальная граница `2026-12-20T15:02:01.803354+00:00`, daily-слот
  `2026-12-20T04:00:00+00:00`; две попытки `finished`.
- Все 12 полей изменены, одна строка удалена. Исходные данные/тексты/анализы неизменны.
- PID1 Storage завершён SIGTERM: RestartCount 0 → 1; application сохранил прежние
  container ID и RestartCount 0.
- Storage и application по отдельности force-recreated. Повторные внешние `/cycle`
  не изменили ни одной таблицы после правки/удаления; четыре SQL-guards запрещали
  повторное сохранение успешного текста и анализа.
- Stop/start обоих контейнеров: те же данные и PDF; integrity `ok`, foreign-key
  нарушений нет, journal `wal`.
- Ровно два healthy-сервиса; непересекающиеся mounts; у application нет SQLite;
  у Storage нет опубликованного host port. После проверки Docker containers/volumes
  probe project удалены; пользовательские данные не использовались.

```bash
git diff --exit-code 60ddf48 -- src/suplaper/workflow
uv run --locked --group dev pyright
uv run --locked --group dev python quard/check.py
```

Workflow comparison: exit 0. Pyright: exit 0, 0 errors/warnings.
Quard: exit 0, 0 diagnostics. Проверки/конфигурация анализаторов не ослаблялись.

## Промежуточные сбои

1. `/tmp/opencode/issue10-docker-live`: оба сервиса healthy, но первый реальный поиск
   получил **HTTP 429**. Probe завершился ошибкой; initial не был принят успешным.
2. `/tmp/opencode/issue10-docker-live-120`: BuildKit обнаружил гонку двух одинаковых
   image tags при параллельной сборке. Исправлен Compose: образ собирает только Storage,
   приложение использует этот же образ. Это исправление вошло в конечный live-прогон.
3. `/tmp/opencode/issue10-docker-final`: реальный сбор, правки, удаление, PID1 restart
   и оба recreate прошли, но probe использовал неподдерживаемый этой Compose v2.40.2
   флаг `start --wait`. Probe исправлен на `start` с собственной проверкой health;
   затем весь путь повторён с новой базой и новым настоящим поиском до PASS.

## Оставшиеся ограничения и приёмка

Текущего внешнего блокера нет: конечный Docker live-прогон завершён успешно.
Публичный Semantic Scholar периодически отвечает 429; будущий такой сбой по-прежнему
означает неуспешную live-проверку, а не skip/ACCEPT. Ключ API не требовался.

Живой узкий запрос дал две исторические статьи; обе непустые группы и точные квоты
проверены дополнительно на сохранённых изолированных метаданных через HTTP.
Все 19 широких live-сценариев родительской спецификации в этой сессии заново не
запускались. Global freshest200/dedup, атомарность Harvest и безлимитное пополнение
сохраняют прежний код и пройденные offline-регрессии принятого монолита.

Нужна свежая независимая приёмка родителя; автор не объявляет независимый ACCEPT
и не закрывает #10. Шаги #11/#12 не реализованы.
Отмеченный smell для отдельной будущей задачи: composition root содержит параллельные
сборки монолита и удалённого Storage; дальнейшее объединение следует обсуждать после
фиксации следующих сервисных границ, без изменения Web Master в этом issue.
