# -*- coding: utf-8 -*-
"""Гейт переноса отчитывается кодами действующего списка платформы (постановка К-06, 12.12.2026):
«Критерии готовности документации сервиса», версия 1.0 от 25.11.2026, dor/readiness-criteria.md —
коды TECH-001…030 и AN-001…016 вместо чек-листа DoR версии 1.2.

Проверяется: сводка по критериям — 30 строк в порядке номеров, четыре значения «Результата»;
критерий с ручной частью без ✗ — «Не проверен», с ✗ — «Не выполнен»; TECH-009 — «Не применяется»;
в выводе и отчёте нет прежних кодов; шапка называет редакцию; сторож редакции в
platform_sync.py --check. НЕсрабатывание: вердикт и счёт отметок на фикстурах гейта — как до смены
кодов (числа сняты прежним кодом на чистом HEAD acec09f2); отчёт --baseline с прежними кодами не
даёт ложных «новых» блокеров."""
import collections
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import transfer_gate as tg  # noqa: E402
import platform_sync as ps  # noqa: E402
from tests.test_transfer_gate import _OQ_OPEN, make_src, platform_catalog  # noqa: E402,F401

_OLD_CODE_RE = re.compile(r"\b(?:SDLC|CORE|FMT|TRF)-\d+")


def _run(src: Path, **kw):
    kw.setdefault("no_validator", True)
    return tg.run_gate(src, **kw)


def _summary(rows):
    """{код: (результат, основание)} из раздела сводки."""
    out = {}
    for ln in tg.criteria_summary(rows):
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if len(cells) == 4 and re.fullmatch(r"TECH-\d{3}", cells[0]):
            out[cells[0]] = (cells[2], cells[3])
    return out


def _report(tmp_path: Path, src: Path, **kw) -> str:
    lines, _ready, data = _run(src, fmt="table", **kw)
    rep = tmp_path / "gate.md"
    tg.write_report(rep, src, lines, data)
    return rep.read_text(encoding="utf-8")


# ---------------------------------------------------------------- сводка

def test_summary_has_30_rows_in_order(tmp_path):
    txt = _report(tmp_path, make_src(tmp_path))
    part = txt.split("## Сводка по критериям платформы", 1)[1].split("## Реестр долгов", 1)[0]
    codes = re.findall(r"^\| (TECH-\d{3}) \|", part, re.M)
    assert codes == [f"TECH-{i:03d}" for i in range(1, 31)]
    assert "| Критерий | Влияние на старт | Результат | Основание |" in part
    assert "`AN-001…AN-016` гейт не оценивает; слой BRD — строки `AN-013`." in part
    # раздел — после таблицы строк, перед реестром долгов
    assert txt.index("| Статус | Критерий | Проверка | Результат |") < txt.index(
        "## Сводка по критериям платформы") < txt.index("## Реестр долгов")


def test_four_results_on_fixture(tmp_path):
    _l, _r, data = _run(make_src(tmp_path, oq=_OQ_OPEN))
    s = _summary(data["lines"])
    assert s["TECH-008"][0] == "Не выполнен"      # открытый вопрос без долга — ✗
    assert s["TECH-018"][0] == "Выполнен"         # матрица ✓, ручной части нет
    assert s["TECH-001"][0] == "Не проверен"      # автоматической части нет
    assert s["TECH-009"][0] == "Не применяется"
    assert s["TECH-001"][1] == ("гейт не проверяет; вручную подтвердить: ответственный за "
                                "содержание и способ связи указаны в комплекте")


def test_manual_part_without_blocker_not_checked_with_blocker_failed():
    ok = _summary([{"mark": "✓", "criterion": "TECH-025"}])
    assert ok["TECH-025"] == ("Не проверен", "автоматическая часть без находок; вручную "
                              "подтвердить: таблицу истории изменений гейт не проверяет: критерий "
                              "расходится с нотацией платформы")
    bad = _summary([{"mark": "✓", "criterion": "TECH-025"}, {"mark": "✗", "criterion": "TECH-025"}])
    assert bad["TECH-025"][0] == "Не выполнен"
    warn = _summary([{"mark": "⚠", "criterion": "TECH-029"}])
    assert warn["TECH-029"][0] == "Не проверен"
    assert warn["TECH-029"][1].startswith("автоматическая часть: предупреждений 1, блокеров нет; ")


def test_tech009_always_not_applicable():
    for rows in ([], [{"mark": "✗", "criterion": "TECH-009"}], [{"mark": "✓", "criterion": "TECH-009"}]):
        assert _summary(rows)["TECH-009"][0] == "Не применяется"


def test_summary_edge_reads():
    # нет строк у критерия с автоматической частью — проверка не запускалась
    assert _summary([])["TECH-021"][1].startswith("строк гейта нет (CODEOWNERS): проверка в этом "
                                                  "режиме не запускалась")
    # одна строка на два кода — засчитывается обоим; кортеж (ранний выход гейта) — как словарь
    s = _summary([("✗", "TECH-021, TECH-022", "x", "t")])
    assert s["TECH-021"][0] == s["TECH-022"][0] == "Не выполнен"
    # только ⚠ без ✓ у критерия без ручной части — не «Выполнен»
    assert _summary([{"mark": "⚠", "criterion": "TECH-024"}])["TECH-024"][0] == "Не проверен"
    # ✓ и ⚠ без ✗ — «Выполнен», предупреждения названы в основании
    s = _summary([{"mark": "✓", "criterion": "TECH-018"}, {"mark": "⚠", "criterion": "TECH-018"}])
    assert s["TECH-018"] == ("Выполнен", "строк ✓ 1, ⚠ 1 — таблица выше")
    # AN-013 в сводку раздела 1 не входит
    assert "AN-013" not in _summary([{"mark": "✗", "criterion": "AN-013"}])


# ---------------------------------------------------------------- коды и шапка

@pytest.mark.parametrize("fmt", ["table", "log"])
def test_no_old_codes_in_output_and_report(tmp_path, fmt):
    src = make_src(tmp_path, oq=_OQ_OPEN)
    lines, _r, data = _run(src, fmt=fmt)
    text = "\n".join(lines)
    assert not _OLD_CODE_RE.search(text), _OLD_CODE_RE.findall(text)
    assert "DoR v1.2" not in text and "чек-лист DoR" not in text
    rep = tmp_path / "gate.md"
    tg.write_report(rep, src, lines if fmt == "table" else tg.run_gate_table_lines(data), data)
    rtxt = rep.read_text(encoding="utf-8")
    assert not _OLD_CODE_RE.search(rtxt), _OLD_CODE_RE.findall(rtxt)
    assert "DoR v1.2" not in rtxt and "чек-лист DoR" not in rtxt
    assert all(re.fullmatch(r"(?:TECH|AN)-\d{3}(?:, (?:TECH|AN)-\d{3})*|ПРИБОР|ВАЛИДАТОР|РЕЖИМ",
                            r["criterion"]) for r in data["lines"]), data["lines"]


def test_report_header_names_edition(tmp_path):
    txt = _report(tmp_path, make_src(tmp_path))
    head = txt.split("| Статус |", 1)[0]
    assert ("Критерии: Критерии готовности документации сервиса, версия 1.0 от 25.11.2026, "
            "`dor/readiness-criteria.md`") in head
    assert "## Ручная часть протокола до подключения" in txt
    assert "- **AN-010** — происхождение правил" in txt
    assert "- **TECH-014** — обратные ссылки от внешних контрактов" in txt


def test_legend_names_list_and_sections(tmp_path):
    lines, _r, _d = _run(make_src(tmp_path), fmt="table")
    legend = lines[-1]
    assert legend.startswith("Критерии — коды действующего списка платформы: Критерии готовности "
                             "документации сервиса, версия 1.0 от 25.11.2026, dor/readiness-criteria.md.")
    assert "гейт переноса строже списка" in legend and "кроме слоя BRD (AN-013)" in legend


# ---------------------------------------------------------------- НЕсрабатывание

@pytest.mark.parametrize("kw, rk, ready, counts", [
    ({}, {}, True, {"i": 5, "⚠": 3, "✓": 17}),
    ({"oq": _OQ_OPEN}, {}, False, {"i": 5, "⚠": 3, "✓": 16, "✗": 1}),
    ({"oq": _OQ_OPEN}, {"after_step": True}, True, {"i": 7, "⚠": 2, "✓": 16}),
])
def test_verdict_and_mark_counts_unchanged(tmp_path, kw, rk, ready, counts):
    _l, got_ready, data = _run(make_src(tmp_path, **kw), **rk)
    assert got_ready is ready
    assert dict(collections.Counter(r["mark"] for r in data["lines"])) == counts


def test_baseline_with_old_codes_gives_no_new_blockers(tmp_path):
    src = make_src(tmp_path, oq=_OQ_OPEN)
    txt = _report(tmp_path, src)
    assert "| ✗ блокер | TECH-008 | открытые вопросы |" in txt
    old = tmp_path / "old.md"
    old.write_text(txt.replace("| TECH-008 |", "| CORE-20 |"), encoding="utf-8")
    lines, _r, _d = _run(src, fmt="table", baseline=old)
    assert any(l.startswith("новых блокеров 0") for l in lines), "\n".join(lines)
    assert tg.legacy_code("SDLC-08", "README: ссылка на матрицу", "") == "TECH-003"
    assert tg.legacy_code("SDLC-05", "glossary.md", "") == "TECH-019"
    assert tg.legacy_code("CORE-09", "ссылки и артефакты", "долги ссылок (link_debts):") == "TECH-008"
    assert tg.legacy_code("ПРИБОР", "", "") == "ПРИБОР"
    assert tg.legacy_code("CORE-09", "долги ссылок (link_debts)", "долг НЕИСПОЛНИМ: …") == "TECH-008"
    assert tg.legacy_code("CORE-09", "ссылки и артефакты", "файл-артефакт: нет файла") == "TECH-006"


# ---------------------------------------------------------------- сторож редакции

pytestmark_git = pytest.mark.skipif(shutil.which("git") is None, reason="нужен git")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout


def _kb(tmp_path: Path, criteria) -> Path:
    kb = tmp_path / "kb"
    kb.mkdir()
    for args in (("init", "-q"), ("config", "user.email", "t@local"), ("config", "user.name", "t"),
                 ("config", "core.autocrlf", "false")):
        _git(kb, *args)
    files = {f"{ps.SKILL_DIR}/SKILL.md": "---\nname: a\nversion: 0.14.0\n---\n# Навык\n",
             f"{ps.SKILL_DIR}/scripts/validate_analytics_docs.py": "print('v')\n",
             f"{ps.SKILL_DIR}/scripts/russian_yo.py": "W = 1\n",
             f"{ps.SKILL_DIR}/rules/common.yaml": "a: 1\n",
             f"{ps.SKILL_DIR}/rules/russian-yo.json": "{}\n"}
    if criteria is not None:
        files[ps.CRITERIA_PATH] = criteria
    for rel, text in files.items():
        p = kb / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    _git(kb, "add", "-A")
    _git(kb, "commit", "-q", "-m", "kb")
    return kb


def _crit(version: str, date: str) -> str:
    return (f"---\nauthor: А\ndate: {date}\nversion: {version}\nstatus: Принято\n---\n\n"
            "# Критерии\n\n| 1 | TECH-001 | … |\n")


@pytestmark_git
def test_guard_same_edition_no_warning(tmp_path):
    kb = _kb(tmp_path, _crit("1.0", "25.11.2026"))
    dest = tmp_path / "platform"
    assert ps.sync(kb, "HEAD", dest, out=lambda s: None) == 0
    out = []
    assert ps.sync(kb, "HEAD", dest, check=True, out=out.append) == 0
    assert not any(s.startswith("⚠") for s in out), out
    assert out[0] == ("✓ редакция критериев платформы 1.0 от 25.11.2026 (dor/readiness-criteria.md) "
                      "совпадает с гейтом")
    assert not (dest / "dor").exists() and not (dest / "readiness-criteria.md").exists()


@pytestmark_git
def test_guard_other_version_warns_exit_code_unchanged(tmp_path):
    kb = _kb(tmp_path, _crit("1.1", "20.01.2027"))
    dest = tmp_path / "platform"
    assert ps.sync(kb, "HEAD", dest, out=lambda s: None) == 0
    out = []
    assert ps.sync(kb, "HEAD", dest, check=True, out=out.append) == 0
    assert ("⚠ редакция критериев платформы изменилась: была 1.0 от 25.11.2026, стала 1.1 от "
            "20.01.2027; сверить таблицу кодов гейта") in out


@pytestmark_git
def test_guard_missing_file_warns(tmp_path):
    kb = _kb(tmp_path, None)
    dest = tmp_path / "platform"
    assert ps.sync(kb, "HEAD", dest, out=lambda s: None) == 0
    out = []
    assert ps.sync(kb, "HEAD", dest, check=True, out=out.append) == 0
    sha = _git(kb, "rev-parse", "HEAD").strip()
    assert (f"⚠ редакция критериев платформы изменилась: была 1.0 от 25.11.2026, стала — файла "
            f"dor/readiness-criteria.md в коммите {sha[:7]} нет; сверить таблицу кодов гейта") in out
