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
