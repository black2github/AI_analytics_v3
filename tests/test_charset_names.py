"""Сторож имён наборов символов в записи «Допустимый алфавит» (постановка прибору 2026-12-02,
поправки «Точек» А–В): перечень — из абзаца «Обозначения» обзора модели данных части, только ⚠."""
from pathlib import Path

import pytest

from app.scripts.CI.kitcheck.checks.charset_names import (
    check_charset_names, classify, declared_sets, elements)

SETS = ("Цифры, Русские буквы, Английские буквы, Английские буквы (верхний регистр), Спец символы, "
        "Знаки препинания")
README = ("---\nid: DM-000\ntitle: 'Модель'\n---\n\n# Модель данных\n\n## Сущности\n\nтекст\n\n"
          "### Обозначения\n\nВ колонках «Обяз.»: **Да** / **Нет**.\n\n"
          f"Запись «Допустимый алфавит» в колонке «Тип» называет стандартные наборы символов: {SETS}. "
          "Состав наборов — в [каталоге наборов](https://example/dictionaries.md#наборы). Символ в "
          "кавычках — отдельный допустимый символ, не набор.\n\n## ER-диаграмма\n\nтекст\n")
DECL = declared_sets(README)


def card(cell: str) -> str:
    return ("---\nid: ENT-001\ntitle: 'Сущность'\ntype: data-model\n---\n\n# ENT-001\n\n"
            "| Атрибут | Тип |\n|---|---|\n" + f"| Имя | Строка (50). Допустимый алфавит: {cell} |\n")


def kit(tmp_path: Path, files: dict, readme=README, part="bc-a") -> Path:
    docs = tmp_path / "docs"
    if readme is not None:
        p = docs / "srs" / part / "data-model" / "README.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(readme, encoding="utf-8")
    for rel, text in files.items():
        p = docs / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return docs


def bad_of(cell: str):
    return [shown for el, _l, shown in elements(cell) if classify(el, DECL) == "bad"]


def test_declared_sets_read_from_designations_paragraph():
    assert DECL == ["Цифры", "Русские буквы", "Английские буквы", "Английские буквы (верхний регистр)",
                    "Спец символы", "Знаки препинания"]


# ---------------------------------------------------------------- несрабатывание

@pytest.mark.parametrize("cell", [
    "цифры, русские буквы",                                         # другой регистр
    "Цифры, Спецсимволы",                                           # имя без пробела
    "Английские буквы (верхний регистр)",                           # имя со скобками из перечня
    "Цифры, 'X', \"-\", «`», ` ` (пробел), '(', ')', ','",           # символы в кавычках
    "Цифры<br>&#39;&#42;&#39; (звездочка)",                          # символ HTML-сущностями
    "0-9<br>a-f<br>A-F",                                             # диапазоны
    "Цифры<br>- (дефис)<br>/, \\ (прямой и обратный слэш)<br>(, ) (скобки)<br>, (запятая)<br>. (точка)",
    "Русские буквы<br>',' (запятая) (согласно информации от 30.05.2023 (ТКС лидов) существуют "
    "нерезиденты, имеющие в имени запятые)",                         # пояснение со скобками и запятыми
    "Цифры<br>Допустимые значения: 1 - главная карта, 0 - дополнительная",  # подпись следом
    "Цифры, Английские буквы, `-` (дефис), ` ` (пробел).",           # точка в конце предложения
    "<br>Цифры<br>Русские буквы<br>Английские буквы",               # через <br>
    "Английские буквы (нижний регистр)",                            # пояснение к имени (решение 02.12)
    "в постановке не задано",                                       # формула канона (поправка А)
    "Цифры, [`0-9`](x.md), ['-'](y.md)",                             # символ и диапазон ссылкой
])
def test_silent_cells(cell):
    assert bad_of(cell) == []
    assert not [el for el, link, _s in elements(cell) if link and classify(el, DECL) == "ok"]


def test_branch_words_after_record_end_it():
    cell = "русские буквы, '-' (дефис),<br>**то** проверка пройдена,<br>**иначе** ошибка"
    assert bad_of(cell) == []
    assert bad_of("**Цифры**, Латиница") == ["Латиница"]   # жирное имя с заглавной — элемент


def test_lowercase_title_without_colon_is_not_record(tmp_path):
    text = ("# Контроли\n\n### CTL-497. Комментарий: допустимый алфавит\n\n"
            "| CTL-497 | Комментарий: допустимый алфавит | x |\n"
            "Если каждый символ входит в допустимый алфавит: цифры, Латиница\n")
    docs = kit(tmp_path, {"srs/bc-a/control/ctl.md": text})
    rep, cnt = check_charset_names(docs)
    assert cnt["records"] == 1 and cnt["bad"] == 1, rep


@pytest.mark.parametrize("line", ["**Допустимый алфавит**: Цифры, Латиница",
                                  "**Допустимый алфавит:** Цифры, Латиница",
                                  "*Допустимый алфавит*: Цифры, Латиница",
                                  "- **допустимый алфавит**: цифры, Латиница"])
def test_bold_label_with_colon_outside_is_record(tmp_path, line):
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": f"# ENT\n\n{line}\n"})
    rep, cnt = check_charset_names(docs)
    assert cnt["records"] == 1 and cnt["bad"] == 1 and any("«Латиница»" in ln for ln in rep), rep


def test_bold_lowercase_title_without_colon_is_not_record(tmp_path):
    docs = kit(tmp_path, {"srs/bc-a/control/ctl.md": "### CTL-497. **Комментарий: допустимый алфавит**\n"
                                                     "| CTL-497 | Комментарий: допустимый алфавит |\n"})
    rep, cnt = check_charset_names(docs)
    assert rep == [] and cnt["records"] == 0, rep


def test_report_shows_quoted_symbol_as_written():
    assert bad_of("цифры, Латиница (`A-Z`)") == ["Латиница (`A-Z`)"]


# Отдельный символ с названием перед скобками — оба порядка равнозначны (решение владельца 02.12,
# постановка «Точек» «отдельный символ с названием перед скобками»): признак по форме, голова не разбирается.

@pytest.mark.parametrize("cell", [
    "дефис (`-`), пробел (` `), запятая (`,`)",                     # три формы с КК
    "дефис ('-')",
    "дефис («-»)",
    "дефис (\"-\")",
    "круглые скобки (`(`, `)`)",                                   # несколько символов
    "скобки ('(' , ')')",
    "амперсанд (`&amp;`)",                                         # HTML-сущность — один знак
    "звёздочка (`\\*`)",                                         # экранирование markdown — один знак
    "`-` (дефис)",                                                 # прежний порядок
    "русские буквы, дефис (`-`),<br>**то** проверка пройдена",
])
def test_symbol_with_name_before_parens_silent(cell):
    assert bad_of(cell) == []


@pytest.mark.parametrize("cell, name", [
    ("Латиница (`A-Z`)", "Латиница (`A-Z`)"),                      # в кавычках не один знак
    ("дефис", "дефис"),                                            # символа в кавычках нет
    ("дефис (минус)", "дефис (минус)"),
    ("дефис (`-` и подобные)", "дефис (`-` и подобные)"),          # в скобках текст
    ("дефис (`-`) короткий", "дефис (`-`) короткий"),              # текст после скобок
    ("дефис (`-`) (`+`)", "дефис (`-`) (`+`)"),                    # две пары скобок
    ("дефис (``)", "дефис (``)"),                                  # пустые кавычки
    ("Латиница", "Латиница"),
])
def test_symbol_with_name_before_parens_still_warns(cell, name):
    assert bad_of(cell) == [name]


def test_declared_name_with_symbol_gloss_stays_ok():
    els = elements("Цифры (`0`)")
    assert [classify(el, DECL) for el, _l, _s in els] == ["ok"]
    linked = elements("[Цифры (`0`)](x.md)")
    assert [(classify(el, DECL), link) for el, link, _s in linked] == [("ok", True)]


def test_list_form_under_record_stops_at_same_level_item(tmp_path):
    form = ("---\nid: SCR-CL-19\ntitle: 'Форма'\ntype: screen-form\n---\n\n# Форма\n\n"
            "- **Поле:**\n  - Допустимый алфавит:\n    - Цифры\n    - Русские буквы\n"
            "  - Отображение по маске: \"XXXX\", где X - цифра\n  - Латиница по смыслу\n\n"
            "Наборы — [Обозначения](../../data-model/README.md#обозначения)\n")
    docs = kit(tmp_path, {"srs/bc-a/screen-form/client/scr-cl-19.md": form})
    rep, cnt = check_charset_names(docs)
    assert cnt["records"] == 1 and cnt["bad"] == 0, rep
    assert rep[0].startswith("✓"), rep


def test_kit_without_records_is_silent_even_without_paragraph(tmp_path):
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": "# ENT\n\nСтрока (50)\n"}, readme="# Модель\n")
    rep, cnt = check_charset_names(docs)
    assert rep == [] and cnt["records"] == 0


def test_record_in_code_block_and_quoted_title_are_not_records(tmp_path):
    text = ("# ENT\n\n```\nДопустимый алфавит: Латиница\n```\n\n"
            "Запись «Допустимый алфавит» — см. [Обозначения](README.md#обозначения).\n"
            "<!-- Допустимый алфавит: Латиница -->\n")
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": text})
    rep, cnt = check_charset_names(docs)
    assert rep == [] and cnt["records"] == 0, rep


def test_part_uses_own_overview_and_root_when_part_has_no_data_model(tmp_path):
    docs = kit(tmp_path, {
        "srs/bc-a/data-model/ent-001.md": card("Цифры"),
        "srs/bc-b/function/fun-01.md": "# FUN\n\nДопустимый алфавит: Цифры\n",
    })
    root = docs / "srs/data-model/README.md"
    root.parent.mkdir(parents=True)
    root.write_text(README, encoding="utf-8")
    rep, cnt = check_charset_names(docs)
    assert cnt["records"] == 2 and cnt["bad"] == 0 and cnt["undeclared_parts"] == 0, rep


def test_link_in_overview_paragraph_is_silent(tmp_path):
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": card("Цифры")})
    rep, cnt = check_charset_names(docs)
    assert cnt["linked"] == 0 and rep[0].startswith("✓"), rep


POINTER = "Наборы — [Обозначения](../data-model/README.md#обозначения)\n"


def test_pointer_missing_outside_data_model_warns_per_part(tmp_path):
    docs = kit(tmp_path, {
        "srs/bc-a/function/fun-01.md": "# F\n\nДопустимый алфавит: Цифры\n\n" + POINTER,
        "srs/bc-a/function/fun-02.md": "# F\n\nДопустимый алфавит: Цифры\n",
        "srs/bc-a/function/fun-03.md": "# F\n\nДопустимый алфавит: Цифры\n",
        "srs/bc-a/data-model/ent-001.md": card("Цифры"),
    })
    rep, cnt = check_charset_names(docs)
    assert cnt["outside_dm"] == 3 and cnt["outside_dm_no_pointer"] == 2
    rows = [ln for ln in rep if "без указателя" in ln and ln.startswith("   ⚠")]
    assert len(rows) == 1 and "с записью «Допустимый алфавит» 3" in rows[0], rep
    assert "fun-02.md" in rows[0] and "fun-03.md" in rows[0] and "fun-01.md" not in rows[0], rep
    assert rep[0].startswith("⚠"), rep


def test_pointer_present_and_data_model_doc_are_silent(tmp_path):
    docs = kit(tmp_path, {
        "srs/bc-a/function/fun-01.md": "# F\n\nДопустимый алфавит: Цифры\n\n" + POINTER,
        "srs/bc-a/data-model/ent-001.md": card("Цифры"),
    })
    rep, cnt = check_charset_names(docs)
    assert cnt["pointer_rows"] == 0 and rep[0].startswith("✓"), rep


def test_part_without_paragraph_gives_one_row_not_two(tmp_path):
    docs = kit(tmp_path, {"srs/bc-a/function/fun-02.md": "# F\n\nДопустимый алфавит: Цифры\n"},
               readme="# Модель\n")
    rep, cnt = check_charset_names(docs)
    sub = [ln for ln in rep if ln.startswith("   ⚠")]
    assert len(sub) == 1 and "перечень наборов не объявлен" in sub[0], rep
    assert cnt["outside_dm_no_pointer"] == 1 and cnt["pointer_rows"] == 0


# ---------------------------------------------------------------- срабатывание

@pytest.mark.parametrize("cell, name", [
    ("Цифры, Латиница", "Латиница"),
    ("<br>Английские буквы в верхнем регистре<br>'-' (дефис)", "Английские буквы в верхнем регистре"),
    ("цифры, дефис, плюс", "дефис"),                               # символ словом без кавычек
    ("русские и английские буквы, ' ' (пробел)", "русские и английские буквы"),  # склейка не разбирается
])
def test_name_outside_list_warns(tmp_path, cell, name):
    assert name in bad_of(cell)
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": card(cell)})
    rep, cnt = check_charset_names(docs)
    assert cnt["bad"] >= 1 and any(f"«{name}»" in ln and "не из перечня" in ln for ln in rep), rep
    assert rep[0].startswith("⚠"), rep


def test_part_without_paragraph_warns_once_and_names_not_checked(tmp_path):
    docs = kit(tmp_path, {
        "srs/bc-a/data-model/ent-001.md": card("Латиница"),
        "srs/bc-a/data-model/ent-002.md": card("Цифры"),
    }, readme="# Модель\n\n### Обозначения\n\nВ колонках «Обяз.»: Да / Нет.\n")
    rep, cnt = check_charset_names(docs)
    lines = [ln for ln in rep if "перечень наборов не объявлен" in ln]
    assert len(lines) == 1 and "записей «Допустимый алфавит» 2" in lines[0], rep
    assert cnt["bad"] == 0 and not any("не из перечня" in ln for ln in rep), rep


def test_paragraph_outside_designations_is_not_a_list(tmp_path):
    readme = README.replace("### Обозначения", "### Прочее")
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": card("Цифры")}, readme=readme)
    rep, cnt = check_charset_names(docs)
    assert cnt["undeclared_parts"] == 1, rep


def test_two_parts_warning_only_for_part_without_paragraph(tmp_path):
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": card("Цифры")})
    other = docs / "srs/bc-b/data-model/README.md"
    other.parent.mkdir(parents=True)
    other.write_text("# Модель\n", encoding="utf-8")
    (docs / "srs/bc-b/data-model/ent-005.md").write_text(card("Цифры"), encoding="utf-8")
    rep, cnt = check_charset_names(docs)
    lines = [ln for ln in rep if "перечень наборов не объявлен" in ln]
    assert len(lines) == 1 and "srs/bc-b" in lines[0], rep


@pytest.mark.parametrize("cell", ["[Цифры](https://example/dictionaries.md#наборы)",
                                  "Русские буквы, [цифры](x.md#y)"])
def test_set_name_as_link_warns(tmp_path, cell):
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": card(cell)})
    rep, cnt = check_charset_names(docs)
    assert cnt["linked"] == 1 and any("имя набора со ссылкой" in ln for ln in rep), rep


def test_verdict_untouched(tmp_path):
    from app.scripts.CI import selfcheck
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": card("Латиница")})
    rep, ok = selfcheck._kc_charset_names(type("C", (), {"docs": docs})())
    assert ok is True and any("Латиница" in ln for ln in rep), rep


# ------------------------------------------- пункт списка внутри ячейки (постановка «Точек» 03.12)

@pytest.mark.parametrize("mark", ["-", "*", "+", "•"])
def test_list_item_marker_in_cell_is_not_part_of_name(mark):
    cell = f"<br>{mark} Цифры<br>{mark} Русские буквы<br>{mark} Спец символы"
    assert [el for el, _l, _s in elements(cell)] == ["Цифры", "Русские буквы", "Спец символы"]
    assert bad_of(cell) == []


@pytest.mark.parametrize("cell", ["<br>- Цифры<br>- \"_\" (подчёркивание)",
                                  "<br>- Цифры<br>- '_' (подчёркивание)",
                                  "<br>- Цифры<br>- подчёркивание ('_')"])
def test_list_item_with_single_symbol_silent(cell):
    assert bad_of(cell) == []


def test_list_item_name_outside_list_warns_without_marker(tmp_path):
    cell = "<br>- Цифры<br>- Латиница"
    assert bad_of(cell) == ["Латиница"]
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": card(cell)})
    rep, cnt = check_charset_names(docs)
    assert cnt["bad"] == 1 and any("не из перечня: «Латиница» (" in ln for ln in rep), rep


def test_list_item_name_as_link_warns(tmp_path):
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md":
                          card("<br>- [Цифры](https://example/dictionaries.md#наборы)")})
    rep, cnt = check_charset_names(docs)
    assert cnt["linked"] == 1 and any("имя набора со ссылкой: «Цифры»" in ln for ln in rep), rep


@pytest.mark.parametrize("cell, kept", [
    ("<br>-Цифры", "-Цифры"),                  # знак без пробела
    ("Цифры<br>-", "-"),                       # текста следом нет
    ("Цифры<br>+ ", "+"),
    ("Цифры, - , +", "-"),                     # знак не в начале сегмента
])
def test_marker_not_stripped(cell, kept):
    assert kept in [el for el, _l, _s in elements(cell)]


# ------------------------------------ абзац о наборах вне «Обозначений» (постановка «Точек» 03.12)

def _undeclared_row(tmp_path, readme):
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": card("Латиница")}, readme=readme)
    rep, cnt = check_charset_names(docs)
    rows = [ln for ln in rep if "перечень наборов не объявлен" in ln]
    assert len(rows) == 1 and cnt["undeclared_parts"] == 1 and cnt["bad"] == 0, rep
    return rows[0]


def test_paragraph_under_other_heading_named_in_row(tmp_path):
    row = _undeclared_row(tmp_path, README.replace("### Обозначения", "### Обозначения ограничений"))
    assert row == ("   ⚠ srs/bc-a: перечень наборов не объявлен — записей «Допустимый алфавит» 1; абзац о "
                   "наборах в srs/bc-a/data-model/README.md стоит вне раздела «Обозначения» (под заголовком "
                   "«Обозначения ограничений») — нужен раздел с заголовком «Обозначения»; имена не сверялись")


def test_paragraph_before_first_heading(tmp_path):
    para = README.split("### Обозначения\n\n", 1)[1].split("\n\n## ER", 1)[0]
    row = _undeclared_row(tmp_path, "---\nid: DM-000\n---\n\n" + para + "\n\n# Модель данных\n\nтекст\n")
    assert "(до первого заголовка)" in row, row


def test_no_paragraph_row_unchanged(tmp_path):
    row = _undeclared_row(tmp_path, "# Модель\n\n### Обозначения\n\nВ колонках «Обяз.»: Да / Нет.\n")
    assert row == ("   ⚠ srs/bc-a: перечень наборов не объявлен — записей «Допустимый алфавит» 1, абзаца в "
                   "«Обозначениях» srs/bc-a/data-model/README.md нет; имена не сверялись")


def test_paragraph_in_designations_declared_no_row(tmp_path):
    docs = kit(tmp_path, {"srs/bc-a/data-model/ent-001.md": card("Цифры")})
    rep, cnt = check_charset_names(docs)
    assert cnt["undeclared_parts"] == 0 and rep[0].startswith("✓"), rep


@pytest.mark.parametrize("wrap", [("```text\n", "\n```"), ("<!--\n", "\n-->")])
def test_paragraph_in_code_or_comment_gives_old_row(tmp_path, wrap):
    para = README.split("### Обозначения\n\n", 1)[1].split("\n\n## ER", 1)[0]
    readme = "# Модель\n\n### Прочее\n\n" + wrap[0] + para + wrap[1] + "\n"
    row = _undeclared_row(tmp_path, readme)
    assert "абзаца в «Обозначениях»" in row and "вне раздела" not in row, row


def test_paragraph_in_frontmatter_ignored(tmp_path):
    para = README.split("### Обозначения\n\n", 1)[1].split("\n\n## ER", 1)[0]
    readme = "---\nid: DM-000\nnote: >\n  " + para.replace("\n", " ") + "\n---\n\n# Модель\n"
    row = _undeclared_row(tmp_path, readme)
    assert "вне раздела" not in row, row
