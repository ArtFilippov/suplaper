# Независимая приёмка durable daily quota #8

2026-12-20. Проверен `7d04167006df27115241a09b27a244e80ead377e`
поверх `ebdcdecb3e40ad10b66d8e84208789e838d47cae`. Исходное дерево чистое.
Работа выполнена одним свежим приёмщиком, без субагентов.

## Вердикт

**ACCEPT #8 после fix `7d04167`. Блокеров нет.** Новых production-дефектов
не обнаружено; дополнительных production-исправлений не потребовалось.
Добавлены четыре независимые HTTP-регрессии и fixture реальных SQLite-отказов.
Полный offline gate выполнен один раз: **exit 0; 86 tests / 409.929 s;
68 passed, 18 live skipped**. Обязательный Quard проходит без диагностик.

Новых запросов к настоящему Semantic Scholar не выполнялось. Прежние независимые
live PASS и свежие offline-регрессии совместно достаточны для этой узкой правки.
Issues только прочитаны, не изменены и не закрыты; amend/push не выполнялись.

## Прочитано и сопоставлено

- `AGENTS.md`, `CODING_STANDARDS.md`, `docs/agents/domain.md`, `GLOSSARY.md`,
  `docs/agents/issue-tracker.md`; ADR отсутствуют.
- #8 с тремя comments, включая повторное открытие из-за historical overflow;
  #1 со спецификацией, comments пусты.
- `issue-8-daily-quota.md`, `issue-8-independent.md`, `issue-8-reacceptance.md`,
  `issue-7-transport-reacceptance.md` в этом каталоге.
- Полный diff от `ebdcdec`; production-сборка manual/automatic, `Master`,
  `Daily`, `Portion`, `Sqlite`, `Harvest`, `Initial`, `Queue`, `Plan`,
  `Scheduled`, `Lease`, `Exclusive`, `Agenda`, `Calendar`, HTTP/process fixtures.

## Spec: контракты, риски и подтверждение

| Риск / требование | Проверенное основание | Результат |
| --- | --- | --- |
| Новый полный выбор после частичного daily | `Portion.pending()` одним `BEGIN IMMEDIATE` фиксирует marker и всю упорядоченную выборку. Возврат к существующему slot не вызывает исходную очередь. Тест исходного n=2 overflow проходит. | PASS |
| Membership не зафиксирован до первой обработки | Новая `test_selection_precedes_the_first_claim_and_ignores_later_candidates`: отказ первого UPDATE started оставляет 4 selected, 0 texts/results/failures. После добавления более приоритетных fresh/historical и рестарта с n=4 опубликованы только первоначальные 2+2. | PASS |
| Несколько SIGKILL пополняют одну из групп | Новая `test_both_quotas_and_edits_survive_repeated_kills_and_priority_changes`: три настоящих SIGKILL на удерживаемом TCP PDF, n меняется 2 → 4 → 1 → 4; добавлены более приоритетные кандидаты. Persisted membership и итоговые строки ровно fresh-0, fresh-1, older-0, older-1; failures=0. | PASS |
| Незатронутый остаток теряется после crash | `selected` и `started` без durable результата/ошибки доступны снова; существующий тест с n=3 восстанавливает older-2, который ещё не начинался. Новая text-only проверка также продолжает обе группы. | PASS |
| Crash после retain, до result и записи ошибки | Новая `test_saved_text_without_result_or_failure_resumes_the_same_selection`: реальные abort triggers прерывают analyses и failures; отдельное соединение видит 4 selected / 1 text / 0 analyses / 0 failures. После открытия приложения с n=1 и новых кандидатов выполнена только исходная выборка 2+2. | PASS |
| Crash после result, до publish и записи ошибки | Новая `test_saved_result_without_publication_or_failure_is_final`: abort rows и failures оставляет 1 text / 1 analysis / 0 failures. После reopen публикация восстановлена, первоначальная порция закончена, запреты повторного успешного text/analysis не сработали, failures=0. | PASS |
| Crash после success/failure/publish, до finished | Существующие `test_saved_success_before_final_mark_is_not_analyzed_again`, `test_saved_failure_before_final_mark_waits_until_the_next_slot`, `test_publication_recovery_before_final_mark_does_not_repeat_ml` проходят. `analyses` либо новая запись `failures` относительно сохранённого cursor завершают попытку даже без finished. | PASS |
| Failure получает повтор или replacement в том же slot | Выборка неизменна, durable failure исключает повтор этой попытки. Тест before-final-mark даёт только older-1 в том же slot; следующий день допускает older-0 и older-2. Обычная next-day retry-регрессия также проходит. | PASS |
| Частичная/пустая reservation или ошибка completion | Insert marker и attempts атомарны; существующие тесты подтверждают rollback всей selection и сохранение пустого marker при отказе INSERT schedule. Пин slot используется и для Plan, и для record после работы. | PASS |
| Два процесса одновременно claim один slot | `Lease` охватывает проверку completion, Plan, обработку и record. Реальный двухпроцессный `TestLease` получает Resource temporarily unavailable у второго процесса без новых строк. SIGKILL/restart-тесты подтверждают освобождение flock ядром. | PASS |
| SQLite write transaction держится во время сети/ML | Reservation и UPDATE started коммитятся до yield; finished записывается после возврата из обработки. Нет SQL-контекста вокруг yield. Во время удерживаемого PDF новые HTTP save и отдельный INSERT papers успешно коммитятся; правка сохраняется после следующих SIGKILL. Существующий background-download тест также проходит. | PASS |
| Меняются manual /cycle, приоритеты, DST или downtime | Manual собирается с обычным `Daily`, без durable Portion; automatic получает Portion и Lease. Исходный SQL отбора не изменён, убран только владелец транзакции. Полный suite подтверждает последовательные manual portions, неполные группы, приоритеты, DST/timezone/coalescing, busy /cycle и SIGTERM. | PASS |
| Ломаются окончательность, edits/deletion, изоляция ошибок | `Master` не изменён. Storage/ML/GUI contracts прежние; tests проверяют final blank result, publish-only retry, сохранение правок/удаления и истории после restart, ошибки схемы/текста/PDF, rollback collection. | PASS |

`Queue.pending()` теперь возвращает `Iterable`, документируя последовательное
исчерпывающее потребление. Единственный production-потребитель `Master` именно
так и работает: обрабатывает статью до следующего шага итерации. Удар между
claim и завершением не создаёт новую выбранную identity. Без durable result/failure
та же in-flight операция может повториться; это не гарантия exactly-once для ML.

`Daily.pending()` материализует обе группы внутри reservation-транзакции.
Отказ документов/SQL при выборе откатывает и marker, и attempts. Снимок failures
использует rowid: штатный путь только добавляет failures, история не очищается.
Successful analyses являются отдельным окончательным признаком независимо
от failure cursor и attempt state. Все rows публикуются идемпотентно прежним кодом.

## Standards

Блокирующих нарушений в diff не найдено. Новые production-классы имеют небольшие
контракты, plain-text docblocks, frozen composition и явные ресурсные границы.
Quard-конфигурация, зависимости и подавления не менялись.

Прежний неблокирующий smell остаётся: `Master` перечитывает все статьи для retry
публикации. Узкая выборка неопубликованных результатов — предложение для отдельной
будущей задачи; issue в этой сессии не создавалась, рефакторинг не выполнялся.

## Команды и результаты

Рабочий каталог для всех команд: `/home/user/mediasrc/suplaper`.

Исходное состояние и чтение tracker, все exit 0:

```bash
git status --short && git diff && git log --oneline -10
gh issue view 8 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
git rev-parse ebdcdec && git diff --stat ebdcdec && git diff ebdcdec && git ls-files --others --exclude-standard
git diff ebdcdec..7d04167006df27115241a09b27a244e80ead377e -- src/suplaper/workflow/master.py src/suplaper/workflow/initial.py src/suplaper/storage/harvest.py src/suplaper/catalog src/suplaper/text src/suplaper/model src/suplaper/storage/edition.py src/suplaper/gui src/suplaper/layout src/suplaper/website && git diff 784d424..HEAD -- src/suplaper/catalog src/suplaper/workflow/initial.py src/suplaper/storage/harvest.py
```

Первый diff последней команды пуст: старые recovery/live-пути не изменены fix.
Во втором только уже независимо принятая нормализация HTTPException в Endpoint
из #7; initial saving limit и его транзакция не менялись.

Предварительно три новые пробы были запущены под черновым именем модуля:

```bash
uv run --locked --group dev python -m unittest tests.suplaper.storage.test_quota -v
```

Exit 0, `Ran 3 tests in 15.395s`, `OK`. Затем Quard потребовал отказаться
от raw tuple signature fixture и разместить TestPortion в test_portion.py.
Fixture возвращает именованные counts, тесты перенесены в правильный модуль;
добавлена четвёртая result-only проба. Чернового test_quota.py больше нет.

```bash
uv run --locked --group dev python quard/stairfmt.py --fix --project .
uv run --locked --group dev python quard/check.py
```

Все formatter-запуски exit 0. Промежуточные Quard: exit 1 / 2 diagnostics,
затем exit 1 / 1 diagnostic (точное имя модуля). Нарушения устранены в тестах,
без suppressions. После окончательной сборки тестов: **exit 0;
PASSED: 0 diagnostics; 8.766 s**.

### Единственный итоговый полный offline regression gate

```bash
SUPLAPER_LIVE=0 uv run --locked --group dev python -m unittest discover -s tests -t . -v
```

Tool timeout: **600000 ms**. Результат: **exit 0**:

```text
Ran 86 tests in 409.929s
OK (skipped=18)
```

Выполнены 68 tests, включая все четыре новые пробы и все авторские quota/lease
регрессии. 18 explicit live skips не засчитываются как успешный Semantic Scholar.
После gate production-код и тесты не изменялись. Полный набор повторно не запускался.

Финальные обязательные проверки после оформления отчёта:

```bash
uv run --locked --group dev python quard/check.py
git diff --check
git status --short && git diff && git log --oneline -10
```

Quard и diff-check: **exit 0**, Quard **0 diagnostics**. Status/diff/log
проверяются перед новым commit evidence и четырёх тестов; только эти изменения
включаются в commit. `uv` игнорирует чужой VIRTUAL_ENV и использует проектную .venv.

## Достаточность и границы

- Fresh evidence использует настоящий application HTTP, TCP/PDF-сокеты, процессы,
  SIGKILL, SQLite и файлы в TemporaryDirectory, production ML Blank.
  Метаданные заранее записаны в изолированную базу; completed collection marker
  исключает поиск. Это local fault tests, **не live Semantic Scholar**.
- Узкие окна между commit стадий моделируются настоящими abort triggers и новым
  открытием приложения. Это не физический SIGKILL в каждой инструкции и не тест
  аппаратного power-loss. Реальный SIGKILL синхронизирован с PDF-сокетом.
- Прежние независимые live recovery/failures/schema/publish-only/no-ML/edits/delete
  из [issue-8-independent.md](issue-8-independent.md) и successful initial rollback
  → 200 unique → restart из [issue-8-reacceptance.md](issue-8-reacceptance.md)
  остаются основанием для неизменённых путей; принятый transport fix #7 уже входит
  в baseline. Свежий полный offline suite проверяет их локальные регрессии.
- Durable quota относится к slots, зарезервированным новой версией. Для старого
  incomplete legacy slot исходную membership реконструировать невозможно.
  Completed markers сохраняются; missed slots по-прежнему coalesce.
- При смене n продолжается первоначальная reservation, без пересчёта её размера.
  Лимит относится к выбранным identities каждого slot, а не к числу повторов
  незакоммиченной операции или публикаций ранее готовых результатов.
- Lease проверен для Linux-монолита с одним общим локальным database/lock path.
  Явный manual /cycle сохраняет прежнюю самостоятельную семантику;
  distributed leases, разные aliases одного файла и remote Storage здесь
  не принимаются. Процент покрытия строк/ветвей не измерялся.

**Standards: 0 блокирующих findings. Spec: 0 незакрытых findings.
Итог #8: ACCEPT; блокеров нет.**
