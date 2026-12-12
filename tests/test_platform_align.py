"""platform_align.py (12.12.2026): разовое выравнивание таблиц комплекта скриптом платформы из
копии platform/manual-writing/ — результат как у запуска скрипта, сторож сохранности ячеек,
обход без sources/, bpm/, tech_docs/, tasks/, сохранение BOM и переводов строк, идемпотентность."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import platform_align as pa  # noqa: E402

SCRIPT = pa.ALIGN_SCRIPT

SAMPLES = {
    "plain.md": "# Т\n\n| A | Длинное имя |\n|---|---|\n| x | y |\n\nтекст | не таблица\n",
    "quote.md": "> | A | B |\n> |---|---|\n> | длинная ячейка | z |\n",
    "list.md": "- пункт\n\n  | A | B |\n  |:--|--:|\n  | слева | справа |\n",
    "code.md": "```text\n| a | bb |\n|---|---|\n| ccc | d |\n```\n",
    "code-md.md": "```markdown\n| a | bb |\n|---|---|\n| ccc | d |\n```\n",
    "crlf.md": "| A | B |\r\n|---|---|\r\n| длинное | z |\r\n",
    "bom.md": "﻿Заголовок\n\n| A | B |\n|---|---|\n| длинное | z |\n",
    "bom-first-row.md": "﻿| A | B |\n|---|---|\n| длинное | z |\n",
    "short.md": "| A | B | C |\n|---|---|---|\n| x |\n| y | z |\n",
    "escaped.md": "| A | B |\n|---|---|\n| a \\| b | c |\n",
    "aligned.md": "| A   | B   |\n| --- | --- |\n| x   | y   |\n",
    "single.md": "| одна строка |\n\nтекст\n",
    "two-tables.md": "| A | B |\n|---|---|\n| 1 | 2 |\n\n| C |\n|:-:|\n| длинное |\n",
    "no-newline-end.md": "| A | B |\n|---|---|\n| длинное | z |",
}


def _w(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))


def _run(docs: Path, write=False, script_path=SCRIPT):
    out = []
    return pa.run(docs, write=write, listing=True, script_path=script_path, out=out.append), out


@pytest.fixture
def kit(tmp_path):
    docs = tmp_path / "kit"
    for name, text in SAMPLES.items():
        _w(docs / "srs" / name, text)
    return docs


def test_script_copy_present():
    assert SCRIPT.is_file(), "копия скрипта платформы: platform_sync.py --kb …"


def test_result_equals_running_platform_script(kit, tmp_path):
    ref = tmp_path / "ref"
    shutil.copytree(kit, ref)
    for p in sorted((ref / "srs").glob("*.md")):
        subprocess.run([sys.executable, "-I", str(SCRIPT), str(p)], check=True,
                       capture_output=True)
    rc, out = _run(kit, write=True)
    assert rc == 0, out
    for name in SAMPLES:
        if name == "code.md":
            continue   # блок кода не markdown — не трогается (В2), скрипт платформы выравнивает
        assert (kit / "srs" / name).read_bytes() == (ref / "srs" / name).read_bytes(), name


def test_check_reports_then_write_then_idempotent(kit):
    rc, out = _run(kit)
    assert rc == 1 and "с невыровненными таблицами" in out[0], out
    before = {p: p.read_bytes() for p in kit.rglob("*.md")}
    assert {p: p.read_bytes() for p in kit.rglob("*.md")} == before   # --check ничего не пишет
    rc, out = _run(kit, write=True)
    assert rc == 0 and "отказов сторожа 0" in out[0], out
    rc, out = _run(kit)
    assert rc == 0 and "с невыровненными таблицами 0" in out[0], out
    mtimes = {p: p.stat().st_mtime_ns for p in kit.rglob("*.md")}
    rc, out = _run(kit, write=True)
    assert rc == 0 and "записано 0" in out[0]
    assert {p: p.stat().st_mtime_ns for p in kit.rglob("*.md")} == mtimes


def test_unchanged_files_not_rewritten(kit):
    # bom-first-row.md: BOM перед первой строкой — скрипт её строкой таблицы не считает и
    # выравнивает две следующие как таблицу (так же, как запуск скрипта) — файл меняется
    keep = [kit / "srs" / n for n in ("aligned.md", "single.md")]
    mtimes = {p: p.stat().st_mtime_ns for p in keep}
    _run(kit, write=True)
    assert {p: p.stat().st_mtime_ns for p in keep} == mtimes


def test_eol_and_bom_preserved(kit):
    _run(kit, write=True)
    crlf = (kit / "srs/crlf.md").read_bytes()
    assert crlf.count(b"\r\n") == 3 and crlf.count(b"\n") == 3
    assert crlf.startswith(b"| A       | B   |\r\n")
    bom = (kit / "srs/bom.md").read_bytes()
    assert bom.startswith(b"\xef\xbb\xbf") and b"| A       | B   |\n" in bom
    assert (kit / "srs/no-newline-end.md").read_bytes().endswith(b"| z   |")


def test_quote_list_code_like_platform(kit):
    _run(kit, write=True)
    assert (kit / "srs/quote.md").read_text(encoding="utf-8").splitlines()[1] == \
        "> | -------------- | --- |"
    assert "  | :---- | -----: |" in (kit / "srs/list.md").read_text(encoding="utf-8")
    assert "| ccc | d   |" in (kit / "srs/code-md.md").read_text(encoding="utf-8")


def test_code_block_tables_reported(kit):
    rc, out = _run(kit)
    line = next(l for l in out if l.startswith("i таблиц в блоках кода не выровнено"))
    assert line.startswith("i таблиц в блоках кода не выровнено: 1 — srs/code.md:2"), line
    assert "code-md.md" not in line and "quote.md" not in line


# --- блоки кода (В2): выравниваются только блоки markdown / md ------------------------------

_LANES = ("|Пользователь|\n|Виджет|\n|УС_РЕК|\n|сервис Корпкарт|\n|АБС Ф1|\n|Пользователь|\n")


def _one(tmp_path, text: str):
    docs = tmp_path / "kit"
    _w(docs / "a.md", text)
    before = (docs / "a.md").read_bytes()
    mtime = (docs / "a.md").stat().st_mtime_ns
    rc, out = _run(docs, write=True)
    return docs / "a.md", before, mtime, rc, out


def test_plantuml_lanes_untouched_not_written(tmp_path):
    p, before, mtime, rc, out = _one(tmp_path, "# Д\n\n```plantuml\n@startuml\n" + _LANES
                                     + ":1.1 Шаг;\n|Виджет|\n@enduml\n```\n")
    assert rc == 0 and p.read_bytes() == before and p.stat().st_mtime_ns == mtime
    assert "записано 0" in out[0]
    assert any(l.startswith("i таблиц в блоках кода не выровнено: 1 — a.md:5") for l in out), out


def test_block_without_language_untouched(tmp_path):
    p, before, *_ = _one(tmp_path, "```\n| a | bb |\n|---|---|\n| ccc | d |\n```\n")
    assert p.read_bytes() == before


def test_markdown_block_aligned_any_case(tmp_path):
    p, *_ = _one(tmp_path, "~~~MD\n| a | bb |\n|---|---|\n| ccc | d |\n~~~\n")
    assert "| ccc | d   |" in p.read_text(encoding="utf-8")


def test_document_table_right_after_closing_fence_aligned(tmp_path):
    p, *_ = _one(tmp_path, "```text\n| a | bb |\n|---|---|\n```\n| A | B |\n|---|---|\n"
                           "| длинное | z |\n")
    t = p.read_text(encoding="utf-8")
    assert "| a | bb |\n|---|---|\n```\n| A       | B   |" in t, t


def test_unclosed_block_untouched_to_end(tmp_path):
    p, before, *_ = _one(tmp_path, "| A | B |\n|---|---|\n| длинное | z |\n\n```markdown\n"
                                   "| a | bb |\n|---|---|\n| ccc | d |\n")
    t = p.read_text(encoding="utf-8")
    assert t.startswith("| A       | B   |") and t.endswith("| a | bb |\n|---|---|\n| ccc | d |\n")


def test_tilde_fence_and_nested_plantuml_in_markdown_sample(tmp_path):
    p, *_ = _one(tmp_path, "````markdown\n| a | bb |\n|---|---|\n| ccc | d |\n\n"
                           "```plantuml\n" + _LANES + "```\n````\n\n~~~\n| x | yy |\n|---|---|\n~~~\n")
    t = p.read_text(encoding="utf-8")
    assert "| ccc | d   |" in t                     # образец markdown — выровнен
    assert "```plantuml\n" + _LANES + "```" in t     # вложенная диаграмма — побайтно прежняя
    assert "~~~\n| x | yy |\n|---|---|\n~~~" in t    # ~~~ без языка — прежний


def test_frozen_lines_unit():
    lines = ["````md", "| a |", "```plantuml", "| b |", "```", "````", "```", "| c |"]
    # ````md — образец: вложенный plantuml заморожен, сам образец нет; дальше незакрытый блок
    assert pa.frozen_lines(lines) == [False, False, True, True, True, False, True, True]
    # по правилу прибора ограждение того же вида и длины закрывает блок и с инфо-строкой:
    # «```plantuml» закрывает «```md», дальше «| b |» — текст документа
    assert pa.frozen_lines(["```md", "| a |", "```plantuml", "| b |"]) == [False] * 4


# --- сторож сохранности ---------------------------------------------------------------

def _broken_script(tmp_path: Path, patch: str) -> Path:
    src = SCRIPT.read_text(encoding="utf-8")
    p = tmp_path / "broken" / "align_tables.py"
    _w(p, src + "\n\n_orig_align = align\n\n\ndef align(block):\n" + patch)
    return p


def test_guard_fires_on_changed_cell_file_not_written(kit, tmp_path):
    bad = _broken_script(tmp_path, "    out = _orig_align(block)\n"
                                   "    return [out[0].replace('A', 'А', 1)] + out[1:]\n")
    before = (kit / "srs/plain.md").read_bytes()
    rc, out = _run(kit, write=True, script_path=bad)
    assert rc == 1
    ref = [l for l in out if l.startswith("✗ отказ") and "srs/plain.md" in l]
    assert ref and "строка 3: ячейки до и после различаются" in ref[0], out
    assert (kit / "srs/plain.md").read_bytes() == before


def test_guard_fires_on_lost_row(kit, tmp_path):
    bad = _broken_script(tmp_path, "    return _orig_align(block)[:-1]\n")
    before = (kit / "srs/plain.md").read_bytes()
    rc, out = _run(kit, write=True, script_path=bad)
    assert rc == 1 and any("srs/plain.md" in l and "строк в таблице было 3, стало 2" in l
                           for l in out), out
    assert (kit / "srs/plain.md").read_bytes() == before


def test_guard_fires_on_separator_colon_lost(kit, tmp_path):
    bad = _broken_script(tmp_path, "    return [l.replace(':', '-') for l in _orig_align(block)]\n")
    rc, out = _run(kit, write=True, script_path=bad)
    assert any("srs/list.md" in l and "разделитель изменился" in l for l in out), out


def test_guard_silent_on_padding_short_rows_and_escapes(kit):
    # НЕсрабатывание: пустые ячейки дополнения, «\|», цитата, отступ, двоеточия
    rc, out = _run(kit, write=True)
    assert rc == 0 and not any(l.startswith("✗ отказ") for l in out), out
    assert "| x   |     |     |" in (kit / "srs/short.md").read_text(encoding="utf-8")


def test_guard_unit():
    b = pa.Block(0, ["| a | b |", "|---|---|", "| x |"], ["| a   | b   |", "| --- | --- |",
                                                         "| x   |     |"])
    pa.guard(b)
    with pytest.raises(pa.GuardError):
        pa.guard(b._replace(after=["| a   | b   |", "| --- | --- |", "| y   |     |"]))
    with pytest.raises(pa.GuardError):
        pa.guard(b._replace(after=["> | a   | b   |", "> | --- | --- |", "> | x   |     |"]))


# --- обход ------------------------------------------------------------------------------

def test_walk_skips_human_sources_tasks_and_dot_dirs(tmp_path):
    docs = tmp_path / "kit"
    t = SAMPLES["plain.md"]
    for rel in ("srs/a.md", "README.md", "sources/x.md", "bpm/x.md", "tech_docs/x.md",
                "tasks/ECO-1.md", "srs/tasks/x.md", ".git/x.md", ".claude/x.md", "srs/b.txt"):
        _w(docs / rel, t)
    got = [p.relative_to(docs).as_posix() for p in pa.walk(docs)]
    assert got == ["README.md", "srs/a.md"]


def test_non_utf8_skipped(tmp_path):
    docs = tmp_path / "kit"
    (docs / "srs").mkdir(parents=True)
    (docs / "srs/cp.md").write_bytes("| A | Б |\n|---|---|\n| длинное | z |\n".encode("cp1251"))
    rc, out = _run(docs, write=True)
    assert rc == 0 and any("i не UTF-8, пропущен: srs/cp.md" in l for l in out), out


def test_no_docs_or_no_script_code_2(tmp_path):
    assert _run(tmp_path / "nope")[0] == 2
    (tmp_path / "kit").mkdir()
    rc, out = _run(tmp_path / "kit", script_path=tmp_path / "none.py")
    assert rc == 2 and "platform_sync.py" in out[0]


def test_cli(kit):
    assert pa.main(["--docs", str(kit), "--check"]) == 1
    assert pa.main(["--docs", str(kit), "--write"]) == 0
    assert pa.main(["--docs", str(kit)]) == 0
