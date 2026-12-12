# tests/test_link_debts.py
"""Сторож долгов ссылок: просрочка (цель существует — ссылка не
проставлена) и исполнимость (дословное имя находится в ожидателе)."""

import re
from pathlib import Path

from app.scripts.CI.link_debts import check, parse_matrix, parse_matrix_full

MATRIX = """# Матрица

## Реестр ID

| ID | Тип | Наименование | Файл |
|---|---|---|---|
| FUN-BNK-01 | function | Функция изменения статуса | srs/functions/fun-bnk-01.md |
| FUN-BNK-02 | function | Функция запуска | srs/functions/fun-bnk-02.md |

## Связи

| От | К | Связь |
|---|---|---|
| FUN-BNK-01…02 | — | нет целевого артефакта PRC «Процесс обработки сообщения о блокировке» — требуется заход create-process |
"""


def make(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def setup_docs(tmp_path, fun_text):
    docs = tmp_path / "docs"
    make(docs / "traceability-matrix.md", MATRIX)
    for n in ("01", "02"):
        make(docs / "srs/functions" / f"fun-bnk-{n}.md",
             f"---\nid: FUN-BNK-{n}\ntitle: 'Ф{n}'\n---\n{fun_text}\n")
    return docs


_ISSUE_ROW_OK = ("| FUN-001 | — | долг открытый вопрос: «Что такое сегмент» — причина: процессы и "
                 "статусы называют сегмент, определения нет; ответственный: аналитик lk-mp; "
                 "ограничение: шаги предоставления доступа к сегменту; закрытие: определение в "
                 "глоссарии; источник: OQ-033 |\n")


def _issue_docs(tmp_path, row):
    docs = tmp_path / "docs"
    make(docs / "srs/function/fun-001.md",
         "---\nid: FUN-001\ntitle: 'Ф'\n---\n# Ф\n\nшаг процесса\n")
    make(docs / "traceability-matrix.md",
         "# М\n\n## 1. Реестр ID\n\n| ID | Тип | Наименование | Файл |\n|---|---|---|---|\n"
         "| FUN-001 | function | Ф | srs/function/fun-001.md |\n\n"
         "## 5. Долги по ссылкам\n\n| От | — | Долг |\n|---|---|---|\n" + row)
    return docs


def test_issue_debt_complete_parsed_and_clean(tmp_path):
    # НЕсрабатывание: долг без цели со всеми полями — разобран, брака нет
    from app.scripts.CI.link_debts import parse_matrix, issue_fields
    docs = _issue_docs(tmp_path, _ISSUE_ROW_OK)
    _reg, debts = parse_matrix((docs / "traceability-matrix.md").read_text(encoding="utf-8"))
    assert len(debts) == 1 and debts[0][1] == "долг:открытый вопрос"
    assert debts[0][2] == "Что такое сегмент" and debts[0][3] is None
    f = issue_fields(debts[0][4])
    assert f["source"] == "OQ-033" and f["responsible"] == "аналитик lk-mp" and f["missing"] == []
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok, "\n".join(report)
    assert any("долгов без отсутствующей цели 1" in r for r in report)


def test_issue_debt_source_task_line_accepted(tmp_path):
    # источник — строка постановки режима C (docs-репозиторий без журнала OQ)
    row = _ISSUE_ROW_OK.replace("источник: OQ-033", "источник: T-TEAMTB-4567890")
    docs = _issue_docs(tmp_path, row)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok, chr(10).join(report)
    from app.scripts.CI.link_debts import issue_fields
    assert issue_fields(row)["source"] == "T-TEAMTB-4567890"


def test_issue_debt_incomplete_caught(tmp_path):
    # срабатывание: нет ограничения и закрытия, у открытого вопроса нет источника
    row = ("| FUN-001 | — | долг открытый вопрос: «Что такое сегмент» — причина: нет определения; "
           "ответственный: аналитик lk-mp |\n")
    docs = _issue_docs(tmp_path, row)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok
    bad = [r for r in report if "НЕПОЛОН" in r]
    assert bad and "ограничение" in bad[0] and "закрытие" in bad[0] and "OQ-NNN" in bad[0]


def test_issue_debt_unknown_from_id_caught(tmp_path):
    # срабатывание: FROM-ID вне реестра — как у долгов по ссылкам
    docs = _issue_docs(tmp_path, _ISSUE_ROW_OK.replace("| FUN-001 |", "| FUN-999 |"))
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok and any("FUN-999: ID отсутствует" in r for r in report)


def test_issue_kind_outside_list_not_a_debt(tmp_path):
    # НЕсрабатывание: вид вне закрытого перечня — строкой долга не считается (как и прежде)
    from app.scripts.CI.link_debts import parse_matrix
    docs = _issue_docs(tmp_path, "| FUN-001 | — | долг пожелание: «сделать красиво» |\n")
    _reg, debts = parse_matrix((docs / "traceability-matrix.md").read_text(encoding="utf-8"))
    assert debts == []


def test_pending_debt_clean(tmp_path):
    # цель не существует, имя находится дословно — долг легален
    docs = setup_docs(tmp_path,
                      "шаг процесса Процесс обработки сообщения о блокировке")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok and "OK" in report[-1]


def test_overdue_debt_caught(tmp_path):
    # цель ПОЯВИЛАСЬ (title содержит имя долга) — долг просрочен
    docs = setup_docs(tmp_path,
                      "шаг процесса Процесс обработки сообщения о блокировке")
    make(docs / "srs/process/prc-001.md",
         "---\nid: PRC-001\ntitle: '[БлокН2Н] Процесс обработки сообщения о блокировке'\n---\n# П\n")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok and any("ПРОСРОЧЕН" in r for r in report)


def test_unfulfillable_debt_caught(tmp_path):
    # имя долга не находится дословно в ожидателе — замена невозможна
    docs = setup_docs(tmp_path, "шаг процесса обработки (пересказ)")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok and any("НЕИСПОЛНИМ" in r for r in report)


def test_debt_name_yo_insensitive(tmp_path):
    # К-02 (12.12): «е»/«ё» в имени не различаются — ядро платформы правит строку долга и
    # упоминание в ожидателе независимо; другое слово по-прежнему НЕИСПОЛНИМ
    docs = setup_docs(tmp_path, "шаг процесса Процесс обработки сообщёния о блокировке")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok, report
    docs = setup_docs(tmp_path / "b", "шаг процесса Процесс обработки извещения о блокировке")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok and any("НЕИСПОЛНИМ" in r for r in report)


def test_registry_variant_columns_parsed(tmp_path):
    # реальные реестры матрицы разноколонны и пишут файл ссылкой:
    # «| ID | Название | Файл-ссылка |», «| ID | page_id | Файл |» —
    # жёсткая 4-колонная форма их не видела (пилот-3: первый именованный
    # долг от FUN-ID дал ложное «ID отсутствует в реестре»)
    docs = tmp_path / "docs"
    make(docs / "traceability-matrix.md", """# Матрица

## Реестр ID (модель данных)

| ID | Название | Файл |
|---|---|---|
| ENT-001 | Поручение | [srs/data-model/ent-001.md](srs/data-model/ent-001.md) |

## Реестр ID (функции)

| ID | page_id | Файл |
|---|---|---|
| FUN-SYS-03 | 2169849256 | [srs/functions/fun-sys-03.md](srs/functions/fun-sys-03.md) |

## Долги

| Источник | — | Долг |
|---|---|---|
| FUN-SYS-03 | — | нет целевого артефакта function «[РРКО_ИПИ] Система: Функция сохранения статуса» — требуется заход create-function |
""")
    make(docs / "srs/data-model/ent-001.md",
         "---\nid: ENT-001\ntitle: 'Поручение'\n---\n# Е\n")
    make(docs / "srs/functions/fun-sys-03.md",
         "---\nid: FUN-SYS-03\ntitle: 'Ф'\n---\nвызов функции "
         "[РРКО_ИПИ] Система: Функция сохранения статуса, далее\n")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok, report
    assert not any("ID отсутствует в реестре" in r for r in report)


def test_registry_id_still_missing_caught(tmp_path):
    # НЕсрабатывание наоборот: долг от ID, которого в реестрах
    # действительно нет, — по-прежнему брак
    docs = tmp_path / "docs"
    make(docs / "traceability-matrix.md", """# Матрица

| ID | Название | Файл |
|---|---|---|
| ENT-001 | Поручение | [srs/data-model/ent-001.md](srs/data-model/ent-001.md) |

| Источник | — | Долг |
|---|---|---|
| FUN-SYS-99 | — | нет целевого артефакта function «Функция призрачная где-то там» — требуется заход create-function |
""")
    make(docs / "srs/data-model/ent-001.md",
         "---\nid: ENT-001\ntitle: 'Поручение'\n---\n# Е\n")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok and any("ID отсутствует в реестре" in r for r in report)


def test_oq_order_violation_caught(tmp_path):
    from app.scripts.CI.link_debts import check_oq_order
    p = tmp_path / "open-questions.md"
    make(p, "## OQ-001. А\n\n## OQ-003. Б\n\n## OQ-002. В\n")
    report, ok = check_oq_order(p)
    assert not ok and "OQ-002" in report[0]


def test_oq_order_ok_and_missing_file(tmp_path):
    from app.scripts.CI.link_debts import check_oq_order
    p = tmp_path / "open-questions.md"
    make(p, "## OQ-001. А\n\n## OQ-002. Б\n")
    report, ok = check_oq_order(p)
    assert ok and "соблюдён" in report[0]
    r2, ok2 = check_oq_order(tmp_path / "нет.md")
    assert ok2 and not r2


def test_config_param_missing_caught(tmp_path):
    from app.scripts.CI.link_debts import check_config_params
    docs = tmp_path / "docs"
    make(docs / "srs/agents/chd-01.md",
         "Значение параметра [Настраиваемые параметры] БлокН2Н.h2h_in_path\n")
    make(docs / "srs/data-model/dictionaries.md",
         "## Настраиваемые параметры\n\n| Ключ | Значение |\n|---|---|\n")
    report, ok = check_config_params(docs)
    assert not ok and "h2h_in_path" in report[0]


def test_config_param_present_ok(tmp_path):
    # тест на НЕсрабатывание: ключ зафиксирован в справочнике
    from app.scripts.CI.link_debts import check_config_params
    docs = tmp_path / "docs"
    make(docs / "srs/agents/chd-01.md",
         "Значение параметра [Настраиваемые параметры] БлокН2Н.h2h_in_path\n")
    make(docs / "srs/data-model/dictionaries.md",
         "## [Настраиваемые параметры] БлокН2Н\n\n| Параметр | Значение | Назначение |\n"
         "|---|---|---|\n| h2h_in_path | /in | Путь входящих файлов |\n")
    report, ok = check_config_params(docs)
    assert ok and not report


def test_config_param_space_before_dot_caught(tmp_path):
    # дефект набора источника: «БлокН2Н .h2h_out_path» (пробел перед
    # точкой) прятал параметр от сторожа
    from app.scripts.CI.link_debts import check_config_params
    docs = tmp_path / "docs"
    make(docs / "srs/process/prc-002.md",
         "путь из [Настраиваемые параметры] БлокН2Н .h2h_out_path. Если отчет\n")
    make(docs / "srs/data-model/dictionaries.md", "| Ключ | |\n")
    report, ok = check_config_params(docs)
    assert not ok and "h2h_out_path" in report[0]


def test_range_expansion_checks_both(tmp_path):
    # диапазон FUN-BNK-01…02: имя ищется в ОБОИХ ожидателях
    docs = tmp_path / "docs"
    make(docs / "traceability-matrix.md", MATRIX)
    make(docs / "srs/functions/fun-bnk-01.md",
         "---\nid: A\ntitle: 'Ф1'\n---\nПроцесс обработки сообщения о блокировке\n")
    make(docs / "srs/functions/fun-bnk-02.md",
         "---\nid: B\ntitle: 'Ф2'\n---\nдругой текст\n")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok and any("fun-bnk-02" in r for r in report)


def test_feedback_order_violation_caught(tmp_path):
    # feedback.md — та же append-only дисциплина, что у OQ (цикл
    # обратной связи команд, модель принята 2026-08-17)
    from app.scripts.CI.link_debts import check_feedback_order
    p = tmp_path / "feedback.md"
    make(p, "## FB-01. А\n\n## FB-03. Б\n\n## FB-02. В\n")
    report, ok = check_feedback_order(p)
    assert not ok and "FB-002 стоит после FB-003" in report[0]


def test_feedback_order_ok_and_missing_file(tmp_path):
    # тест на НЕсрабатывание: порядок соблюдён; файла нет — не брак
    from app.scripts.CI.link_debts import check_feedback_order
    p = tmp_path / "feedback.md"
    make(p, "## FB-01. А\n\n## FB-02. Б\n")
    report, ok = check_feedback_order(p)
    assert ok and "feedback" in report[0] and "соблюдён" in report[0]
    r2, ok2 = check_feedback_order(tmp_path / "нет.md")
    assert ok2 and not r2


MATRIX_CROSS = """# Матрица

## Реестр ID

| ID | Тип | Наименование | Файл |
|---|---|---|---|
| FUN-BNK-01 | function | Функция изменения статуса | srs/functions/fun-bnk-01.md |

## Связи

| От | К | Связь |
|---|---|---|
| FUN-BNK-01 | — | нет целевого артефакта internal-contract «Метод получения данных о блокировках» у владельца file-storage — требуется публикация владельцем |
"""


def test_cross_service_debt_skips_local_overdue(tmp_path):
    # межсервисный долг («у владельца <service-id>»): локальный документ
    # с совпадающим title НЕ делает долг просроченным — цель в чужом репо
    docs = tmp_path / "docs"
    make(docs / "traceability-matrix.md", MATRIX_CROSS)
    make(docs / "srs/functions/fun-bnk-01.md",
         "---\nid: FUN-BNK-01\ntitle: 'Ф1'\n---\n"
         "вызов Метод получения данных о блокировках\n")
    make(docs / "srs/internal-contract/intc-001.md",
         "---\nid: INTC-001\ntitle: '[ФС] Метод получения данных о "
         "блокировках'\n---\n# М\n")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok, report
    assert not any("ПРОСРОЧЕН" in r for r in report)
    assert any("межсервисных долгов 1" in r and "file-storage" in r
               for r in report)


def test_cross_service_debt_unfulfillable_still_caught(tmp_path):
    # исполнимость имени для межсервисного долга проверяется как обычно
    docs = tmp_path / "docs"
    make(docs / "traceability-matrix.md", MATRIX_CROSS)
    make(docs / "srs/functions/fun-bnk-01.md",
         "---\nid: FUN-BNK-01\ntitle: 'Ф1'\n---\nпересказ без имени\n")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok and any("НЕИСПОЛНИМ" in r for r in report)


def test_dotted_sub_id_in_registry_resolved(tmp_path):
    # FRAME-01 (2026-08-31): суб-ID с точкой — легальный ID реестра;
    # долг от SCR-CL-01.0 резолвится в его файл-ожидатель
    docs = tmp_path / "docs"
    make(docs / "traceability-matrix.md",
         "# Матрица\n\n## Реестр ID\n\n"
         "| ID | Тип | Наименование | Файл |\n|---|---|---|---|\n"
         "| SCR-CL-01.0 | screen-form | Главная карточка | "
         "srs/screen-form/scr-cl-01-main.md |\n\n"
         "## Связи\n\n| От | К | Связь |\n|---|---|---|\n"
         "| SCR-CL-01.0 | — | нет целевого артефакта function «Функция "
         "создания заявки» — требуется заход create-function |\n")
    make(docs / "srs/screen-form/scr-cl-01-main.md",
         "---\nid: SCR-CL-01.0\ntitle: 'Гл'\n---\n"
         "Вызов: Функция создания заявки.\n")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok, report

    # НЕсрабатывание послабления: имени нет в ожидателе — брак виден
    make(docs / "srs/screen-form/scr-cl-01-main.md",
         "---\nid: SCR-CL-01.0\ntitle: 'Гл'\n---\nпусто\n")
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok
    assert any("не найдено дословно" in ln for ln in report)


class TestRegisterCountSkipsCodeBlocks:
    """FB-04: заголовок-образец в блоке кода не считается записью реестра."""

    def test_example_heading_in_code_block_not_counted(self, tmp_path):
        from app.scripts.CI import link_debts as ld
        p = tmp_path / "open-questions.md"
        p.write_text("# Открытые вопросы\n\nФормат записи:\n\n```markdown\n"
                     "## OQ-01 — <дата> — <тема>\n```\n", encoding="utf-8")
        rep, ok = ld.check_oq_order(p)
        assert ok and "(0 записей)" in rep[0], rep

    def test_real_entries_still_counted_and_order_checked(self, tmp_path):
        # тест на НЕсрабатывание исключения: настоящие записи вне блоков
        # кода считаются, нарушение порядка по-прежнему брак
        from app.scripts.CI import link_debts as ld
        p = tmp_path / "open-questions.md"
        p.write_text("# Открытые вопросы\n\n```markdown\n## OQ-09 — пример\n```\n\n"
                     "## OQ-01 — 2026-09-11 — тема\n\n## OQ-02 — 2026-09-15 — тема\n",
                     encoding="utf-8")
        rep, ok = ld.check_oq_order(p)
        assert ok and "(2 записей)" in rep[0], rep
        p.write_text("## OQ-02 — тема\n\n## OQ-01 — тема\n", encoding="utf-8")
        rep, ok = ld.check_oq_order(p)
        assert not ok and "порядок реестра нарушен" in rep[0]


class TestCoordinationLogEntryLength:
    """Д-34 (2026-10-09): запись журнала координации длиннее 600 знаков — ⚠;
    вердикт не трогает; файла нет — пусто."""

    def _log(self, tmp_path, entries):
        p = tmp_path / "coordination-log.md"
        p.write_text("# Журнал\n\n---\n\n" + "\n".join(entries) + "\n",
                     encoding="utf-8")
        return p

    def test_short_entries_ok(self, tmp_path):
        from app.scripts.CI import link_debts as ld
        p = self._log(tmp_path, [
            "- 2026-10-09 | прогноз z02 | ожидаю: журнал; риск: натяжка",
            "- 2026-10-09 | приёмка z02 | принято; FB-03 заведён",
            "  - подробность с отступом — часть записи",
        ])
        rep, ok = ld.check_coordination_log(p)
        assert ok and rep == ["coordination-log: записей 2, сверх лимита 600 знаков — 0 ✓"]

    def test_long_entry_warned_with_date_and_topic(self, tmp_path):
        from app.scripts.CI import link_debts as ld
        p = self._log(tmp_path, [
            "- 2026-10-09 | короткая | ок",
            "- 2026-10-09 | техприёмка STS-02 | " + "дословный вывод " * 60,
        ])
        rep, ok = ld.check_coordination_log(p)
        assert ok  # вердикт не трогает
        assert rep[0].startswith("coordination-log: записей 2, сверх лимита 600 знаков — 1")
        assert any(l.startswith("предупреждение: запись журнала «2026-10-09 | техприёмка STS-02» — ")
                   and "(лимит 600)" in l for l in rep), rep

    def test_continuation_lines_count_into_entry(self, tmp_path):
        from app.scripts.CI import link_debts as ld
        p = self._log(tmp_path, ["- 2026-10-09 | заход | старт"]
                      + ["  - пункт " + "x" * 80 for _ in range(10)])
        rep, _ = ld.check_coordination_log(p)
        assert "сверх лимита 600 знаков — 1" in rep[0]

    def test_missing_file_silent(self, tmp_path):
        from app.scripts.CI import link_debts as ld
        assert ld.check_coordination_log(tmp_path / "coordination-log.md") == ([], True)

    def test_wired_into_selfcheck(self, tmp_path):
        from app.scripts.CI import selfcheck
        docs = tmp_path / "docs"; docs.mkdir()
        (docs / "traceability-matrix.md").write_text(
            "# Матрица\n\n| ID | Тип | Наименование | Файл |\n|---|---|---|---|\n",
            encoding="utf-8")
        self._log(tmp_path, ["- 2026-10-09 | длинная | " + "y" * 700])
        report, _ = selfcheck.run(docs, None)
        assert any(l.startswith("i журнал координации:") for l in report)
        assert any("запись журнала «2026-10-09 | длинная»" in l for l in report)


def test_overdue_not_triggered_by_word_in_other_title(tmp_path):
    # FB-02 common-dictionary: долг data-model «Пользователь» — функция с
    # «пользователь» в заголовке целью не является
    docs = setup_docs(tmp_path, "сущность Пользователь")
    mx = docs / "traceability-matrix.md"
    mx.write_text(mx.read_text(encoding="utf-8").replace(
        "PRC «Процесс обработки сообщения о блокировке»",
        "data-model «Пользователь»"), encoding="utf-8")
    make(docs / "srs/function/client/fun-cl-01-hint.md",
         "---\nid: FUN-CL-01\ntitle: '[УЛ] Клиент: Функция получения подсказки, "
         "что пользователь является УЛ'\n---\n# Ф\n")
    report, ok = check(mx, docs)
    assert ok and not any("ПРОСРОЧЕН" in r for r in report), report


def test_overdue_requires_same_type_when_known(tmp_path):
    # карточка с тем же заголовком, но другого типа (по реестру) — не цель;
    # того же типа — просрочка
    docs = setup_docs(tmp_path, "сущность Пользователь")
    mx = docs / "traceability-matrix.md"
    mx.write_text(mx.read_text(encoding="utf-8").replace(
        "PRC «Процесс обработки сообщения о блокировке»",
        "data-model «Пользователь»"), encoding="utf-8")
    make(docs / "srs/screen-form/scr-bnk-01-user.md",
         "---\nid: SCR-BNK-01\ntitle: '[УЛ] Пользователь'\n---\n# Э\n")
    mx = docs / "traceability-matrix.md"
    mx.write_text(mx.read_text(encoding="utf-8")
                  + "| SCR-BNK-01 | screen-form | Пользователь | srs/screen-form/scr-bnk-01-user.md |\n",
                  encoding="utf-8")
    report, ok = check(mx, docs)
    assert ok and not any("ПРОСРОЧЕН" in r for r in report), report
    make(docs / "srs/data-model/ent-009-user.md",
         "---\nid: ENT-009\ntitle: '[УЛ] Пользователь'\n---\n# С\n")
    mx.write_text(mx.read_text(encoding="utf-8")
                  + "| ENT-009 | data-model | Пользователь | srs/data-model/ent-009-user.md |\n",
                  encoding="utf-8")
    report, ok = check(mx, docs)
    assert not ok and any("ПРОСРОЧЕН" in r and "ent-009-user.md" in r for r in report), report



def test_overdue_type_from_frontmatter_when_registry_has_no_type_column(tmp_path):
    # матрица по шаблону канона: реестр «ID | Название | Файл» без «Тип»;
    # карточка того же названия другого типа (type в шапке) — не цель,
    # того же типа — просрочка (FB-23 КК: dictionary vs process «Статусы»)
    docs = setup_docs(tmp_path, "сущность Пользователь")
    mx = docs / "traceability-matrix.md"
    text = mx.read_text(encoding="utf-8").replace(
        "PRC «Процесс обработки сообщения о блокировке»",
        "data-model «Пользователь»")
    out = []
    for ln in text.split("\n"):
        cells = [c.strip() for c in ln.strip().strip("|").split("|")] if ln.startswith("|") else None
        if cells and len(cells) == 4 and cells[1] in ("Тип", "---") or (
                cells and len(cells) == 4 and re.fullmatch(r"[a-z][a-z-]*", cells[1] or "")):
            if cells[1] == "---":
                ln = "|---|---|---|"
            else:
                ln = "| " + " | ".join([cells[0], cells[2], cells[3]]) + " |"
        out.append(ln)
    text = "\n".join(out)
    make(docs / "srs/screen-form/scr-bnk-01-user.md",
         "---\nid: SCR-BNK-01\ntitle: '[УЛ] Пользователь'\ntype: screen-form\n---\n# Э\n")
    mx.write_text(text + "| SCR-BNK-01 | Пользователь | srs/screen-form/scr-bnk-01-user.md |\n",
                  encoding="utf-8")
    report, ok = check(mx, docs)
    assert not any("ПРОСРОЧЕН" in r for r in report), report
    make(docs / "srs/data-model/ent-009-user.md",
         "---\nid: ENT-009\ntitle: '[УЛ] Пользователь'\ntype: data-model\n---\n# С\n")
    mx.write_text(mx.read_text(encoding="utf-8")
                  + "| ENT-009 | Пользователь | srs/data-model/ent-009-user.md |\n",
                  encoding="utf-8")
    report, ok = check(mx, docs)
    assert any("ПРОСРОЧЕН" in r and "ent-009-user.md" in r for r in report), report


NFR_PAGE = """---
id: nfr-prf
type: nfr
nfr_type: Производительность
ingress: reverse
confluence_page_ids: 123
---
# Производительность

| ID | Показатель | Норма | Не задано |
|---|---|---|---|
| nfr-prf-001 | Время отклика | ≤ 2 с | окно измерения |
"""


def _nfr_docs(tmp_path, gap_text):
    docs = setup_docs(tmp_path, "функция")
    make(tmp_path / "nfr/nfr-prf.md", NFR_PAGE)
    mx = docs / "traceability-matrix.md"
    # строка долга фикстуры целиком → запись реестра страницы типа + пробел
    mx.write_text(re.sub(
        r"(?m)^\| FUN-BNK-01…02 \|.*$",
        "| nfr-prf | nfr | Производительность | ../nfr/nfr-prf.md |\n"
        f"| nfr-prf | — | «{gap_text}» |",
        mx.read_text(encoding="utf-8")), encoding="utf-8")
    return docs, mx


def test_nfr_gap_is_not_overdue(tmp_path):
    # пробел НФТ: страница типа существует, но это не «цель существует»
    docs, mx = _nfr_docs(tmp_path, "окно измерения")
    report, ok = check(mx, docs)
    assert ok, report
    assert not any("ПРОСРОЧЕН" in r for r in report), report
    assert any("пробелов НФТ 1" in r for r in report), report


def test_nfr_gap_quote_must_be_on_page(tmp_path):
    # цитата пробела не на странице — долг неисполним
    docs, mx = _nfr_docs(tmp_path, "доля запросов")
    report, ok = check(mx, docs)
    assert not ok and any("НЕИСПОЛНИМ" in r and "доля запросов" in r
                          for r in report), report


def test_nfr_lowercase_ids_in_registry(tmp_path):
    # строчные nfr-ID реестра читаются как записи реестра
    registry, debts = parse_matrix(
        "| nfr | nfr | Реестр НФТ | ../nfr/README.md |\n"
        "| nfr-prf | nfr | Производительность | ../nfr/nfr-prf.md |\n"
        "| nfr-prf-001 | nfr | Время отклика | ../nfr/nfr-prf.md |\n"
        "| nfr-xx | nfr | мусор | ../nfr/x.md |\n")
    assert set(registry) == {"nfr", "nfr-prf", "nfr-prf-001"}, registry


def _debts_matrix(rows: str) -> str:
    return ("# Матрица\n\n## Реестр ID\n\n| ID | Тип | Наименование | Файл |\n|---|---|---|---|\n"
            "| FUN-BNK-01 | function | Ф | srs/functions/fun-bnk-01.md |\n\n"
            "## Покрытие: процессы → артефакты\n\n| Процесс | — | Артефакты |\n|---|---|---|\n"
            "| PRC-001 | — | FUN-BNK-01 |\n\n"
            "## 6. Долги по ссылкам\n\n| От | — | Долг |\n|---|---|---|\n" + rows)


def test_unrecognized_debt_row_is_warning_not_silent(tmp_path):
    # ЗК-29 ОНБ-В: строка раздела долгов иного формата раньше молча пропускалась;
    # строка «—» в разделе покрытия — не долг и не предупреждение
    docs = tmp_path / "docs"
    make(docs / "srs/functions/fun-bnk-01.md",
         "---\nid: FUN-BNK-01\ntitle: 'Ф'\n---\nиспользует «Процесс выпуска»\n")
    mx = docs / "traceability-matrix.md"
    make(mx, _debts_matrix(
        "| FUN-BNK-01 | — | нет целевого артефакта process «Процесс выпуска» — требуется заход |\n"
        "| FUN-BNK-01 | — | нужно уточнить формат у владельца (свободный текст) |\n"))
    reg, debts, unrec = parse_matrix_full(mx.read_text(encoding="utf-8"))
    assert len(debts) == 1 and unrec == [
        "| FUN-BNK-01 | — | нужно уточнить формат у владельца (свободный текст) |"]
    # закрытый долг (во второй колонке — ID появившейся цели) — не долг и не
    # нераспознанная строка (форма lk-mp и ОНБ-В)
    closed = _debts_matrix("| FUN-BNK-01 | PRC-001 | Процесс выпуска |\n"
                           "| FUN-BNK-01, ENT-001 | EXT-002 | — |\n")
    _r, d2, u2 = parse_matrix_full(closed)
    assert d2 == [] and u2 == []
    report, ok = check(mx, docs)
    assert ok, report  # предупреждение, вердикт самопроверки не меняет
    assert any(r.startswith("⚠ строка раздела «Долги по ссылкам» не распознана") for r in report)
    assert any("нераспознанных строк раздела долгов 1" in r for r in report)


def test_param_debt_recognized_and_overdue_by_dictionaries(tmp_path):
    docs = tmp_path / "docs"
    make(docs / "srs/functions/fun-bnk-01.md",
         "---\nid: FUN-BNK-01\ntitle: 'Ф'\n---\nсрок хранения = onb.ttl_hours\n")
    mx = docs / "traceability-matrix.md"
    make(mx, _debts_matrix(
        "| FUN-BNK-01 | — | параметр onb.ttl_hours не зафиксирован — требуется дозаход create-data-model |\n"))
    _reg, debts, unrec = parse_matrix_full(mx.read_text(encoding="utf-8"))
    assert unrec == [] and debts[0][1] == "параметр" and debts[0][2] == "onb.ttl_hours"
    report, ok = check(mx, docs)
    assert ok and any("долгов параметров 1" in r for r in report), report
    make(docs / "srs/data-model/dictionaries.md", "# Справочники\n\n| onb.ttl_hours | 24 |\n")
    report, ok = check(mx, docs)
    assert not ok and any("ПРОСРОЧЕН долг: параметр «onb.ttl_hours»" in r for r in report), report


def test_owner_code_checked_against_catalog(tmp_path):
    # ЗК-11 ОНБ-В: каталог переименовал код — долг адресуется в никуда
    docs = tmp_path / "docs"
    make(docs / "srs/functions/fun-bnk-01.md",
         "---\nid: FUN-BNK-01\ntitle: 'Ф'\n---\nвызывает «Метод ссылки»\n")
    mx = docs / "traceability-matrix.md"
    make(mx, _debts_matrix(
        "| FUN-BNK-01 | — | нет целевого артефакта internal-contract «Метод ссылки» у владельца shortLinkDirectory — требуется публикация |\n"))
    report, ok = check(mx, docs)
    assert ok and not any("⚠ владелец" in r for r in report)  # без каталога — не сверяется
    report, ok = check(mx, docs, catalog_codes={"short-link", "ONB"})
    assert ok and any(r.startswith("⚠ владелец «shortLinkDirectory» ×1") for r in report), report
    report, ok = check(mx, docs, catalog_codes={"shortLinkDirectory"})
    assert ok and not any("⚠ владелец" in r for r in report)


def test_debts_section_recognized_under_nonstandard_name(tmp_path):
    # КК 16.10: раздел «Долги ссылок» прибор не видел — ложная чистота
    docs = tmp_path / "docs"
    make(docs / "srs/functions/fun-bnk-01.md",
         "---\nid: FUN-BNK-01\ntitle: 'Ф'\n---\nиспользует «Процесс выпуска»\n")
    mx = docs / "traceability-matrix.md"
    make(mx, _debts_matrix("| FUN-BNK-01 | — | нужно уточнить формат (свободный текст) |\n")
         .replace("## 6. Долги по ссылкам", "## Долги ссылок"))
    from app.scripts.CI.link_debts import debts_heading
    assert debts_heading(mx.read_text(encoding="utf-8")) == "Долги ссылок"
    _r, debts, unrec = parse_matrix_full(mx.read_text(encoding="utf-8"))
    assert len(unrec) == 1
    report, ok = check(mx, docs)
    assert ok and any(r.startswith("⚠ раздел долгов назван «Долги ссылок»") for r in report), report


def test_closed_debt_with_markdown_link_and_base_contract(tmp_path):
    docs = tmp_path / "docs"
    make(docs / "srs/functions/fun-bnk-01.md",
         "---\nid: FUN-BNK-01\ntitle: 'Ф'\n---\nвызывает «Метод СВФЕ»\n")
    mx = docs / "traceability-matrix.md"
    make(mx, _debts_matrix(
        "| FUN-BNK-01 | [ENT-024](srs/data-model/ent-024.md) | содержимое перенесено, долг закрыт |\n"
        "| FUN-BNK-01 | [PRN-11 Печатная форма](srs/print-form/prn-11.md) | закрыт |\n"
        "| FUN-BNK-01 | — | [SCR-BNK-03](srs/screen-form/scr-bnk-03.md) |\n"
        "| FUN-BNK-01 | FUN-SYS-07, FUN-SYS-08 | [FUN-SYS-07](srs/f7.md), [FUN-SYS-08](srs/f8.md) |\n"
        "| CALL-EXT-001..006 | EXTINT-F1-008..013 | базовые контракты перенесены в [внешний репо](https://x/f1/) |\n"
        "| FUN-BNK-01 | — | нет базового контракта «Метод СВФЕ» у владельца svfe — требуется контур base |\n"))
    _r, debts, unrec = parse_matrix_full(mx.read_text(encoding="utf-8"))
    assert unrec == [] and len(debts) == 1
    assert debts[0][1] == "base-contract" and debts[0][3] == "svfe"
    report, ok = check(mx, docs, catalog_codes={"ONB"})
    assert ok and not any("⚠ владелец" in r for r in report), report



# ---------------------------------------------------------------- FB-29 КК: вид «вне плана»

_OUT_ROW = ("| FUN-001 | — | долг вне плана: «[КК_Виджет_ПИН] ЭФ Клиента» — причина: подсервис "
            "bc-widget вне плана миграции (OQ-157); ответственный: владелец комплекта; ограничение: "
            "переход на ЭФ виджета не детализируется; закрытие: включение подсервиса в план |\n")
_PLAN = "# План\n\n| [КК_БК] | подсервис bc-status | `srs/bc-status/` |\n| общая часть | core bc-component | |\n"


def test_out_of_plan_debt_complete_clean(tmp_path):
    # полная строка: не ✗, не просрочка, не НЕИСПОЛНИМ (имени в ожидателе нет — не применяется);
    # bc-widget в плане нет — ⚠ ограничителя нет
    docs = _issue_docs(tmp_path, _OUT_ROW)
    make(tmp_path / "migration-plan.md", _PLAN)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok, "\n".join(report)
    assert not any("НЕИСПОЛНИМ" in r or "ПРОСРОЧЕН" in r or "✗" in r or r.startswith("⚠") for r in report), report
    assert any("долгов без отсутствующей цели 1" in r and "из них «вне плана» 1" in r for r in report)


def test_out_of_plan_debt_without_oq_incomplete(tmp_path):
    docs = _issue_docs(tmp_path, _OUT_ROW.replace(" (OQ-157)", ""))
    make(tmp_path / "migration-plan.md", _PLAN)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok
    bad = [r for r in report if "НЕПОЛОН" in r]
    assert bad and "источник OQ-NNN" in bad[0], report


def test_out_of_plan_debt_source_field_accepted(tmp_path):
    row = _OUT_ROW.replace(" (OQ-157)", "").replace("в план |", "в план; источник: OQ-157 |")
    docs = _issue_docs(tmp_path, row)
    make(tmp_path / "migration-plan.md", _PLAN)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok, "\n".join(report)


def test_out_of_plan_subservice_in_plan_warns(tmp_path):
    # ограничитель: видом нельзя спрятать исполнимый долг — подсервис есть в плане
    docs = _issue_docs(tmp_path, _OUT_ROW.replace("bc-widget", "bc-status"))
    make(tmp_path / "migration-plan.md", _PLAN)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok  # только ⚠, вердикт не меняет
    assert ("⚠ долг «вне плана» от FUN-001: подсервис «bc-status» есть в плане миграции — вид не "
            "подходит, долг по ссылке формой 1") in report, report


def test_out_of_plan_without_plan_warns(tmp_path):
    docs = _issue_docs(tmp_path, _OUT_ROW)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok
    assert any(r.startswith("⚠ долг «вне плана» от FUN-001: план миграции") and "проверить приёмкой" in r
               for r in report), report


def test_out_of_plan_cause_without_slug_warns(tmp_path):
    docs = _issue_docs(tmp_path, _OUT_ROW.replace("подсервис bc-widget вне плана миграции", "вне плана миграции"))
    make(tmp_path / "migration-plan.md", _PLAN)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok
    assert "⚠ долг «вне плана» от FUN-001: причина не называет подсервис — проверить приёмкой" in report


def test_other_issue_kinds_unchanged_by_plan_guard(tmp_path):
    # прежние виды: ни ⚠ ограничителя, ни приписки «из них «вне плана»»
    docs = _issue_docs(tmp_path, _ISSUE_ROW_OK)
    make(tmp_path / "migration-plan.md", _PLAN)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok and not any("вне плана»" in r for r in report), report


def _registry_link_docs(tmp_path, file_cell, make_card=True):
    docs = tmp_path / "docs"
    make(docs / "traceability-matrix.md",
         "# Матрица\n\n## 1. Реестр ID\n\n| ID | Название | Файл | Базовый контракт |\n"
         "|---|---|---|---|\n"
         "| CALL-EXT-014 | Сведения о состоянии контракта | " + file_cell + " | — |\n\n"
         "## Долги по ссылкам\n\n| Артефакт | Цель | Причина |\n|---|---|---|\n"
         "| CALL-EXT-014 | — | нет целевого артефакта function «Функция расчёта срока» — "
         "требуется заход create-function |\n")
    if make_card:
        make(docs / "srs/contract-call/external/call-ext-014.md",
             "---\nid: CALL-EXT-014\ntitle: 'В'\n---\n# В\n\nвызывается из Функция расчёта срока\n")
    return docs


def test_registry_link_text_is_bare_file_name_target_wins(tmp_path):
    # текст ссылки — одно имя файла, адрес — путь от корня комплекта: файл реестра берётся
    # по адресу (прогон /change 2026-12-07: ложное «файл реестра не найден» вынудило агента
    # снять ссылку в строке реестра)
    docs = _registry_link_docs(
        tmp_path, "[call-ext-014.md](srs/contract-call/external/call-ext-014.md)")
    reg, _debts, _unrec = parse_matrix_full(
        (docs / "traceability-matrix.md").read_text(encoding="utf-8"))
    assert reg["CALL-EXT-014"][1] == "srs/contract-call/external/call-ext-014.md"
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert ok, report
    assert not any("файл реестра не найден" in r for r in report)


def test_registry_link_forms_and_external_link_not_a_file(tmp_path):
    from app.scripts.CI.link_debts import _registry_file
    # якорь адреса отбрасывается; голый путь и ссылка с путём в тексте — как прежде
    assert _registry_file("[cards-gk.md](srs/control/cards-gk.md#ctl-076)") == "srs/control/cards-gk.md"
    assert _registry_file("srs/function/fun-001.md") == "srs/function/fun-001.md"
    assert _registry_file("`srs/function/fun-001.md`") == "srs/function/fun-001.md"
    assert _registry_file("[srs/data-model/ent-001.md](srs/data-model/ent-001.md)") == "srs/data-model/ent-001.md"
    assert _registry_file("Поручение") is None
    assert _registry_file("[fun-001.md](./srs/function/fun-001.md)") == "srs/function/fun-001.md"
    # адрес выходит из корня — путём от корня быть не может: прежний разбор текста ячейки
    assert _registry_file("[srs/function/fun-001.md](../srs/function/fun-001.md)") == "srs/function/fun-001.md"
    # колонка базового контракта стоит правее файла: внешний адрес файлом не становится
    row = ("| CALL-EXT-011 | Полномочия | [call-ext-011.md](srs/contract-call/external/call-ext-011.md) "
           "| [EXTINT-ESK-003](https://gitlab.example/docs/-/blob/HEAD/esk/extint-esk-003.md) |")
    reg, _d, _u = parse_matrix_full("## Реестр\n\n| ID | Название | Файл | Контракт |\n|---|---|---|---|\n" + row + "\n")
    assert reg["CALL-EXT-011"][1] == "srs/contract-call/external/call-ext-011.md"
    cell = "[EXTINT-ESK-003](https://gitlab.example/docs/esk/extint-esk-003.md), [call.md](srs/call.md)"
    assert _registry_file(cell) == "srs/call.md"


def test_registry_link_to_missing_file_still_caught(tmp_path):
    # НЕсрабатывание наоборот: адрес ссылки ведёт в никуда — брак остаётся
    docs = _registry_link_docs(
        tmp_path, "[call-ext-014.md](srs/contract-call/external/call-ext-014.md)", make_card=False)
    report, ok = check(docs / "traceability-matrix.md", docs)
    assert not ok
    assert any("файл реестра не найден (srs/contract-call/external/call-ext-014.md)" in r for r in report)
