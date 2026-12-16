# tests/test_data_model_false_rejects.py
"""Сторожи модели данных: карточка по шаблону и нотации §7 не получает ложного ✗, настоящая ошибка
✗ даёт (постановка 2026-12-16). Данные придуманы: сервис склада, сущности «Накладная», «Паллета»,
«Кладовщик». На каждый пункт — тест «ложного ✗ нет» и тест «ошибка поймана»."""
from pathlib import Path

import pytest

from app.scripts.CI.kitcheck.checks.card_deviation import (
    DEVIATION_PREFIX, Corrections, apply_notes, apply_notes_to_pages, blank_corrections, find_corrections)
from app.scripts.CI.kitcheck.checks.card_model import (
    Targets, attr_keys, blocks_not_inside, check_attribute_rows)
from app.scripts.CI.kitcheck.checks.card_run import run_check
from app.scripts.CI.kitcheck.checks.card_source import source_role_literals, split_pair
from app.scripts.CI.kitcheck.columns import (
    is_number_column, is_pair_column, is_row_number, is_uniqueness_column, validate_columns)
from app.scripts.CI.kitcheck.html import (
    _norm_cell, _plain, _strip_markdown_links, drop_link_tags, expand_grid, find_top_tables)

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
         title="[Склад] Накладная", more=None):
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
    for fname, text in (more or {}).items():
        (dm / fname).write_text(text, encoding="utf-8")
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


EXTRA = ("5", "Код тары", "Строка", "", "Да / Нет")
EXTRA_CARD = "| Код тары | | Строка | Да | Нет | |"


def test_attribute_without_row_in_catalogue_is_rejected(tmp_path):
    rep, ok = _kit(tmp_path, _html(HDR, *ROWS, EXTRA), _body() + "\nСвязь «Код тары» описана выше.\n")
    assert not ok
    assert "атрибуты источника без строки в карточках модели данных ×1 ✗" in rep
    assert "«Код тары»" in rep.split("без строки в карточках", 1)[1]


@pytest.mark.parametrize("pages,good", [((OTHER_PAGE, PAGE), True), (OTHER_PAGE, False)])
def test_attribute_in_another_card_counts_only_with_the_page(tmp_path, pages, good):
    """Перенос в другую карточку виден по странице в её шапке; одноимённый атрибут — не перенос."""
    tare = _card("ENT-004", pages, "Тара", ATTR_HEAD + EXTRA_CARD)
    rep, ok = _kit(tmp_path, _html(HDR, *ROWS, EXTRA), _body(), more={"ent-004-tare.md": tare})
    if good:
        assert "i обязательность и уникальность не сверены: строка атрибута — в другой карточке" in rep
        assert "Код тары — ENT-004" in rep and "без строки в карточках" not in rep
    else:
        assert not ok
        assert "«Код тары» — одноимённый есть в ENT-004, но страницы нет в confluence_page_ids" in rep


def test_glued_source_links_equal_name_with_space():
    src = _html(HDR, ("1", 'Ссылка на "<a href="a">Склад</a><a href="a">Груза</a>"', "UUID", "", "Да / Нет"))
    card = ATTR_HEAD + "| Ссылка на «Склад Груза» | | UUID | {} | Нет | |\n"
    assert check_attribute_rows(src, [("ENT-001", card.format("Да"))], Targets(), []).ok
    bad = check_attribute_rows(src, [("ENT-001", card.format("Нет"))], Targets(), [])
    assert not bad.ok and any("обязательность в источнике «да»" in ln for ln in bad.report)


@pytest.mark.parametrize("phys,good", [("`tare_code`", True), ("`tare_kind`", False)])
def test_physical_name_in_brackets_of_the_source_name(phys, good):
    """«Код тары (tare_code)» источника — строка «Код тары» с физическим именем `tare_code`."""
    src = _html(HDR, ("5", "Код тары (tare_code)", "Строка", "", "Да / Нет"))
    card = ATTR_HEAD + EXTRA_CARD.replace("| Код тары | |", f"| Код тары | {phys} |") + "\n"
    res = check_attribute_rows(src, [("ENT-001", card)], Targets(), [])
    assert res.ok is good, res.report


RENAMED = ("Исправлено как санкционированное отклонение, решение акцептующего 2026-12-16:\n\n"
           "- ENT-001.«Вид тары»: {}.\n\n")


@pytest.mark.parametrize("table", ["html", "md"])
def test_renamed_attribute_with_note_is_warning(tmp_path, table):
    new = _body(**{"Код тары": EXTRA_CARD.replace("Код тары", "Вид тары")})
    md = ("| № | Наименование поля | Обязательность / Уникальность |\n| --- | --- | --- |\n"
          "| 1 | Есть опись | Нет / Нет |\n| 2 | Код тары | Да / Нет |\n")
    src = _html(HDR, *ROWS, EXTRA) if table == "html" else md
    rep, ok = _kit(tmp_path / "a", src, new)
    assert not ok and "«Код тары»" in rep
    rep, ok = _kit(tmp_path / "b", src, RENAMED.format("в источнике «Код тары»") + new)
    assert ok, rep
    assert "исправлено ENT-001.«Вид тары»" in rep and "без строки в карточках" not in rep
    # пояснение без прежнего названия и чужое прежнее название ничего не снимают
    for n, text in enumerate(("название уточнено", "в источнике «Вес тары»")):
        rep, ok = _kit(tmp_path / f"c{n}", src, RENAMED.format(text) + new)
        assert not ok, text


def test_renamed_attribute_still_compares_obligation():
    src = _html(HDR, EXTRA)
    card = RENAMED.format("в источнике «Код тары»") + ATTR_HEAD + EXTRA_CARD.replace("Код тары", "Вид тары").replace(
        "| Да | Нет |", "| Нет | Нет |") + "\n"
    items, warns = find_corrections([("ent-001.md", card)], {"ENT-001"})
    res = check_attribute_rows(src, [("ENT-001", blank_corrections(card))], Targets(), [],
                               corrected=Corrections(items, attr_keys))
    assert not warns and res.ok
    assert any(ln.startswith(DEVIATION_PREFIX) and "обязательность — да" in ln for ln in res.report)


@pytest.mark.parametrize("note,n", [("ENT-001.«Вид тары», ENT-001.«Вес»: в источнике «Код тары»", 2),
                                    ("ENT-001.«Вид тары»: в источнике «Код тары»", 1)])
def test_source_name_belongs_to_the_only_address(note, n):
    text = "Исправлено как санкционированное отклонение, решение акцептующего 2026-12-16:\n\n- " + note + "\n"
    items, _w = find_corrections([("a.md", text)], {"ENT-001"})
    assert len(items) == n
    assert [c.source_names for c in items] == ([("Код тары",)] if n == 1 else [(), ()])


def test_skipped_row_numbers_are_reported(tmp_path):
    md = ("| № | Наименование поля | Тип поля |\n| --- | --- | --- |\n"
          "| 1 | Идентификатор записи | UUID |\n| 2 | Есть опись | Логический |\n")
    rep, ok = _kit(tmp_path / "a", md, _body())
    assert ok and "i номера строк источника из колонки «№» не требуются: 2" in rep
    rep, _ok = _kit(tmp_path / "b", md.replace("| № |", "| Код |"), _body())
    assert "номера строк источника" not in rep


DICT_HEAD = ("| Техническое наименование поля | Русскоязычное наименование поля | Уникальность / Обязательность |\n"
             "|---|---|---|\n")


def test_card_row_with_empty_technical_name_is_found():
    src = DICT_HEAD + "|  | Код | Да/Нет |\n"
    assert check_attribute_rows(src, [("ENT-001", src)], Targets(), []).ok
    bad = check_attribute_rows(src, [("ENT-001", src.replace("Да/Нет", "Нет/Нет"))], Targets(), [])
    assert not bad.ok and any("«Код»: уникальность" in ln for ln in bad.report)


@pytest.mark.parametrize("value,good", [("Нет/Нет", True), ("Нет/Да", False)])
def test_same_name_in_two_tables_of_one_card(value, good):
    first = DICT_HEAD + "|  | Код | Да/Да |\n|  | Подсказка | Нет/Да |\n|  | Лейбл | Нет/Да |\n"
    second = DICT_HEAD + "|  | Код | Да/Да |\n|  | Подсказка | {} |\n"
    res = check_attribute_rows(second.format("Нет/Нет"), [("ENT-001", first + "\n" + second.format(value))],
                               Targets(), [])
    assert res.ok is good, res.report


def test_second_header_row_is_not_an_attribute():
    src = ('<table><thead><tr><td rowspan="2">Наименование поля</td><td rowspan="2">Обязательность / '
           'Уникальность</td><td colspan="2">Логика</td></tr><tr><td>Создание</td><td>Обновление</td></tr>'
           '</thead><tbody><tr><td>Есть опись</td><td>Нет / Нет</td><td></td><td></td></tr></tbody></table>')
    res = check_attribute_rows(src, [("ENT-001", _body())], Targets(), [])
    assert res.ok, res.report


def test_correction_note_does_not_allow_to_drop_the_row(tmp_path):
    """Заметка об исправлении меняет строку атрибута, а не снимает её: строки нет — ✗."""
    note = ("Исправлено как санкционированное отклонение, решение акцептующего 2026-12-16:\n\n"
            "- ENT-001.«Код тары»: тип уточнён.\n\n")
    src = _html(HDR, *ROWS, EXTRA)
    rep, ok = _kit(tmp_path / "a", src, note + _body())
    assert not ok and "без строки в карточках модели данных ×1" in rep
    rep, ok = _kit(tmp_path / "b", src, note + _body(**{"Код тары": EXTRA_CARD}))
    assert ok, rep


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


# ───────────────────────── тег сервиса в подписи ссылки колонки названия

RULE_HEAD = "| Наименование поля | Номер |\n|---|---|\n"
RULE_SRC = ("**Если** [[Склад] Накладная]([Склад]-Накладная.md).<Есть опись> = true<br>**то** "
            "[[Склад] Паллета]([Склад]-Паллета.md).<Номер листа><br>**иначе** не заполняется")
RULE_CARD = ("**Если** [ENT-001 Накладная](ent-001-invoice.md).«Есть опись» == true<br>**то** "
             "[ENT-002 Паллета](ent-002-pallet.md).«Номер листа»<br>**иначе** не заполняется")


def _names(source: str, card: str) -> int:
    """Число строк колонки названия, которые сторож считает пояснением вместо имени."""
    hdr, rows = ["Наименование поля", "Номер"], [[card, "1"]]
    lits = source_role_literals(RULE_HEAD + f"| {source} | 1 |\n")
    return next(c for c in validate_columns(hdr, rows, path_index=None, source_literals=lits)
                if c["role"] == "название")["suspicious_count"]


def test_service_tag_in_link_label_of_name_column_is_not_a_difference():
    assert _names(RULE_SRC, RULE_CARD) == 0


@pytest.mark.parametrize("old,new", [
    ("[ENT-002 Паллета](ent-002-pallet.md)", "[ENT-003 Кладовщик](ent-003-worker.md)"),
    ("[ENT-002 Паллета](ent-002-pallet.md)", "[ENT-002 [Архив] Паллета](ent-002-pallet.md)"),
    ("== true", "== false"), ("«Номер листа»", "«Вес брутто»"), ("**иначе** не заполняется", "")])
def test_other_difference_in_name_column_is_still_rejected(old, new):
    assert old in RULE_CARD and _names(RULE_SRC, RULE_CARD.replace(old, new)) == 1


def test_tag_outside_the_link_is_still_a_difference():
    src = RULE_SRC.replace("[[Склад] Паллета]([Склад]-Паллета.md)", "[Склад] Паллета")
    assert _names(src, RULE_CARD) == 1
    assert drop_link_tags("[Склад] Груз и [[Склад] Паллета](п.md)") == "[Склад] Груз и [Паллета](п.md)"
    assert drop_link_tags("[[Склад]](п.md)") == "[[Склад]](п.md)"


# ───────────────────────── снятие строки атрибута и заметка без адреса

REMOVED = "Не перенесено как санкционированное отклонение, решение владельца 2026-12-16: строка «{}». Снято.\n\n"


@pytest.mark.parametrize("table", ["html", "md"])
@pytest.mark.parametrize("name,good", [("Код тары", True), ("5", True), ("Код", False), ("Вид тары", False)])
def test_removed_attribute_is_named_by_title_or_number(tmp_path, table, name, good):
    md = ("| № | Наименование поля | Обязательность / Уникальность |\n| --- | --- | --- |\n"
          "| 2 | Есть опись | Нет / Нет |\n| 5 | Код тары | Да / Нет |\n")
    src = _html(HDR, *ROWS[:4], EXTRA) if table == "html" else md
    rep, ok = _kit(tmp_path, src, REMOVED.format(name) + _body())
    assert ok is good, rep
    assert (f"снято из сверки — строка «{name}» (строк источника 1)" in rep) is good
    assert ("в источнике не найдено, по этому элементу ничего не снято" in rep) is not good


def test_removed_row_name_with_inner_quotes():
    src = _src(PAGE, "T", _html(HDR, ("1", "Признак «Есть тара»", "Строка", "", "Да / Нет")))
    _t, rep, cut = apply_notes(src, [("a.md", REMOVED.format("Признак «Есть тара»"))])
    assert cut, rep


def test_removed_row_name_in_two_tables_removes_both_and_says_so():
    src = _src(PAGE, "T", _html(HDR, EXTRA) + "\n" + _html(("Тара", "Смысл"), ("Код тары", "Ключ")))
    text, rep, cut = apply_notes(src, [("a.md", REMOVED.format("Код тары"))])
    assert cut and "Код тары" not in text and "строк источника 2" in rep[0]
    # строка, где название стоит не первой ячейкой после номера, не снимается
    other = _src(PAGE, "T", _html(HDR, ("7", "Вид тары", "Код тары", "", "Да / Нет")))
    assert not apply_notes(other, [("a.md", REMOVED.format("Код тары"))])[2]


def test_correction_without_address_is_info_but_without_decision_is_warning():
    par = "Исправлено как санкционированное отклонение, {} — заголовок «Версия 31».\n"
    items, rep = find_corrections([("a.md", par.format("решение акцептующего 2026-12-16"))], {"ENT-001"})
    assert not items and len(rep) == 1
    assert rep[0].startswith("i заметка об исправлении: адреса атрибута нет, из сверки ничего не снято")
    for bad in ("решение акцептующего", "согласовано 2026-12-16"):
        items, rep = find_corrections([("a.md", par.format(bad))], {"ENT-001"})
        assert not items and rep[0].startswith("предупреждение: заметка об исправлении без даты")


# ───────────────────────── раздельные колонки «Обязательность» и «Уникальность» источника

APART = ("№", "Наименование поля", "Тип поля", "Описание поля", "Обязательность", "Уникальность")


def _apart(*rows, header=APART) -> str:
    return _html(header, *rows)


def _rows(source: str, card_rows: str, catalogue=()):
    cards = [("ENT-001", _card("ENT-001", PAGE, "Т", ATTR_HEAD + card_rows))]
    rep, ok = check_attribute_rows(source, cards, Targets(), cards + list(catalogue))
    return "\n".join(rep), ok


@pytest.mark.parametrize("title, good", [
    ("Уникальность", True), ("**Уникаль-ность**", True), ("Уник.", True),
    ("Уникальный код записи", False), ("Обязательность / Уникальность", False), ("Код", False),
])
def test_uniqueness_column_title(title, good):
    assert is_uniqueness_column(title) is good


@pytest.mark.parametrize("obl, uniq, good", [
    ("Да", "Нет", True), ("Нет", "Нет", False), ("Да", "Да", False)])
def test_separate_columns_are_compared_by_row(obl, uniq, good):
    rep, ok = _rows(_apart(("1", "Вес", "Число", "Вес груза", obl, uniq)), "| Вес | | Число | Да | Нет | Вес груза |\n")
    assert ok is good, rep
    if not good:
        assert "«Вес»" in rep and BAD in rep, rep


def test_missing_attribute_of_separate_columns_is_rejected():
    rep, ok = _rows(_apart(("1", "Вес", "Число", "Вес груза", "Да", "Нет"), ("2", "Цвет", "Строка", "Цвет", "Нет", "Нет")),
                    "| Вес | | Число | Да | Нет | Вес груза |\n")
    assert not ok and "«Цвет»" in rep, rep


def test_only_one_of_the_columns_is_in_the_source():
    """Колонки уникальности в источнике нет — сверяется одна обязательность."""
    src = _apart(("1", "Вес", "Число", "Вес груза", "Да"), header=APART[:5])
    assert _rows(src, "| Вес | | Число | Да | Да | Вес груза |\n")[1]
    assert not _rows(src, "| Вес | | Число | Нет | Да | Вес груза |\n")[1]


@pytest.mark.parametrize("sign, card, good, line", [
    ("+", "Да", True, "i знак «+» источника прочитан как «да» ×1 (Вес — уникальность)"),
    ("+", "Нет", False, ""),
    ("-", "Нет", True, "i прочерк источника записан в карточке словом «нет» ×1 (Вес — уникальность)"),
    ("—", "-", True, ""),
    ("-", "Да", False, ""),
])
def test_signs_of_the_source(sign, card, good, line):
    rep, ok = _rows(_apart(("1", "Вес", "Число", "Вес груза", "Да", sign)), f"| Вес | | Число | Да | {card} | Вес груза |\n")
    assert ok is good, rep
    assert line in rep and ("прочерк источника" in rep) is (line.startswith("i прочерк")), rep


# ───────────────────────── заголовок группы реквизитов — не атрибут

WEIGHT, WEIGHT_CARD = ("2", "Вес", "Число", "Вес груза", "Да", "Нет"), "| Вес | | Число | Да | Нет | Вес груза |\n"


@pytest.mark.parametrize("group", [
    ("1", "Реквизиты груза", "Реквизиты груза", "Реквизиты груза", "Нет", "-"),
    ("", "Реквизиты груза", "Реквизиты груза", "Свой текст", "Реквизиты груза", "Реквизиты груза"),
    ("", "Реквизиты груза", "", "", "", ""),
])
def test_group_heading_is_not_an_attribute(group):
    rep, ok = _rows(_apart(group, WEIGHT), WEIGHT_CARD)
    assert ok and "i заголовки групп реквизитов источника, не атрибуты ×1 (Реквизиты груза)" in rep, rep


@pytest.mark.parametrize("row", [
    ("1", "Цвет", "", "", "Да", ""),                # только название и обязательность
    ("1", "Цвет", "", "", "", "Да"),                # только название и уникальность
    ("1", "Дата", "Дата", "", "Да", "Нет"),         # тип равен названию
    ("1", "Цвет", "", "", "", ""),                  # номер есть, подпунктов нет
])
def test_attribute_with_few_cells_is_not_a_group(row):
    rep, ok = _rows(_apart(row, WEIGHT), WEIGHT_CARD)
    assert "заголовки групп" not in rep, rep
    if any(row[4:]):
        assert not ok and f"«{row[1]}»" in rep, rep


def test_attribute_with_only_multiplicity_is_not_a_group():
    src = _apart(("", "Цвет", "", "", "", "", "0..1"), WEIGHT + ("1",), header=APART + ("Кратность",))
    assert "заголовки групп" not in _rows(src, WEIGHT_CARD)[0]


@pytest.mark.parametrize("heading, child, good", [
    ("### Подпись", "1.1", True), ("**Подпись** — структура реквизитов.", "1.1", True),
    ("Подпись груза.", "1.1", False), ("### Подпись", "2", False)])
def test_group_with_own_type_needs_heading_in_card_and_children(heading, child, good):
    src = _apart(("1", "Подпись", "Структура", "", "Да", "Нет"), (child,) + WEIGHT[1:])
    body = f"{heading}\n\n{ATTR_HEAD}{WEIGHT_CARD}"
    rep, ok = check_attribute_rows(src, [("ENT-001", _card("ENT-001", PAGE, "Т", body))], Targets(), [])
    assert ok is good, rep


# ───────────────────────── сущность названа в источнике текстом

@pytest.mark.parametrize("cid, good", [("ENT-002", True), ("ENT-003", False)])
def test_entity_named_by_title_in_the_source(cid, good):
    cat = [(c, _card(c, p, t, ATTR_HEAD + "| Номер | | Строка | Да | Нет | Номер |\n"))
           for c, p, t in (("ENT-002", PALLET_PAGE, "[Склад] Паллета"), ("ENT-003", WORKER_PAGE, "Кладовщик"))]
    src = _apart(("1", "Код", "Строка", 'Равен "Паллета". &lt;Номер&gt;', "Да", "Нет"))
    own = "| Номер | | Строка | Да | Нет | Свой номер |\n"        # одноимённый реквизит своей карточки
    rep, ok = _rows(src, f"{own}| Код | | Строка | Да | Нет | Равен {cid}.«Номер» |\n", cat)
    assert ok is good, rep


# ───────────────────────── тяжёлые ячейки, которых сторож не нашёл в таблицах: ⚠

def test_block_inside_a_longer_element():
    cell = '<ul><li><a href="a.md">Приём груза</a></li></ul>'
    for text, gone, inside in (
            ("- запись — [FUN-01 Приём груза](a.md);", [], ["Приём груза"]),
            ("- [FUN-01 Приём груза](a.md)", [], []),
            ("- [FUN-01 Приём груза](a.md) (Этап 1)", ["Приём груза"], []),
            ("- [FUN-02 Приём груза со склада](a.md)", ["Приём груза"], []),
            ("- [FUN-03 Повторный неприём груза](a.md)", ["Приём груза"], [])):
        assert blocks_not_inside(cell, [text], Targets()) == (gone, inside), text


def test_removed_item_is_not_found_in_its_longer_neighbour():
    """Из пунктов «X» и «X (Этап 1)» удалён первый: второй его не закрывает."""
    cell = '<ul><li><a href="a.md">Приём груза</a></li><li><a href="a.md">Приём груза</a> (Этап 1)</li></ul>'
    both = "- [FUN-01 Приём груза](a.md)\n- [FUN-01 Приём груза](a.md) (Этап 1)"
    assert blocks_not_inside(cell, [both], Targets()) == ([], [])
    assert blocks_not_inside(cell, [both.splitlines()[1]], Targets()) == (["Приём груза"], [])


@pytest.mark.parametrize("items", [("Приёмка ведётся ночью", "Выдача ведётся днём"),
                                   ("Приёмка ведётся ночью, кроме выходных и праздничных дней, по графику склада",
                                    "Выдача ведётся днём, кроме выходных и праздничных дней, по графику склада")])
def test_skipped_passport_cell_loss_is_a_warning(tmp_path, items):
    """Ячейка разложена по разделам карточки: сторож таблиц её не видит, длина ячейки не важна."""
    src = ("<table><tr><td>Порядок</td><td><ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul></td></tr></table>\n\n"
           + _html(HDR, *ROWS))
    full = "\n".join(f"- {x}" for x in items)
    for n, (text, warn) in enumerate(((full, False), (f"- {items[0]}", True))):
        rep, ok = _kit(tmp_path / str(n), src, f"## Порядок\n\n{text}\n\n{_body()}")
        line = "предупреждение: паспорт модели данных — в карточке не найдены абзацы и пункты"
        assert (line in rep) is warn, rep
        assert not warn or items[1] in rep.split(line)[1].splitlines()[0], rep


def test_lost_item_without_table_is_only_a_warning(tmp_path):
    src = ("<table><tr><td>Порядок</td><td><ul><li>Приёмка ночью</li><li>Выдача днём</li></ul></td></tr></table>\n\n"
           + _html(HDR, *ROWS))
    rep, ok = _kit(tmp_path, src, f"## Порядок\n\n- Приёмка ночью\n\n{_body()}")
    assert ok and "Выдача днём" in rep, rep


# ───────────────────────── заметка «Не перенесено…» и дополнительные страницы карточки

def _note(element: str) -> str:
    return f"Не перенесено как санкционированное отклонение, решение владельца 2026-12-16: {element}. Почему: …"


def _pages(element: str, main: str, *extra):
    """Текст главной, строки отчёта, изменённые дополнительные; extra — (title, тело)."""
    page = _src(PAGE, "Накладная", main)
    text, rep, _cut, changed = apply_notes_to_pages(
        page, [("c.md", _note(element))], None, [(n, _src(str(n), t, b)) for n, (t, b) in enumerate(extra)])
    return text != page, "\n".join(rep), changed


ROW_A, ROW_B = _apart(("1", "Комментарий", "Строка", "Текст", "Да", "Нет")), _apart(
    ("7", "Комментарий", "Строка", "Другой", "Нет", "Нет"), ("8", "Код", "Строка", "Код", "Да", "Нет"))


def test_note_takes_the_row_of_the_main_page_first():
    main, rep, changed = _pages("строка «Комментарий»", ROW_A, ("Паллета", ROW_B))
    assert main and not changed and "доп. страница" not in rep, rep


def test_note_takes_the_row_of_the_only_additional_page():
    main, rep, changed = _pages("строка «Код»", ROW_A, ("Паллета", ROW_B), ("Стеллаж", ROW_A))
    assert not main and list(changed) == [0], rep
    assert "Другой" in changed[0] and "<td>Код</td>" not in changed[0]
    assert "строка «Код» (доп. страница «Паллета», строк источника 1)" in rep, rep


def test_note_takes_nothing_when_several_additional_pages_have_it():
    main, rep, changed = _pages("строка «Комментарий»", "Текст.", ("Паллета", ROW_B), ("Стеллаж", ROW_A))
    assert not main and not changed and DEVIATION_PREFIX not in rep, rep
    assert "на нескольких дополнительных страницах, ничего не снято: «Паллета»; «Стеллаж»" in rep, rep


@pytest.mark.parametrize("title, key", [("Паллета", 0), ("[Склад] Стеллаж «А»; ряд 1.2", 1)])
def test_note_names_the_page(title, key):
    main, rep, changed = _pages(f"строка «Комментарий» страницы «{title}»; строка «Код»", ROW_A,
                                ("Паллета", ROW_B), ("[Склад] Стеллаж «А»; ряд 1.2", ROW_A))
    assert not main and key in changed and "Комментарий" not in changed[key], rep
    assert "Код" not in changed[0], rep          # второй элемент перечня прочитан


def test_note_names_the_main_page_and_an_unknown_page():
    main, rep, changed = _pages("строка «Комментарий» страницы «Накладная»", ROW_A, ("Паллета", ROW_B))
    assert main and not changed, rep
    main, rep, changed = _pages("строка «Комментарий» страницы «Весы»", ROW_A, ("Паллета", ROW_B))
    assert not main and not changed and "страницы «Весы» у карточки нет, ничего не снято" in rep, rep


def test_named_page_without_the_element_takes_nothing():
    main, rep, changed = _pages("строка «Код» страницы «Накладная»", ROW_A, ("Паллета", ROW_B))
    assert not main and not changed and "в источнике не найдено" in rep, rep


@pytest.mark.parametrize("element, gone", [("шаг 2 страницы «Паллета»", "Шаг 2"), ("раздел «Права» страницы «Паллета»", "Права")])
def test_step_and_section_of_a_named_page(element, gone):
    body = "# Права\n\nТекст.\n\n# Процесс\n\n**Шаг 1:** Первый.\n\n**Шаг 2:** Второй.\n"
    main, rep, changed = _pages(element, body, ("Паллета", body))
    assert not main and gone not in changed[0], rep


def test_note_removes_the_row_of_an_additional_page_from_all_checks(tmp_path):
    extra = {"700050": _html(HDR, ("1", "Цвет", "Строка", "Цвет", "Да / Нет"))}
    rep, ok = _kit(tmp_path / "a", _html(HDR, *ROWS), _body() + "\n## Доп 0\n\nТекст.\n", pages=[PAGE, "700050"], extra_src=extra)
    assert not ok and "«Цвет»" in rep, rep
    rep, ok = _kit(tmp_path / "b", _html(HDR, *ROWS), _note("строка «Цвет»") + "\n\n" + _body() + "\n## Доп 0\n\nТекст.\n",
                   pages=[PAGE, "700050"], extra_src=extra)
    assert ok and "доп. страница «Доп 0»" in rep, rep


def test_note_about_one_attribute_keeps_the_namesake_of_another_page(tmp_path):
    """Решение о строке главной страницы не снимает одноимённую строку дополнительной."""
    extra = {"700050": _html(HDR, ("1", "Цвет", "Строка", "Цвет", "Да / Нет"))}
    main = _html(HDR, *ROWS, ("6", "Цвет", "Строка", "Цвет", "Нет / Нет"))
    rep, ok = _kit(tmp_path, main, _note("строка «Цвет»") + "\n\n" + _body() + "\n## Доп 0\n\nТекст.\n",
                   pages=[PAGE, "700050"], extra_src=extra)
    assert not ok and "«Цвет»" in rep, rep


# ───────────────────────── одноимённые атрибуты: строк источника больше, чем строк карточки

TWINS = (("1", "Номер", "Строка", "Номер накладной", "Да / Нет"),
         ("2", "Номер", "Строка", "Номер путевого листа", "Нет / Нет"))
TWIN_CARD = ("| Номер | | Строка | Да | Нет | Номер накладной |\n", "| Номер | | Строка | Нет | Нет | Номер путевого листа |\n")
LOST_TWIN = "одноимённые атрибуты источника без своей строки в карточке ×1 ✗ НИЖЕ ПОРОГА"


@pytest.mark.parametrize("left", [0, 1])
def test_lost_namesake_is_rejected_with_both_counts(left):
    src = _html(HDR, *TWINS)
    assert _rows(src, "".join(TWIN_CARD))[1]
    rep, ok = _rows(src, TWIN_CARD[left])
    assert not ok and LOST_TWIN in rep, rep
    assert "«Номер»: строк в источнике 2, в карточке 1" in rep, rep
    assert rep.count("✗") == 1, rep              # расхождение с «тёзкой» — при счёте, не вторым ✗


def test_lost_namesake_of_separate_columns():
    src = _apart(*(r[:4] + tuple(r[4].split(" / ")) for r in TWINS))
    assert _rows(src, "".join(TWIN_CARD))[1]
    assert LOST_TWIN in _rows(src, TWIN_CARD[0])[0]


def test_lost_namesake_names_the_page(tmp_path):
    """Описание потерянной строки есть в тексте карточки: полнота ячеек молчит, видит счёт."""
    rep, ok = _kit(tmp_path, _html(HDR, *TWINS), ATTR_HEAD + TWIN_CARD[0] + "\nНомер путевого листа.\n")
    assert not ok and "«Номер»: строк в источнике 2 (страница «[Склад] Накладная»), в карточке 1" in rep, rep


def test_loss_named_by_cell_coverage_is_not_rejected_twice(tmp_path):
    rep, ok = _kit(tmp_path, _html(HDR, *TWINS), ATTR_HEAD + TWIN_CARD[0])
    assert not ok and "строка «номер», колонка" in rep, rep
    assert LOST_TWIN not in rep and "i одноимённые атрибуты: строк в карточке меньше, потеря названа выше" in rep, rep
    assert "расходятся с источником" not in rep, rep


def test_group_named_as_its_attribute_is_not_counted():
    """Группа «4. Согласие» и атрибут «4.1 Согласие», в карточке — раздел и одна строка."""
    hdr = ("№ п/п", "№ п/п") + APART[1:]
    src = _apart(("4", "Согласие", "Согласие", "Согласие", "", "Нет", ""), ("", "4.1", "Согласие", "Логический", "Дано", "Нет", "Нет"), header=hdr)
    row = "| Согласие | | Логический | Нет | Нет | Дано |\n"
    rep, ok = check_attribute_rows(src, [("ENT-001", _card("ENT-001", PAGE, "Т", f"### Согласие\n\n{ATTR_HEAD}{row}"))], Targets(), [])
    rep = "\n".join(rep)
    assert ok and "i заголовки групп реквизитов источника, не атрибуты ×1 (Согласие)" in rep, rep
    # раздела с таким названием в карточке нет — обе строки атрибуты
    assert not _rows(src, row)[1]


def test_group_sign_does_not_hide_an_attribute_when_rows_are_enough():
    src = _apart(("4", "Согласие", "Структура", "Даты", "Да", "Нет"), ("4.1", "Дата", "Дата", "Дата подписи", "Нет", "Нет"))
    body = f"### Согласие\n\n{ATTR_HEAD}" + "| Согласие | | Структура | {} | Нет | Даты |\n| Дата | | Дата | Нет | Нет | Дата подписи |\n"
    for value, good in (("Да", True), ("Нет", False)):
        rep, ok = check_attribute_rows(src, [("ENT-001", _card("ENT-001", PAGE, "Т", body.format(value)))], Targets(), [])
        assert ok is good and not any("заголовки групп" in ln for ln in rep), rep


def test_attribute_table_repeated_in_the_card_is_not_a_loss():
    rep, ok = _rows(_html(HDR, *TWINS[:1]), TWIN_CARD[0] + "\nТаблица источника:\n\n" + ATTR_HEAD + TWIN_CARD[0])
    assert ok and "одноимённые" not in rep, rep


def test_rows_repeated_in_the_source_are_a_warning():
    rep, ok = _rows(_html(HDR, TWINS[0], ("2",) + TWINS[0][1:]), TWIN_CARD[0])
    assert ok and "предупреждение: одноимённые атрибуты — строки источника не различаются" in rep, rep


TWO_PAGES = "\n## Доп 0\n\nТекст.\n"


def _two_pages(root, extra_row, body):
    return _kit(root, _html(HDR, TWINS[0]), body + TWO_PAGES, pages=[PAGE, "700050"], extra_src={"700050": _html(HDR, extra_row)})


def test_namesakes_of_two_pages_are_a_warning(tmp_path):
    """Две страницы описывают один атрибут: ⚠, не ✗; строк столько же, сколько в источнике, — молчание."""
    rep, ok = _two_pages(tmp_path / "a", TWINS[0], ATTR_HEAD + TWIN_CARD[0])
    assert ok and "предупреждение: одноимённые атрибуты страниц карточки" in rep, rep
    assert "«Номер» — в источнике 2 («[Склад] Накладная» — 1, «Доп 0» — 1), в карточке 1" in rep, rep
    rep, ok = _two_pages(tmp_path / "b", TWINS[1], ATTR_HEAD + "".join(TWIN_CARD))
    assert ok and "одноимённые" not in rep, rep


def test_row_removed_by_note_leaves_the_count(tmp_path):
    note = _note("строка «Номер» страницы «Доп 0»") + "\n\n"
    rep, ok = _two_pages(tmp_path, TWINS[1], note + ATTR_HEAD + TWIN_CARD[0])
    assert ok and "одноимённые" not in rep and DEVIATION_PREFIX in rep, rep


@pytest.mark.parametrize("note, good", [(True, True), (False, False)])
def test_renamed_namesake_is_counted_by_the_new_name(note, good):
    card = _card("ENT-001", PAGE, "Т", (
        "Исправлено как санкционированное отклонение, решение владельца 2026-12-16:\n\n"
        "- ENT-001.«Номер листа»: в источнике «Номер».\n\n" if note else "")
        + ATTR_HEAD + TWIN_CARD[0] + TWIN_CARD[1].replace("| Номер |", "| Номер листа |"))
    items, _w = find_corrections([("a.md", card)], {"ENT-001"})
    rep, ok = check_attribute_rows(_html(HDR, *TWINS), [("ENT-001", blank_corrections(card))], Targets(), [],
                                   corrected=Corrections(items, attr_keys) if items else None)
    assert ok is good, rep
    assert any("название — Номер" in ln for ln in rep) is note, rep


@pytest.mark.parametrize("value, good", [("Нет", True), ("Да", False)])
def test_namesakes_in_other_order_are_compared_with_their_own_rows(value, good):
    card = TWIN_CARD[1].replace("| Нет | Нет |", f"| {value} | Нет |") + TWIN_CARD[0]
    rep, ok = _rows(_html(HDR, *TWINS), card)
    assert ok is good and "одноимённые" not in rep, rep
