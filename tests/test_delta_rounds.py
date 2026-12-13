"""Журнал раундов в файле постановки и сверки по нему (delta_report.py, постановка прибору
2026-12-13): всё, что закрыто не словами аналитика и не правилом канона, стоит пунктом с номером,
и пункт показан аналитику раньше, чем на него получен ответ. Режимы --questions и --check;
замечания, код выхода 0."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import delta_report as dr  # noqa: E402
import test_delta_report as tdr  # noqa: E402

K = "ECO-1"
FLAG_Q = ("**Feature-flag — изменение.** Варианты: (а) имя флага — назовите; (б) флаг не требуется "
          "— назовите причину. Рекомендации нет: решает аналитик.")


def task(lines=("Постановка.", "Постановка верна.", "п. 1 — флаг не требуется. Границы приняты."),
         rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-02",),
         decisions=((1, FLAG_Q, "T-ECO-1-03 (вариант (б): флаг не требуется)"),),
         boundaries=((2, "**«Форма» (`SCR-CL-01`): не меняю** — по умолчанию DFR-004.",
                      "T-ECO-1-03 (принято)"),
                     (3, "**«Ролевая модель» (`rbac.md`): не меняю** — права без изменений.",
                      "T-ECO-1-03 (принято)")),
         facts=(("Поле обязательно", "T-ECO-1-01, п. 1"),), rounds_head=True):
    body = "".join(f"- **T-{K}-{i:02d}** (2026-12-13, аналитик): {t}\n\n" for i, t in enumerate(lines, 1))
    fr = "".join(f"| {f} | «Форма» (SCR-CL-01) | {b} |\n" for f, b in facts)
    rj = ("### Раунды\n\n" + "".join(r + "\n" for r in rounds) + "\n") if rounds_head else ""
    dec = "".join(f"| {n} | {q} | {a} |\n" for n, q, a in decisions)
    bnd = "".join(f"| {n} | {q} | {a} |\n" for n, q, a in boundaries)
    return (f"---\ntype: task\ntask: {K}\nservice: x\n---\n\n# {K}. Задача\n\n"
            f"## Постановка (дословно)\n\n{body}"
            f"## Факты по домам\n\n| Факт | Дом (карточка, раздел или поле) | Основание |\n"
            f"|---|---|---|\n{fr}\n"
            f"## Вопросы и ответы\n\n{rj}### Решения\n\n| № | Вопрос агента | Ответ |\n|---|---|---|\n"
            f"{dec}\n### Границы захода\n\n| № | Граница (что делаю / чего не делаю) | Ответ |\n"
            f"|---|---|---|\n{bnd}")


def test_clean_task_silent():
    assert dr.check_rounds(task()) == []


# 1. журнала нет --------------------------------------------------------------------------------

def test_no_journal_one_note():
    out = dr.check_rounds(task(rounds_head=False))
    assert out == ["журнала раундов нет: в «Вопросах и ответах» перед «Решениями» впиши подраздел "
                   "«### Раунды» — строка на каждый показ аналитику: «- Раунд N — пункты A–B, "
                   "показан после T-<JIRA-ID>-NN»"]


def test_empty_journal_section_is_no_journal():
    out = dr.check_rounds(task(rounds=()))
    assert len(out) == 1 and out[0].startswith("журнала раундов нет")


def test_no_items_no_journal_silent():
    # НЕсрабатывание: таблиц с пунктами нет — журнал не нужен
    assert dr.check_rounds(task(rounds_head=False, decisions=(), boundaries=())) == []


def test_bad_journal_line_noted():
    out = dr.check_rounds(task(rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-02",
                                       "- раунд второй: пункт 4")))
    assert out == ["строка журнала раундов не разобрана: «- раунд второй: пункт 4» — форма: «- Раунд "
                   "N — пункты A–B, показан после T-<JIRA-ID>-NN» либо «- После T-<JIRA-ID>-KK (п. N "
                   "— иначе): новых пунктов нет — <основание>»"]


# 2. пункт ровно в одном раунде ----------------------------------------------------------------

def test_item_outside_rounds():
    out = dr.check_rounds(task(rounds=("- Раунд 1 — пункты 1–2, показан после T-ECO-1-02",)))
    assert out == ["пункт 3 вне раундов: пункт, появившийся после ответа аналитика, — следующий "
                   "раунд: впиши строку раунда, покажи пункт и дождись ответа; прямые слова "
                   "аналитика пунктом не делай — это факт с основанием T-…"]


def test_item_in_two_rounds():
    out = dr.check_rounds(task(rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-02",
                                       "- Раунд 2 — пункт 3, показан после T-ECO-1-02")))
    assert out == ["пункт 3 входит в раунды 1, 2 — пункт показывается одним раундом"]


def test_round_number_without_item():
    out = dr.check_rounds(task(rounds=("- Раунд 1 — пункты 1–4, показан после T-ECO-1-02",)))
    assert out == ["раунд 1: пункта 4 нет в таблицах «Решения» и «Границы захода»"]


@pytest.mark.parametrize("rng", ["1–3", "1—3", "1-3", "1, 2, 3", "1–2, 3", "1 – 3"])
def test_round_range_forms(rng):
    # НЕсрабатывание: диапазон тире, коротким тире, дефисом; перечень через запятую
    assert dr.check_rounds(task(rounds=(f"- Раунд 1 — пункты {rng}, показан после T-ECO-1-02",))) == []


def test_single_item_round_and_two_rounds():
    t = task(lines=("Постановка.", "Постановка верна.", "п. 1 — флаг не требуется. Границы приняты.",
                    "п. 4 — да."),
             rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-02",
                     "- Раунд 2 — пункт 4, показан после T-ECO-1-03"),
             boundaries=((2, "**«Форма»: не меняю** — DFR-004.", "T-ECO-1-03"),
                         (3, "**«Роли»: не меняю**.", "T-ECO-1-03"),
                         (4, "**«Процесс»: меняю шаг 2**.", "T-ECO-1-04")))
    assert dr.check_rounds(t) == []


# 3. строка показа существует ------------------------------------------------------------------

def test_shown_after_missing_line():
    out = dr.check_rounds(task(rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-07",)))
    assert out == ["раунд 1: показан после T-ECO-1-07 — такой строки нет в «Постановке (дословно)»"]


# 4. ответ позже показа ------------------------------------------------------------------------

def test_answer_not_after_show():
    # пункт показан после T-03, ответ — T-03: аналитик пункт не видел
    out = dr.check_rounds(task(rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-03",)))
    assert out == [f"пункт {n}: ответ T-ECO-1-03 не позже показа раунда 1 (показан после "
                   "T-ECO-1-03) — аналитик пункт не видел: покажи раунд и дождись ответа"
                   for n in (1, 2, 3)]


def test_answer_max_ref_counts():
    # ответ ссылается на две строки — берётся наибольшая
    t = task(lines=("Постановка.", "Постановка верна.", "Границы приняты.", "п. 1 — флаг не требуется."),
             rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-03",),
             decisions=((1, FLAG_Q, "T-ECO-1-03; T-ECO-1-04"),),
             boundaries=((2, "**«Форма»: не меняю** — DFR-004.", "T-ECO-1-04"),
                         (3, "**«Роли»: не меняю**.", "T-ECO-1-04")))
    assert dr.check_rounds(t) == []


def test_unanswered_item_not_checked():
    # НЕсрабатывание: пункт без ответа («—») сверкой 4 не проверяется
    t = task(rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-03",),
             decisions=((1, FLAG_Q, "—"),),
             boundaries=((2, "**«Форма»: не меняю** — DFR-004.", "—"), (3, "**«Роли»**.", "")))
    assert dr.check_rounds(t) == []


# 5. факт по аналогу или умолчанию назван пунктом ------------------------------------------

def test_fact_by_analog_not_named():
    out = dr.check_rounds(task(facts=(("Шаг 6: отклонение через функцию изменения статуса",
                                       "T-ECO-1-01, п. 1; аналог PROC-005, шаг 9"),)))
    assert out == ["факт «Шаг 6: отклонение через функцию изменения статуса»: закрыт аналогом в "
                   "комплекте, но пунктом «Границ захода» не назван — добавь границу и впиши в "
                   "основание «граница N»"]


@pytest.mark.parametrize("basis", ["аналог в комплекте: PROC-005; граница 2",
                                   "по аналогии с PROC-005 (вопрос 1)",
                                   "аналог PROC-005; решение 1", "аналог PROC-005, п. 3",
                                   "аналог PROC-005 — границы 2"])
def test_fact_by_analog_named_silent(basis):
    assert dr.check_rounds(task(facts=(("Шаг 6", basis),))) == []


@pytest.mark.parametrize("basis", ["T-ECO-1-01, п. 2; аналог PROC-005",
                                   "T-ECO-1-01 (п. 3); аналог PROC-005",
                                   "аналог PROC-005; граница 9"])
def test_fact_task_item_or_unknown_number_is_not_named(basis):
    # «п. N» за строкой постановки — пункт постановки; номер, которого нет в таблицах, — не пункт
    out = dr.check_rounds(task(facts=(("Шаг 6", basis),)))
    assert len(out) == 1 and "закрыт аналогом в комплекте" in out[0]


def test_fact_by_dfr_named_in_boundary_silent():
    # DFR-004 назван в тексте границы 2 — тихо
    assert dr.check_rounds(task(facts=(("Уведомлений нет", "T-ECO-1-01, п. 3; DFR-004"),))) == []


def test_fact_by_dfr_not_in_boundary():
    out = dr.check_rounds(task(facts=(("Состав ПФ без изменений", "DFR-003"),)))
    assert out == ["факт «Состав ПФ без изменений»: закрыт умолчанием DFR-003, но пунктом «Границ "
                   "захода» не назван — добавь границу и впиши в основание «граница N»"]


def test_fact_by_dfr_named_item_silent():
    assert dr.check_rounds(task(facts=(("Состав ПФ без изменений", "DFR-003; граница 3"),))) == []


def test_fact_analog_and_dfr():
    out = dr.check_rounds(task(facts=(("Факт", "аналог PROC-005; DFR-003"),)))
    assert out == ["факт «Факт»: закрыт аналогом в комплекте и умолчанием DFR-003, но пунктом "
                   "«Границ захода» не назван — добавь границу и впиши в основание «граница N»"]


@pytest.mark.parametrize("basis", ["T-ECO-1-01, п. 1", "правило канона: шаблон status-model",
                                   "T-ECO-1-03; правило канона"])
def test_fact_by_analyst_or_canon_silent(basis):
    assert dr.check_rounds(task(facts=(("Факт", basis),))) == []


def test_fact_head_trimmed():
    long = "Оркестратор при исходе «Заявка отклонена» подпроцесса PROC-006 переходит на шаг 16"
    out = dr.check_rounds(task(facts=((long, "аналог PROC-005"),)))
    assert out[0].startswith("факт «" + long[:60].rstrip() + "…»: закрыт аналогом")


def test_fact_basis_column_by_header():
    # колонка «Основание» — по шапке, не по месту: в средней колонке слово «аналог» не в счёт
    t = task().replace("| Факт | Дом (карточка, раздел или поле) | Основание |",
                       "| Факт | Основание | Дом (карточка, раздел или поле) |")
    t = t.replace("| Поле обязательно | «Форма» (SCR-CL-01) | T-ECO-1-01, п. 1 |",
                  "| Поле обязательно | аналог PROC-005 | «Форма» (SCR-CL-01) |")
    out = dr.check_rounds(t)
    assert len(out) == 1 and out[0].startswith("факт «Поле обязательно»: закрыт аналогом")


# 6. след после «иначе» -------------------------------------------------------------------

OTHERWISE = (3, "**«Роли»: не меняю**.", "T-ECO-1-03 (п. 3 — иначе: роль BANK_ADMIN добавить)")


def test_otherwise_without_trace():
    out = dr.check_rounds(task(boundaries=((2, "**«Форма»: не меняю** — DFR-004.", "T-ECO-1-03"),
                                           OTHERWISE)))
    assert out == ["граница 3 решена иначе (T-ECO-1-03): повтори для неё разбор по домам; факты, "
                   "закрытые аналогом или умолчанием, — пункты следующего раунда; новых пунктов нет "
                   "— впиши в «Раунды» строку «- После T-ECO-1-03 (п. 3 — иначе): новых пунктов нет "
                   "— <основание>»"]


def test_otherwise_with_next_round_silent():
    t = task(lines=("Постановка.", "Постановка верна.", "п. 3 — иначе.", "п. 4 — да."),
             rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-02",
                     "- Раунд 2 — пункт 4, показан после T-ECO-1-03"),
             boundaries=((2, "**«Форма»: не меняю** — DFR-004.", "T-ECO-1-03"), OTHERWISE,
                         (4, "**«Роли»: добавляю роль**.", "T-ECO-1-04")))
    assert dr.check_rounds(t) == []


def test_otherwise_with_after_line_silent():
    t = task(rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-02",
                     "- После T-ECO-1-03 (п. 3 — иначе): новых пунктов нет — роль добавляется "
                     "строкой постановки"),
             boundaries=((2, "**«Форма»: не меняю** — DFR-004.", "T-ECO-1-03"), OTHERWISE))
    assert dr.check_rounds(t) == []


def test_otherwise_after_line_wrong_item_or_empty_reason():
    t = task(rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-02",
                     "- После T-ECO-1-03 (п. 2 — иначе): новых пунктов нет — основание"),
             boundaries=((2, "**«Форма»: не меняю** — DFR-004.", "T-ECO-1-03"), OTHERWISE))
    assert any(n.startswith("граница 3 решена иначе") for n in dr.check_rounds(t))
    t = task(rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-02",
                     "- После T-ECO-1-03 (п. 3 — иначе): новых пунктов нет"),
             boundaries=((2, "**«Форма»: не меняю** — DFR-004.", "T-ECO-1-03"), OTHERWISE))
    out = dr.check_rounds(t)
    assert any("основание пусто" in n for n in out)
    assert any(n.startswith("граница 3 решена иначе") for n in out)


def test_otherwise_in_decision_not_checked():
    # НЕсрабатывание: решения сверкой 6 не проверяются; «иначе» в постановке, а не в ответе, — тоже
    t = task(lines=("Постановка.", "Постановка верна.", "п. 1 — иначе: флаг не требуется. Границы приняты."),
             decisions=((1, FLAG_Q, "T-ECO-1-03 (иначе: флаг не требуется)"),))
    assert dr.check_rounds(t) == []
    t = task(lines=("Постановка.", "Постановка верна.", "Границы приняты, иначе — нет."))
    assert dr.check_rounds(t) == []


def test_otherwise_word_boundary():
    # «иначе» — слово: «Иначеевка» не в счёт
    b = (3, "**«Роли»: не меняю**.", "T-ECO-1-03 (Иначеевка)")
    assert dr.check_rounds(task(boundaries=((2, "**«Форма»** — DFR-004.", "T-ECO-1-03"), b))) == []


# 7. состояние раундов и переход ------------------------------------------------------------

def test_state_to_edits():
    t = task()
    notes = dr.check_rounds(t)
    assert dr.rounds_state(t, notes) == ["раунд 1: пунктов 3, без ответа нет", "дальше: к правкам"]


def test_state_show_round():
    t = task(lines=("Постановка.", "Постановка верна.", "п. 1 — флаг не требуется. Границы приняты."),
             rounds=("- Раунд 1 — пункты 1–3, показан после T-ECO-1-02",
                     "- Раунд 2 — пункты 4–5, показан после T-ECO-1-03"),
             boundaries=((2, "**«Форма»** — DFR-004.", "T-ECO-1-03"), (3, "**«Роли»**.", "T-ECO-1-03"),
                         (4, "**«Процесс»**.", "—"), (5, "**«Справочник»**.", "")))
    notes = dr.check_rounds(t)
    assert notes == []
    assert dr.rounds_state(t, notes) == [
        "раунд 1: пунктов 3, без ответа нет", "раунд 2: пунктов 2, без ответа: 4, 5",
        "дальше: покажи аналитику раунд 2 (пункты 4–5) и жди ответа; комплект не правь"]


def test_state_fix_notes():
    t = task(rounds_head=False)
    notes = dr.check_rounds(t)
    assert dr.rounds_state(t, notes) == ["дальше: исправь замечания и запусти снова"]


def test_questions_cli_prints_state_last(tmp_path):
    repo = tdr.make_repo(tmp_path)
    tdr._w(repo / "tasks" / f"{K}.md", task())
    r = subprocess.run([sys.executable, str(Path(dr.__file__)), "--repo", str(repo), "--questions", K],
                       capture_output=True, encoding="utf-8",
                       env={"PYTHONIOENCODING": "utf-8", "PATH": __import__("os").environ["PATH"]})
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout.rstrip("\n").splitlines()
    assert "OK: замечаний по вопросам нет" in out
    assert out.index("OK: замечаний по вопросам нет") < out.index("раунд 1: пунктов 3, без ответа нет")
    assert out[-1] == "дальше: к правкам"


def test_questions_cli_notes_then_fix(tmp_path):
    repo = tdr.make_repo(tmp_path)
    tdr._w(repo / "tasks" / f"{K}.md", task(rounds_head=False))
    r = subprocess.run([sys.executable, str(Path(dr.__file__)), "--repo", str(repo), "--questions", K],
                       capture_output=True, encoding="utf-8",
                       env={"PYTHONIOENCODING": "utf-8", "PATH": __import__("os").environ["PATH"]})
    assert "- журнала раундов нет" in r.stdout
    assert r.stdout.rstrip("\n").splitlines()[-1] == "дальше: исправь замечания и запусти снова"


def test_check_report_includes_rounds(tmp_path):
    # --check: сверки раундов — вместе со сторожем ответа (типовая дельта без журнала)
    no_journal = tdr._TASK.replace("### Раунды\n\n- Раунд 1 — пункты 1–2, показан после T-ECO-123-01\n\n", "")
    assert no_journal != tdr._TASK
    repo = tdr.make_delta(tdr.make_repo(tmp_path), task=no_journal)
    notes = dr.check_report(tdr._filled_report(repo), repo)
    assert any(n.startswith("журнала раундов нет") for n in notes)
