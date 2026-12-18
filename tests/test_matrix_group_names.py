# tests/test_matrix_group_names.py
"""Название группы контролей в «Реестре ID» (18.12.2026). У таблицы групп по шаблону controls.md колонки
«ID | Контур | Точка применения/Привязка | Где используется»: названия нет, и прибор брал вторую ячейку —
контур «BE»/«FE». Теперь название выводится из привязки: «Группа контролей: <текст привязки>». Строка
реестра, где название равно контуру группы, получает выведенное; любое другое название остаётся."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import link_debts as ld  # noqa: E402
import matrix_sync as ms  # noqa: E402
from tests.test_matrix_sync import fm, kit, w  # noqa: E402
from tests.test_matrix_unread_rows import put, reg_row, text, written  # noqa: E402

HEAD = "| ID | Контур | Точка применения/Привязка | Где используется |\n|---|---|---|---|\n"
BIND = "при выполнении [FUN-CL-01 Сохранение](../function/fun-cl-01.md)"
NAME = "Группа контролей: при выполнении FUN-CL-01 Сохранение"
GRP1 = "| CTL-GRP-1 | Группа сохранения | `srs/control/README.md` |"


def groups(docs: Path, *rows: str, head: str = HEAD) -> None:
    w(docs / "srs/control/README.md", fm("CTL-000", "control", "Контроли")
      + "## Группы контролей\n\n" + head + "".join(r + "\n" for r in rows))


def grp(n: int, contour: str = "BE", bind: str = BIND) -> str:
    return f"| CTL-GRP-{n} | {contour} | {bind} | [FUN-CL-01](../function/fun-cl-01.md) |"


def reg_name(docs: Path, rid: str) -> str:
    rows = reg_row(docs, rid)
    assert len(rows) == 1, text(docs)
    return rows[0][1]


def test_new_group_row_is_named_by_its_binding(tmp_path):
    docs = kit(tmp_path)
    groups(docs, grp(1), grp(2, "FE", "при нажатии кнопки «Отправить»"))
    report, warn = ms.check(docs)
    assert warn and any("CTL-GRP-2" in ln for ln in report), report
    written(docs)
    assert reg_name(docs, "CTL-GRP-2") == "Группа контролей: при нажатии кнопки «Отправить»"
    # прежнее человеческое название группы 1 не тронуто
    assert reg_name(docs, "CTL-GRP-1") == "Группа сохранения"


@pytest.mark.parametrize("contour", ["BE", "FE"])
def test_name_equal_to_the_contour_is_replaced(tmp_path, contour):
    docs = kit(tmp_path)
    groups(docs, grp(1, contour))
    put(docs, "| CTL-GRP-1 | Группа сохранения |", f"| CTL-GRP-1 | {contour} |")
    written(docs)
    assert reg_name(docs, "CTL-GRP-1") == NAME
    assert "](" not in next(ln for ln in text(docs).splitlines() if ln.startswith("| CTL-GRP-1 "))


@pytest.mark.parametrize("old", ["Группа сохранения", "BE: переход в статус X", "BE сохранение", "be"])
def test_other_names_are_kept(tmp_path, old):
    docs = kit(tmp_path)
    groups(docs, grp(1, "BE"))
    put(docs, "| CTL-GRP-1 | Группа сохранения |", f"| CTL-GRP-1 | {old} |")
    before = text(docs)
    assert not ms.check(docs)[1], ms.check(docs)
    report, code = ms.write(docs)
    assert code == 0 and text(docs) == before, report


def test_table_without_contour_column_keeps_the_second_cell(tmp_path):
    docs = kit(tmp_path)
    groups(docs, "| CTL-GRP-1 | Группа сохранения — [FUN-CL-01](../function/fun-cl-01.md) |",
           "| CTL-GRP-2 | Группа отправки |", head="| ID | Суть |\n|---|---|\n")
    written(docs)
    assert reg_name(docs, "CTL-GRP-2") == "Группа отправки"


def test_other_table_with_a_contour_column_but_no_binding(tmp_path):
    docs = kit(tmp_path)
    groups(docs, "| CTL-GRP-1 | BE | [FUN-CL-01](../function/fun-cl-01.md) |", "| CTL-GRP-2 | FE | Группа отправки |",
           head="| ID | Контур | Название |\n|---|---|---|\n")
    written(docs)
    assert reg_name(docs, "CTL-GRP-2") == "FE"


def test_withdrawn_manual_row_stays(tmp_path):
    docs = kit(tmp_path)
    groups(docs, grp(1))
    put(docs, GRP1, GRP1 + "\n| CTL-GRP-2 | снят 2026-12-09: группа объединена, преемник CTL-GRP-1 | — |")
    written(docs)
    assert reg_name(docs, "CTL-GRP-2") == "снят 2026-12-09: группа объединена, преемник CTL-GRP-1"


def test_empty_binding_gives_the_bare_name(tmp_path):
    docs = kit(tmp_path)
    groups(docs, grp(1), grp(2, "BE", "—"))
    written(docs)
    assert reg_name(docs, "CTL-GRP-2") == "Группа контролей"


def test_binding_with_a_pipe_and_bold_head(tmp_path):
    docs = kit(tmp_path)
    groups(docs, grp(1), grp(2, "BE", "статус `A \\| B`"),
           head="| **ID** | **Контур** | **Точка применения / Привязка** | **Где используется** |\n|---|---|---|---|\n")
    written(docs)
    assert reg_name(docs, "CTL-GRP-2") == "Группа контролей: статус `A \\| B`"
    assert ms.check(docs)[1] is False


def test_link_with_brackets_in_its_text_becomes_text(tmp_path):
    docs = kit(tmp_path)
    groups(docs, grp(1), grp(2, "BE", "при вызове [FUN-CL-01 [КК_СК] Клиент: Сохранение](../function/fun-cl-01.md)"))
    written(docs)
    assert reg_name(docs, "CTL-GRP-2") == "Группа контролей: при вызове FUN-CL-01 [КК_СК] Клиент: Сохранение"


def test_group_name_is_not_read_as_a_link_or_a_debt(tmp_path):
    # ID другого документа в названии не делает строку реестра связью или долгом
    docs = kit(tmp_path)
    groups(docs, grp(1))
    put(docs, "| CTL-GRP-1 | Группа сохранения |", "| CTL-GRP-1 | BE |")
    written(docs)
    reg, debts = ld.parse_matrix(text(docs))
    assert reg["CTL-GRP-1"][1] == "srs/control/README.md" and debts == [], (reg["CTL-GRP-1"], debts)


@pytest.mark.parametrize("contour, old", [
    ("Не указан в источнике", "Не указан в источнике"),   # равно ячейке «Контур» — любой непустой
    ("FE", "BE"),                                         # значение шаблона, контур сменили позже
])
def test_name_written_from_the_contour_is_replaced(tmp_path, contour, old):
    docs = kit(tmp_path)
    groups(docs, grp(1, contour))
    put(docs, "| CTL-GRP-1 | Группа сохранения |", f"| CTL-GRP-1 | {old} |")
    written(docs)
    assert reg_name(docs, "CTL-GRP-1") == NAME


@pytest.mark.parametrize("contour, old", [
    ("BE", "Не указан в источнике"),   # не равно контуру и не значение шаблона
    ("", "Группа сохранения"),          # пустой контур — правило «равно ячейке» не действует
])
def test_name_not_equal_to_the_contour_stays(tmp_path, contour, old):
    docs = kit(tmp_path)
    groups(docs, grp(1, contour))
    put(docs, "| CTL-GRP-1 | Группа сохранения |", f"| CTL-GRP-1 | {old} |")
    before = text(docs)
    report, code = ms.write(docs)
    assert code == 0 and text(docs) == before, report


NAMED = ("| ID | Контур | Название | Точка применения/Привязка | Где используется |\n"
         "|---|---|---|---|---|\n")


def test_name_column_of_the_team_wins_over_the_binding(tmp_path):
    docs = kit(tmp_path)
    groups(docs, "| CTL-GRP-1 | BE | Сохранение заявки | " + BIND + " | [FUN-CL-01](../function/fun-cl-01.md) |",
           "| CTL-GRP-2 | FE | — | при нажатии «Отправить» | — |", head=NAMED)
    put(docs, "| CTL-GRP-1 | Группа сохранения |", "| CTL-GRP-1 | BE |")
    written(docs)
    assert reg_name(docs, "CTL-GRP-1") == "Сохранение заявки"
    # пустая ячейка названия — вывод из привязки
    assert reg_name(docs, "CTL-GRP-2") == "Группа контролей: при нажатии «Отправить»"
