"""Сторож ответа аналитика и сторож решения о Feature-flag (delta_report.py, постановка прибору
2026-12-12 по прогону change на слабой модели): ответ пункта «Решений» и «Границ захода»
ссылается на строку постановки, которая подтверждает именно этот пункт; в постановке есть
решение о Feature-flag. Режимы --questions и --check; замечания, код выхода 0."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import delta_report as dr  # noqa: E402
import test_delta_report as tdr  # noqa: E402

FLAG = ("| 1 | **Feature-flag — ручной перевод в отклонённые.** Варианты: (а) имя флага — назовите; "
        "(б) флаг не требуется — назовите причину. Рекомендации нет: решает аналитик. | {ans} |\n")


def task(lines, decisions="", boundaries="", key="ECO-1"):
    body = "".join(f"- **T-{key}-{i:02d}** (2026-12-12, аналитик): {t}\n" for i, t in enumerate(lines, 1))
    return (f"---\ntype: task\ntask: {key}\nservice: x\n---\n\n# {key}. Задача\n\n"
            f"## Постановка (дословно)\n\n{body}\n## Вопросы и ответы\n\n### Решения\n\n"
            f"| № | Вопрос агента | Ответ |\n|---|---|---|\n{decisions}\n### Границы захода\n\n"
            f"| № | Граница (что делаю / чего не делаю) | Ответ |\n|---|---|---|\n{boundaries}")


def brow(n, ans):
    return f"| {n} | **«Форма» (`SCR-CL-01`): не меняю** — по умолчанию DFR-004. | {ans} |\n"


def drow(n, ans):
    return f"| {n} | **«Форма» (`SCR-CL-01`) — что решить.** Рекомендую (а) — основание. | {ans} |\n"


# --- номера пунктов -----------------------------------------------------------------

@pytest.mark.parametrize("text, nums", [
    ("1–6 — как рекомендуете. Границы приняты.", set(range(1, 7))),
    ("1-6 — как рекомендуете", set(range(1, 7))),
    ("4—14 — да", set(range(4, 15))),
    ("1, 3, 5 — как рекомендуете", {1, 3, 5}),
    ("Постановка подтверждена. 1 — (б). 2 и 3 — значения задаются настройкой.", {1, 2, 3}),
    ("10 — (а). 11 — (б). Границы приняты.", {10, 11}),
    ("п. 4 — иначе: форму меняем", {4}),
    ("пп. 2, 3 — согласна", {2, 3}),
    ("№ 7 — нет", {7}),
    ("2. Флаг не нужен. 3) Да", {2, 3}),
    ("Согласна. 5 — да", {5}),
    ("Требуется: 1. Администратор", {1}),
    ("ок<br>8 — да", {8}),
])
def test_item_numbers_found(text, nums):
    assert dr.item_numbers(text) == nums


@pytest.mark.parametrize("text", [
    "Статус EXPORT_FILES_TO_F1_ERROR переводится в REJECTED.",
    "Постановка верна.",
    "Срок 12.12.2026 — до релиза.",
    "Сумма 10 000 руб.",
    "Лимит 1,5 млн — как есть.",
    "Строка T-ECO-1-04 верна.",
    "Как рекомендуете в варианте 2",
    "Склад и 3 этажа — как есть",
    "Версия v2 — да",
])
def test_item_numbers_not_found(text):
    assert dr.item_numbers(text) == set()


def test_item_numbers_status_code_not_number():
    assert dr.item_numbers("EXPORT_FILES_TO_F1_ERROR") == set()


# --- сторож ответа: границы -----------------------------------------------------------

def test_seven_boundaries_on_postanovka_verna():
    # прогон 12.12: семь границ со ссылкой на «Постановка верна.» — семь замечаний
    t = task(["Сделать.", "Постановка верна."], FLAG.format(ans="T-ECO-1-01"),
             "".join(brow(n, "T-ECO-1-02 (границы приняты)") for n in range(2, 9)))
    notes = dr.check_answers(t)
    assert len(notes) == 7
    assert notes[0] == ("п. 2: ответ ссылается на строку T-ECO-1-02, в ней нет номера пункта и слов "
                        "«границы приняты» — покажи пункт аналитику и получи ответ")


def test_boundaries_accepted_and_range_silent():
    # «1–6 — как рекомендуете. Границы приняты.» — тихо для шести решений и всех границ
    t = task(["Сделать.", "1–6 — как рекомендуете. Границы приняты."],
             "".join(drow(n, "T-ECO-1-02") for n in range(1, 7)),
             "".join(brow(n, "T-ECO-1-02 (границы приняты)") for n in range(7, 10)))
    assert dr.check_answers(t) == []


def test_boundary_answered_by_number_silent():
    t = task(["Сделать.", "Границы приняты.", "п. 4 — иначе: форму меняем."], "",
             brow(3, "T-ECO-1-02 (границы приняты)") + brow(4, "T-ECO-1-03 (п. 4 — иначе: …)"))
    assert dr.check_answers(t) == []


def test_boundary_other_number_noted():
    t = task(["Сделать.", "п. 5 — иначе: форму меняем."], "", brow(4, "T-ECO-1-02"))
    assert dr.check_answers(t) == ["п. 4: ответ ссылается на строку T-ECO-1-02, в ней нет номера пункта "
                                   "и слов «границы приняты» — покажи пункт аналитику и получи ответ"]


def test_boundary_accepted_case_insensitive():
    t = task(["Сделать.", "ГРАНИЦЫ   ПРИНЯТЫ"], "", brow(1, "T-ECO-1-02"))
    assert dr.check_answers(t) == []


def test_boundary_number_inside_status_code_not_number():
    # «F1» внутри кода статуса — не номер пункта 1
    t = task(["Сделать.", "Статус EXPORT_FILES_TO_F1_ERROR не трогаем."], "", brow(1, "T-ECO-1-02"))
    assert len(dr.check_answers(t)) == 1


# --- сторож ответа: решения ------------------------------------------------------------

def test_single_decision_own_words_silent():
    t = task(["Сделать.", "Нет, делаем через функцию банка."], drow(1, "T-ECO-1-02"))
    assert dr.check_answers(t) == []


def test_two_decisions_one_line_without_numbers_noted():
    t = task(["Сделать.", "Как рекомендуете."], drow(1, "T-ECO-1-02") + drow(2, "T-ECO-1-02"))
    notes = dr.check_answers(t)
    assert len(notes) == 2
    assert notes[0] == ("п. 1: ответ ссылается на строку T-ECO-1-02, на неё ссылаются 2 пункта решений, "
                        "в ней нет номера пункта — покажи пункт аналитику и получи ответ")


def test_two_decisions_one_numbered_other_not():
    t = task(["Сделать.", "1 — как рекомендуете."], drow(1, "T-ECO-1-02") + drow(2, "T-ECO-1-02"))
    notes = dr.check_answers(t)
    assert len(notes) == 1 and notes[0].startswith("п. 2:")


def test_decision_with_boundaries_on_same_line_counts_decisions_only():
    # одно решение и границы на одной строке: решение — единственное, текст не проверяется
    t = task(["Сделать.", "Как рекомендуете. Границы приняты."], drow(1, "T-ECO-1-02"),
             brow(2, "T-ECO-1-02") + brow(3, "T-ECO-1-02"))
    assert dr.check_answers(t) == []


def test_missing_line_noted():
    t = task(["Сделать."], drow(1, "T-ECO-1-07"))
    assert dr.check_answers(t) == ["п. 1: ответ ссылается на строку T-ECO-1-07, её нет в «Постановке "
                                   "(дословно)» — запиши ответ аналитика строкой постановки дословно"]


@pytest.mark.parametrize("ans", ["", "—", "— (долг «открытый вопрос», ответственный аналитик)"])
def test_empty_or_open_answer_not_checked(ans):
    t = task(["Сделать."], drow(1, ans) + drow(2, ans), brow(3, ans))
    assert dr.check_answers(t) == []


def test_answer_without_reference_not_checked():
    t = task(["Сделать."], "", brow(1, "принято устно"))
    assert dr.check_answers(t) == []


def test_continuation_line_of_task_item_read():
    t = task(["Сделать.", "Ответ:"], "", brow(4, "T-ECO-1-02")).replace(
        "Ответ:\n", "Ответ:\n  п. 4 — иначе: меняем.\n")
    assert dr.check_answers(t) == []


# --- сторож решения о Feature-flag ---------------------------------------------------------

def test_no_flag_decision_noted():
    t = task(["Сделать."], drow(1, "—"))
    assert dr.check_feature_flag(t) == ["нет решения о Feature-flag: добавь в «Решения» пункт по образцу "
                                        "шаблона постановки; имя флага не предлагай"]


def test_flag_item_in_decisions_silent():
    assert dr.check_feature_flag(task(["Сделать."], FLAG.format(ans="—"))) == []


def test_flag_item_in_boundaries_not_counted():
    t = task(["Сделать."], "", FLAG.format(ans="—"))
    assert len(dr.check_feature_flag(t)) == 1


@pytest.mark.parametrize("line", ["Флаг не требуется.", "Feature-flag: ff_manual_reject", "Под флагом ff_x.",
                                  "feature-flag не нужен"])
def test_flag_word_in_postanovka_silent(line):
    assert dr.check_feature_flag(task(["Сделать.", line])) == []


@pytest.mark.parametrize("line", ["Флагман продукта.", "Отметить флажок."])
def test_flag_like_words_not_flag(line):
    assert len(dr.check_feature_flag(task(["Сделать.", line]))) == 1


def test_flag_item_no_recommendation_note():
    # пункт о флаге без рекомендации — сторож формы молчит
    t = task(["Сделать."], FLAG.format(ans="—"))
    assert dr.check_questions(t) == []


def test_ordinary_decision_without_recommendation_still_noted():
    t = task(["Сделать."], "| 1 | **«Форма» (`SCR-CL-01`) — что решить.** Варианты: а, б. | — |\n")
    assert dr.check_questions(t) == ["вопрос 1: нет рекомендации агента («Рекомендую …»)"]


# --- режимы ---------------------------------------------------------------------------

def _cli(*args):
    return subprocess.run([sys.executable, str(Path(dr.__file__)), *args], capture_output=True,
                          text=True, encoding="utf-8")


def test_questions_mode_prints_both_guards(tmp_path):
    repo = tmp_path / "docs"
    tdr._w(repo / "traceability-matrix.md", tdr._MATRIX)
    tdr._w(repo / "tasks/ECO-1.md", task(["Сделать.", "Постановка верна."], "",
                                         brow(1, "T-ECO-1-02 (границы приняты)"))
           .replace("### Решения", "### Раунды\n\n- Раунд 1 — пункт 1, показан после T-ECO-1-01\n\n"
                    "### Решения"))
    r = _cli("--repo", str(repo), "--questions", "ECO-1")
    assert r.returncode == 0
    assert "- п. 1: ответ ссылается на строку T-ECO-1-02" in r.stdout
    assert "- нет решения о Feature-flag" in r.stdout
    assert "i замечаний: 2" in r.stdout


def _flag_task(flag: bool) -> str:
    t = tdr._TASK.replace("\n## Вопросы и ответы",
                          "- **T-ECO-123-03** (2026-10-15, аналитик): 2 — да; границы приняты.\n"
                          "\n## Вопросы и ответы")
    if flag:
        t = t.replace("- **T-ECO-123-03**", "- **T-ECO-123-04** (2026-10-15, аналитик): флаг не требуется.\n"
                                            "- **T-ECO-123-03**")
    return t


def test_check_mode_flag_with_card_delta(tmp_path):
    repo = tdr.make_delta(tdr.make_repo(tmp_path), task=_flag_task(False))
    notes = dr.check_report(tdr._filled_report(repo), repo)
    assert notes == ["нет решения о Feature-flag: добавь в «Решения» пункт по образцу шаблона "
                     "постановки; имя флага не предлагай"]


def test_check_mode_flag_present_silent(tmp_path):
    repo = tdr.make_delta(tdr.make_repo(tmp_path), task=_flag_task(True))
    assert dr.check_report(tdr._filled_report(repo), repo) == []


def test_check_mode_answer_guard(tmp_path):
    t = _flag_task(True).replace("| T-ECO-123-02 |", "| T-ECO-123-09 |")
    repo = tdr.make_delta(tdr.make_repo(tmp_path), task=t)
    notes = dr.check_report(tdr._filled_report(repo), repo)
    assert notes == ["п. 1: ответ ссылается на строку T-ECO-123-09, её нет в «Постановке (дословно)» — "
                     "запиши ответ аналитика строкой постановки дословно"]


def test_check_mode_flag_silent_without_card_delta(tmp_path):
    # дельта без карточек (только постановка) — сторож флага в --check молчит
    repo = tdr.make_repo(tmp_path)
    tdr._w(repo / "tasks/ECO-123.md", _flag_task(False))
    data = tdr._build(repo, task_arg="ECO-123")
    assert not any(f["kind"] == "card" for f in data["files"])
    assert dr._task_answer_notes(Path(data["kit"]), data) == []
