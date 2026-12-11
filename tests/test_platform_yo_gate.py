"""Проверка буквы «ё» в гейте переноса (решения владельца 12.12.2026): копия скрипта платформы
v0.14.0 запускается через обёртку platform_yo.py (каталог скрипта в пути поиска под -I,
находки «ё» скрипта отключены); ключ --yo включает полный счёт ядром копии; без ключа — строка
i; каталог tasks/ в корне репозитория или комплекта проверкой «ё» не читается (замечание
владельца 12.12); кавычки — норма «Change режим» 12.12 (в JSON/YAML прямые " — синтаксис)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import platform_yo as pyo  # noqa: E402
import transfer_gate as tg  # noqa: E402
from tests.test_transfer_gate import _CARD, _w, make_src, platform_catalog  # noqa: E402,F401

_HAS = shutil.which("git") is not None and (pyo.PLATFORM_DIR / "scripts/russian_yo.py").is_file()
needs_copy = pytest.mark.skipif(not _HAS, reason="нужны git и копия скрипта платформы с ядром «ё»")

# «Счет» вне кавычек и внутри «ёлочек»; слово из словаря платформы (форма «счёт»)
_YO_CARD = _CARD.replace("см.", "Счет клиента и кнопка «Открыть счет». см.")
_TASK = "---\nid: TASK-001\ntype: task\ntitle: 'Задача'\n---\n\n# Задача\n\nСчет открыт.\n"


def _run(src, **kw):
    kw.setdefault("no_validator", False)
    return tg.run_gate(src, **kw)


def _yo_lines(lines):
    return [l for l in lines if "буква «ё»" in l]


def _git_repo(repo: Path) -> str:
    """Репозиторий как у гейта: пустой коммит (база сравнения скрипта) → комплект."""
    def g(*args):
        return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                              text=True).stdout.strip()
    for args in (("init", "-q"), ("config", "user.email", "t@l"), ("config", "user.name", "t"),
                 ("commit", "-q", "--allow-empty", "-m", "empty")):
        g(*args)
    base = g("rev-parse", "HEAD")
    g("add", "-A")
    g("commit", "-q", "-m", "k")
    return base


# --- кавычки и место находки ----------------------------------------------------------

def test_quote_spans_kinds_and_nesting():
    line = 'А «внеш «внутр» хвост» и „низ“ и “англ” и "прям" и \'один\''
    got = [line[a:b + 1] for a, b in pyo.quote_spans(line)]
    assert "«внутр»" in got and "«внеш «внутр» хвост»" in got
    assert "„низ“" in got and "“англ”" in got and '"прям"' in got
    assert not any(s.startswith("'") for s in got)  # одинарные не считаются


def test_quote_unclosed_and_crossline_not_inside():
    assert pyo.quote_spans("Кнопка «Открыть") == []
    assert pyo.quote_spans('один " без пары') == []


@needs_copy
def test_classify_inside_outside_and_case():
    pl = pyo.load_platform()
    text = "Счет и «Новый Счет» и `счет` и [счет](счет.md)\n"
    found = list(pl.core.markdown_findings(text, pl.forms, frontmatter=False))
    rows = pyo.classify(pl.core, pl.forms, text, found)
    assert [r[4] for r in rows] == [pyo.OUTSIDE, pyo.INSIDE, pyo.OUTSIDE]  # код — не находка
    # заглавная внутри кавычек находится: слово ядра в нижнем регистре
    assert rows[1][3] == "счет"


@needs_copy
def test_fix_candidates_skip_code_by_core():
    pl = pyo.load_platform()
    line = "`счет` и счет"
    cands = pyo.fix_candidates(pl.core, pl.forms, line, "счет")
    assert [(line[a:b], r) for a, b, r in cands] == [("счет", "счёт")]
    assert cands[0][0] == line.rindex("счет")


# --- обёртка запуска -----------------------------------------------------------------

@needs_copy
def test_wrapper_runs_new_copy_under_isolation(tmp_path):
    # без обёртки под -I v0.14.0 падает на импорте russian_yo; с обёрткой — проверка идёт
    repo = tmp_path / "r"
    _w(repo / "a.md", "---\nid: X-1\ntype: note\n---\nСчет\n")
    base = _git_repo(repo)
    v = pyo.PLATFORM_DIR / "scripts" / pyo.VALIDATOR_NAME
    args = ["--repo", str(repo), "--role", "SA", "--base-ref",
            base, "--format", "json", "--max-findings", "200"]
    bare = subprocess.run([sys.executable, "-I", str(v), *args], capture_output=True, text=True,
                          encoding="utf-8", cwd=tmp_path)
    assert bare.returncode == 2 and "russian_yo" in bare.stderr
    r = subprocess.run([sys.executable, "-I", str(tg._VALIDATOR_WRAPPER), str(v), *args],
                       capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
    data = json.loads(r.stdout)
    assert not any(f["code"].startswith("E_RUSSIAN_YO") for f in data["findings"])


# --- гейт ----------------------------------------------------------------------------

@needs_copy
def test_gate_default_yo_off_info_line(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _YO_CARD)
    lines, ready, data = _run(src)
    assert ready, "\n".join(lines)
    assert any(l == "i [ВАЛИДАТОР] " + tg._YO_OFF for l in lines)
    assert _yo_lines(lines) == ["i [ВАЛИДАТОР] " + tg._YO_OFF]
    assert any("[ВАЛИДАТОР] ошибок нет" in l for l in lines)
    assert data["yo"] is False
    assert "artifact-consistency v" in data["validator"] and "design-knowledge-base" in data["validator"]


@needs_copy
def test_gate_yo_on_counts_and_blocks(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _YO_CARD)
    lines, ready, data = _run(src, yo=True)
    assert not ready
    x = [l for l in lines if l.startswith("✗ [ВАЛИДАТОР] буква «ё»")]
    assert len(x) == 1 and "пропусков 2 (вне кавычек 1, внутри кавычек 1, позиция не определена 0)" in x[0]
    assert "srs/function/client/fun-cl-01-f1.md (2)" in x[0] and "yo_fix.py" in x[0]
    assert any(l.startswith("i [ВАЛИДАТОР] буква «ё»: находок ядра 2") for l in lines)
    assert data["yo"] is True
    assert not any(tg._YO_OFF in l for l in lines)


@needs_copy
def test_gate_yo_root_tasks_not_checked(tmp_path):
    # корневой tasks/ комплекта проверкой «ё» не читается: ни находок, ни строки ⚠
    src = make_src(tmp_path)
    _w(src / "docs/tasks/task-001.md", _TASK)
    lines, ready, _ = _run(src, yo=True)
    yo = _yo_lines(lines)
    assert not any(l.startswith("⚠") or l.startswith("✗") for l in yo), yo
    assert any(l == "✓ [ВАЛИДАТОР] буква «ё»: находок нет" for l in lines)
    assert any(l.startswith("i [ВАЛИДАТОР] буква «ё»: находок ядра 0")
               and l.endswith("каталог tasks/ не проверяется") for l in lines)


@needs_copy
def test_gate_yo_nested_tasks_dir_checked(tmp_path):
    # НЕсрабатывание исключения: вложенный каталог с именем tasks — обычный каталог
    src = make_src(tmp_path)
    _w(src / "docs/srs/tasks/note.md", "---\nid: FUN-CL-09\ntype: function\n---\n\nСчет.\n")
    lines, ready, _ = _run(src, yo=True)
    x = [l for l in lines if l.startswith("✗ [ВАЛИДАТОР] буква «ё»")]
    assert len(x) == 1 and "srs/tasks/note.md (1)" in x[0]


@needs_copy
def test_gate_other_findings_stay_without_yo(tmp_path):
    # НЕсрабатывание: обёртка гасит только «ё» — прочие находки скрипта остаются ✗
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md",
       _YO_CARD.replace("см.", "пример [r](examples/r.json); см."))
    p = src / "docs/srs/function/client/examples/r.json"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"\xef\xbb\xbf{}")
    lines, ready, data = _run(src)
    assert not ready
    assert any(r["check"] == "валидатор E_STRUCTURED_FILE_INVALID" for r in data["lines"])
    assert not any("E_RUSSIAN_YO" in r["check"] for r in data["lines"])


def test_gate_yo_with_no_validator_warns(tmp_path):
    lines, _, _ = _run(make_src(tmp_path), no_validator=True, yo=True)
    assert any(l == "⚠ [ВАЛИДАТОР] буква «ё»: проверка запрошена ключом --yo, но не выполнена — "
               "валидатор отключён ключом --no-validator" for l in lines)
    lines, _, _ = _run(make_src(tmp_path / "b"), no_validator=True)
    assert any(l == "i [ВАЛИДАТОР] " + tg._YO_OFF for l in lines)


@needs_copy
def test_yo_count_equals_platform_core(tmp_path):
    # критерий равенства с платформой: полный счёт = число E_RUSSIAN_YO_* скрипта копии без
    # обёртки (проверка «ё» включена) на том же снимке
    repo = tmp_path / "r"
    _w(repo / "srs/a.md", "---\nid: A-1\ntype: note\ntitle: Счет\n---\n"
       + "".join(f"Счет {i} и «счет» и счета\n" for i in range(3)) + "```\nсчет\n```\n")
    _w(repo / "api/x.yaml", "openapi: 3.0.1\ninfo:\n  title: Счет\n  description: счет и счет\n"
       "paths: {}\n")
    _w(repo / "srs/b.json", '{"example": "счет"}\n')  # не OpenAPI — не читается
    _w(repo / "tasks/t.md", "---\nid: T-1\ntype: task\n---\nСчет\n")
    _w(repo / "srs/tasks/n.md", "---\nid: N-1\ntype: note\n---\nСчет\n")  # вложенный — проверяется
    base = _git_repo(repo)
    v = pyo.PLATFORM_DIR / "scripts" / pyo.VALIDATOR_NAME
    r = subprocess.run([sys.executable, str(v), "--repo", str(repo), "--role", "SA", "--base-ref",
                        base, "--format", "json",
                        "--max-findings", "200"], capture_output=True, text=True, encoding="utf-8",
                       cwd=v.parent)
    platform = sorted((f["path"], f["line"], f["code"], f["detail"])
                      for f in json.loads(r.stdout)["findings"] if f["code"].startswith("E_RUSSIAN_YO"))
    ours = pyo.yo_findings(repo)
    # счёт скрипта за вычетом корневого tasks/
    assert any(f[0] == "tasks/t.md" for f in platform)
    assert sorted((f.path, f.line, f.code, f.detail) for f in ours) == [
        f for f in platform if not f[0].startswith("tasks/")]
    assert any(f.path == "srs/tasks/n.md" for f in ours)
    assert len(ours) >= 10
    s = pyo.summary(ours)
    assert s["all"]["total"] == len(ours) and s["all"][pyo.INSIDE] == 3


@needs_copy
def test_json_straight_quotes_are_syntax(tmp_path):
    # в JSON/YAML прямые кавычки — разделители строки, а не цитата; «…» внутри значения — цитата
    repo = tmp_path / "r"
    _w(repo / "srs/a.md", "---\nid: A-1\ntype: note\n---\nТекст\n")
    _w(repo / "api/x.json", '{\n "openapi": "3.0.1",\n "info": {\n  "title": "T",\n'
       '  "description": "Отчет клиента и кнопка «Открыть счет»"\n },\n "paths": {}\n}\n')
    _w(repo / "srs/q.md", '---\nid: Q-1\ntype: note\n---\nКнопка "Открыть счет" и счет\n')
    _git_repo(repo)
    got = {(f.path, f.place) for f in pyo.yo_findings(repo)}
    places = sorted(f.place for f in pyo.yo_findings(repo) if f.path == "api/x.json")
    assert places == sorted([pyo.OUTSIDE, pyo.INSIDE])
    # в markdown прямые кавычки — по-прежнему цитата
    assert ("srs/q.md", pyo.INSIDE) in got and ("srs/q.md", pyo.OUTSIDE) in got
    assert pyo.quote_spans('"a" «b»', straight_quotes=False) == [(4, 6)]
