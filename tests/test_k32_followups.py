"""Замечания З-1…З-3 к сверке теговых упоминаний после правки FB-48 (постановка «Точек»
2026-12-02): граница текста ссылки источника, экранированный тег карточки, подмена тега."""

import pytest

from app.scripts.CI.kitcheck.checks.card_clean import check_source_tag_mentions, source_tag_mentions

SHORT = "[АЛЬФА] Функция выдачи списка"
LONG = "[БЕТА] Функция выдачи списка договоров"


def _defaced(rep):
    return [ln for ln in rep if "дефейс" in ln]


def _missing(rep):
    return [ln for ln in rep if "не найдено" in ln]


# ---------------------------------------------------------------- несрабатывание

@pytest.mark.parametrize("names", [(SHORT, LONG), (LONG, SHORT)])
@pytest.mark.parametrize("kept", [SHORT, LONG])
def test_neighbour_with_other_tag_in_source_is_not_defacement(names, kept):
    rep, ok = check_source_tag_mentions(kept + "\n", "\n".join(names) + "\n")
    assert ok and not _defaced(rep), rep


def test_link_to_longer_name_is_not_short_name_and_not_defacement():
    rep, ok = check_source_tag_mentions(
        "[FUN-CL-02 Функция выдачи списка договоров](fun-cl-02.md)\n", SHORT + "\n" + LONG + "\n")
    assert ok and not _defaced(rep), rep
    assert any(SHORT in ln for ln in _missing(rep)), rep


@pytest.mark.parametrize("form", ["html", "md"])
def test_core_ends_at_source_link_text(form):
    def link(t):
        return (f'<a href="x.md">{t}</a>' if form == "html" else f"[{t}](x.md)")
    name = "[КК_ЛК] Справочник иерархии типов лимитов"
    src = (f"<p>в {link(name)} есть запись, где атрибут</p>\n"
           f"<p>в {link(name)} существует запись, в которой</p>\n")
    assert list(source_tag_mentions(src)) == ["[кк_лк] справочник иерархии типов лимитов"]
    card = "Поле «Тип» [[КК_ЛК] Справочник иерархии типов лимитов](dictionaries.md#x) — третье продолжение\n"
    rep, ok = check_source_tag_mentions(card, src)
    assert ok and rep == [], rep


def test_tag_outside_link_keeps_tail_core():
    src = "<p>см. [КК] Заявка на выпуск карты, далее</p>\n"
    assert list(source_tag_mentions(src)) == ["[кк] заявка на выпуск карты"]


def test_tag_only_link_text_keeps_mention_with_tail_core():
    src = '<p><a href="x.md">[КК_ЛК]</a> Справочник иерархии типов лимитов</p>\n'
    assert list(source_tag_mentions(src)) == ["[кк_лк] справочник иерархии типов лимитов"]
    rep, ok = check_source_tag_mentions("[КК_ЛК] Справочник иерархии типов лимитов\n", src)
    assert ok and rep == [], rep
    rep, ok = check_source_tag_mentions("Справочник иерархии типов лимитов\n", src)
    assert not ok and _defaced(rep), rep


@pytest.mark.parametrize("neighbour", [False, True])
def test_escaped_tag_in_link_text_is_found(neighbour):
    # сосед с тем же началом и другим тегом — группа с общей иглой: сравнение по полному имени
    src = ("<p>группа контролей 1 <a href='c.md'>[КК_ВК] Контроли заявки (back)</a></p>\n"
           + ("<p>см. <a href='l.md'>[КК_ЛК] Контроли заявки (back)</a></p>\n" if neighbour else ""))
    card = "группа контролей 1 [CTL-078 \\[КК_ВК\\] Контроли заявки (back)](../control/README.md)\n"
    rep, ok = check_source_tag_mentions(card, src)
    assert ok and not any("[КК_ВК]" in ln for ln in rep), rep


def test_escaped_tag_outside_link_is_tag_in_place():
    rep, ok = check_source_tag_mentions("\\[КК\\] Заявка на выпуск карты\n",
                                        "[КК] Заявка на выпуск карты\n")
    assert ok and rep == [], rep


def test_foreign_tag_justified_by_source_page_title():
    src = ("---\ntitle: '[КК_ВК] Контроли ЭФ (front)'\n---\n\n"
           "<p>см. <a href='l.md'>[КК_ЛК] Контроли ЭФ (front)</a> группа контролей №2</p>\n")
    card = "---\ntitle: '[КК_ВК] Контроли ЭФ (front)'\n---\n\n# [КК_ВК] Контроли ЭФ (front)\n"
    rep, ok = check_source_tag_mentions(card, src)
    assert ok and not _defaced(rep), rep
    assert any("[КК_ЛК] Контроли ЭФ (front)" in ln for ln in _missing(rep)), rep


def test_foreign_tag_justified_by_extra_page_title_param():
    src = "<p>см. [БЕТА] Функция выдачи списка</p>\n"
    card = "## [ГАММА] Функция выдачи списка договоров\n"
    rep, ok = check_source_tag_mentions(card, src)
    assert not ok and _defaced(rep), rep
    rep, ok = check_source_tag_mentions(
        card, src, known_titles=["[АЛЬФА] Главная", "[ГАММА] Функция выдачи списка договоров"])
    assert ok and not _defaced(rep), rep


def _group_kit(tmp_path, with_extra: bool):
    from app.scripts.CI.kitcheck.checks.card_run import run_check
    docs = tmp_path / "docs"
    fun = docs / "srs/bc-issue/function/client/fun-cl-01.md"
    fun.parent.mkdir(parents=True)
    fun.write_text("---\nid: FUN-CL-01\ntitle: '[АЛЬФА] Главная'\ntype: function\n"
                   "confluence_page_ids: ['111', '222']\n---\n\n# [АЛЬФА] Главная\n\n"
                   "## [ГАММА] Функция выдачи списка договоров\n\nтекст\n", encoding="utf-8")
    conf = tmp_path / "conf"
    conf.mkdir()
    main = conf / "main.md"
    main.write_text("---\ntitle: '[АЛЬФА] Главная'\nconfluence_page_id: '111'\n---\n\n"
                    "<p>см. [БЕТА] Функция выдачи списка</p>\n", encoding="utf-8")
    extra = conf / "extra.md"
    extra.write_text("---\ntitle: '[ГАММА] Функция выдачи списка договоров'\n"
                     "confluence_page_id: '222'\n---\n\nтекст\n", encoding="utf-8")
    rep, _ok = run_check([fun], main, docs_root=docs,
                         amnesty_sources=[extra] if with_extra else None)
    return "\n".join(rep)


def test_foreign_tag_justified_by_extra_page_title_in_group(tmp_path):
    text = _group_kit(tmp_path, with_extra=True)
    assert "К-32 дефейс" not in text, text
    assert "[БЕТА] Функция выдачи списка" in text, text


def test_without_extra_page_same_words_are_defacement(tmp_path):
    text = _group_kit(tmp_path, with_extra=False)
    assert "К-32 дефейс" in text, text


# ---------------------------------------------------------------- срабатывание

def test_tag_swapped_for_tag_unknown_to_source_is_defacement():
    rep, ok = check_source_tag_mentions("[ВК] Заявка на выпуск карты\n", "[КК] Заявка на выпуск карты\n")
    assert not ok and _defaced(rep), rep


def test_tag_removed_is_defacement():
    rep, ok = check_source_tag_mentions("Заявка на выпуск карты\n", "[КК] Заявка на выпуск карты\n")
    assert not ok and _defaced(rep), rep


def test_really_missing_mention_is_warning():
    rep, ok = check_source_tag_mentions("Другой текст\n", "[КК] Заявка на выпуск карты\n")
    assert ok and _missing(rep) and not _defaced(rep), rep


def test_link_boundary_does_not_hide_bare_words_outside_link():
    src = '<p><a href="x.md">[КК_ЛК] Справочник типов лимитов</a> атрибут</p>\n'
    rep, ok = check_source_tag_mentions("в Справочник типов лимитов атрибут\n", src)
    assert not ok and _defaced(rep), rep


def test_foreign_tag_known_to_source_with_other_words_is_defacement():
    src = "[КК] Заявка на выпуск карты\n[ВК] Справочник статусов\n"
    rep, ok = check_source_tag_mentions("[ВК] Заявка на выпуск карты\n[ВК] Справочник статусов\n", src)
    assert not ok and _defaced(rep), rep
