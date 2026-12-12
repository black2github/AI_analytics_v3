"""Гейт переноса снимает свои временные каталоги (12.12.2026).

Сборка несёт .git валидатора; git на Windows кладёт объекты с признаком «только чтение», и
shutil.rmtree(..., ignore_errors=True) оставлял каталог молча (в %TEMP% — около 2260 каталогов
transfer-gate-*). Теперь признак снимается обработчиком; не снялось — строка i с путём.
"""
import os
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import transfer_gate as tg  # noqa: E402
from test_transfer_gate import _w, git_commit, make_src, platform_catalog  # noqa: E402,F401


def _track(monkeypatch):
    made = []
    real = tg.tempfile.mkdtemp

    def mk(*a, **kw):
        d = real(*a, **kw)
        made.append(Path(d))
        return d
    monkeypatch.setattr(tg.tempfile, "mkdtemp", mk)
    return made


def _readonly_in_stage(monkeypatch):
    """В сборку кладётся файл «только чтение» — как объект git валидатора."""
    real = tg.stage_kit

    def stage(docs, target):
        res = real(docs, target)
        ro = Path(target) / ".git" / "objects" / "ab" / "cdef"
        ro.parent.mkdir(parents=True, exist_ok=True)
        ro.write_bytes(b"x")
        os.chmod(ro, stat.S_IREAD)
        return res
    monkeypatch.setattr(tg, "stage_kit", stage)


def test_remove_tree_readonly_file(tmp_path):
    d = tmp_path / "t"
    f = d / ".git" / "objects" / "x"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"x")
    os.chmod(f, stat.S_IREAD)
    assert tg.remove_tree(d) is None and not d.exists()
    assert tg.remove_tree(d) is None  # каталога нет — не ошибка


def test_gate_temp_dir_removed_with_readonly_files(tmp_path, monkeypatch):
    made = _track(monkeypatch)
    _readonly_in_stage(monkeypatch)
    lines, _r, _d = tg.run_gate(make_src(tmp_path), no_validator=True)
    stage = [d for d in made if d.name.startswith("transfer-gate-")]
    assert stage and all(not d.exists() for d in stage)
    assert not any(l.startswith(tg._TMP_LEFT) for l in lines)


def test_gate_temp_dir_not_removed_reported(tmp_path, monkeypatch):
    made = _track(monkeypatch)
    monkeypatch.setattr(tg, "remove_tree", lambda p: "PermissionError: занято")
    lines, _r, _d = tg.run_gate(make_src(tmp_path), no_validator=True)
    stage = [d for d in made if d.name.startswith("transfer-gate-")]
    left = [l for l in lines if l.startswith(tg._TMP_LEFT)]
    assert len(left) == 1 and str(stage[0]) in left[0] and "занято" in left[0]
    monkeypatch.undo()
    for d in stage:
        tg.remove_tree(d)


def test_keep_replaces_previous_build_with_readonly(tmp_path, monkeypatch):
    # --keep: прежняя сборка с .git валидатора снимается (раньше rmtree падал на «только чтение»)
    keep = tmp_path / "keep"
    ro = keep / ".git" / "objects" / "x"
    ro.parent.mkdir(parents=True)
    ro.write_bytes(b"x")
    os.chmod(ro, stat.S_IREAD)
    lines, _r, _d = tg.run_gate(make_src(tmp_path), no_validator=True, keep=keep)
    assert not ro.exists() and (keep / "traceability-matrix.md").is_file()


def test_base_copy_and_its_stage_removed(tmp_path, monkeypatch):
    import subprocess
    made = _track(monkeypatch)
    _readonly_in_stage(monkeypatch)
    src = git_commit(make_src(tmp_path))
    lines, _r, data = tg.run_gate(src, no_validator=True, base="HEAD")
    assert "sha" in data["base"]
    assert made and all(not d.exists() for d in made)  # сборки обоих прогонов и копия базы
    assert not any(l.startswith(tg._TMP_LEFT) for l in lines)
    wl = subprocess.run(["git", "-C", str(src), "worktree", "list"], capture_output=True,
                        text=True).stdout.strip().splitlines()
    assert len(wl) == 1


# ------------------------------------------------- «опись не найдена» — проверка не выполнена

def test_missing_inventory_not_inherited(tmp_path):
    src = git_commit(make_src(tmp_path))
    miss = tmp_path / "нет" / "inventory.md"
    _lines, _r, data = tg.run_gate(src, no_validator=True, base="HEAD", inventory=miss)
    rows = [n for n in data["base"]["new"] if n["check"] == "опись выгрузки"]
    assert len(rows) == 1 and rows[0]["why"] == "не наследуется: проверка не выполнена"


def test_existing_inventory_no_new(tmp_path):
    src = make_src(tmp_path)
    _w(src / "inventory.md", "# Опись\n")
    git_commit(src)
    _lines, _r, data = tg.run_gate(src, no_validator=True, base="HEAD",
                                   inventory=src / "inventory.md")
    assert not any(n["check"] == "опись выгрузки" for n in data["base"]["new"])
    assert data["base"]["new"] == []
