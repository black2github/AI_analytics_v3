"""Таблицы матрицы выровнены (12.12.2026): общая функция выравнивания kitcheck.md.aligned (правило
ширины скрипта платформы align_tables.py), matrix_sync.py --write решает «не изменён» по ячейкам и
пишет выводимые таблицы выровненными, delta_report.py сравнивает строки матрицы по ячейкам."""
import re
import sys
from pathlib import Path
from typing import Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import delta_report as dr  # noqa: E402
from kitcheck import md  # noqa: E402
from app.scripts.CI import extint_registry as er  # noqa: E402
from app.scripts.CI import matrix_sync as ms  # noqa: E402
from tests.test_matrix_sync import kit, has_row, w, fm  # noqa: E402
from test_delta_report import _MATRIX, _git, _w, make_repo  # noqa: E402

_ROW = re.compile(r"^(\s*(?:>\s?)*)(\|.*)$")


def pipes(line: str):
    """Позиции «|» как у скрипта платформы (pipe_positions: «\\|» — два знака)."""
    row = _ROW.match(line).group(2).rstrip().replace("\\|", "\0\0")
    return [i for i, ch in enumerate(row) if ch == "|"]


def tables(text: str):
    out, block = [], []
    for ln in text.split("\n") + [""]:
        if ln.lstrip().startswith("|"):
            block.append(ln)
        elif block:
            out.append(block)
            block = []
    return out


def is_aligned(block) -> bool:
    first = pipes(block[0])
    return all(pipes(ln) == first for ln in block[1:])


# ---------------------------------------------------------------- общая функция

def test_aligned_moved_to_md_and_used_by_extint():
    assert er.aligned is md.aligned
    t = md.aligned(["ID", "Название"], [["A-1", "очень длинное название"], ["B", "x \\| y"]])
    assert is_aligned(t)
    assert t[1] == "| --- | ---------------------- |"
    # ширина не меньше 3, «\|» — два знака
    assert t[3] == "| B   | x \\| y                 |"


def test_aligned_block_keeps_cells_and_pads_short_rows():
    block = ["| A | Б |", "|---|---|", "| длинная ячейка | x |", "| y |"]
    out = md.aligned_block(block)
    assert is_aligned(out)
    assert [md.table_cells(r) for r in out] == [["A", "Б"], ["--------------", "---"],
                                                 ["длинная ячейка", "x"], ["y", ""]]


# ---------------------------------------------------------------- matrix_sync --write
# запись следует форме таблицы (12.12.2026): выровненная — выровненной, компактная — компактной,
# пустая — выровненной; «не изменён» — по ячейкам

DERIVED = ("registry", "fun", "proc", "sources")


def _block(text: str, key: str):
    sec = next(s for s in ms.parse_matrix(text) if s.key == key)
    t0, t1 = sec.tables[0]
    return text.split("\n")[t0:t1]


def _align_sections(m: Path, keys) -> None:
    """Выровнять таблицы названных разделов (как скрипт платформы), прочее — как есть."""
    text = m.read_text(encoding="utf-8")
    lines = text.split("\n")
    for sec in sorted((s for s in ms.parse_matrix(text) if s.key in keys),
                      key=lambda s: -s.tables[0][0]):
        t0, t1 = sec.tables[0]
        lines[t0:t1] = md.aligned_block(lines[t0:t1])
    m.write_text("\n".join(lines), encoding="utf-8", newline="")


def _add_ent(docs: Path, title: str = "Адрес") -> None:
    w(docs / "srs/data-model/ent-002.md", fm("ENT-002", "data-model", title))


def test_is_aligned_block_matches_platform_rule():
    assert md.is_aligned_block(["| ab | c   |", "| --- | --- |"]) is False
    assert md.is_aligned_block(["| ab  | c   |", "| --- | --- |", "| x \\| | y   |"]) is False
    assert md.is_aligned_block(md.aligned_block(["| a | x \\| y |", "|---|---|", "| длинное | z |"]))
    for t in (["| a | b |", "|---|---|", "| cc | d |"], ["| ab | c |", "| --- | --- |"]):
        assert md.is_aligned_block(t) is is_aligned(t)


def test_compact_table_changed_stays_compact_other_lines_byte_same(tmp_path):
    docs = kit(tmp_path)
    _add_ent(docs)
    m = docs / "traceability-matrix.md"
    before = m.read_text(encoding="utf-8")
    rep, code = ms.write(docs)
    assert code == 0, rep
    after = m.read_text(encoding="utf-8")
    assert "\n".join(rep[1:]) == "   «Реестр ID»: строк новых или изменённых 1, ушедших или изменённых 0"
    # одна добавленная строка — компактная, прочие строки файла байт в байт
    b, a = before.split("\n"), after.split("\n")
    assert len(a) == len(b) + 1
    extra = [ln for ln in a if ln not in b]
    assert extra == ["| ENT-002 | Адрес | `srs/data-model/ent-002.md` |"], extra
    assert [ln for ln in a if ln != extra[0]] == b
    assert not is_aligned(_block(after, "registry"))


def test_aligned_table_changed_rewritten_aligned_compact_neighbours_untouched(tmp_path):
    docs = kit(tmp_path)
    m = docs / "traceability-matrix.md"
    _align_sections(m, ("registry",))
    _add_ent(docs)
    before = m.read_text(encoding="utf-8")
    rep, code = ms.write(docs)
    assert code == 0, rep
    after = m.read_text(encoding="utf-8")
    assert is_aligned(_block(after, "registry")), after
    assert has_row("| ENT-002 | Адрес | `srs/data-model/ent-002.md` |", after)
    # компактные соседние таблицы и всё после реестра — байт в байт
    assert before.split("## Покрытие: функции")[1] == after.split("## Покрытие: функции")[1]
    assert not ms.check(docs)[1]


def test_aligned_table_new_row_widens_column_whole_table_rewritten(tmp_path):
    docs = kit(tmp_path)
    m = docs / "traceability-matrix.md"
    _align_sections(m, DERIVED)
    _add_ent(docs, "Адрес регистрации клиента по месту жительства и пребывания")
    old = _block(m.read_text(encoding="utf-8"), "registry")
    ms.write(docs)
    new = _block(m.read_text(encoding="utf-8"), "registry")
    assert is_aligned(new) and len(new) == len(old) + 1
    # колонка расширилась — переписаны все строки, ячейки прежних те же
    assert not set(old) & set(new)
    assert [md.table_cells(r) for r in old[2:]] == [md.table_cells(r) for r in new[2:]
                                                    if "ENT-002" not in r]


def test_empty_table_written_aligned(tmp_path):
    docs = kit(tmp_path)
    m = docs / "traceability-matrix.md"
    text = m.read_text(encoding="utf-8")
    fun = _block(text, "fun")
    # таблица раздела пуста (только шапка) — пишется выровненной: целевая форма
    m.write_text(text.replace("\n".join(fun), "\n".join(fun[:2])), encoding="utf-8", newline="")
    rep, code = ms.write(docs)
    assert code == 0, rep
    after = m.read_text(encoding="utf-8")
    assert is_aligned(_block(after, "fun")), after
    # НЕсрабатывание: непустые компактные таблицы остались компактными
    for key in ("registry", "proc", "sources"):
        assert _block(after, key) == _block(text, key)


def test_same_cells_untouched_aligned_and_compact_mixed(tmp_path):
    docs = kit(tmp_path)
    m = docs / "traceability-matrix.md"
    for keys in ((), ("registry", "proc"), DERIVED):
        if keys:
            _align_sections(m, keys)
        before = m.read_bytes()
        rep, code = ms.write(docs)
        assert code == 0 and "не перезаписан" in rep[0], (keys, rep)
        assert m.read_bytes() == before


def test_repeat_write_noop_for_both_forms(tmp_path):
    for n, keys in enumerate(((), DERIVED)):
        docs = kit(tmp_path / str(n))
        m = docs / "traceability-matrix.md"
        _align_sections(m, keys)
        _add_ent(docs)
        rep, _ = ms.write(docs)
        assert not any("выровнена" in ln for ln in rep), rep
        before = m.read_bytes()
        rep2, code2 = ms.write(docs)
        assert code2 == 0 and "не перезаписан" in rep2[0], rep2
        assert m.read_bytes() == before


def test_platform_aligned_matrix_changed_fact_all_derived_aligned(tmp_path):
    # приёмка (б) в малом: матрица выровнена целиком, факт изменён — четыре выводимые таблицы
    # проходят проверку платформы, ручные разделы не тронуты
    docs = kit(tmp_path)
    m = docs / "traceability-matrix.md"
    _align_sections(m, DERIVED + ("api", "debts"))
    _add_ent(docs)
    before = m.read_text(encoding="utf-8")
    ms.write(docs)
    after = m.read_text(encoding="utf-8")
    assert all(is_aligned(_block(after, k)) for k in DERIVED), after
    for k in ("api", "debts"):
        assert _block(after, k) == _block(before, k)


# ---------------------------------------------------------------- delta_report

def _commit(repo: Path, msg: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", msg)


def _align_matrix(repo: Path) -> None:
    m = repo / "traceability-matrix.md"
    text = m.read_text(encoding="utf-8")
    lines = text.split("\n")
    for t in reversed(tables(text)):
        i = lines.index(t[0])
        lines[i:i + len(t)] = md.aligned_block(t)
    _w(m, "\n".join(lines))


def _matrix_section(data: dict) -> dict:
    return {k: v for k, v in data["matrix"]["added"].items() if v} | {
        "removed:" + k: v for k, v in data["matrix"]["removed"].items() if v}


def test_delta_aligned_matrix_same_facts_section_empty(tmp_path):
    repo = make_repo(tmp_path)
    base = subprocess_out(repo, "rev-parse", "HEAD")
    _align_matrix(repo)
    _commit(repo, "выравнивание")
    data, err = dr.build(repo, base_arg=base)
    assert err is None, err
    assert _matrix_section(data) == {}, data["matrix"]


def test_delta_one_cell_changed_one_row(tmp_path):
    repo = make_repo(tmp_path)
    base = subprocess_out(repo, "rev-parse", "HEAD")
    _align_matrix(repo)
    m = repo / "traceability-matrix.md"
    text = m.read_text(encoding="utf-8")
    old = next(ln for ln in text.split("\n") if ln.startswith("| SCR-CL-02 ") and "→" in ln)
    _w(m, text.replace(old, old.replace("поля формы → атрибуты", "поля формы и атрибуты")))
    _align_matrix(repo)   # длина ячейки сменилась — таблица выровнена заново
    _commit(repo, "ячейка")
    data, err = dr.build(repo, base_arg=base)
    assert err is None, err
    added, removed = data["matrix"]["added"], data["matrix"]["removed"]
    assert [md.table_cells(r)[2] for r in added["links"]] == ["поля формы и атрибуты"]
    assert [md.table_cells(r)[2] for r in removed["links"]] == ["поля формы → атрибуты"]
    assert not added["registry"] and not removed["registry"]


def test_cells_changed_keeps_real_changes_and_order():
    added = ["| A  | 1 |", "| B | 2 |", "| C | 3 |"]
    removed = ["| A | 1 |", "| B | 22 |"]
    a, r = dr._cells_changed(added, removed)
    assert a == ["| B | 2 |", "| C | 3 |"] and r == ["| B | 22 |"]
    # одинаковая строка дважды снята и один раз добавлена — одна остаётся снятой
    a, r = dr._cells_changed(["| A | 1 |"], ["| A |  1 |", "|A|1|"])
    assert a == [] and r == ["|A|1|"]


def subprocess_out(repo: Path, *args: str) -> str:
    import subprocess
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True,
                          check=True).stdout.strip()


def test_matrix_fixture_has_tables():
    assert len(tables(_MATRIX)) == 3


# ---------------------------------------------------------------- delta_report: факты карточек

_SCR_PATH = "srs/screen-form/scr-cl-02.md"


def _align_card(repo: Path) -> None:
    p = repo / _SCR_PATH
    text = p.read_text(encoding="utf-8")
    lines = text.split("\n")
    for t in reversed(tables(text)):
        i = lines.index(t[0])
        lines[i:i + len(t)] = md.aligned_block(t)
    _w(p, "\n".join(lines))


def _card_facts(repo: Path, base: str) -> list:
    data, err = dr.build(repo, base_arg=base)
    assert err is None, err
    return [f["fact"] for f in data["facts"] if f["file"] == _SCR_PATH]


def _card_with_aligned_table(tmp_path) -> Tuple[Path, str]:
    repo = make_repo(tmp_path)
    p = repo / _SCR_PATH
    _w(p, p.read_text(encoding="utf-8").replace("| Имя | строка | да |\n",
                                                "| Имя | строка | да |\n| Отчество | строка | нет |\n"))
    _align_card(repo)
    _commit(repo, "выровнено")
    return repo, subprocess_out(repo, "rev-parse", "HEAD")


def test_card_facts_widened_column_one_changed_cell_one_fact(tmp_path):
    repo, base = _card_with_aligned_table(tmp_path)
    p = repo / _SCR_PATH
    text = p.read_text(encoding="utf-8")
    row = next(ln for ln in text.split("\n") if ln.startswith("| Отчество "))
    # ячейка длиннее колонки — после выравнивания меняются все строки таблицы
    _w(p, text.replace(row, "| Отчество | строка | да, если есть в документе |"))
    _align_card(repo)
    _commit(repo, "ячейка")
    facts = _card_facts(repo, base)
    assert facts == ["Отчество \\| строка \\| да, если есть в документе"], facts


def test_card_facts_added_row_stays_fact(tmp_path):
    # НЕсрабатывание: реально добавленная строка таблицы — факт, и при расширении колонки
    repo, base = _card_with_aligned_table(tmp_path)
    p = repo / _SCR_PATH
    text = p.read_text(encoding="utf-8")
    row = next(ln for ln in text.split("\n") if ln.startswith("| Отчество "))
    _w(p, text.replace(row, row + "\n| Дата рождения в формате документа | дата | да |"))
    _align_card(repo)
    _commit(repo, "строка")
    facts = _card_facts(repo, base)
    assert len(facts) == 1 and "Дата рождения в формате документа" in facts[0], facts


def test_card_facts_compact_table_unchanged_behaviour(tmp_path):
    # компактная таблица: изменённая строка — факт, как прежде
    repo = make_repo(tmp_path)
    base = subprocess_out(repo, "rev-parse", "HEAD")
    p = repo / _SCR_PATH
    _w(p, p.read_text(encoding="utf-8").replace("| Имя | строка | да |", "| Имя | строка | нет |"))
    _commit(repo, "ячейка")
    facts = _card_facts(repo, base)
    assert len(facts) == 1 and "нет" in facts[0], facts


def test_fact_text_without_alignment_padding():
    assert dr._fact_text("| Имя      | строка | да                |") == "Имя \\| строка \\| да"
    # «\|» в ячейке и пробелы внутри ячейки не трогаются
    assert dr._fact_text("| a  \\| b | c d |") == "a  \\\\| b \\| c d"
