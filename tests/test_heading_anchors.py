# tests/test_heading_anchors.py
"""Якорь заголовка с повторными дефисами (19.12.2026): GitLab их не схлопывает — «ТР-05 — Маршрут» →
«тр-05--маршрут». Прежняя форма ссылки («#тр-05-маршрут») в GitLab не работает, о ней предупреждает
selfcheck; связи матрицы и отказ --drop-sources она не теряет, yo_fix пишет на её место верный якорь."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import matrix_sync as ms  # noqa: E402
import yo_fix as yf  # noqa: E402
from kitcheck.md import gitlab_slug  # noqa: E402
from tests.test_matrix_sync import fm, kit, w  # noqa: E402

RULES = "srs/business-rules.md"


# якоря прочитаны со страниц gitlab.gboteam.ru 19.12.2026 (матрицы двух сервисов, шаблоны канона)
@pytest.mark.parametrize("heading, anchor", [
    ("Покрытие: API ↔ SRS", "покрытие-api--srs"),
    ("Покрытие: функции → артефакты", "покрытие-функции--артефакты"),
    ("Матрица трассировки — комплект «СУЗ»", "матрица-трассировки--комплект-суз"),
    ("Асинхронные операции (MQ / Kafka)", "асинхронные-операции-mq--kafka"),
    ("reverse / forward / sync", "reverse--forward--sync"),
    ("5. Связи: вызовы контрактов (CALL-EXT / CALL-INT) ↔ процессы",
     "5-связи-вызовы-контрактов-call-ext--call-int--процессы"),
    ("3.1. REST — клиентский контур", "31-rest--клиентский-контур"),
    ("Шаблон: docs/README.md (вход в комплект сервиса)", "шаблон-docsreadmemd-вход-в-комплект-сервиса"),
    ("README каталога (INTC-000)", "readme-каталога-intc-000"),
    # ссылка, в тексте которой есть скобки: остаётся весь текст, путь файла в якорь не входит
    ("Сущность [ENT-023 [КК_ЛК] Лимит по карте](../data-model/ent-023-card-limit.md)",
     "сущность-ent-023-кк_лк-лимит-по-карте"),
    ("Сущность [ENT-019 [КК_ЛК] Заявка на управление лимитами по карте]"
     "(../data-model/ent-019-limit-management-request.md)",
     "сущность-ent-019-кк_лк-заявка-на-управление-лимитами-по-карте"),
    # «<…>» в обратных кавычках — текст
    ("Каркас `_meta/skills/<name>.md`", "каркас-_metaskillsnamemd"),
    ("Шаблон `.cursor/commands/<name>.md`", "шаблон-cursorcommandsnamemd"),
    ("Шаблон `.claude/skills/<name>/SKILL.md`", "шаблон-claudeskillsnameskillmd"),
    # кириллица в угловых скобках — текст, латиница — тег
    ("MSG-1. «Удаление <Роль>»", "msg-1-удаление-роль"),
    ("MAP-39 (ранее FLD-39). «Продукты в действующей доверенности .<Код продукта>»",
     "map-39-ранее-fld-39-продукты-в-действующей-доверенности-код-продукта"),
    ("MAP-40 (ранее FLD-40). «Продукты в действующей доверенности .<Наименование продукта>»",
     "map-40-ранее-fld-40-продукты-в-действующей-доверенности-наименование-продукта"),
    ("MAP-48 (ранее FLD-48). «[Сотрудники] Продукты в доверенности в заявке на доступ сотрудника .<Код продукта>»",
     "map-48-ранее-fld-48-сотрудники-продукты-в-доверенности-в-заявке-на-доступ-сотрудника-код-продукта"),
    ("сотрудника - Действующая", "сотрудника---действующая"),
    ('Заявка. <Тип документа> = "USER_ESK_EDIT" и <Отозвать действующую продуктовую доверенность> (вых. параметр)',
     "заявка-тип-документа--user_esk_edit-и-отозвать-действующую-продуктовую-доверенность-вых-параметр"),
    ("README папки АС (EXTINT-<AS>-000)", "readme-папки-ас-extint--000")])
def test_anchor_is_the_one_gitlab_builds(heading, anchor):
    assert gitlab_slug(heading) == anchor


def test_tag_in_code_is_text_and_tag_outside_is_not():
    assert gitlab_slug("Поле `<b>` и <b>текст</b>") == "поле-b-и-текст"


def test_escaped_brackets_in_the_link_text():
    assert gitlab_slug("[CALL-INT-010 \\[КК_БК\\] Клиент](x.md)") == "call-int-010-кк_бк-клиент"


@pytest.mark.parametrize("heading, anchor", [
    ("B-2. «Удалить<br>(Корзина)»", "b-2-удалитькорзина"),                  # HTML-тег вне кода
    ('<a id="fld-1"></a>FLD-1. «Все (n)»', "fld-1-все-n"),
    ("Итог </b>: <!-- пометка -->сумма", "итог--сумма"),
    ("[FUN-CL-01](fun-cl-01.md) и [`а`](b.md)", "fun-cl-01-и-а"),
    ("[ЭП] Подпись [FUN-CL-01](fun-cl-01.md)", "эп-подпись-fun-cl-01"),
    ("Подпись `код без пары <br>", "подпись-код-без-пары-")])
def test_other_headings_are_read_as_before(heading, anchor):
    assert gitlab_slug(heading) == anchor


def linked(tmp_path: Path, anchor: str, rules: str = "### BR-05 — Маршрут\n\nтекст\n") -> set:
    """ID, на которые ссылается функция; ссылка — без ID в тексте, цель узнаётся только по якорю."""
    docs = kit(tmp_path)
    w(docs / RULES, fm("BR-000", "business-rules", "Правила") + rules)
    p = docs / "srs/function/fun-cl-01.md"
    w(p, p.read_text(encoding="utf-8") + f"\nПо [правилу маршрута](../business-rules.md#{anchor}).\n")
    return ms.Kit(docs, docs / ms.MATRIX).out["FUN-CL-01"]


@pytest.mark.parametrize("anchor", ["br-05--маршрут", "br-05-маршрут"])
def test_relation_is_found_by_both_forms_of_the_anchor(tmp_path, anchor):
    assert "BR-05" in linked(tmp_path, anchor)


def test_exact_anchor_wins_over_the_collapsed_form(tmp_path):
    got = linked(tmp_path, "br-05-маршрут", "### BR-05 — Маршрут\n\n### BR-05-маршрут\n")
    assert "BR-05" in got
    k = ms.Kit(tmp_path / "docs", tmp_path / "docs" / ms.MATRIX)
    amap = k.anchor_id[(tmp_path / "docs" / RULES).resolve()]
    assert set(amap) == {"br-05--маршрут", "br-05-маршрут"}


def test_unknown_anchor_gives_no_id(tmp_path):
    assert "BR-05" not in linked(tmp_path, "br-05-другое")


@pytest.mark.parametrize("anchor, found", [
    ("источники-миграции-страницы--артефакты", 1), ("источники-миграции-страницы-артефакты", 1),
    ("источники-миграции", 0)])
def test_links_to_the_section_are_found_by_both_forms(tmp_path, anchor, found):
    docs = kit(tmp_path)
    m = docs / ms.MATRIX
    body = "## Источники миграции: страницы → артефакты\n\nтекст\n"
    sec = SimpleNamespace(start=0, end=body.count("\n"))
    w(docs / "srs/note.md", f"# Н\n\n[источники](../{ms.MATRIX}#{anchor})\n")
    assert len(ms.section_links(docs, m, sec, body)) == found


def test_yo_fix_writes_the_right_anchor_for_both_forms():
    ch = yf.anchor_changes("## Счет — клиент\n", "## Счёт — клиент\n")
    assert ch == {"счет--клиент": "счёт--клиент", "счет-клиент": "счёт--клиент"}
    out, n = yf.rewrite_anchor_links("[а](x.md#счет--клиент) [б](x.md#счет-клиент)\n", "y.md", {"x.md": ch})
    assert n == 2 and out == "[а](x.md#счёт--клиент) [б](x.md#счёт--клиент)\n"


def test_yo_fix_keeps_the_anchor_of_another_heading():
    # «#счет-клиент» — якорь своего заголовка, который правка не меняет
    ch = yf.anchor_changes("## Счет — клиент\n## Счет-клиент\n", "## Счёт — клиент\n## Счет-клиент\n")
    assert ch == {"счет--клиент": "счёт--клиент"}
