# #11 — отдельные Collector и ML service: авторская проверка

Дата: 2026-12-20. Начало работы: `b97532d` после независимого ACCEPT/CLOSED #10.
Монолитный baseline для workflow: `60ddf48`.

**Реализация и локальные проверки готовы. Полная live-проверка нового сбора
заблокирована настоящим Semantic Scholar HTTP 429. #11 остаётся OPEN; независимой
приёмки в этой сессии нет.** Успешная проверка сохранённых данных не считается
успешным live-сбором.

Прочитаны AGENTS.md, CODING_STANDARDS.md, инструкции tracker/domain, GLOSSARY.md,
#11 и родитель #1 с comments (comments отсутствуют), контракты и средства приёмки
#9/#10. ADR в `docs/adr/` нет. Использованы implement и TDD на согласованной внешней
HTTP-границе. Субагенты не запускались: независимую приёмку организует родитель.

## Реализация

- `python -m suplaper.main.collector <pdf-directory>`: REST поиска всех страниц
  настоящего Semantic Scholar, отдельного получения метаданных и подготовки текста
  прежним `Abstract(Pdf)`. SQLite сервису не требуется.
- `python -m suplaper.main.model`: отдельный REST с production `Blank(Review)`;
  весь текст одним запросом, все 11 полей одним результатом, значения пустые.
- `catalog.remote.Remote`, `text.remote.Remote`, `model.remote.Remote` реализуют
  прежние Python-контракты. Общие REST/JSON-транспорт и парсинг используются из #10.
  DNS/отказы соединения теперь также сохраняют адрес сервиса и exception cause.
- Адреса `SUPLAPER_COLLECTOR_URL`, `SUPLAPER_MODEL_URL` меняют только wiring.
  Без них прежние монолит и двухконтейнерный Storage работают локально.
  **Весь `src/suplaper/workflow/` неизменён относительно `60ddf48`.**
- `compose.services.yaml`: ровно Storage/Collector/ML/application GUI+Web Master;
  общий образ, отдельные volumes SQLite/PDF/lease, ML без постоянного состояния,
  healthchecks, `unless-stopped`, loopback GUI и отсутствие внутренних host ports.
- Обновлены `.env.example`, README, [контракты](../contracts.md#collector-и-ml-rest-11)
  и [развёртывание](../deployment.md#collector-и-ml-service-11). #12 не реализована.

Docker-образы обоих инструментов строились из текущего рабочего дерева **до коммита
реализации `7b97e6e`**. Поэтому поле `commit` в JSON-артефактах показывает прежний
HEAD `b97532d`, а не отсутствие реализованных изменений в проверенных образах.

## Тесты и статические проверки

```bash
uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

**PASS**, exit 0: **98 тестов, 473.915 s; 79 прошли, 19 live-сценариев явно skipped**
без `SUPLAPER_LIVE=1`. Монолитные HTTP/SQLite/file/socket-регрессии включены.
После уточнения контекста сетевых ошибок повторён затронутый REST-набор:

```bash
uv run --locked --group dev python -m unittest tests.suplaper.website.test_rest -v
```

**PASS**, exit 0: 9 тестов, 58.148 s; 8 прошли, один прежний live-сценарий skipped.
Новые/расширенные проверки на браузерной HTTP-границе:

- Недоступный Collector не завершает initial пустой успешной подборкой.
- Недоступный Collector не подставляет локальную аннотацию: ошибка сохраняется,
  текста/анализа/строки нет. Недоступный ML также не создаёт успех.
- Удалённый Collector сохраняет обе полные страницы настоящего сгенерированного PDF;
  HTTP 404 PDF приводит к аннотации внутри Collector. Реальны сокеты, файлы и SQLite.
- Неверная форма удалённого ML-ответа не публикуется; production ML возвращается
  по тому же адресу без рестарта application. Ошибки, правки и удаление сохраняются.
  Fake относится только к ошибочному ML-результату, не к Semantic Scholar.
- Окончательный пустой результат остаётся доступен при отключённом ML.
- Отказ публикации повторяет только публикацию, при уже выключенных Collector/ML;
  SQL guards запрещают повторные успешные текст/анализ.
- Остановка Storage при удерживаемом PDF-сокете теперь проходит через **все четыре
  процесса**. GUI возвращает 502 на чтение, затем продолжает работу. Свежая и
  историческая квоты n=1, обе попытки `finished` и слот сохраняются после рестарта
  с n=3 и уже выключенными Collector/ML — без добора новой порции.

TDD: отсутствие удалённого ML/Collector сначала давало ошибочный успешный анализ;
запуск новых сервисов сначала завершался отсутствующим модулем. Соответствующие
HTTP-проверки стали зелёными после реализации вертикальных срезов.

```bash
uv run --locked --group dev pyright
uv run --locked --group dev python quard/check.py
git diff --check
git diff --exit-code 60ddf48 -- src/suplaper/workflow
```

**PASS**, exit 0: Pyright — 0 errors/warnings; Quard — 0 diagnostics; workflow diff пуст.
Проверки не ослаблялись, diagnostics не подавлялись. Форматирование исправлено
штатным `quard/stairfmt.py --fix --project .`.

## Новый настоящий поиск: внешний блокер

```bash
uv run --locked --group dev python docs/verification/issue-11-docker-probe.py \
  /tmp/opencode/issue11-docker-live-context --proxy --pause 120

uv run --locked --group dev python docs/verification/issue-11-docker-probe.py \
  /tmp/opencode/issue11-docker-live-180 --proxy --pause 180

uv run --locked --group dev python docs/verification/issue-11-docker-probe.py \
  /tmp/opencode/issue11-docker-live-reordered --proxy --pause 180 \
  --query '"Attention Is All You Need for KV Cache in Diffusion LLMs" | "Leveraging large language models for rare disease named entity recognition"'
```

**Все три — FAIL, exit 1 из-за настоящего HTTP 429**, не skip/успех.
Каждый прогон строил образ и создавал новые project/volumes/config.
Сначала действительно выключался Collector: приложение оставалось доступно,
`POST /cycle` возвращал 502 с адресом/сетевой причиной, `papers=0`, `collection=0`,
граница и daily-slot отсутствовали. После возврата Collector автоматический поиск
дошёл до настоящего `paper/search/bulk` и получил:

```text
Service http://collector:8002 HTTP 400:
{"error": "Semantic Scholar HTTP 429: ... Too Many Requests ..."}
```

Начальная граница не продвинулась. Probe немедленно завершался ошибкой; дальнейшие
live-сценарии не заявляются пройденными. Внутренних автоповторов запроса нет.
JSON, команды, логи и остановленные копии данных находятся в указанных каталогах.
Docker containers/volumes этих проектов удалены (`cleanup` пуст).

Первый технический прогон `/tmp/opencode/issue11-docker-live` остановился ещё до
вызова источника: assertion требовал адрес Collector в сетевой причине, а прежний
`Connection` возвращал только DNS-ошибку. Таблицы/граница действительно были пусты.
Контекст исправлен в транспорте без изменения класса ошибки; следующие прогоны
прошли эту проверку и остановились уже на внешнем 429.

### Отдельное живое получение метаданных

В отдельном процессе Collector с `SEMANTIC_SCHOLAR_PAUSE=180` запрос
`GET /papers/00490bf4b6773493772569ce0c8a549534fa6fb5` фактически завершился **200**:

```json
{"status": 200, "paperId": "00490bf4b6773493772569ce0c8a549534fa6fb5", "title": "Leveraging large language models for rare disease named entity recognition"}
```

Это настоящий Graph API через `Article`, без сохранённого ответа и без Storage.
Проверены непустые paperId/title; тот же путь включён в полный live-probe. Повторить
в двух терминалах (каталог для PDF — отдельный):

```bash
SEMANTIC_SCHOLAR_PAUSE=180 uv run --locked python -m suplaper.main.collector \
  /tmp/opencode/issue11-metadata-pdfs --port 18002
curl --fail-with-body --max-time 300 \
  http://127.0.0.1:18002/papers/00490bf4b6773493772569ce0c8a549534fa6fb5
```

Предыдущая отдельная попытка дала 400; тело тогда не было выведено, её причина
не классифицируется и успехом она не считается. Следующая попытка с печатью тела
ошибки прошла до показанного 200. Успех metadata не отменяет блокер bulk search.

## Docker: обработка уже сохранённых настоящих метаданных

```bash
uv run --locked --group dev python docs/verification/issue-11-docker-saved.py \
  /tmp/opencode/issue11-docker-saved-guards \
  /tmp/opencode/issue10-docker-pass/storage-data/overview.sqlite3 --proxy
```

**PASS_SAVED_DATA_ONLY**, exit 0; project `suplaper-issue11-saved-1c50b525ebe2`.
Предыдущий `/tmp/opencode/issue11-docker-saved` также прошёл; конечный прогон добавил
четыре SQL guards **до первого анализа**, проверяя окончательность успеха
на всём пути восстановления, а не только после правок/удаления.

Источник входных метаданных — остановленная изолированная база успешной live-приёмки
#10. Открыта read-only; скопированы через REST только две исходные статьи и успешная
граница, **не** тексты, анализы, строки или суточные состояния. Semantic Scholar search
здесь не вызывается и не заменяется fake-источником; это регрессия после сбора.

- Новый automatic daily n=1: один успешный пустой анализ, одна строка, попытка `finished`.
- Остановка Collector: одна ошибка, прежние текст/анализ неизменны; ожидающая статья
  не становится готовой. Возврат Collector + остановка ML: сохранён полный текст,
  вторая ошибка, успешного анализа ожидающей статьи нет.
- Возврат ML: два готовых анализа/две строки, ровно две сохранённые ошибки. Guards
  запрещали пересчёт первого успеха; результаты/состояния не были скопированы из #10.
- Collector заново скачал настоящий PDF: **94 695 символов** всех страниц совпадают
  с полным текстом remote Storage. Вторая статья использует сохранённую аннотацию.
  Все 11 полей production remote Blank пусты.
- Все 12 полей формы сохранены; другая строка удалена. Повторный `/cycle` при
  выключенных Collector/ML не изменил ни одной таблицы.
- PID1 Collector, ML и Storage по отдельности завершены SIGTERM: RestartCount 0→1,
  прежний application ID и RestartCount 0. Затем все четыре контейнера по отдельности
  force-recreated и весь Compose остановлен/запущен. Правки, удаление, тексты, анализы,
  ошибки, граница, слот и PDF неизменны.
- Ровно четыре healthy-сервиса; непересекающиеся volumes; SQLite только у Storage,
  PDF только у Collector, application без обоих. Внутренних host ports нет.
  SQLite integrity `ok`, foreign keys без нарушений, journal `wal`.
- Отчёт/команды/логи/остановленные данные — в каталоге прогона; его Docker resources
  удалены. Эта проверка **не подтверждает новый успешный сбор**.

## Остаток для свежей приёмки

Неподтверждённый обязательный критерий — **новая сквозная live-цепочка от успешного
поиска Semantic Scholar через удалённые Collector/ML/Storage до GUI**. Нужен новый
успешный запуск `issue-11-docker-probe.py` при доступной квоте источника. Его части
после initial search в этой сессии заблокированы; отдельно проверены HTTP-регрессиями
и Docker saved-data сценарием, но не объявлены полным live-PASS.

Остальные реализованные границы и локальные сценарии зелёные; независимый ACCEPT
автор не объявляет, issue не закрывает и push не делает. Нужен свежий агент родителя.

Smells для будущих отдельных задач: параллельные сборки монолита/remote Storage
в composition root (уже отмечалось в #10); общий сервисный JSON-транспорт пока
исторически находится в `storage/`. Их перенос/объединение здесь не выполнялись.
