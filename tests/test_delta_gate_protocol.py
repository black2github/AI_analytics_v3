"""Порог гейта в проверке отчёта дельты (delta_report.py --check, п. 12; постановка прибору
2026-12-13 по прогону change на слабой модели: гейт ответил «новых блокеров 1», агент назвал
блокер в отчёте и сдал заход, --check ответил OK). Протокол гейта gate-<JIRA-ID>.md читается
из папки отчёта дельты; гейт не запускается. Замечания, код выхода 0."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import delta_report as dr  # noqa: E402
import test_delta_report as tdr  # noqa: E402

NEW_1 = ("   новый: [TECH-029] типы вне закрытого набора платформы не описаны в README комплекта: "
         "task ×1 (T) — описать в таблице типов — строки нет в базе")
NEW_2 = "   новый: [AN-005] srs/control/ctl-cl-001.md: брак — новая причина"


def protocol(n_new=0, new_lines=(), tail="i база trunk = abcdef12: прогон гейта на рабочей копии "
             "коммита 12 с, копия снята"):
    head = ("# Гейт переноса: docs-x\n\n| Статус | Критерий | Проверка | Результат |\n"
            "|---|---|---|---|\n| ✗ блокер | TECH-029 | типы документов | … |\n\n"
            f"ИТОГ: NOT READY — блокеров {3 + n_new} (новых {n_new}), предупреждений 1\n")
    body = f"относительно базы abcdef12: новых блокеров {n_new}, прежних 3, ушло 0\n"
    body += "".join(ln + "\n" for ln in new_lines) + tail + "\n"
    return head + body + ("\n## Сравнение с базой\n\nОтносительно базы `abcdef12` (`trunk`): новых "
                          f"блокеров {n_new}, прежних 3, ушло 0.\n")


def make_case(tmp_path, gate_text=None, task=tdr._TASK):
    repo = tdr.make_delta(tdr.make_repo(tmp_path), task=task)
    rep = tmp_path / "rep" / "delta-ECO-123.md"
    tdr._w(rep, tdr._filled_report(repo))
    if gate_text is not None:
        g = rep.parent / "gate-ECO-123.md"
        tdr._w(g, gate_text)
        future = time.time() + 60          # протокол записан после правок комплекта
        os.utime(g, (future, future))
    return repo, rep


def notes(repo, rep):
    return dr.check_report(rep.read_text(encoding="utf-8"), repo, report_path=rep)


def test_no_new_blockers_silent(tmp_path):
    # НЕсрабатывание: протокол рядом, сравнение с базой есть, новых 0, свежий
    repo, rep = make_case(tmp_path, protocol(0))
    assert notes(repo, rep) == []


def test_without_report_path_not_checked(tmp_path):
    # без пути отчёта (вызов функцией, как в прежних тестах) пункт не проверяется
    repo, rep = make_case(tmp_path, None)
    assert dr.check_report(rep.read_text(encoding="utf-8"), repo) == []


def test_protocol_missing(tmp_path):
    repo, rep = make_case(tmp_path, None)
    assert notes(repo, rep) == [
        "гейт не прогнан: нет протокола gate-ECO-123.md рядом с отчётом — запусти "
        "transfer_gate.py --src . --base <база> --report <путь>"]


def test_protocol_of_other_task_not_counted(tmp_path):
    # протокол чужой задачи рядом — не протокол этого захода
    repo, rep = make_case(tmp_path, None)
    tdr._w(rep.parent / "gate-ECO-999.md", protocol(0))
    assert any("нет протокола gate-ECO-123.md" in n for n in notes(repo, rep))


def test_protocol_without_base_line(tmp_path):
    text = protocol(0).replace("относительно базы abcdef12: новых блокеров 0, прежних 3, ушло 0\n", "")
    text = text.replace("ИТОГ: NOT READY — блокеров 3 (новых 0)", "ИТОГ: NOT READY — блокеров 3")
    text = text.split("\n## Сравнение с базой")[0] + "\n"
    repo, rep = make_case(tmp_path, text)
    assert notes(repo, rep) == ["гейт прогнан без --base: новые блокеры не отделены от прежних"]


def test_protocol_base_failed(tmp_path):
    # сбой прогона базы: строки сравнения нет, причина из протокола — в замечании
    text = ("ИТОГ: NOT READY — блокеров 3, предупреждений 1\n✗ --base trunk: прогон базы упал: "
            "OSError() — сравнение с базой не выполнено\n")
    repo, rep = make_case(tmp_path, text)
    out = notes(repo, rep)
    assert len(out) == 1 and out[0].startswith("гейт прогнан без --base: новые блокеры не отделены "
                                               "от прежних (в протоколе: «✗ --base trunk: прогон")


def test_base_line_in_section_text_not_counted(tmp_path):
    # «Относительно базы …» в абзаце раздела «Сравнение с базой» — не строка итога:
    # без строки итога — замечание «без --base», а не тишина
    text = protocol(0).replace("относительно базы abcdef12: новых блокеров 0, прежних 3, ушло 0\n", "")
    repo, rep = make_case(tmp_path, text)
    assert notes(repo, rep) == ["гейт прогнан без --base: новые блокеры не отделены от прежних"]


def test_new_blockers_listed(tmp_path):
    repo, rep = make_case(tmp_path, protocol(2, [NEW_1, NEW_2]))
    assert notes(repo, rep) == [
        "новых блокеров гейта 2 — заход не сдаётся: исправь их и прогони гейт снова"
        "\n  " + NEW_1.strip() + "\n  " + NEW_2.strip()]


def test_new_blockers_with_more_line(tmp_path):
    more = "   … ещё 3 (полный перечень — отчёт --report)"
    repo, rep = make_case(tmp_path, protocol(23, [NEW_1, more]))
    out = notes(repo, rep)
    assert len(out) == 1 and out[0].startswith("новых блокеров гейта 23 — заход не сдаётся")
    assert out[0].endswith("\n  … ещё 3 (полный перечень — отчёт --report)")


def test_gate_stopped_before_checks(tmp_path):
    # гейт остановился до проверок: строка сравнения в другой форме, блокер новый
    text = ("ИТОГ: NOT READY\nотносительно базы trunk: база не прогонялась — гейт остановился до "
            "проверок; новых блокеров 1, прежних 0, ушло 0\n")
    repo, rep = make_case(tmp_path, text)
    assert notes(repo, rep) == ["новых блокеров гейта 1 — заход не сдаётся: исправь их и прогони "
                                "гейт снова"]


def test_protocol_older_than_edits(tmp_path):
    repo, rep = make_case(tmp_path, protocol(0))
    g = rep.parent / "gate-ECO-123.md"
    past = time.time() - 3600
    os.utime(g, (past, past))
    out = notes(repo, rep)
    assert len(out) == 1
    assert out[0].startswith("гейт прогнан до последних правок — прогони снова (после протокола "
                             "gate-ECO-123.md изменены: ")
    assert "`srs/screen-form/scr-cl-02.md`" in out[0] and "`tasks/ECO-123.md`" not in out[0]


def test_task_edited_after_protocol_silent(tmp_path):
    # НЕсрабатывание: после гейта правилась только постановка (ответ аналитика) — tasks/ не в счёт
    repo, rep = make_case(tmp_path, protocol(0))
    t = repo / "tasks" / "ECO-123.md"
    later = time.time() + 120
    os.utime(t, (later, later))
    assert notes(repo, rep) == []


def test_stale_and_new_both_noted(tmp_path):
    repo, rep = make_case(tmp_path, protocol(1, [NEW_1]))
    g = rep.parent / "gate-ECO-123.md"
    past = time.time() - 3600
    os.utime(g, (past, past))
    out = notes(repo, rep)
    assert [n.split(" — ")[0] for n in out] == ["новых блокеров гейта 1",
                                                "гейт прогнан до последних правок"]


def test_no_task_not_checked(tmp_path):
    # заход по выгрузке (постановки в дельте нет) — пунктом не проверяется
    repo = tdr.make_delta(tdr.make_repo(tmp_path))
    (repo / "tasks" / "ECO-123.md").unlink()
    rep = tmp_path / "rep" / "delta-x.md"
    tdr._w(rep, tdr._filled_report(repo).replace("ECO-123", "ECO-0"))
    data, err = dr.build(repo)
    assert err is None and data["task"] == ""
    assert dr.gate_protocol_notes(rep.parent, data) == []


def test_cli_reads_protocol_next_to_report(tmp_path):
    repo, rep = make_case(tmp_path, protocol(1, [NEW_1]))
    r = tdr._cli("--repo", str(repo), "--check", str(rep))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "- новых блокеров гейта 1 — заход не сдаётся" in r.stdout
    assert "\n  новый: [TECH-029]" in r.stdout
    assert "i замечаний: 1 — отчёт к сдаче не готов" in r.stdout
