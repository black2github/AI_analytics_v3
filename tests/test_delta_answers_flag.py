"""Сторож ответа аналитика и сторож решения о Feature-flag (delta_report.py, постановка прибору
2026-12-12 по прогону change на слабой модели; 13.12 — сторож ответа не читает речь
аналитика): ответ пункта «Решений» и «Границ захода» ссылается на строку постановки, которая
есть; ячейка «Ответ» после ссылки называет значение из закрытого списка (граница — «принято»
или «иначе», прежняя запись «границы приняты»; решение — «вариант (буква)» или «свой ответ»);
в постановке есть решение о Feature-flag. Режимы --questions и --check; замечания, код 0."""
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


VALUE_NOTE = ("в ячейке «Ответ» нет значения — для границы «принято» или «иначе», для решения "
              "«вариант (буква)» или «свой ответ»; запиши, как понят ответ аналитика")


# --- сторож ответа: строка аналитика не разбирается -------------------------------------

@pytest.mark.parametrize("line", ["Границы 20–24 приняты", "Всё принимаю", "Постановка верна.",
                                  "Статус EXPORT_FILES_TO_F1_ERROR не трогаем."])
def test_analyst_words_not_read_boundaries_accepted(line):
    # речь аналитика любой формы: агент записал толкование «принято» — замечаний нет
    t = task(["Сделать.", "Флаг не требуется.", "п. 1 — (а)", line], "",
             "".join(brow(n, "T-ECO-1-04 (принято)") for n in range(20, 25)))
    assert dr.check_answers(t) == []


def test_analyst_line_with_item_numbers_does_not_replace_cell_value():
    # строка аналитика называет пункт 4, а в ячейке значения нет — замечание о ячейке
    t = task(["Сделать.", "п. 4 — иначе: форму меняем."], "", brow(4, "T-ECO-1-02"))
    assert dr.check_answers(t) == [f"п. 4: {VALUE_NOTE}"]


def test_continuation_line_of_task_item_not_read():
    t = task(["Сделать.", "Ответ:"], "", brow(4, "T-ECO-1-02")).replace(
        "Ответ:\n", "Ответ:\n  п. 4 — иначе: меняем.\n")
    assert dr.check_answers(t) == [f"п. 4: {VALUE_NOTE}"]


# --- сторож ответа: значение ячейки у границы ---------------------------------------------

@pytest.mark.parametrize("ans", [
    "T-ECO-1-02 (принято)",
    "T-ECO-1-02 (ПРИНЯТО)",
    "T-ECO-1-02 (иначе: форму меняем)",
    "T-ECO-1-02 (границы приняты)",                      # прежняя форма шаблона
    "T-ECO-1-02 (границы приняты, пп. 2, 3, 5)",
    "T-ECO-1-02 (п. 4 — иначе: …)",                      # прежняя форма шаблона
    "T-ECO-1-02 (п. 9 — иначе): новых атрибутов нет",
    "T-ECO-1-02, T-ECO-1-03 (принято)",
])
def test_boundary_value_silent(ans):
    t = task(["Сделать.", "Да.", "Да."], "", brow(4, ans))
    assert dr.check_answers(t) == []


@pytest.mark.parametrize("ans", [
    "T-ECO-1-02",
    "T-ECO-1-02 (да)",
    "T-ECO-1-02 (принятое решение)",                     # не слово «принято»
    "T-ECO-1-02 (вариант (а))",                          # значение решения у границы
    "принято, T-ECO-1-02",                               # значение до ссылки не считается
])
def test_boundary_without_value_noted(ans):
    t = task(["Сделать.", "Да."], "", brow(4, ans))
    assert dr.check_answers(t) == [f"п. 4: {VALUE_NOTE}"]


def test_seven_boundaries_without_value_seven_notes():
    t = task(["Сделать.", "Постановка верна."], FLAG.format(ans="T-ECO-1-01 (вариант (б): сразу)"),
             "".join(brow(n, "T-ECO-1-02") for n in range(2, 9)))
    notes = dr.check_answers(t)
    assert notes == [f"п. {n}: {VALUE_NOTE}" for n in range(2, 9)]


# --- сторож ответа: значение ячейки у решения -----------------------------------------------

@pytest.mark.parametrize("ans", [
    "T-ECO-1-04 (вариант (а))",
    "T-ECO-1-04 (Вариант (Б): флаг не требуется)",
    "T-ECO-1-04 (свой ответ: «Укажите причину отказа»)",
    "T-ECO-1-04 (п. 14 — вариант (а): новая группа контролей)",
    "T-ECO-1-04 (вариант (b))",
])
def test_decision_value_silent(ans):
    t = task(["Сделать.", "Да.", "Да.", "1 — (а)"], drow(1, ans))
    assert dr.check_answers(t) == []


@pytest.mark.parametrize("ans", [
    "T-ECO-1-04 (да)",
    "T-ECO-1-04",
    "T-ECO-1-04 (п. 1 — (б))",                           # буква без слова «вариант»
    "T-ECO-1-04 (принято)",                              # значение границы у решения
    "T-ECO-1-04 (вариант (а1))",
])
def test_decision_without_value_noted(ans):
    t = task(["Сделать.", "Да.", "Да.", "1 — (а)"], drow(1, ans))
    assert dr.check_answers(t) == [f"п. 1: {VALUE_NOTE}"]


def test_two_decisions_one_line_without_numbers_silent():
    # прежде: два решения на строке без номеров — замечание; теперь строка не разбирается
    t = task(["Сделать.", "Как рекомендуете."],
             drow(1, "T-ECO-1-02 (вариант (а))") + drow(2, "T-ECO-1-02 (вариант (б))"))
    assert dr.check_answers(t) == []


# --- сторож ответа: ссылка на строку постановки ---------------------------------------------

def test_missing_line_noted():
    t = task(["Сделать."], drow(1, "T-ECO-1-07 (вариант (а))"))
    assert dr.check_answers(t) == ["п. 1: ответ ссылается на строку T-ECO-1-07, её нет в «Постановке "
                                   "(дословно)» — запиши ответ аналитика строкой постановки дословно"]


def test_missing_line_and_no_value_two_notes():
    t = task(["Сделать."], "", brow(3, "T-ECO-1-07"))
    assert dr.check_answers(t) == [
        "п. 3: ответ ссылается на строку T-ECO-1-07, её нет в «Постановке (дословно)» — запиши "
        "ответ аналитика строкой постановки дословно",
        f"п. 3: {VALUE_NOTE}"]


@pytest.mark.parametrize("ans", ["", "—", "— (долг «открытый вопрос», ответственный аналитик)"])
def test_empty_or_open_answer_not_checked(ans):
    t = task(["Сделать."], drow(1, ans) + drow(2, ans), brow(3, ans))
    assert dr.check_answers(t) == []


def test_answer_without_reference_not_checked():
    t = task(["Сделать."], "", brow(1, "принято устно"))
    assert dr.check_answers(t) == []


# --- сторож решения о Feature-flag ---------------------------------------------------------

NO_FLAG = ("нет решения о Feature-flag: аналитик сказал о флаге в постановке — добавь в «Факты по "
           "домам» строку «Feature-flag: …» с основанием — строкой постановки; не сказал — добавь в "
           "«Решения» пункт по образцу шаблона постановки; имя флага не предлагай")
FACT_NOTE = ("факт «Feature-flag»: в основании нет строки постановки T-…, которая есть в «Постановке "
             "(дословно)»")


def test_no_flag_decision_noted():
    t = task(["Сделать."], drow(1, "—"))
    assert dr.check_feature_flag(t) == [NO_FLAG]


def test_flag_item_in_decisions_silent():
    assert dr.check_feature_flag(task(["Сделать."], FLAG.format(ans="—"))) == []


def test_flag_item_in_boundaries_not_counted():
    t = task(["Сделать."], "", FLAG.format(ans="—"))
    assert len(dr.check_feature_flag(t)) == 1


@pytest.mark.parametrize("line", ["Флаг не требуется.", "Feature-flag: ff_manual_reject", "Под флагом ff_x.",
                                  "feature-flag не нужен", "Флагман продукта."])
def test_flag_word_in_postanovka_not_read(line):
    # прежде слово «флаг» в строке аналитика глушило сторож; теперь строка не читается
    assert dr.check_feature_flag(task(["Сделать.", line])) == [NO_FLAG]


def facts(rows, lines=("Сделать.", "Флаг не требуется.")):
    t = task(list(lines), drow(2, "—"))
    return t.replace("## Вопросы и ответы", "## Факты по домам\n\n| Факт | Дом (карточка, раздел или "
                     "поле) | Основание |\n|---|---|---|\n" + rows + "\n## Вопросы и ответы")


@pytest.mark.parametrize("row", [
    "| Feature-flag: имя «ff_manual_reject» | Функция (`FUN-BNK-05`) | T-ECO-1-01 |\n",
    "| **Feature-flag**: имя «ff_manual_reject» | Функция (`FUN-BNK-05`) | T-ECO-1-01 |\n",
    "| Feature-flag: не требуется | — | T-ECO-1-02 |\n",
    "| Feature-flag: не требуется | — | T-ECO-1-02, п. 1 |\n",
])
def test_flag_fact_row_with_task_line_silent(row):
    assert dr.check_feature_flag(facts(row)) == []


@pytest.mark.parametrize("row", [
    "| Feature-flag: не требуется | — | аналог в комплекте: FUN-BNK-06 |\n",
    "| Feature-flag: не требуется | — | T-ECO-1-07 |\n",
])
def test_flag_fact_row_without_task_line_noted(row):
    assert dr.check_feature_flag(facts(row)) == [FACT_NOTE]


def test_flag_fact_rows_each_checked():
    rows = ("| Feature-flag: имя «ff_a» | — | T-ECO-1-01 |\n"
            "| Feature-flag: не требуется | — | DFR-004 |\n")
    assert dr.check_feature_flag(facts(rows)) == [FACT_NOTE]


def test_flag_word_not_at_start_of_fact_not_counted():
    row = "| поле под Feature-flag ff_x | Функция (`FUN-BNK-05`) | T-ECO-1-01 |\n"
    assert dr.check_feature_flag(facts(row)) == [NO_FLAG]


def test_flag_item_in_decisions_silent_despite_bad_fact_row():
    t = facts("| Feature-flag: не требуется | — | T-ECO-1-07 |\n").replace(
        drow(2, "—"), FLAG.format(ans="—") + drow(2, "—"))
    assert dr.check_feature_flag(t) == []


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
                                         brow(1, "T-ECO-1-02"))
           .replace("### Решения", "### Раунды\n\n- Раунд 1 — пункт 1, показан после T-ECO-1-01\n\n"
                    "### Решения"))
    r = _cli("--repo", str(repo), "--questions", "ECO-1")
    assert r.returncode == 0
    assert f"- п. 1: {VALUE_NOTE}" in r.stdout
    assert "- нет решения о Feature-flag" in r.stdout
    assert ("i замечаний: 2 — исправь по правилам опроса и журналу раундов "
            "(_meta/rules/questions.md), затем запусти снова") in r.stdout
    assert "переформулируй" not in r.stdout


def test_questions_mode_silent_on_analyst_own_words(tmp_path):
    # «Границы 20–24 приняты» строкой аналитика, «(принято)» в ячейках — сторож ответа молчит
    repo = tmp_path / "docs"
    tdr._w(repo / "traceability-matrix.md", tdr._MATRIX)
    tdr._w(repo / "tasks/ECO-1.md", task(
        ["Сделать.", "Постановка верна.", "Флаг не требуется.", "Границы 20–24 приняты"], "",
        "".join(brow(n, "T-ECO-1-04 (принято)") for n in range(20, 25)))
        .replace("### Решения", "### Раунды\n\n- Раунд 1 — пункты 20–24, показан после T-ECO-1-02\n\n"
                 "### Решения")
        .replace("## Вопросы и ответы", "## Факты по домам\n\n| Факт | Дом | Основание |\n|---|---|---|\n"
                 "| Feature-flag: не требуется | — | T-ECO-1-03 |\n\n## Вопросы и ответы"))
    r = _cli("--repo", str(repo), "--questions", "ECO-1")
    assert r.returncode == 0
    assert "OK: замечаний по вопросам нет" in r.stdout
    assert r.stdout.rstrip().endswith("дальше: к правкам")


def _flag_task(flag: bool) -> str:
    # без строки факта о флаге слово «флаг» в строке T-03 сторож не глушит
    row = "| Feature-flag: не требуется | — | T-ECO-123-03 |\n"
    assert tdr._TASK.count(row) == 1
    return tdr._TASK if flag else tdr._TASK.replace(row, "")


def test_check_mode_flag_with_card_delta(tmp_path):
    repo = tdr.make_delta(tdr.make_repo(tmp_path), task=_flag_task(False))
    notes = dr.check_report(tdr._filled_report(repo), repo)
    assert notes == [NO_FLAG]


def test_check_mode_flag_present_silent(tmp_path):
    repo = tdr.make_delta(tdr.make_repo(tmp_path), task=_flag_task(True))
    assert dr.check_report(tdr._filled_report(repo), repo) == []


def test_check_mode_answer_guard(tmp_path):
    t = _flag_task(True).replace("| T-ECO-123-02 (свой ответ) |", "| T-ECO-123-09 (свой ответ) |")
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
