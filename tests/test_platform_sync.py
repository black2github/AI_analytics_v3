"""platform_sync.py (решения владельца 12.12.2026): копия скрипта платформы обновляется утилитой
из коммита design-knowledge-base через git show, побайтно на уровне блобов; --check ничего не
пишет; повторный запуск без изменений ничего не пишет; нет обязательного файла в коммите —
отказ без частичной записи."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import platform_sync as ps  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="нужен git")
SK = ps.SKILL_DIR


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout


def _kb(tmp_path: Path, files: dict, version: str = "0.14.0") -> Path:
    kb = tmp_path / "kb"
    kb.mkdir()
    for args in (("init", "-q"), ("config", "user.email", "t@local"), ("config", "user.name", "t"),
                 ("config", "core.autocrlf", "false")):
        _git(kb, *args)
    base = {"SKILL.md": f"---\nname: artifact-consistency\nversion: {version}\n---\n# Навык\n",
            "scripts/validate_analytics_docs.py": "print('v')\n",
            "scripts/russian_yo.py": "WORD = 1\n",
            "scripts/evidence_pack.py": "# не копируется\n",
            "rules/common.yaml": "a: 1\n",
            "rules/system_analyst.yaml": "b: 2\n",
            "rules/russian-yo.json": '{"version": 1, "forms": ["счёт"]}\n'}
    base.update(files)
    for rel, text in base.items():
        if text is None:
            continue
        p = kb / SK / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    _git(kb, "add", "-A")
    _git(kb, "commit", "-q", "-m", "kb")
    return kb


def _run(kb, dest, check=False, ref="HEAD"):
    out = []
    rc = ps.sync(kb, ref, dest, check, out=out.append)
    return rc, out


def test_copy_byte_for_byte_and_origin(tmp_path):
    kb = _kb(tmp_path, {})
    dest = tmp_path / "platform"
    rc, out = _run(kb, dest)
    assert rc == 0, out
    for rel in ("scripts/validate_analytics_docs.py", "scripts/russian_yo.py",
                "rules/common.yaml", "rules/system_analyst.yaml", "rules/russian-yo.json"):
        assert (dest / rel).read_bytes() == (kb / SK / rel).read_bytes()
    assert not (dest / "scripts/evidence_pack.py").exists()
    assert not (dest / "SKILL.md").exists()
    origin = json.loads((dest / "origin.json").read_text(encoding="utf-8"))
    assert origin["commit"] == _git(kb, "rev-parse", "HEAD").strip()
    assert origin["skill_version"] == "0.14.0"
    assert origin["commit_date"][:4].isdigit()
    assert origin["files"]["scripts/russian_yo.py"] == _git(
        kb, "rev-parse", f"HEAD:{SK}/scripts/russian_yo.py").strip()


def test_check_and_idempotent(tmp_path):
    kb = _kb(tmp_path, {})
    dest = tmp_path / "platform"
    rc, out = _run(kb, dest, check=True)
    assert rc == 1 and any("нет в копии: scripts/russian_yo.py" in l for l in out)
    assert not dest.exists()  # --check ничего не пишет
    assert _run(kb, dest)[0] == 0
    before = {p: p.stat().st_mtime_ns for p in dest.rglob("*") if p.is_file()}
    rc, out = _run(kb, dest)
    assert rc == 0 and "ничего не записано" in out[-1]
    assert {p: p.stat().st_mtime_ns for p in dest.rglob("*") if p.is_file()} == before
    assert _run(kb, dest, check=True)[0] == 0
    # правка копии руками — --check находит, синхронизация возвращает
    (dest / "scripts/validate_analytics_docs.py").write_text("print('правка')\n", encoding="utf-8")
    rc, out = _run(kb, dest, check=True)
    assert rc == 1 and any("отличается: scripts/validate_analytics_docs.py" in l for l in out)
    assert _run(kb, dest)[0] == 0 and _run(kb, dest, check=True)[0] == 0


def test_crlf_working_tree_is_same_blob(tmp_path):
    # копия в рабочем дереве с core.autocrlf=true — тот же блоб, не расхождение
    kb = _kb(tmp_path, {})
    dest = tmp_path / "platform"
    _run(kb, dest)
    p = dest / "rules/common.yaml"
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
    assert _run(kb, dest, check=True)[0] == 0
    assert ps.same_blob(b"a\r\nb\r\n", b"a\nb\n")
    assert not ps.same_blob(b"a\r\nb\r\n", b"a\r\nb\n")  # блоб с CRLF — побайтно


def test_missing_file_refused_without_partial_write(tmp_path):
    kb = _kb(tmp_path, {"scripts/russian_yo.py": None})
    dest = tmp_path / "platform"
    (dest / "scripts").mkdir(parents=True)
    (dest / "scripts/validate_analytics_docs.py").write_text("старая\n", encoding="utf-8")
    rc, out = _run(kb, dest)
    assert rc == 2 and "scripts/russian_yo.py" in out[0] and "копия не изменена" in out[0]
    assert (dest / "scripts/validate_analytics_docs.py").read_text(encoding="utf-8") == "старая\n"
    assert sorted(p.name for p in dest.rglob("*") if p.is_file()) == ["validate_analytics_docs.py"]


def test_stale_rule_removed(tmp_path):
    kb = _kb(tmp_path, {})
    dest = tmp_path / "platform"
    _run(kb, dest)
    (dest / "rules/old_role.yaml").write_text("x: 1\n", encoding="utf-8")
    rc, out = _run(kb, dest, check=True)
    assert rc == 1 and any("лишний в копии: rules/old_role.yaml" in l for l in out)
    assert _run(kb, dest)[0] == 0 and not (dest / "rules/old_role.yaml").exists()


def test_ref_selects_commit_not_worktree(tmp_path):
    kb = _kb(tmp_path, {}, version="0.13.0")
    first = _git(kb, "rev-parse", "HEAD").strip()
    (kb / SK / "SKILL.md").write_text("---\nversion: 0.14.0\n---\n", encoding="utf-8")
    _git(kb, "commit", "-q", "-am", "v14")
    (kb / SK / "scripts/russian_yo.py").write_text("НЕ ЗАКОММИЧЕНО\n", encoding="utf-8")
    dest = tmp_path / "platform"
    assert _run(kb, dest, ref=first)[0] == 0
    assert json.loads((dest / "origin.json").read_text(encoding="utf-8"))["skill_version"] == "0.13.0"
    assert _run(kb, dest)[0] == 0
    assert (dest / "scripts/russian_yo.py").read_text(encoding="utf-8") == "WORD = 1\n"
    assert ps.read_origin(dest)["skill_version"] == "0.14.0"


def test_real_copy_matches_its_origin():
    # копия прибора — побайтно блобы коммита, записанного в origin.json
    dest = ps.DEFAULT_DEST
    origin = ps.read_origin(dest)
    assert origin and origin["skill_version"]
    def blob_of(data: bytes) -> str:
        return subprocess.run(["git", "hash-object", "--no-filters", "--stdin"], input=data,
                              capture_output=True, check=True).stdout.decode().strip()

    for rel, blob in origin["files"].items():
        data = (dest / rel).read_bytes()
        # рабочее дерево с core.autocrlf=true — CRLF при блобе LF
        assert blob in (blob_of(data), blob_of(data.replace(b"\r\n", b"\n"))), rel


# --- профили навыков (12.12.2026): artifact-consistency и manual-writing из одного коммита ---

MW = "skills/manual-writing"
_ALIGN = "print('align')\n"


def _kb2(tmp_path: Path, align: str = _ALIGN) -> Path:
    kb = _kb(tmp_path, {})
    files = {"SKILL.md": "---\nname: manual-writing\nversion: 1.2.1\n---\n# Скилл\n",
             "scripts/check_sentences.py": "# не копируется\n"}
    if align is not None:
        files["scripts/align_tables.py"] = align
    for rel, text in files.items():
        p = kb / MW / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    _git(kb, "add", "-A")
    _git(kb, "commit", "-q", "-m", "mw")
    return kb


def _run2(kb, dest, check=False, ref="HEAD"):
    out = []
    return ps.sync_profiles(kb, ref, dest, check, out=out.append), out


def _files(dest: Path) -> dict:
    return {p.relative_to(dest).as_posix(): p.read_bytes() for p in dest.rglob("*") if p.is_file()}


def test_profiles_both_copied_from_one_commit(tmp_path):
    kb = _kb2(tmp_path)
    dest = tmp_path / "platform"
    rc, out = _run2(kb, dest)
    assert rc == 0, out
    head = _git(kb, "rev-parse", "HEAD").strip()
    assert (dest / "manual-writing/scripts/align_tables.py").read_bytes() == _ALIGN.encode()
    assert not (dest / "manual-writing/scripts/check_sentences.py").exists()
    mw = ps.read_origin(dest / "manual-writing")
    ac = ps.read_origin(dest)
    assert mw["commit"] == ac["commit"] == head
    assert mw["skill_dir"] == MW and mw["skill_version"] == "1.2.1"
    assert mw["files"] == {"scripts/align_tables.py":
                           _git(kb, "rev-parse", f"HEAD:{MW}/scripts/align_tables.py").strip()}
    # origin.json профиля artifact-consistency — прежнего формата, без файлов manual-writing
    assert ac["skill_dir"] == SK and set(ac["files"]) == {
        "scripts/validate_analytics_docs.py", "scripts/russian_yo.py", "rules/common.yaml",
        "rules/system_analyst.yaml", "rules/russian-yo.json"}


def test_profiles_same_result_for_artifact_consistency_as_single(tmp_path):
    # НЕсрабатывание: файлы artifact-consistency побайтно те же, что у прежнего режима
    kb = _kb2(tmp_path)
    one, both = tmp_path / "one", tmp_path / "both"
    assert ps.sync(kb, "HEAD", one, out=lambda s: None) == 0
    assert _run2(kb, both)[0] == 0
    got = {k: v for k, v in _files(both).items() if not k.startswith("manual-writing/")}
    assert got == _files(one)


def test_profiles_missing_file_in_one_profile_nothing_written(tmp_path):
    kb = _kb2(tmp_path, align=None)
    dest = tmp_path / "platform"
    rc, out = _run2(kb, dest)
    assert rc == 2 and "scripts/align_tables.py" in out[0] and "копия не изменена" in out[0], out
    assert not dest.exists()   # и профиль artifact-consistency не записан


def test_profiles_check_each_profile_criteria_line_first(tmp_path):
    kb = _kb2(tmp_path)
    dest = tmp_path / "platform"
    _run2(kb, dest)
    rc, out = _run2(kb, dest, check=True)
    assert rc == 0 and out[0].startswith(("✓ редакция критериев", "⚠ редакция критериев")), out
    assert sum(l.startswith("✓ копия") for l in out) == 2
    (dest / "manual-writing/scripts/align_tables.py").write_text("правка\n", encoding="utf-8")
    rc, out = _run2(kb, dest, check=True)
    assert rc == 1 and any("отличается: scripts/align_tables.py" in l for l in out), out
    assert any(l.startswith("✓ копия") and "artifact-consistency" in l for l in out)
    assert _run2(kb, dest)[0] == 0 and _run2(kb, dest, check=True)[0] == 0


def test_profiles_repeat_run_writes_nothing(tmp_path):
    kb = _kb2(tmp_path)
    dest = tmp_path / "platform"
    _run2(kb, dest)
    before = {p: p.stat().st_mtime_ns for p in dest.rglob("*") if p.is_file()}
    rc, out = _run2(kb, dest)
    assert rc == 0 and all("ничего не записано" in l for l in out), out
    assert {p: p.stat().st_mtime_ns for p in dest.rglob("*") if p.is_file()} == before


def test_cli_without_skill_dir_syncs_both_with_skill_dir_one(tmp_path):
    kb = _kb2(tmp_path)
    one, both = tmp_path / "one", tmp_path / "both"
    assert ps.main(["--kb", str(kb), "--ref", "HEAD", "--dest", str(both)]) == 0
    assert (both / "manual-writing/scripts/align_tables.py").is_file()
    assert ps.main(["--kb", str(kb), "--ref", "HEAD", "--dest", str(one), "--skill-dir", SK]) == 0
    assert not (one / "manual-writing").exists() and (one / "scripts/russian_yo.py").is_file()


def test_real_manual_writing_copy_matches_its_origin():
    dest = ps.DEFAULT_DEST / "manual-writing"
    origin = ps.read_origin(dest)
    assert origin and origin["skill_dir"] == MW
    assert origin["commit"] == ps.read_origin(ps.DEFAULT_DEST)["commit"]

    def blob_of(data: bytes) -> str:
        return subprocess.run(["git", "hash-object", "--no-filters", "--stdin"], input=data,
                              capture_output=True, check=True).stdout.decode().strip()

    for rel, blob in origin["files"].items():
        data = (dest / rel).read_bytes()
        assert blob in (blob_of(data), blob_of(data.replace(b"\r\n", b"\n"))), rel
