# -*- coding: utf-8 -*-
"""Сверка базового контракта с источником: три ложных брака (постановка «Точек» 2026-11-18, шаг 2.57
КК; приёмка предложения 18.11). Норма — шаблон contract-call.md, раздел A: в базовом контракте только
то, что задаёт владелец системы; содержимое потребителя — дословно в его карточке вызова (--call).

А — слова тегового упоминания без тега в контракте: имя параметра владельца целыми ячейками, упоминание
    с тегом — в карточке вызова (EXTINT-F1-064 / CALL-EXT-021, EXTINT-ESK-016 / CALL-EXT-031);
Б — тяжёлая ячейка паспорта, вынесенная в карточку вызова целиком («Привилегии» F1-064, «Где
    используется» ESK-016, EFR-001);
В — сегмент пути <item> (безымянный элемент массива), записанный в источнике текстом &lt;item&gt;
    (ESK-016, 45 путей из 177)."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "scripts" / "CI"))

from kitcheck.checks.card_clean import check_source_tag_mentions  # noqa: E402
from kitcheck.checks.card_passport import check_heavy_pair_structure  # noqa: E402
from kitcheck.columns import validate_columns  # noqa: E402
from kitcheck.core import is_soft_signal  # noqa: E402

# ---------------------------------------------------------------- класс А
SRC_A = ("<table>\n<tr><th>Код параметра</th><th>Наименование</th><th>Описание</th></tr>\n"
         "<tr><td>Req/CardProduct</td>\n<td>Карточный продукт</td>\n<td></td></tr>\n"
         "<tr><td>Req/CardProduct/Code</td>\n<td>Код карточного продукта</td>\n"
         "<td>Согласно <a href=\"../m/[КК_ВК]-Карточный-продукт.md\">[КК_ВК] Карточный продукт</a>. "
         "Соответствует реквизиту \"Код карточного продукта\"</td></tr>\n</table>\n")
BASE_A = ("---\nid: EXTINT-F1-064\ntype: external-integration\n---\n\n"
          "| Код параметра | Наименование параметра | Тип |\n|---|---|---|\n"
          "| `Req/CardProduct` | Карточный продукт | CardProductType |\n"
          "| `Req/CardProduct/Code` | Код карточного продукта | string |\n")
CALL_A = ("---\nid: CALL-EXT-021\ntype: contract-call\n---\n\n"
          "| Параметр | Правило |\n|---|---|\n"
          "| Req/CardProduct/Code | Согласно «[КК_ВК] Карточный продукт». Соответствует реквизиту "
          "\"Код карточного продукта\" |\n")
CALLS_A = [("call-ext-021.md", CALL_A)]


def test_a_owner_name_cells_with_call_is_info():
    rep, ok = check_source_tag_mentions(BASE_A, SRC_A, call_texts=CALLS_A)
    assert ok, rep
    assert not any("дефейс" in r for r in rep), rep
    line = next(r for r in rep if r.startswith("i теговые упоминания потребителя"))
    assert "«[КК_ВК] Карточный продукт» (call-ext-021.md)" in line and ": 1 —" in line, line


def test_a_without_call_still_defeis():
    # НЕсрабатывание: без --call — дефейс как прежде
    rep, ok = check_source_tag_mentions(BASE_A, SRC_A)
    assert not ok and any("К-32 дефейс" in r for r in rep), rep


def test_a_call_card_without_tagged_mention_still_defeis():
    # НЕсрабатывание: в карточке вызова упоминания с тегом нет
    call = [("call-ext-021.md", CALL_A.replace("[КК_ВК] ", ""))]
    rep, ok = check_source_tag_mentions(BASE_A, SRC_A, call_texts=call)
    assert not ok and any("К-32 дефейс" in r for r in rep), rep


def test_a_bare_words_in_prose_still_defeis():
    # НЕсрабатывание (образец EXTINT-TESSA-009): тег снят из прозы контракта — не целая ячейка
    base = BASE_A + "\nJSON формируется на основе атрибутов сущности Карточный продукт.\n"
    rep, ok = check_source_tag_mentions(base, SRC_A, call_texts=CALLS_A)
    assert not ok and any("К-32 дефейс" in r for r in rep), rep
    assert not any(r.startswith("i теговые упоминания потребителя") for r in rep), rep


def test_a_no_bare_cell_in_source_still_defeis():
    # НЕсрабатывание: в источнике нет целой ячейки без тега с теми же словами
    src = SRC_A.replace("<td>Карточный продукт</td>", "<td>Продукт карты</td>")
    rep, ok = check_source_tag_mentions(BASE_A, src, call_texts=CALLS_A)
    assert not ok and any("К-32 дефейс" in r for r in rep), rep


def test_a_contract_cell_differs_from_source_cell_still_defeis():
    # НЕсрабатывание: ячейка контракта «Карточный продукт клиента» — в источнике такой ячейки нет
    base = BASE_A.replace("| Карточный продукт |", "| Карточный продукт клиента |")
    rep, ok = check_source_tag_mentions(base, SRC_A, call_texts=CALLS_A)
    assert not ok and any("К-32 дефейс" in r for r in rep), rep


# ---------------------------------------------------------------- класс Б
PRIV = ["Вызывающий метод пользователь должен иметь привилегию на просмотр счетов клиента",
        "Привилегия выдаётся администратором организации по заявке клиента банка",
        "Без привилегии метод возвращает ошибку доступа с кодом отказа в ответе"]
SRC_B = ("<table>\n<tr><th>Система</th><td>РКО Ф1</td></tr>\n"
         "<tr><th>Привилегии</th><td><ul>" + "".join(f"<li>{x}</li>" for x in PRIV) + "</ul></td></tr>\n"
         "</table>\n")
BASE_B = "---\nid: EXTINT-F1-064\ntype: external-integration\n---\n\n## 1. Паспорт\n\nСистема: РКО Ф1.\n"
CALL_B = ("---\nid: CALL-EXT-021\ntype: contract-call\n---\n\n## Привилегии\n\n"
          + "".join(f"- {x}\n" for x in PRIV))
CALLS_B = [("call-ext-021.md", CALL_B)]


def test_b_heavy_cell_in_call_card_is_info():
    rep, ok = check_heavy_pair_structure(BASE_B, SRC_B, call_texts=CALLS_B)
    assert ok, rep
    line = next(r for r in rep if r.startswith("i тяжёлая ячейка паспорта — в карточке вызова"))
    assert "«Привилегии» (call-ext-021.md)" in line and ": 1 —" in line, line


def test_b_without_call_still_flagged():
    # НЕсрабатывание: без --call — ✗ как прежде
    rep, ok = check_heavy_pair_structure(BASE_B, SRC_B)
    assert not ok and any("тяжёлых пар расходится" in r for r in rep), rep


def test_b_partial_in_call_card_still_flagged():
    # НЕсрабатывание: в карточке вызова только первый пункт — не все пробы
    call = [("call-ext-021.md", CALL_B.split("- " + PRIV[1])[0])]
    rep, ok = check_heavy_pair_structure(BASE_B, SRC_B, call_texts=call)
    assert not ok and any("тяжёлых пар расходится" in r for r in rep), rep
    assert not any(r.startswith("i тяжёлая ячейка паспорта — в карточке вызова") for r in rep), rep


def test_b_partly_in_contract_judged_as_before():
    # НЕсрабатывание: проба найдена в контракте — ячейка судится профилем, вынос не засчитывается
    base = BASE_B + "\n" + PRIV[0] + " " + PRIV[1] + "\n"
    rep, ok = check_heavy_pair_structure(base, SRC_B, call_texts=CALLS_B)
    assert not any(r.startswith("i тяжёлая ячейка паспорта — в карточке вызова") for r in rep), rep


# -------------------------------------------- точки вызова нескольких потребителей (2026-12-15)
INTRO = "Сообщения этого раздела используются в следующих процессах сервисов:"
P_ALFA = "[АЛЬФА] Создать заявку на выдачу пропуска во внешней системе (70)"
P_OLD = "[БЕТА] Создать заявку на продление пропуска во внешней системе (70) (Этап 1)"
P_BETA = "[БЕТА] Создать заявку на продление пропуска во внешней системе (70)"


def _src_points(*points, intro=INTRO, tail=""):
    return ("<table>\n<tr><th>Система</th><td>Бюро пропусков</td></tr>\n<tr><th>Где используется</th><td>"
            f"<p>{intro}</p><ul>" + "".join(f'<li>"<a href="p{k}.md">{x}</a>".</li>'
                                            for k, x in enumerate(points))
            + f"</ul>{tail}</td></tr>\n</table>\n")


SRC_P = _src_points(P_ALFA, P_OLD, P_BETA)
BASE_P = ("---\nid: EXTINT-BP-001\ntype: external-integration\n---\n\n## 1. Паспорт\n\n"
          "| Поле | Значение |\n|---|---|\n"
          "| Где используется | Потребители — в разделе «Потребители» и в docs сервисов |\n\n"
          "## Потребители\n\n| Сервис | Карточка вызова |\n|---|---|\n"
          "| alfa | CALL-EXT-001 |\n| beta | CALL-EXT-002 |\n| beta | CALL-EXT-003 |\n")


def _call(body):
    return "---\nid: CALL-EXT-001\ntype: contract-call\n---\n\n# CALL-EXT-001. Вызов\n\n" + body


# название без тега и с ID карточки впереди, ячейкой таблицы
CARD_ALFA = ("alfa.md", _call("| Процесс | Шаг |\n|---|---|\n| [PROC-005. Создать заявку на выдачу пропуска во "
                              "внешней системе (70)](../proc-005.md) | 2 |\n"))
CARD_BETA = ("beta.md", _call(f"### Где используется\n\n{INTRO}\n\n- {P_OLD}.\n"))
CARD_BETA2 = ("beta2.md", _call(f"- [{P_BETA}](../proc-026.md).\n"))


def _points(src, calls, base=BASE_P):
    rep, ok = check_heavy_pair_structure(base, src, call_texts=calls)
    info = [r for r in rep if r.startswith("i точки вызова ячейки паспорта — в карточках вызова")]
    lost = [r for r in rep if r.startswith("точки вызова ячейки «")]
    return ok, info, lost, rep


def test_points_spread_over_three_cards_is_info():
    ok, info, lost, rep = _points(SRC_P, [CARD_ALFA, CARD_BETA, CARD_BETA2])
    assert ok and not lost and len(info) == 1, rep
    assert "«Где используется», точек 3" in info[0], info
    assert f"„{P_ALFA}“ (alfa.md)" in info[0] and f"„{P_BETA}“ (beta2.md)" in info[0], info


def test_points_lost_point_hidden_in_longer_name_is_named():
    # действующая точка удалена, рядом осталась точка с тем же началом названия
    ok, info, lost, rep = _points(SRC_P, [CARD_ALFA, CARD_BETA])
    assert not ok and not info and len(lost) == 1, rep
    assert (f"точка вызова „{P_BETA}“ не найдена ни в одной из 2 переданных карточек вызова"
            in lost[0]) and "✗ НИЖЕ ПОРОГА" in lost[0], lost
    assert P_OLD not in lost[0] and P_ALFA not in lost[0], lost


def test_points_consumer_card_not_passed_all_lost_named():
    ok, _info, lost, rep = _points(SRC_P, [CARD_BETA])
    assert not ok and P_ALFA in lost[0] and f"„{P_BETA}“" in lost[0], rep


def test_points_without_call_still_flagged():
    rep, ok = check_heavy_pair_structure(BASE_P, SRC_P)
    assert not ok and any("тяжёлых пар расходится" in r for r in rep), rep
    assert not any("точка вызова" in r for r in rep), rep


def test_points_foreign_tag_not_counted():
    foreign = ("alfa.md", _call("- " + P_ALFA.replace("[АЛЬФА]", "[ГАММА]") + "\n"))
    ok, _info, lost, rep = _points(SRC_P, [foreign, CARD_BETA, CARD_BETA2])
    assert not ok and f"„{P_ALFA}“" in lost[0] and "БЕТА" not in lost[0], rep


def test_points_equal_without_tag_need_own_element():
    name = "Отправить запрос во внешнюю систему на выдачу пропуска сотруднику"
    src = _src_points(f"[АЛЬФА] {name}", f"[БЕТА] {name}")
    intro = ("i.md", _call(INTRO + "\n"))
    bare = ("a.md", _call(f"- {name}\n\n| Процесс | Шаг |\n|---|---|\n| PROC-001. {name} | 2 |\n"))
    # элемент без тега один на карточку: второй пункт не засчитан, даже если название стоит дважды
    ok, _i, lost, rep = _points(src, [intro, bare])
    assert not ok and lost[0].count("точка вызова „") == 1, rep
    # второй — в другой карточке без тега
    ok, info, _l, rep = _points(src, [intro, bare, ("b.md", bare[1])])
    assert ok and "(a.md)" in info[0] and "(b.md)" in info[0], rep
    # второй — по своему тегу
    ok, info, _l, rep = _points(src, [intro, bare, ("b.md", _call(f"- [БЕТА] {name}\n"))])
    assert ok and f"„[АЛЬФА] {name}“ (a.md)" in info[0] and f"„[БЕТА] {name}“ (b.md)" in info[0], rep


def test_points_paragraph_before_and_after_list_required():
    calls = [CARD_ALFA, ("beta.md", CARD_BETA[1].replace(INTRO, "")), CARD_BETA2]
    ok, _i, lost, rep = _points(SRC_P, calls)
    assert not ok and f"абзац „{INTRO}“ не найден ни в одной из 3" in lost[0], rep
    src = _src_points(P_ALFA, P_OLD, P_BETA, tail="<p>Кроме заявок на гостевые пропуска.</p>")
    ok, _i, lost, rep = _points(src, [CARD_ALFA, CARD_BETA, CARD_BETA2])
    assert not ok and "абзац „Кроме заявок на гостевые пропуска“" in lost[0], rep


def test_points_only_in_code_comment_or_heading_not_counted():
    for body in (f"```text\n{P_BETA}\n```\n", f"<!-- {P_BETA} -->\n", f"### {P_BETA}\n"):
        ok, _i, lost, rep = _points(SRC_P, [CARD_ALFA, CARD_BETA, ("beta2.md", _call(body))])
        assert not ok and f"„{P_BETA}“" in lost[0], (body, rep)


def test_points_description_split_between_cards_still_flagged():
    # НЕсрабатывание: пункты — описание владельца, не ссылки; разорвано между карточками — ✗ как прежде
    calls = [("a.md", _call(f"- {PRIV[0]}\n")), ("b.md", _call(f"- {PRIV[1]}\n- {PRIV[2]}\n"))]
    ok, info, lost, rep = _points(SRC_B, calls, base=BASE_B)
    assert not ok and not info and not lost, rep
    assert any("тяжёлых пар расходится" in r for r in rep), rep


def test_points_item_with_text_beside_link_still_flagged():
    # НЕсрабатывание: у пункта есть текст вне ссылки — не перечень точек
    src = SRC_P.replace('</a>".</li><li>', '</a>" — шаг 3 процесса.</li><li>', 1)
    ok, info, lost, rep = _points(src, [CARD_ALFA, CARD_BETA, CARD_BETA2])
    assert not ok and not info and not lost, rep


def test_points_inner_quotes_kept_in_message():
    # кавычка в конце названия — часть названия, в сообщении остаётся парной
    name = '[БЕТА] ЭФ Клиента "Список действующих пропусков"'
    ok, _i, lost, rep = _points(_src_points(P_ALFA, name), [CARD_ALFA, CARD_BETA])
    assert not ok and f"точка вызова „{name}“ не найдена" in lost[0], rep
    ok, _i, _l, rep = _points(_src_points(P_ALFA, name),
                              [CARD_ALFA, CARD_BETA, ("c.md", _call(f"- [{name}](../scr-1.md).\n"))])
    assert ok, rep


def test_points_whole_cell_in_one_card_keeps_old_line():
    one = ("one.md", _call(f"{INTRO}\n\n- \"{P_ALFA}\".\n- \"{P_OLD}\".\n- \"{P_BETA}\".\n"))
    ok, info, _l, rep = _points(SRC_P, [one])
    assert ok and not info, rep
    assert any(r.startswith("i тяжёлая ячейка паспорта — в карточке вызова: 1") for r in rep), rep


def test_points_cli_code_and_visibility(tmp_path):
    files = {"base.md": BASE_P, "src.md": SRC_P}
    files.update({n: t for n, t in (CARD_ALFA, CARD_BETA, CARD_BETA2)})
    for n, t in files.items():
        (tmp_path / n).write_text(t, encoding="utf-8")

    def run(*calls):
        cmd = [sys.executable, str(ROOT / "app/scripts/CI/normalize_tables.py"), "--check",
               str(tmp_path / "base.md"), "--source", str(tmp_path / "src.md")]
        for c in calls:
            cmd += ["--call", str(tmp_path / c)]
        r = subprocess.run(cmd, capture_output=True, cwd=str(ROOT),
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        return r.returncode, (r.stdout + r.stderr).decode("utf-8")

    _rc, out = run("alfa.md", "beta.md", "beta2.md")
    assert "i точки вызова ячейки паспорта — в карточках вызова" in out and "тяжёлых пар" not in out, out
    rc, out = run("alfa.md", "beta.md")
    assert rc == 2 and f"точка вызова „{P_BETA}“ не найдена" in out, out


# ------------------------------------ потеря между пробами: ячейка сверяется всеми блоками (2026-12-15)
LONG = ["Метод возвращает перечень действующих пропусков сотрудника организации",
        "В ответ попадают только пропуска со сроком действия не раньше текущей даты",
        "Гостевые пропуска метод возвращает отдельным блоком после основных",
        "Запрос выполняется не чаще одного раза в минуту для одной организации",
        "При недоступности бюро пропусков метод возвращает код временной ошибки"]
SRC_L = SRC_B.replace("".join(f"<li>{x}</li>" for x in PRIV), "".join(f"<li>{x}</li>" for x in LONG))


def _long_card(skip=None, name="long.md"):
    return name, _call("".join(f"- {x}\n" for x in LONG if x != skip))


def test_blocks_all_in_one_card_is_info():
    rep, ok = check_heavy_pair_structure(BASE_B, SRC_L, call_texts=[_long_card()])
    assert ok and any(r.startswith("i тяжёлая ячейка паспорта — в карточке вызова: 1 — «Привилегии» (long.md)")
                      for r in rep), rep


def test_blocks_lost_between_probes_is_named():
    # последний пункт не попадает ни в одну из трёх проб: прежняя сверка печатала «в карточке все»
    rep, ok = check_heavy_pair_structure(BASE_B, SRC_L, call_texts=[_long_card(skip=LONG[-1])])
    line = next(r for r in rep if "✗ НИЖЕ ПОРОГА" in r)
    assert not ok and "«Привилегии» стоит в long.md не целиком" in line and f"„{LONG[-1]}“" in line, rep
    assert LONG[0] not in line and not any(r.startswith("i тяжёлая ячейка") for r in rep), rep


def test_blocks_lost_one_hidden_in_longer_item_is_named():
    # потерянный пункт — начало другого, более длинного пункта карточки
    name, text = _long_card(skip=LONG[-1])
    rep, ok = check_heavy_pair_structure(BASE_B, SRC_L,
                                         call_texts=[(name, text + f"- {LONG[-1]} (прежняя редакция)\n")])
    assert not ok and any(f"„{LONG[-1]}“" in r for r in rep), rep


def test_blocks_one_stands_in_contract_is_info():
    # НЕсрабатывание: пункт не потерян — он в самом контракте, остальное в карточке вызова;
    # место пункта в ячейке безразлично
    for x in LONG[2:]:
        rep, ok = check_heavy_pair_structure(BASE_B + f"\n- {x}\n", SRC_L, call_texts=[_long_card(skip=x)])
        assert ok and any("«Привилегии» (long.md)" in r for r in rep), (x, rep)


def test_blocks_neither_in_card_nor_in_contract_is_named():
    # один пункт стоит в контракте, другого нет ни там, ни там — назван только он
    card = ("long.md", _call("".join(f"- {x}\n" for x in LONG if x not in (LONG[3], LONG[4]))))
    rep, ok = check_heavy_pair_structure(BASE_B + f"\n- {LONG[3]}\n", SRC_L, call_texts=[card])
    line = next(r for r in rep if "✗ НИЖЕ ПОРОГА" in r)
    assert not ok and f"„{LONG[4]}“" in line and LONG[3] not in line, rep


def test_blocks_naming_threshold_changes_text_not_verdict():
    # пробы не проходят (первых пунктов нет): половина и больше — блоки названы, меньше — общая строка
    def run(*kept):
        return check_heavy_pair_structure(
            BASE_B, SRC_L, call_texts=[("part.md", _call("".join(f"- {x}\n" for x in kept)))])

    rep, ok = run(*LONG[2:])
    assert not ok and any("стоит в part.md не целиком" in r and f"„{LONG[0]}“" in r and f"„{LONG[1]}“" in r
                          for r in rep), rep
    rep, ok = run(*LONG[3:])
    assert not ok and any("расходится с эталоном конвертера ×1" in r for r in rep), rep
    assert not any("не целиком" in r for r in rep), rep


def test_blocks_torn_between_two_cards_still_flagged():
    calls = [("a.md", _call("".join(f"- {x}\n" for x in LONG[:3]))),
             ("b.md", _call("".join(f"- {x}\n" for x in LONG[3:])))]
    rep, ok = check_heavy_pair_structure(BASE_B, SRC_L, call_texts=calls)
    assert not ok and any("тяжёлых пар расходится" in r for r in rep), rep


def test_points_lost_between_probes_in_one_card_is_named():
    # перечень ссылок в одной карточке без последней точки
    names = [f"[БЕТА] {x}" for x in LONG]
    card = ("one.md", _call(INTRO + "\n\n" + "".join(f'- "{x}".\n' for x in names[:-1])))
    ok, _i, lost, rep = _points(_src_points(*names), [card])
    assert not ok and f"точка вызова „{names[-1]}“ не найдена" in lost[0], rep
    assert not any(r.startswith("i тяжёлая ячейка") for r in rep), rep


def test_points_named_in_contract_table_still_lost():
    # точка исчезла из карточки потребителя, её название стоит в таблице «Потребители» контракта
    for name in (P_BETA, P_BETA.replace("[БЕТА] ", "")):
        base = BASE_P.replace("| beta | CALL-EXT-003 |", f"| beta | {name} |")
        assert base != BASE_P
        ok, info, lost, rep = _points(SRC_P, [CARD_ALFA, CARD_BETA], base=base)
        assert not ok and not info and len(lost) == 1, rep
        assert f"точка вызова „{P_BETA}“ не найдена ни в одной из 2" in lost[0], rep


def test_points_long_name_in_two_column_table_still_lost():
    # длинное название накрывает две пробы: строка «Потребителей» не принимается за строку паспорта
    long_name = ("[БЕТА] Создать заявку на продление постоянного пропуска сотрудника организации "
                 "во внешней системе бюро пропусков с уведомлением службы охраны (70)")
    src = _src_points(long_name, P_ALFA, intro="Где:")
    base = BASE_P.replace("| beta | CALL-EXT-003 |", f"| beta | {long_name} |")
    calls = [CARD_ALFA, ("i.md", _call("Где:\n"))]
    ok, _i, lost, rep = _points(src, calls, base=base)
    assert not ok and f"„{long_name}“" in lost[0], rep


def test_points_whole_cell_in_contract_passport_row_as_before():
    # НЕсрабатывание: вся ячейка стоит строкой паспорта контракта — её судит check_heavy_cells
    row = "| Где используется | " + INTRO + "<br>" + "<br>".join(f"- {x}" for x in (P_ALFA, P_OLD, P_BETA)) + " |"
    base = BASE_P.replace("| Где используется | Потребители — в разделе «Потребители» и в docs сервисов |", row)
    assert row in base
    ok, info, lost, rep = _points(SRC_P, [CARD_ALFA], base=base)
    assert ok and not info and not lost, rep


def test_points_escaped_tag_after_id_inside_link():
    # тег внутри ссылки экранирован и стоит после ID карточки
    name = P_BETA.replace("[БЕТА]", "\\[БЕТА\\]")
    card = ("beta2.md", _call(f"| Функция | Шаг |\n|---|---|\n| [FUN-CL-08 {name}](../fun-cl-08.md) | 1 |\n"))
    ok, info, lost, rep = _points(SRC_P, [CARD_ALFA, CARD_BETA, card])
    assert ok and f"„{P_BETA}“ (beta2.md)" in info[0], rep
    foreign = ("beta2.md", card[1].replace("БЕТА", "ГАММА"))
    ok, _i, lost, rep = _points(SRC_P, [CARD_ALFA, CARD_BETA, foreign])
    assert not ok and f"„{P_BETA}“" in lost[0], rep


def test_points_paragraph_in_contract_still_lost():
    # абзац перечня засчитывается тоже только по карточке
    beta = ("beta.md", CARD_BETA[1].replace(INTRO, ""))
    base = BASE_P + f"\n{P_ALFA}\n"
    ok, _i, lost, rep = _points(SRC_P, [beta, CARD_BETA2], base=base)
    assert not ok and f"„{P_ALFA}“" in lost[0] and f"абзац „{INTRO}“ не найден" in lost[0], rep


# ---------------------------------------------------------------- класс В
HDR = ["Код параметра", "Наименование параметра"]
ROWS = [["Msg/PostAddr/<item>/Type", "Тип адреса"], ["Msg/PostAddr/<item>", "Адрес"], ["Msg/Id", "ID"]]


def _path_col(cols):
    return next(c for c in cols if c["role"] == "путь")


def test_c_angle_segment_from_source_valid():
    col = _path_col(validate_columns(HDR, ROWS, path_index=0, angle_segments={"item"}))
    assert col["valid_pct"] == 100.0 and col["angle_paths"] == 2 and col["angle_names"] == ["item"], col


def test_c_without_source_as_before():
    # НЕсрабатывание: без источника — <item> не путь
    col = _path_col(validate_columns(HDR, ROWS, path_index=0))
    assert col["bad"] == 2 and not col["angle_paths"], col


def test_c_segment_not_in_source_flagged():
    # НЕсрабатывание: сегмента нет в тексте источника
    col = _path_col(validate_columns(HDR, ROWS, path_index=0, angle_segments={"Result"}))
    assert col["bad"] == 2, col


def test_c_rest_of_path_still_validated():
    # НЕсрабатывание: остальной путь не проходит прежнюю форму (пробелы-слова — предложение)
    rows = [["Msg/<item>/это не путь вовсе", "Тип"]]
    col = _path_col(validate_columns(HDR, rows, path_index=0, angle_segments={"item"}))
    assert col["bad"] == 1, col


BASE_C = ("---\nid: EXTINT-ESK-016\ntitle: 'ЕСК Запрос'\ntype: external-integration\n---\n\n"
          "# EXTINT-ESK-016. ЕСК Запрос\n\n"
          "| Код параметра | Наименование параметра | Тип | Обяз. | Кратность |\n|---|---|---|---|---|\n"
          "| `Msg/PostAddr` | Адреса | object | Н | [0..1] |\n"
          "| `Msg/PostAddr/<item>` | Адрес | object | Н | [0..*] |\n"
          "| `Msg/PostAddr/<item>/Type` | Тип адреса | string | Н | [0..1] |\n")


def _run_c(tmp_path, src_body):
    card = tmp_path / "extint-esk-016.md"
    card.write_text(BASE_C, encoding="utf-8")
    src = tmp_path / "src.md"
    src.write_text("---\ntitle: 'ЕСК Запрос'\n---\n\n" + src_body, encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "app/scripts/CI/normalize_tables.py"), "--check", str(card),
                        "--source", str(src)], capture_output=True, cwd=str(ROOT),
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return (r.stdout + r.stderr).decode("utf-8")


def test_c_cli_escaped_item_in_source_is_info(tmp_path):
    out = _run_c(tmp_path, "<table><tr><td>PostAddr</td></tr><tr><td>&lt;item&gt;</td></tr>"
                           "<tr><td>Type</td></tr></table>\n<p>Указывается без имени.</p>\n")
    assert "i сегменты пути в угловых скобках дословно из источника (таблица 0, колонка «Код параметра»): " \
           "2 путей (<item>)" in out, out
    assert "(роль: путь): валидных 100.0%" in out, out


def test_c_cli_item_only_as_markup_flagged(tmp_path):
    # НЕсрабатывание: <item> в источнике — разметка, не текст
    out = _run_c(tmp_path, "<table><tr><td>PostAddr</td></tr></table>\n<item>x</item>\n")
    assert "сегменты пути в угловых скобках" not in out, out
    assert "(роль: путь): валидных 33.3% [1/3] ✗ НИЖЕ ПОРОГА" in out, out


# ---------------------------------------------------------------- видимость при ✓
def test_new_info_lines_visible_on_green_card():
    for line in ("i теговые упоминания потребителя — в карточке вызова, в контракте имя параметра "
                 "владельца целыми ячейками: 1 — «[X] Y» (call.md)",
                 "i тяжёлая ячейка паспорта — в карточке вызова: 1 — «Привилегии» (call.md)",
                 "i точки вызова ячейки паспорта — в карточках вызова: «Где используется», точек 1 — „X“ (a.md)",
                 "i сегменты пути в угловых скобках дословно из источника (таблица 1, колонка «Код»): 2 путей "
                 "(<item>)"):
        assert is_soft_signal(line), line
