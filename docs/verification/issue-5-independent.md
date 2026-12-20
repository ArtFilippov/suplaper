# Независимая приёмка #5: редактирование и удаление строк обзора

Дата: 2026-12-20. Проверенный HEAD: `bea49f37b5a25a4e3b6c266a61526c497d6b3b3e`.
Проверка выполнена свежим независимым приёмщиком, без субагентов.
Исходное рабочее дерево чистое. Прикладной код и тесты не изменялись.

## Вердикт

- **Код: ACCEPT.** Все критерии #5 реализованы в актуальном коде;
  11 целевых локальных HTTP-тестов прошли. Блокирующих нарушений стандартов нет.
- **Live: ACCEPT.** Собственный production auto-monolith сценарий прошёл со второй
  отдельной попытки: настоящий Semantic Scholar, ML-заглушка `Blank`, настоящий PDF,
  все 12 редактируемых полей, удаление, два обычных CLI-рестарта и `POST /cycle`.
- Первая попытка получила настоящий HTTP 429 и завершилась ошибкой; она не засчитана.
- **Блокеров #5 нет.** Обязательный Quard: exit 0, `PASSED: 0 diagnostics`.

## Прочитанные основания и границы

Прочитаны `AGENTS.md`, `CODING_STANDARDS.md`, `docs/agents/domain.md`,
`GLOSSARY.md`, `docs/agents/issue-tracker.md`, актуальные #5 и #1 с comments,
`docs/verification/issue-5.md` и `docs/verification/issue-9.md`. ADR отсутствуют.
У #5 один комментарий: прежний независимый code ACCEPT, авторский live PASS,
собственная live-проверка прежнего приёмщика blocked429. У #1 comments пусты.
Issues не изменялись и не закрывались.

Проверена текущая реализация, а не только diff первоначального коммита #5
`1b6caea`. После него до проверенного HEAD не менялись `Edition`, `Overview`,
`Html`, `Gui`, `Application`, `Form`, `Urlencoded`; сборка CLI, очереди и расписание
проверены в актуальном виде. Исходные `Storage`, `Harvest`, `Daily`, `Master`
просмотрены для проверки окончательности анализа и однократной публикации.

### Оценка независимого evidence #9

Успешный второй прогон в `docs/verification/issue-9.md`, раздел «Live отдельно»,
релевантен критериям #5: production CLI, реальные статьи/PDF, 12 полей правки,
два рестарта, сохранность исходных данных и отсутствие возврата удалённой строки
после `/cycle`. Код указанного теста прочитан: итоговое утверждение действительно
сравнивает правки, исходные данные и видимость после двух рестартов. Это достаточное
независимое подтверждение соответствующих live-поведений #5; прежний 429 другого
приёмщика его не отменяет. Docker runtime blocker относится к #9 и не является
дополнительным критерием #5. Собственная успешная проверка ниже подтверждает этот
evidence новым прогоном, а не выдаёт чужой результат за свой.

## Покрытие acceptance criteria

| Критерий #5 | Проверенный код и собственная проверка |
| --- | --- |
| HTML-кнопки «Изменить» и «Удалить» | `Html.page()`; локальный тест формы проверяет обе кнопки |
| Все поля анализа и комментарий, «Сохранить», допустимы пустые значения | `Html.form()`, `Urlencoded.fields()`, `Edition.revise()`; локально независимый список 11 полей анализа + `comment`, сохранение и очистка всех; live исходные 12 полей пустые, затем все изменены |
| Правки сохраняются при повторном открытии и обычном рестарте с той же базой | Локальный тест повторного открытия и CLI-рестарта; live два automatic CLI-рестарта и чтение формы |
| Редактирование не запускает анализ и повторная обработка не затирает правки | `/save` и `/delete` обращаются прямо к GUI; локально журнал Echo не меняется даже при ожидающей статье; live production Blank, триггеры окончательности и неизменная форма после `/cycle` |
| Удаление сохраняет статью, успешный анализ и факт публикации | `Edition.remove()` добавляет только `deletions`; локально и live сравниваются metadata/abstract/result/text/added; запись `rows` остаётся |
| Нет возврата удалённой строки и дублей при повторном поиске или обработке | `Harvest.collect()` не перезаписывает существующие статьи, `Daily.pending()` исключает успешные, `Sqlite.publish()` использует PK и `ON CONFLICT DO NOTHING`, `Sqlite.rows()` исключает удаления; локально и live повторный `/cycle` после рестарта сохраняет удаление и правки; live 2 unique / 2 rows до и после |
| Сортировка по первоначальному времени добавления DESC | `Sqlite.rows()` сортирует `added DESC, rowid DESC`; правка меняет только `rows.content`; локально изменение старой строки не меняет порядок, live исходные `added` неизменны |
| Внешний HTTP, настоящий источник, MLstub, реальные изолированные ресурсы | Live запускает production CLI без `--manual`, Scholar/Endpoint и Blank; HTTP через настоящий loopback TCP, SQLite/PDF в TemporaryDirectory; локальные fixtures явно используют сохранённые статьи и не изображают настоящий поиск |
| Правила проекта и Quard без диагностик | Проверка актуальных контрактов, назначения классов, разделения команд/запросов, транзакций и освобождения ресурсов; обязательный gate exit 0 |

Дополнительно прошли локальные проверки атомарности некорректной формы, устаревшей
формы после удаления, идемпотентного удаления и подготовки существующей базы.
Процент покрытия строк/ветвей не измерялся: здесь поведенческое покрытие критериев.
Полный offline-набор не повторялся: пользователь сообщил о прежних 48 PASS,
в этой сессии выполнены только релевантные 11 локальных тестов и отдельный live.
Новый недельный сетевой поиск после удаления не запускался: выполнена явно
допустимая критерием повторная команда обработки через `/cycle`.

## Точные команды и результаты

Все команды выполнены из `/home/user/mediasrc/suplaper`.

Исходное состояние и спецификация:

```bash
git status --short && git diff && git log --oneline -10
git rev-parse HEAD
gh issue view 5 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
gh issue view 1 --repo ArtFilippov/suplaper --json number,title,body,labels,comments
```

Все exit 0. Status/diff пусты, HEAD соответствует указанному выше.

Целевой локальный прогон:

```bash
uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_edit_form_contains_all_analysis_fields_and_comment \
  tests.suplaper.website.test_application.TestApplication.test_manual_fields_survive_reopening_and_process_restart \
  tests.suplaper.website.test_application.TestApplication.test_all_manual_fields_can_be_cleared \
  tests.suplaper.website.test_application.TestApplication.test_editing_does_not_run_analysis_or_process_pending_articles \
  tests.suplaper.website.test_application.TestApplication.test_deletion_survives_restart_without_losing_article_analysis_or_publication \
  tests.suplaper.website.test_application.TestApplication.test_editing_old_row_does_not_change_publication_order \
  tests.suplaper.website.test_application.TestApplication.test_hidden_row_cannot_be_opened_or_restored_by_stale_form \
  tests.suplaper.website.test_application.TestApplication.test_extra_manual_field_does_not_change_metadata \
  tests.suplaper.website.test_application.TestApplication.test_missing_manual_field_does_not_partially_save \
  tests.suplaper.website.test_application.TestApplication.test_repeated_manual_field_does_not_partially_save \
  tests.suplaper.website.test_application.TestApplication.test_existing_database_gains_deletion_storage_without_losing_rows -v
```

Exit 0: `Ran 11 tests in 75.931s`, `OK`, без пропусков.

### Собственный live: две отдельные попытки

В обеих попытках команда одна и та же; query и источник между попытками не менялись:

```bash
SUPLAPER_LIVE=1 SEMANTIC_SCHOLAR_PAUSE=120 \
  uv run --locked --group dev python -m unittest \
  tests.suplaper.website.test_application.TestApplication.test_live_automatic_monolith_preserves_pdf_edits_and_deletion -v
```

1. **Exit 1**, `Ran 1 test in 121.524s`, `FAILED (errors=1)`.
   `completion(path)` поднял `RuntimeError: Background work failed: Semantic Scholar
   HTTP 429`, ответ содержал `Too Many Requests` и `code: 429`. Это внешний отказ,
   не PASS и не skip. После него выполнен целевой локальный прогон (~76 секунд).
2. **Exit 0**, `Ran 1 test in 131.577s`, `OK`, без пропусков.

Узкий реальный bulk-search, используемый тестом:

```text
"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"
```

Фактический вывод собственного успешного прогона:

```text
initial = final = {
  'papers': 2, 'unique': 2, 'analyses': 2, 'rows': 2, 'failures': 0,
  'boundary': '2026-12-20T10:55:24.756843+00:00',
  'daily': '2026-12-20T04:00:00+00:00', 'oldest': '2025-08-12'
}
PDF characters = {'00490bf4b6773493772569ce0c8a549534fa6fb5': 94695}
visible = ['00490bf4b6773493772569ce0c8a549534fa6fb5']
two automatic restarts
```

Начальный запуск сам собрал статьи и опубликовал два результата `Blank`.
Через HTTP сохранены разные значения во всех 12 полях с кириллицей, `<>&"`,
переводом строки, `+%`. Первый обычный restart с той же SQLite сохранил правки,
затем HTTP-удаление скрыло другую строку. Второй restart и `POST /cycle` не вернули
удалённую строку и не затёрли правки. Исходные metadata/abstract/text/result/added,
числа записей и байты PDF остались прежними. `submission()` проверяет 303 и
`Location: /`; формы и видимость читаются через GET по настоящему HTTP.

`finality()` ставит SQLite-триггеры против повторной записи успешных текста/анализа;
после `/cycle` число `failures` осталось 0. `extraction()` независимо извлекает все
страницы скачанного PDF и сравнивает с сохранённым полным текстом: 94 695 символов.
Повторные старты используют сохранённую подборку, а не новый успешный сетевой поиск.

Предупреждения pypdf об optional fontTools присутствовали, но извлечение и тест
завершились успешно. `uv` сообщил о чужом `VIRTUAL_ENV` и использовал проектную
`.venv`; это не меняет приведённые результаты. Пользовательские данные не затронуты,
временные тестовые каталоги удалены штатными context managers.

### Обязательный gate

```bash
uv run --locked --group dev python quard/check.py
git diff --check
```

Quard: exit 0, `PASSED: 0 diagnostics`. `git diff --check`: exit 0, вывода нет.
Конфигурация проверок, исключения и подавления не менялись.

## Замечания

Новых дефектов #5 не обнаружено. Неблокирующий существующий smell:
`Review.analysis()` и `Html.form()` выделяют поля анализа позиционными срезами
колонок. Отдельная схема — кандидат для будущей задачи; рефакторинг и создание
issue в эту приёмку не входят.
