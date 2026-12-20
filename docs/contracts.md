# Monolith baseline: Python-контракты

Исходная точка #9: один процесс в одном контейнере, пять компонентов; никакого
внутреннего REST. Composition root — `src/suplaper/main/__main__.py`. Определения
Protocol — источник истины для сигнатур. `workflow/master.py` остаётся без изменений
относительно входного commit `6c17889`; Docker, сигналы и resource lifecycle находятся
на границе приложения. Дата фиксации baseline: 2026-12-20.

| Компонент | Python-контракт → монолитная реализация |
| --- | --- |
| Collector | `catalog.Catalog.papers(query, start, end)` → `Scholar(Endpoint, Documents)`; `text.Text.content(paper)` → `Abstract(Pdf)` |
| Storage | `storage.Storage` → `Sqlite`; `storage.collection.Collection` → `Harvest`; `storage.queue.Queue` → `Daily`; `storage.overview.Overview` → `Edition`; `schedule.journal.Journal` → `Agenda` |
| ML service | `model.Model.analysis(text)` → `Blank(Layout)`; заменяемые `Echo` и `Fixed` предназначены для проверок |
| Web Master | `workflow.Workflow.run()` → `Master`; `Initial`, `Increment`, `Weekly`, `Scheduled`, `Exclusive` собираются вокруг тех же контрактов |
| Python GUI | `gui.Gui` → `Html(Storage, Layout, Overview)`; `website.Website` → WSGI `Application(Workflow, Gui, Form)` |

## Обязательства границ

- `Catalog.papers(query: str, start: date, end: date) -> Iterable[Paper]`:
  все страницы включительного диапазона, без скрытых повторов HTTP. Ошибка любой
  страницы передаётся наружу. `Initial` объединяет все фразы по `paperId`, сортирует
  и ограничивает **сохранение** 200; `Increment` не применяет этот лимит.
- `Paper`: `identity() -> str`, `date() -> date`, `metadata() -> str` (исходный JSON),
  `text() -> str` (аннотация), `cells() -> Mapping[str, str]`. Дата без точного дня —
  1 января года. Статья и строка обзора — разные сущности.
- `Text.content(paper: Paper) -> str`: один полный PDF-текст либо доступная аннотация.
  Скачивание и извлечение детерминированы; без текста — ошибка. Файлы принадлежат
  реализации Collector, координатор о путях и pypdf не знает.
- `Storage.prepare()` создаёт схему; `save(paper)` сохраняет метаданные;
  `papers() -> Sequence[Paper]`, `paper(identity) -> Paper` читают статьи;
  `ready(identity) -> bool` означает наличие успешного окончательного анализа.
  `retain(identity, text)` коммитит весь ML-вход **до** анализа;
  `complete(identity, result)` проверяет схему и отдельно коммитит результат;
  `publish(identity)` независимо, идемпотентно создаёт строку;
  `rows() -> Sequence[Mapping[str, str]]` возвращает видимые строки, новые сверху;
  `fail(identity, reason)` сохраняет причину и время попытки.
- `Collection.collected() -> bool`, `boundary() -> str`,
  `collect(papers: Sequence[Paper], *, boundary: str) -> None`: подборка и UTC-граница
  успешного сбора фиксируются атомарно; пустая успешная подборка тоже завершена.
- `Queue.pending(n: int) -> Iterable[Paper]`: до n свежих и до n исторических,
  без переноса квоты, только без готового анализа; даты/цитирования определяют порядок.
  Потребитель завершает каждую статью до следующего шага и исчерпывает итерацию.
  Для automatic daily `Portion` сохраняет состав слота до обработки, а `Lease`
  исключает одновременные claims; restart не добирает новую порцию того же слота.
  Ручной `/cycle` использует самостоятельную выборку `Daily`.
- `Model.analysis(text: str) -> Mapping[str, object]`: весь текст одним аргументом,
  один результат. После проверки это ровно 11 строк: `relevance`, `affiliations`,
  `code`, `advantages`, `disadvantages`, `datasets`, `results`, `resources`, `input`,
  `summary`, `motivation`. Пустые строки — допустимый окончательный результат.
- `Gui.publish(identity)` публикует через Storage. `page() -> str` и
  `form(identity) -> str` возвращают HTML; `revise(identity, values)` и
  `remove(identity)` обслуживают браузер напрямую. `Overview.row(identity)` читает
  видимую строку; `revise` меняет только 11 полей анализа и `comment` строки, а не
  исходный результат; `remove` скрывает её, сохраняя факт публикации и статью.
- `Workflow.run() -> None` — команда, успех не несёт payload. Ошибка отдельной
  статьи разрешается на worker-границе `Master` сохранением failure; остальные
  статьи продолжаются. Ошибка самого сохранения причины, коллекции или координатора
  выходит на HTTP/фоновую границу. Успешный анализ исключает повторную подготовку/ML;
  при неудачной публикации повторяется только публикация, без возвращения удалённых строк.
- `Occurrence.latest() -> str` рассчитывает последний локальный слот в UTC;
  `Journal.history(name) -> Sequence[str]`, `record(name, instant) -> None` сохраняют
  завершение; `Clock.now() -> str` даёт UTC ISO timestamp. `Scheduled` отмечает слот
  только после возврата `Workflow.run`; `Exclusive` не допускает двух циклов.

Queries возвращают значения/пустые коллекции или выбрасывают контекстную ошибку;
команды возвращают `None`. Отсутствующая статья/строка — ошибка, не nullable объект.
Неуспешный источник не становится успешной пустой подборкой. Правки, удаления и
окончательность успешного анализа сохраняются через перезапуски.

## Будущие REST-адаптеры

При следующем этапе меняются wiring и реализации этих контрактов: HTTP-адаптеры
должны реализовать те же операции, восстановить `Paper` из метаданных и перевести
сетевые ошибки в ошибки Python-контракта. Нельзя превращать ошибку транспорта в
пустой успешный результат. SQLite-соединения и транзакции останутся внутри Storage;
границы commit, идемпотентность и tombstone удаления должны сохраниться.

`Master` зависит только от `Workflow`, `Storage`, `Model`, `Gui`, `Text`, `Queue`.
Он не импортирует SQLite, HTTP, Docker, конкретные реализации или планировщик.
Код Web Master менять не требуется. Браузер продолжит обращаться прямо к GUI.
Новые маршруты REST и распределённое развёртывание baseline не определяет.
Публичные браузерные маршруты сейчас: `GET /`, `POST /cycle`, `GET /edit`,
`POST /save`, `POST /delete`; это не внутренние сервисные API.

Внешняя проверка baseline — HTTP-сценарии в `tests/suplaper/website` и
`tests/suplaper/workflow`: настоящий TCP, SQLite, файлы и отдельные каталоги.
Live-набор обращается к настоящему Semantic Scholar только при `SUPLAPER_LIVE=1`.
Результаты текущей приёмки: [issue #9 — независимый ACCEPT](verification/issue-9-docker-independent.md).

## Storage REST (#10)

Принятый монолит остаётся baseline. В двухконтейнерной сборке меняются только адаптеры
и composition root. `src/suplaper/workflow/` целиком неизменён относительно `60ddf48`:

```bash
git diff --exit-code 60ddf48 -- src/suplaper/workflow
```

| Python-контракт | HTTP-адаптер |
| --- | --- |
| `Storage` | `storage.remote.Remote` |
| `Collection` | `storage.harvested.Harvested` |
| `Overview` | `storage.revision.Revision` |
| `Queue` | `storage.pending.Pending` (самостоятельная очередь либо конкретный слот) |
| `Journal` | `schedule.history.History` |

`storage.Persistence` группирует эти порты для сборки; `Ports` связывает их без знания
транспорта. `Connection` выполняет запросы с тайм-аутом 40 секунд и без скрытых повторов.
`Payload` проверяет типы JSON на границе. Метаданные передаются строкой исходного JSON,
а затем восстанавливаются как `Paper`; отсутствие PDF/аннотации не меняет идентичность.

Сервис запускается через `python -m suplaper.main.storage <database>`. Схема создаётся
до HTTP-сокета, WAL включён. Каждый запрос получает своё настоящее SQLite-соединение
с `foreign_keys=ON`; соединение закрывается после формирования ответа. Маршруты
делегируют прежним `Sqlite`, `Harvest`, `Edition`, `Daily`, `Portion` и `Agenda`.

### Минимальные маршруты

Все ответы — JSON-объекты; успешная команда отвечает `200 {}` после commit.
`<id>`, `<slot>` и `<name>` URL-кодируются. Существующие браузерные маршруты GUI
`/`, `/cycle`, `/edit`, `/save`, `/delete` не меняются.

| Метод и путь | JSON-запрос | JSON-ответ / действие |
| --- | --- | --- |
| `GET /health` | — | `{"rows": [...]}`; реальное чтение SQLite. |
| `POST /schema` | `{}` | Идемпотентное создание схемы. |
| `POST /papers` | `{"metadata": "<original JSON>"}` | Сохранение статьи без перезаписи дубля. |
| `GET /papers` | — | `{"papers": ["<original JSON>", ...]}`. |
| `GET /papers/<id>` | — | `{"metadata": "<original JSON>"}`. |
| `GET /analyses/<id>` | — | `{"ready": true/false}`. |
| `PUT /analyses/<id>` | `{"result": {11 полей}}` | Проверка схемы и окончательный результат. |
| `PUT /texts/<id>` | `{"text": "<full text>"}` | Сохранение полного ML-входа. |
| `POST /failures/<id>` | `{"reason": "..."}` | Причина и серверное время неуспешной попытки. |
| `POST /rows/<id>` | `{}` | Однократная публикация готового анализа. |
| `GET /rows` | — | `{"rows": [{...}, ...]}`; только видимые, новые сверху. |
| `GET /rows/<id>` | — | `{"row": {...}}`; видимая строка формы. |
| `PUT /rows/<id>` | `{"values": {11 полей, "comment": "..."}}` | Ручные правки только строки. |
| `DELETE /rows/<id>` | `{}` | Идемпотентное скрытие строки. |
| `GET /collection` | — | `{"collected": true/false}`. |
| `GET /boundary` | — | `{"boundary": "<UTC instant>"}`. |
| `PUT /collection` | `{"papers": ["<original JSON>", ...], "boundary": "..."}` | Подборка и граница одной транзакцией. |
| `POST /queue` | `{"n": 1}` | `{"papers": [...]}`; до n свежих и n исторических. |
| `POST /slots/<slot>` | `{"n": 1}` | `{"papers": [...]}`; следующая статья зафиксированной суточной выборки либо пустой список. |
| `GET /schedule/<name>` | — | `{"history": ["<UTC slot>"]}` либо пустой список. |
| `PUT /schedule/<name>` | `{"instant": "<UTC slot>"}` | Завершение расписания после успешного цикла. |

Отсутствующая строка обзора — `404`, неверные значения — `400`, ошибка SQLite/ОС —
`503` с JSON `{"error": "..."}`. Адаптер восстанавливает соответственно `LookupError`,
`ValueError`, `OSError`; сетевые ошибки не превращаются в пустые успешные результаты.
Исходная причина остаётся в сообщении и цепочке исключений. Автоповторов внутри клиента нет.

### Commit и возобновление

`PUT /collection` сохраняет весь переданный набор вместе с границей либо откатывает
его целиком. Global freshest200 и dedup остаются в неизменённом `Initial`; недельное
пополнение использует прежний `Increment` без этого лимита. Успешный анализ коммитится
до публикации, а сбой публикации не возвращает статью в ML-очередь.

Суточный REST не материализует весь `Portion.pending` до обработки: первый запрос
атомарно фиксирует состав слота и возвращает **одну** начатую попытку. Клиент передаёт
статью Web Master и запрашивает следующую только после возврата потребителя. Следующий
запрос на сервере завершает прежние попытки с уже сохранёнными результатами/ошибками
и переходит дальше. Последний пустой ответ завершает итерацию.
При обрыве связи начатая попытка остаётся в SQLite; последующий цикл использует тот
же состав слота. Новые кандидаты и увеличение n не расширяют уже сохранённую порцию.
Статус расписания записывается только после полного цикла. Файловый lease остаётся
у единственного приложения; этот этап не вводит распределённый multi-writer lease.

Перезапуск Storage не требует перезапуска клиента: новые запросы устанавливают новые
соединения. SQLite принадлежит только сервису Storage, PDF и lease — application.
Запуск: [deployment](deployment.md#отдельный-storage-10).
Проверки: [независимый ACCEPT #10, issue CLOSED](verification/issue-10-independent.md),
[исходный авторский отчёт](verification/issue-10.md).

## Collector и ML REST (#11)

`Catalog`, `Text` и `Model` сохраняют прежние сигнатуры; HTTP-реализации —
`catalog.remote.Remote`, `text.remote.Remote`, `model.remote.Remote`.
Транспорт выбирается в composition root переменными `SUPLAPER_COLLECTOR_URL` и
`SUPLAPER_MODEL_URL`. Без адреса используется прежняя локальная реализация.
Это относится к ручному, первоначальному, недельному и суточному путям.
`src/suplaper/workflow/` целиком неизменён относительно `60ddf48`.

### Collector

`python -m suplaper.main.collector <pdf-directory>` собирает настоящий
`Scholar(Endpoint, Documents)` и `Abstract(Pdf)`. SQLite ему не требуется.
Метаданные поиска сохраняются как исходный JSON; PDF скачиваются только по их ссылкам,
а fallback остаётся внутри Collector. Недоступность самого Collector **не** является
причиной локально подставить аннотацию: попытка завершается ошибкой.

| Метод и путь | JSON-запрос | JSON-ответ |
| --- | --- | --- |
| `GET /health` | — | `{"status": "ready"}`; доступность процесса, без запроса к источнику. |
| `POST /search` | `{"query": "...", "start": "YYYY-MM-DD", "end": "YYYY-MM-DD"}` | `{"papers": ["<original JSON>", ...]}` после всех страниц включительного диапазона. |
| `GET /papers/<paperId>` | — | `{"metadata": "<original JSON>"}`; отдельный настоящий запрос Graph API, не чтение Storage. |
| `POST /text` | `{"metadata": "<original JSON>"}` | `{"text": "<all PDF pages or abstract>"}`. |

Поиск использует прежнюю пагинацию и локальную фильтрацию Semantic Scholar; лимит 200
и dedup остаются в `Initial`, не в REST. Ошибка любой страницы не возвращает частичный
успешный ответ. Запрос метаданных использует узкий `Metadata.__call__(identity) -> Paper`
и `catalog.article.Article`, запрашивает те же поля и требует непустой `paperId`.
Collector не сохраняет успешность сбора; границу атомарно фиксирует Storage после
полного успешного ответа. Тайм-аут загрузки PDF по-прежнему 40 секунд.

### ML service

`python -m suplaper.main.model` предоставляет `Blank(Review)` в отдельном процессе.

| Метод и путь | JSON-запрос | JSON-ответ |
| --- | --- | --- |
| `GET /health` | — | `{"status": "ready"}`. |
| `POST /analysis` | `{"text": "<one complete available text>"}` | `{"result": {11 полей анализа}}`; все значения — пустые строки. |

Вызов один, без разбиения текста/полей. Пустой вход отвергается. HTTP-адаптер проверяет
JSON-форму; окончательную проверку ровно 11 имён выполняет прежний Storage/Layout.
Ошибка формы, сети или сервиса не создаёт готового анализа. Успех окончателен;
последующая недоступность ML/Collector не препятствует повторной публикации сохранённого
результата. Настоящая модель/LLM не добавлена.

### Ошибки и возобновление

Сервисы используют тот же JSON REST и `Exchange`/`Message`, что и #10; общие реализации
`Connection`/`Payload` исторически размещены в `storage/`. Ошибки HTTP `400`, `404`, `503`
переводятся в `ValueError`, `LookupError`, `OSError`. Исходные ответы Semantic Scholar,
включая 429, остаются в причине `400` Collector; приложение возвращает прежний `502`
при неуспешном сборе. DNS, отказ соединения, тайм-аут и обрыв HTTP содержат адрес сервиса
и исходную причину с exception chaining. Скрытых повторов нет.

Сбой подготовки/ML отдельной статьи сохраняется как `failures`, не создаёт анализа/строки
и не останавливает остальных. `303 /cycle` по-прежнему означает завершение цикла, а не
успех каждой статьи. Неуспешная попытка суточного слота не добирает замену; повторяется
в следующем суточном слоте либо при явном ручном цикле. Слот/состав очереди/состояния
остаются у Storage, файловый lease — у единственного application. Ошибка записи самой
причины передаётся наружу и не отмечает слот завершённым.

Сервис можно вернуть по тому же адресу без перезапуска приложения. Успешные результаты,
подготовленный для них текст, правки и tombstone удаления не пересчитываются/не теряются.
Запуск и хранение: [четыре контейнера](deployment.md#collector-и-ml-service-11).
Проверки: [авторский отчёт #11](verification/issue-11.md).
