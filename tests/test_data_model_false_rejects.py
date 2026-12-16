# tests/test_data_model_false_rejects.py
"""Сторожи модели данных: карточка по шаблону и нотации §7 не получает ложного ✗, настоящая ошибка
✗ даёт (постановка 2026-12-16). Данные придуманы: сервис склада, сущности «Накладная», «Паллета»,
«Кладовщик». На каждый пункт — тест «ложного ✗ нет» и тест «ошибка поймана»."""
from pathlib import Path

import pytest

from app.scripts.CI.kitcheck.checks.card_deviation import (
    DEVIATION_PREFIX, blank_corrections, find_corrections)
from app.scripts.CI.kitcheck.checks.card_model import Targets, check_attribute_rows
from app.scripts.CI.kitcheck.checks.card_run import run_check
from app.scripts.CI.kitcheck.checks.card_source import split_pair
from app.scripts.CI.kitcheck.columns import is_number_column, is_pair_column, is_row_number
from app.scripts.CI.kitcheck.html import (
    _norm_cell, _plain, _strip_markdown_links, expand_grid, find_top_tables)

BAD = "✗ НИЖЕ ПОРОГА"
PAGE, PALLET_PAGE, WORKER_PAGE, OTHER_PAGE = "700001", "700002", "700003", "700099"


def _src(page: str, title: str, body: str) -> str:
    return f"---\ntitle: '{title}'\nconfluence_page_id: '{page}'\n---\n\n{body}\n"


def _html(header, *rows) -> str:
    def tr(cells, tag):
        return "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>\n"
    return "<table>\n" + tr(header, "th") + "".join(tr(r, "td") for r in rows) + "</table>\n"


HDR = ("№", "Наименование поля", "Тип поля", "Описание поля", "Обязательность / Уникальность")
PALLET_LINK = '<a href="[Склад]-Паллета.md">[Склад] Паллета</a>'
WORKER_LINK = '<a href="https://wiki.local/pages/viewpage.action?pageId=700003">Кладовщик</a>'

ROWS = [
    ("1", "Идентификатор записи", "UUID", "Уникальный идентификатор накладной", "Да / Да"),
    ("2", "Есть опись", "Логический", "Признак описи груза", "Нет/ Нет"),
    ("3", "Номер описи", "Строка", f"Соответствует {PALLET_LINK}.<Номер листа>, если <Есть опись> = true",
     "Нет / Нет"),
    ("4", "Вес описи", "Число", f"Соответствует {PALLET_LINK}.<Вес брутто>, если <Есть опись> = true",
     "Да / Нет"),
    ("5", "Принял", "UUID", f"Ссылка на {WORKER_LINK}.<Табельный номер>", "Да / Нет"),
]
CARD_ROWS = {
    "Идентификатор записи": "| Идентификатор записи | `id` | UUID | Да | Да | Уникальный идентификатор накладной |",
    "Есть опись": "| Есть опись | | Логический | Нет | Нет | Признак описи груза |",
    "Номер описи": ("| Номер описи | | Строка | Нет | Нет | Соответствует [ENT-002 Паллета](ent-002-pallet.md)."
                    "«Номер листа», если ENT-001.«Есть опись» == true |"),
    "Вес описи": ("| Вес описи | | Число | Да | Нет | Соответствует [ENT-002 Паллета](ent-002-pallet.md)."
                  "«Вес брутто», если ENT-001.«Есть опись» == true |"),
    "Принял": "| Принял | | UUID | Да | Нет | Ссылка на [ENT-003 Кладовщик](ent-003-worker.md).«Табельный номер» |",
}
ATTR_HEAD = "| Атрибут | Физ. имя | Тип | Обяз. | Уникальность | Описание |\n|---|---|---|---|---|---|\n"


def _card(cid: str, page, title: str, body: str, ctype: str = "data-model") -> str:
    pages = ", ".join(f"'{p}'" for p in ([page] if isinstance(page, str) else page))
    return (f"---\nid: {cid}\ntitle: '{title}'\ntype: {ctype}\nservice: sklad\n"
            f"confluence_page_ids: [{pages}]\n---\n\n# {cid}. {title}\n\n{body}\n")


def _kit(tmp_path: Path, source: str, body: str, pages=PAGE, extra_src=None, name="ent-001-invoice.md",
         title="[Склад] Накладная"):
    """Комплект из трёх сущностей и выгрузка; возвращает вызов run_check по первой карточке."""
    dm = tmp_path / "docs" / "srs" / "data-model"
    dm.mkdir(parents=True)
    conf = tmp_path / "sources" / "confluence"
    conf.mkdir(parents=True)
    (dm / name).write_text(_card("ENT-001", pages, title, body), encoding="utf-8")
    (dm / "ent-002-pallet.md").write_text(_card(
        "ENT-002", PALLET_PAGE, "[Склад] Паллета", ATTR_HEAD
        + "| Номер листа | | Строка | Да | Нет | Номер |\n| Вес брутто | | Число | Да | Нет | Вес |\n"),
        encoding="utf-8")
    (dm / "ent-003-worker.md").write_text(_card(
        "ENT-003", WORKER_PAGE, "Кладовщик", ATTR_HEAD
        + "| Табельный номер | | Строка | Да | Да | Номер |\n| Номер листа | | Строка | Да | Нет | Номер |\n"),
        encoding="utf-8")
    (conf / "[Склад]-Накладная.md").write_text(_src(PAGE, title, source), encoding="utf-8")
    (conf / "[Склад]-Паллета.md").write_text(_src(PALLET_PAGE, "[Склад] Паллета", "Текст."), encoding="utf-8")
    (conf / "[Склад]-Посторонняя.md").write_text(_src(OTHER_PAGE, "Посторонняя", "Текст."), encoding="utf-8")
    extras = []
    for n, (page, text) in enumerate((extra_src or {}).items()):
        p = conf / f"extra-{n}.md"
        p.write_text(_src(page, f"Доп {n}", text), encoding="utf-8")
        extras.append(p)
    rep, ok = run_check([dm / name], conf / "[Склад]-Накладная.md", docs_root=tmp_path / "docs",
                        amnesty_sources=extras, kit_summary=True, soft_markers=True)
    return "\n".join(rep), ok


def _body(**replace) -> str:
    return ATTR_HEAD + "\n".join({**CARD_ROWS, **replace}.values()) + "\n"


# ───────────────────────── колонка «№», составная колонка

@pytest.mark.parametrize("title", ["№", "№ п/п", "**№ п/п**", "п/п", "№п/п"])
def test_number_column_titles(title):
    assert is_number_column(title)


@pytest.mark.parametrize("title", ["№ на макете", "№ шага", "Номер заявки", "Порядковый номер"])
def test_other_number_like_titles_are_data(title):
    assert not is_number_column(title)


def test_row_number_is_not_a_code():
    assert is_row_number("3") and is_row_number("**1.2**") and is_row_number("")
    assert not is_row_number("К-5")


def test_template_card_passes_html_and_md_tables(tmp_path):
    md = ("| № | Наименование поля | Тип поля | Обязательность / Уникальность |\n| --- | --- | --- | --- |\n"
          "| 1 | Идентификатор записи | UUID | Да / Да |\n| 2 | Есть опись | Логический | Нет/ Нет |\n")
    rep, ok = _kit(tmp_path, _html(HDR, *ROWS) + "\n" + md, _body())
    assert ok, rep
    assert "i обязательность и уникальность атрибутов: сверено 7, расхождений нет" in rep


def test_code_in_number_column_is_still_required(tmp_path):
    md = ("| № | Наименование поля | Тип поля |\n| --- | --- | --- |\n"
          "| Ж-71 | Идентификатор записи | UUID |\n| 2 | Есть опись | Логический |\n")
    rep, ok = _kit(tmp_path, md, _body())
    assert not ok and "пример потери: 'Ж-71'" in rep


@pytest.mark.parametrize("source", ["html", "md"])
def test_changed_obligation_is_rejected_with_name_and_values(tmp_path, source):
    md = ("| № | Наименование поля | Обязательность / Уникальность |\n| --- | --- | --- |\n"
          "| 1 | Идентификатор записи | Да / Да |\n| 2 | Вес описи | Да / Нет |\n")
    body = _body(**{"Вес описи": CARD_ROWS["Вес описи"].replace("| Да | Нет |", "| Нет | Нет |")})
    rep, ok = _kit(tmp_path, _html(HDR, *ROWS) if source == "html" else md, body)
    assert not ok
    assert "«Вес описи»: обязательность в источнике «да», в карточке «нет»" in rep


def test_pair_order_follows_the_title():
    assert split_pair("Обязательность / Уникальность", "Да / Нет") == ("да", "нет")
    assert split_pair("Уникальность/Обязательность", "Да/Нет") == ("нет", "да")
    assert split_pair("Обязательность / Уникальность", "НетДа") is None
    assert not is_pair_column("Обязательность") and not is_pair_column("Уникальность")


def test_attribute_absent_in_card_is_info_not_reject():
    res = check_attribute_rows(_html(HDR, ("1", "Лишний реквизит", "Строка", "", "Да / Нет")),
                               [("ENT-001", _body())], Targets(), [])
    assert res.ok
    assert any(ln.startswith("i ") and "Лишний реквизит" in ln for ln in res.report)


def test_composite_key_explanation():
    src = _html(HDR, ("1", "Есть опись", "Логический", "", "Нет / Да<br>(опись + номер)"))
    key = "Составной уникальный ключ: опись + номер.\n\n"
    ok_card = key + _body(**{"Есть опись": "| Есть опись | | Логический | Нет | — | |"})
    assert check_attribute_rows(src, [("ENT-001", ok_card)], Targets(), []).ok
    lost = check_attribute_rows(src, [("ENT-001", ok_card.replace(key, ""))], Targets(), [])
    assert not lost.ok and any("пояснение" in ln for ln in lost.report)


# ───────────────────────── нотация §7 и §2, сущность реквизита

def test_other_attribute_in_condition_is_rejected(tmp_path):
    body = _body(**{"Номер описи": CARD_ROWS["Номер описи"].replace("«Есть опись»", "«Вес описи»")})
    rep, ok = _kit(tmp_path, _html(HDR, *ROWS), body)
    assert not ok
    assert "реквизита «Есть опись» в строке карточки нет, вместо него «Вес описи»" in rep


def test_wrong_entity_is_rejected_though_neighbour_row_is_right(tmp_path):
    rows = ROWS[:3] + [("4", "Копия номера описи", "Строка", ROWS[2][3], "Нет / Нет")]
    good = CARD_ROWS["Номер описи"]
    right = good.replace("| Номер описи |", "| Копия номера описи |")
    wrong = good.replace("[ENT-002 Паллета](ent-002-pallet.md)", "[ENT-003 Кладовщик](ent-003-worker.md)")
    head = ATTR_HEAD + CARD_ROWS["Идентификатор записи"] + "\n" + CARD_ROWS["Есть опись"] + "\n"
    rep, ok = _kit(tmp_path, _html(HDR, *rows), head + wrong + "\n" + right + "\n")
    assert "полнота ячеек источника: фрагментов" in rep      # по каталогу фраза нашлась
    assert not ok
    assert "строка «Номер описи»: реквизит «Номер листа» приписан ENT-003, в источнике — ENT-002" in rep


def test_attribute_without_entity_given_to_another_entity_is_rejected():
    src = _html(HDR, ("1", "Номер описи", "Строка", "Если <Есть опись> = true", "Нет / Нет"))
    row = "| Номер описи | | Строка | Нет | Нет | Если {}.«Есть опись» == true |\n"
    own = CARD_ROWS["Есть опись"] + "\n"
    cat = [("ENT-002", ATTR_HEAD + own)]
    good, bad = ATTR_HEAD + own + row.format("ENT-001"), ATTR_HEAD + own + row.format("ENT-002")
    assert check_attribute_rows(src, [("ENT-001", good)], Targets(), cat + [("ENT-001", good)]).ok
    assert not check_attribute_rows(src, [("ENT-001", bad)], Targets(), cat + [("ENT-001", bad)]).ok


SHORT = '<a href="{}">Паллета</a>.<Номер листа> = 5'


def test_short_link_text_equals_card_of_the_same_page(tmp_path):
    rows = [("1", "Номер описи", "Строка", "Для " + SHORT.format("[Склад]-Паллета.md").replace(
        ">Паллета<", ">Груз<"), "Нет / Нет")]
    card = ("| Номер описи | | Строка | Нет | Нет | Для [ENT-002 Паллета](ent-002-pallet.md)."
            "«Номер листа» == 5 |\n")
    rep, ok = _kit(tmp_path, _html(HDR, *rows), ATTR_HEAD + card)
    assert ok, rep


def test_short_link_to_a_page_the_card_does_not_have_is_rejected(tmp_path):
    rows = [("1", "Номер описи", "Строка", "Для " + SHORT.format("[Склад]-Посторонняя.md").replace(
        ">Паллета<", ">Груз<"), "Нет / Нет")]
    card = ("| Номер описи | | Строка | Нет | Нет | Для [ENT-002 Паллета](ent-002-pallet.md)."
            "«Номер листа» == 5 |\n")
    rep, ok = _kit(tmp_path, _html(HDR, *rows), ATTR_HEAD + card)
    assert not ok and "полнота ячеек источника: потеряно 1" in rep


# ───────────────────────── паспорт таблицей и его полнота

PASSPORT = ("<table>\n<tr>\n<th>Запись создаётся</th>\n<td><p>Создание записей происходит:</p><ul>"
            "<li>При исполнении процесса <a href=\"p1.md\">[Склад] Принять груз от перевозчика</a></li>"
            f"<li>На шаге №7 процесса {PALLET_LINK} при переупаковке груза на складе</li>"
            "<li>При ручном вводе накладной оператором смены</li></ul></td>\n</tr>\n</table>\n")
PASSPORT_CARD = ("| Параметр | Значение |\n| --- | --- |\n"
                 "| **Запись создаётся** | Создание записей происходит:<br>При исполнении процесса "
                 "«[Склад] Принять груз от перевозчика»;<br>На шаге №7 процесса "
                 "[ENT-002 Паллета](ent-002-pallet.md) при переупаковке груза на складе<br>"
                 "При ручном вводе накладной оператором смены |\n")


def test_passport_row_is_legal_for_data_model(tmp_path):
    rep, ok = _kit(tmp_path, PASSPORT, PASSPORT_CARD)
    assert ok, rep
    assert "i паспорт модели данных" in rep and "все абзацы и пункты на месте" in rep


def test_lost_passport_paragraph_is_rejected_by_text(tmp_path):
    rep, ok = _kit(tmp_path, PASSPORT, PASSPORT_CARD.replace(
        "<br>При ручном вводе накладной оператором смены", ""))
    assert not ok
    assert "не найдено: 'При ручном вводе накладной оператором смены'" in rep


def test_passport_cell_in_wide_table_is_still_rejected(tmp_path):
    wide = PASSPORT_CARD.replace("| Параметр | Значение |\n| --- | --- |", "| Параметр | Значение | Прочее |\n"
                                 "| --- | --- | --- |").replace("смены |", "смены | — |")
    rep, ok = _kit(tmp_path, PASSPORT, wide)
    assert not ok and "расплющена строкой md-таблицы" in rep


def test_cell_unfolded_outside_tables_and_mentioned_in_a_row(tmp_path):
    name = "[Склад] Исполнение конкретного правила приёмки и отгрузки груза со склада перевозчика по накладной"
    src = (f"<table>\n<tr>\n<th>Запись изменяется</th>\n<td><ul><li><a href=\"p.md\">{name}</a> "
           "(п. Обновить связь накладной с паллетой)</li></ul></td>\n</tr>\n</table>\n")
    text = f"{name} (п. Обновить связь накладной с паллетой)"
    table = ATTR_HEAD + f"| Источник | | Строка | Нет | Нет | Заполняется в процессе {name} |\n"
    rep, ok = _kit(tmp_path / "a", src, f"## Запись изменяется\n\n- {text}\n\n{table}")
    assert ok, rep
    rep, ok = _kit(tmp_path / "b", src, f"## Запись изменяется\n\n- {name}\n\n{table}")
    assert not ok
    assert "разложена по разделам карточки не целиком" in rep
    assert "п. Обновить связь накладной с паллетой" in rep.split("не найдено: ", 1)[1].splitlines()[0]


MD_LINK_ROWS = ("| № | Наименование поля | Описание поля | Обязательность / Уникальность |\n"
                "| --- | --- | --- | --- |\n"
                "| 1 | Основание | Ссылка на [\\[Склад\\] Паллета]([Склад]-Паллета.md) | Нет / Нет |\n"
                "| 2 | Есть опись | Признак описи груза | Нет/ Нет |\n")


@pytest.mark.parametrize("link,good", [("[ENT-002 Паллета](ent-002-pallet.md)", True),
                                       ("[ENT-003 Кладовщик](ent-003-worker.md)", False)])
def test_service_tag_in_md_table_link(tmp_path, link, good):
    card = ATTR_HEAD + f"| Основание | | UUID | Нет | Нет | Ссылка на {link} |\n" + CARD_ROWS["Есть опись"] + "\n"
    rep, ok = _kit(tmp_path, MD_LINK_ROWS, card)
    assert ok is good, rep
    if not good:
        assert "пример потери: 'Ссылка на" in rep


# ───────────────────────── разбор текста

def test_footnote_asterisk_is_not_markup():
    assert _plain("db.table (*) | x (*)") == "db.table (*) | x (*)"
    assert _plain("это *курсив* и (*)") == "это курсив и (*)"


def test_link_target_with_unclosed_bracket_is_removed_whole():
    v = '[ЭФ "Приём"(ввод)](../Экраны/Приём-груза-(ввод)/ЭФ-Приём-груза(редактирован.md) и дальше (да)'
    assert _strip_markdown_links(v) == 'ЭФ "Приём"(ввод) и дальше (да)'
    assert _strip_markdown_links("[Формат](a/Формат-(2).md#раздел) конец") == "Формат конец"
    assert _norm_cell("[Файл](a/(2).xsd) (x)") == "файл (x)"


def test_header_rowspan_does_not_cover_body_rows():
    t = ('<table><thead><tr><th rowspan="2">№</th><th rowspan="2">Поле</th></tr></thead>'
         "<tbody><tr><td>1</td><td>Вес</td></tr></tbody></table>")
    assert expand_grid(find_top_tables(t)[0]) == [["№", "Поле"], ["1", "Вес"]]
    two = ('<table><tbody><tr><th rowspan="2">№</th><th>Поле</th></tr><tr><th>Имя</th></tr>'
           "<tr><td>1</td><td>Вес</td></tr></tbody></table>")
    assert expand_grid(find_top_tables(two)[0]) == [["№", "Поле"], ["№", "Имя"], ["1", "Вес"]]


# ───────────────────────── название параметра с дополнительной страницы

LONG = "Признак приёма груза без описи.<br>Если признак не задан, то опись обязательна"


@pytest.mark.parametrize("name,good", [(LONG, True), ("Груз без описи разрешён.<br>Если не задан, то опись нужна", False)])
def test_parameter_name_from_additional_page(tmp_path, name, good):
    params = f"| Название | Значение |\n| --- | --- |\n| {LONG} | 0 |\n| Срок хранения | 5 |\n"
    body = ("| Название | Код параметра | Правила заполнения |\n| --- | --- | --- |\n"
            f"| {name} | no_list | 0 |\n| Срок хранения | keep_days | 5 |\n")
    rep, ok = _kit(tmp_path, "Текст страницы параметров.", body, pages=[PAGE, "700010"],
                   extra_src={"700010": params}, name="dictionaries.md")
    assert ("«Название» несёт пояснения/значения/тип (1 строк) — разнесите" in rep) is not good, rep


# ───────────────────────── заметка об исправлении

NOTE = ("Исправлено как санкционированное отклонение, решение {}; исходный литерал — в выгрузке:\n\n"
        "- ENT-001.«{}»: вес — в килограммах;\n- ENT-001.«Принял»: тип — UUID.\n\n")
FIX_ROWS = [("1", "Вес описи", "Число", "Вес груза в тоннах на дату приёмки", "Да / Нет"),
            ("2", "Номер описи", "Строка", "Номер описи груза", "Нет / Нет")]
FIX_CARD = (ATTR_HEAD + "| Вес описи | | Число | Да | Нет | Вес груза в килограммах на дату приёмки |\n"
            "| Номер описи | | Строка | Нет | Нет | Номер описи груза |\n")


def test_corrected_attribute_is_a_warning_with_source_text(tmp_path):
    rep, ok = _kit(tmp_path, _html(HDR, *FIX_ROWS), NOTE.format("акцептующего 2026-12-15", "Вес описи") + FIX_CARD)
    assert ok, rep
    line = next(ln for ln in rep.splitlines() if ln.startswith(DEVIATION_PREFIX))
    assert "решение 2026-12-15" in line and "ENT-001.«Вес описи»" in line
    assert "вес груза в тоннах на дату приемки" in line


@pytest.mark.parametrize("who,attr", [("акцептующего 2026-12-15", "Номер описи"), ("акцептующего", "Вес описи")])
def test_correction_of_other_attribute_or_without_date_covers_nothing(tmp_path, who, attr):
    rep, ok = _kit(tmp_path, _html(HDR, *FIX_ROWS), NOTE.format(who, attr) + FIX_CARD)
    assert not ok and "полнота ячеек источника: потеряно 1" in rep


def test_correction_without_decision_word_is_reported():
    text = NOTE.format("акцептующего 2026-12-15", "Вес описи").replace("решение", "согласовано")
    items, warns = find_corrections([("c.md", text)], {"ENT-001"})
    assert items == [] and len(warns) == 1 and "ничего не снято" in warns[0]


def test_correction_quote_does_not_close_the_loss(tmp_path):
    note = NOTE.format("акцептующего 2026-12-15", "Принял").replace(
        "вес — в килограммах", "было «Вес груза в тоннах на дату приёмки»")
    assert "тоннах" not in blank_corrections(note + FIX_CARD) and "килограммах" in blank_corrections(note + FIX_CARD)
    rep, ok = _kit(tmp_path, _html(HDR, *FIX_ROWS), note + FIX_CARD)
    assert not ok


def test_changed_obligation_of_corrected_attribute_is_a_warning(tmp_path):
    card = FIX_CARD.replace("| Число | Да |", "| Число | Нет |")
    rep, ok = _kit(tmp_path, _html(HDR, *FIX_ROWS), NOTE.format("акцептующего 2026-12-15", "Вес описи") + card)
    assert ok, rep
    assert "обязательность — да" in rep
