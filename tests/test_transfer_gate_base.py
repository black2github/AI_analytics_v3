"""Гейт переноса: сравнение с базовым коммитом --base (решение владельца 12.12.2026).

Гейт сам прогоняет базовый коммит текущим кодом во временной рабочей копии и сравнивает строки ✗:
сводная строка — по полному перечню элементов, строка файла selfcheck — по причинам; строки
«проверка не выполнена», состояние запуска, находки в файле, которого в базе нет, и в постановке
tasks/<ID>.md захода не наследуются. Вердикт и код выхода не меняются.
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import transfer_gate as tg  # noqa: E402
from test_transfer_gate import (_CARD, _MATRIX, _w, git_commit, make_src,  # noqa: E402,F401
                                platform_catalog)


def _gate(*rows):
    """Gate из строк (знак, критерий, текст, проверка, дополнительные ключи add)."""
    g = tg.Gate()
    for r in rows:
        m, c, t, k = r[:4]
        kw = r[4] if len(r) > 4 else {}
        g.add(m, c, t, check=k, **kw)
    return g


def _with_reasons(g: tg.Gate, n: int, reasons):
    g.reasons[n] = list(reasons)
    return g


def _cmp(cur, base, new_files=(), task_files=(), kit_files=()):
    return tg.base_compare(cur, base, list(new_files), list(task_files), list(kit_files))


# ------------------------------------------------------------------ сводная строка по элементам

def test_summary_same_count_other_element_is_new():
    base = _gate(("✗", "TECH-008", "открытые вопросы без долга в матрице: 2 (OQ-1, OQ-2)",
                  "открытые вопросы", {"items": ("вопросы без долга", ["OQ-1", "OQ-2"])}))
    cur = _gate(("✗", "TECH-008", "открытые вопросы без долга в матрице: 2 (OQ-1, OQ-3)",
                 "открытые вопросы", {"items": ("вопросы без долга", ["OQ-1", "OQ-3"])}))
    r = _cmp(cur, base)
    assert len(r["new"]) == 1 and "OQ-3" in r["new"][0][3] and "OQ-1" not in r["new"][0][3]
    assert r["old"] == 0 and r["gone"] == 0


def test_summary_same_elements_other_order_not_new():
    base = _gate(("✗", "TECH-018", "структура матрицы не по шаблону ×2: a; b", "матрица: структура",
                  {"items": ("структура", ["a", "b"])}))
    cur = _gate(("✗", "TECH-018", "структура матрицы не по шаблону ×2: b; a", "матрица: структура",
                 {"items": ("структура", ["b", "a"])}))
    r = _cmp(cur, base)
    assert r["new"] == [] and r["old"] == 1 and r["gone"] == 0


def test_summary_truncated_text_full_items_compared():
    # в тексте строки перечень усечён одинаково, полный перечень отличается — новый блокер
    many = [f"OQ-{i}" for i in range(1, 12)]
    base = _gate(("✗", "TECH-008", "открытые вопросы без долга в матрице: 11 (OQ-1…)",
                  "открытые вопросы", {"items": ("вопросы без долга", many)}))
    cur = _gate(("✗", "TECH-008", "открытые вопросы без долга в матрице: 11 (OQ-1…)",
                 "открытые вопросы", {"items": ("вопросы без долга", many[:-1] + ["OQ-99"])}))
    assert [w for *_x, w in _cmp(cur, base)["new"]] == [
        "новые элементы (вопросы без долга) ×1: OQ-99"]


def test_derived_selfcheck_total_not_counted_twice():
    # новый файл в браке: строка файла новая; итог selfcheck с тем же элементом второй раз не
    # считается. Без новой строки файла новый элемент итога — новый блокер
    base = _gate(("✗", "ПРИБОР", "a.md: брак", "прибор selfcheck"),
                 ("✗", "ПРИБОР", "файлов 2 — ✓ 1, ✗ 1", "selfcheck",
                  {"items": ("единицы в браке", ["a.md"]), "derived": True}))
    cur = _gate(("✗", "ПРИБОР", "a.md: брак", "прибор selfcheck"),
                ("✗", "ПРИБОР", "srs/b.md: брак", "прибор selfcheck"),
                ("✗", "ПРИБОР", "файлов 2 — ✓ 0, ✗ 2", "selfcheck",
                 {"items": ("единицы в браке", ["a.md", "srs/b.md"]), "derived": True}))
    r = _cmp(cur, base)
    assert [t for _c, _k, t, _w in r["new"]] == ["srs/b.md: брак"]
    assert r["old"] == 2
    cur2 = _gate(("✗", "ПРИБОР", "a.md: брак", "прибор selfcheck"),
                 ("✗", "ПРИБОР", "файлов 2 — ✓ 0, ✗ 2", "selfcheck",
                  {"items": ("единицы в браке", ["a.md", "srs/b.md"]), "derived": True}))
    r2 = _cmp(cur2, base)
    assert len(r2["new"]) == 1 and "srs/b.md" in r2["new"][0][3]


# ------------------------------------------------------------------ причины брака файла

def _file_rows(reasons):
    g = _gate(("✗", "ПРИБОР", "srs\\x.md: брак внутренних сторожей (причины ниже)",
               "прибор selfcheck"))
    return _with_reasons(g, 0, reasons)


def test_file_defect_same_reason_not_new():
    base = _file_rows(["проверка карточки: x.md", "blockquote «>» ×5 в чистовике ✗"])
    cur = _file_rows(["проверка карточки: x.md", "blockquote «>» ×5 в чистовике ✗"])
    r = _cmp(cur, base)
    assert r["new"] == [] and r["old"] == 1


def test_file_defect_added_reason_is_new():
    base = _file_rows(["проверка карточки: x.md", "blockquote «>» ×5 в чистовике ✗"])
    cur = _file_rows(["проверка карточки: x.md", "blockquote «>» ×5 в чистовике ✗",
                      "отступный код-блок с текстом ×2 ✗"])
    r = _cmp(cur, base)
    assert len(r["new"]) == 1 and r["new"][0][3].startswith("новые причины ×1: отступный")


def test_accompanying_lines_are_not_causes():
    # пройденные проверки, предупреждения и заголовки таблиц — не причины брака: их
    # изменение строку файла новой не делает (замер КК 12.12.2026: «валидных 97.9% [47/48] ✓»)
    base = _file_rows(["проверка карточки: x.md", "гомоглифы/смешанное письмо в словах ×1 ('ОK')",
                       "таблица 1 (47 строк):", "колонка «Обяз.» (роль: обязат): валидных 100.0% "
                       "[47/47] ✓"])
    cur = _file_rows(["проверка карточки: x.md", "гомоглифы/смешанное письмо в словах ×1 ('ОK')",
                      "предупреждение: имя существующей карточки без ссылки — «Y» ×1",
                      "таблица 1 (48 строк):", "колонка «Обяз.» (роль: обязат): валидных 97.9% "
                      "[47/48] ✓", "таблица 2 (3 строк): ролей не распознано — пропущена"])
    assert _cmp(cur, base)["new"] == []
    # причина без знака ✗ (гомоглиф в новом слове) — причина
    cur2 = _file_rows(["гомоглифы/смешанное письмо в словах ×1 ('ОK')",
                       "гомоглифы/смешанное письмо в словах ×1 ('cлово')"])
    assert len(_cmp(cur2, base)["new"]) == 1


def test_truncated_reasons_growth_is_new_same_is_not():
    base = _file_rows(["a → b", "… ещё 3"])
    assert _cmp(_file_rows(["a → b", "… ещё 3"]), base)["new"] == []
    assert len(_cmp(_file_rows(["a → b", "… ещё 4"]), base)["new"]) == 1


# ------------------------------------------------------------------ строки, которые не наследуются

def test_not_run_row_in_base_and_now_is_new():
    row = ("✗", "ВАЛИДАТОР", "валидатор платформы не найден: v.py — половина гейта не выполнена",
           "валидатор платформы", {"fresh": tg._FRESH_NOT_RUN})
    r = _cmp(_gate(row), _gate(row))
    assert len(r["new"]) == 1 and r["new"][0][3] == "не наследуется: проверка не выполнена"
    assert r["gone"] == 0 and r["old"] == 0  # строка базы снята текущей, в «ушло» не идёт


def test_same_plain_row_without_fresh_not_new():
    row = ("✗", "TECH-006", "битых ссылок: 3", "внешние ссылки")
    r = _cmp(_gate(row), _gate(row))
    assert r["new"] == [] and r["old"] == 1 and r["gone"] == 0


def test_finding_in_created_file_is_new_even_if_text_matches_base():
    # находка новой карточки совпала по тексту с находкой соседней карточки базы — новая
    base = _gate(("✗", "TECH-010", "srs/a.md:3: E_FRONTMATTER", "валидатор E_FRONTMATTER"))
    cur = _gate(("✗", "TECH-010", "srs/a.md:3: E_FRONTMATTER", "валидатор E_FRONTMATTER"),
                ("✗", "TECH-010", "srs/b.md:3: E_FRONTMATTER", "валидатор E_FRONTMATTER"))
    r = _cmp(cur, base, new_files=["srs/b.md"], kit_files=["srs/a.md", "srs/b.md"])
    assert [w for *_x, w in r["new"]] == ["файл создан в заходе: srs/b.md"]
    assert r["old"] == 1
    # тот же текст в файле, который был в базе, — прежний
    r2 = _cmp(cur, _gate(*[(m, c, t, k) for m, c, k, t in cur.lines]),
              kit_files=["srs/a.md", "srs/b.md"])
    assert r2["new"] == [] and r2["old"] == 2


def test_finding_in_task_file_is_new():
    row = ("✗", "ПРИБОР", "tasks\\TEAMTB-1.md: брак внутренних сторожей (причины ниже)",
           "прибор selfcheck")
    r = _cmp(_gate(row), _gate(row), task_files=["tasks/TEAMTB-1.md"],
             kit_files=["tasks/TEAMTB-1.md"])
    assert [w for *_x, w in r["new"]] == ["постановка захода: tasks/TEAMTB-1.md"]
    assert _cmp(_gate(row), _gate(row), kit_files=["tasks/TEAMTB-1.md"])["new"] == []


def test_unique_basename_attributes_row_to_created_file():
    row = ("✗", "ПРИБОР", "проверка карточки: fun-cl-02-new.md — брак", "прибор selfcheck")
    r = _cmp(_gate(row), _gate(row), new_files=["srs/function/fun-cl-02-new.md"],
             kit_files=["srs/function/fun-cl-02-new.md", "srs/function/fun-cl-01.md"])
    assert r["new"] and r["new"][0][3].startswith("файл создан в заходе")
    # имя не единственное в комплекте — по имени не приписывается
    r2 = _cmp(_gate(("✗", "ПРИБОР", "README.md — брак", "x")),
              _gate(("✗", "ПРИБОР", "README.md — брак", "x")), new_files=["srs/README.md"],
              kit_files=["README.md", "srs/README.md"])
    assert r2["new"] == []


def test_path_match_is_whole_path_not_suffix():
    # новый файл корня a.md не приписывается строке о srs/a.md
    row = ("✗", "TECH-010", "srs/a.md:3: E_FRONTMATTER", "валидатор E_FRONTMATTER")
    r = _cmp(_gate(row), _gate(row), new_files=["a.md"], kit_files=["a.md", "srs/a.md"])
    assert r["new"] == [] and r["old"] == 1


# ------------------------------------------------------------------ прогон базы (git worktree)

def _repo(tmp_path):
    src = git_commit(make_src(tmp_path))
    _git(src, "branch", "-M", "main")
    return src


def _git(src, *args):
    return subprocess.run(["git", "-C", str(src), *args], check=True, capture_output=True,
                          text=True).stdout.strip()


def _commit_all(src, msg="step"):
    _git(src, "add", "-A")
    _git(src, "commit", "-q", "-m", msg)


def test_unchanged_kit_no_new(tmp_path):
    src = _repo(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md",
       _CARD.replace("../../../traceability-matrix.md", "../none.md"))
    _commit_all(src)
    lines, ready, data = tg.run_gate(src, no_validator=True, base="HEAD")
    assert not ready
    line = next(l for l in lines if l.startswith("относительно базы"))
    assert "новых блокеров 0" in line and "ушло 0" in line
    assert data["base"]["new"] == [] and data["base"]["old"] == data["blockers"]
    assert data["new_blockers"] == 0
    assert any("(новых 0)" in l for l in lines if l.startswith("ИТОГ"))


def test_new_broken_link_element_in_same_summary_row(tmp_path):
    # база: одна битая ссылка; заход добавил вторую в той же карточке — строка «битые
    # относительные ссылки» та же по ключу, элемент новый
    src = _repo(tmp_path)
    card = src / "docs/srs/function/client/fun-cl-01-f1.md"
    _w(card, _CARD.replace("../../../traceability-matrix.md", "../none.md"))
    _commit_all(src, "base")
    _w(card, _CARD.replace("../../../traceability-matrix.md", "../none.md")
       + "\nи [ещё](../none2.md)\n")
    _commit_all(src, "step")
    lines, _r, data = tg.run_gate(src, no_validator=True, base="HEAD~1")
    news = data["base"]["new"]
    link = [n for n in news if "битые относительные ссылки" in n["text"]]
    assert link and "none2.md" in link[0]["why"] and "none.md;" not in link[0]["why"]


def test_created_file_finding_new_and_task_file(tmp_path):
    src = _repo(tmp_path)
    base = _git(src, "rev-parse", "HEAD")
    _w(src / "docs/srs/function/client/fun-cl-02-f2.md",
       _CARD.replace("FUN-CL-01", "FUN-CL-02").replace("../../../traceability-matrix.md",
                                                        "../none.md"))
    _w(src / "docs/tasks/TEAMTB-1.md", "---\nid: TEAMTB-1\n---\n# П\n\n[x](../nowhere.md)\n")
    _commit_all(src)
    lines, _r, data = tg.run_gate(src, no_validator=True, base=base)
    whys = [n["why"] for n in data["base"]["new"]]
    assert any("fun-cl-02-f2.md" in w for w in whys)
    assert data["base"]["task_files"] == ["tasks/TEAMTB-1.md"]
    assert data["base"]["new_files"] == 2


def test_state_row_new_even_when_in_base(tmp_path):
    # служебный файл миграции в репозитории документации закоммичен и в базе, и сейчас:
    # строка TECH-027 есть в обоих прогонах, но это состояние запуска — новая всегда
    from test_transfer_gate import make_docs_repo
    repo = make_docs_repo(tmp_path)
    _w(repo / "coordination-log.md", "# журнал\n")
    git_commit(repo)
    lines, _r, data = tg.run_gate(repo, no_validator=True, base="HEAD")
    rows = [r for r in data["lines"] if r["mark"] == "✗" and r["criterion"] == "TECH-027"]
    assert len(rows) == 1
    state = [n for n in data["base"]["new"] if n["why"] == "не наследуется: состояние запуска"]
    assert [n["criterion"] for n in state] == ["TECH-027"]


def test_base_and_baseline_together_refused(tmp_path):
    with pytest.raises(ValueError):
        tg.run_gate(make_src(tmp_path), no_validator=True, base="HEAD",
                    baseline=tmp_path / "r.md")
    r = subprocess.run([sys.executable, str(Path(tg.__file__)), "--src", str(tmp_path),
                        "--base", "HEAD", "--baseline", str(tmp_path / "r.md")],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2 and "вместе не задаются" in r.stdout


def _temp_dirs(monkeypatch):
    made = []
    real = tg.tempfile.mkdtemp

    def mk(*a, **kw):
        d = real(*a, **kw)
        if kw.get("prefix") == "transfer-gate-base-":
            made.append(Path(d))
        return d
    monkeypatch.setattr(tg.tempfile, "mkdtemp", mk)
    return made


def test_temp_copy_removed_after_success(tmp_path, monkeypatch):
    made = _temp_dirs(monkeypatch)
    src = _repo(tmp_path)
    _lines, _r, data = tg.run_gate(src, no_validator=True, base="HEAD")
    assert "sha" in data["base"] and len(made) == 1
    assert not made[0].exists()
    assert len(_git(src, "worktree", "list").splitlines()) == 1


def test_temp_copy_removed_after_error(tmp_path, monkeypatch):
    made = _temp_dirs(monkeypatch)
    src = _repo(tmp_path)
    real = tg.run_gate

    def boom(*a, **kw):
        if kw.get("_sink") is not None:
            raise RuntimeError("сбой прогона базы")
        return real(*a, **kw)
    monkeypatch.setattr(tg, "run_gate", boom)
    lines, ready, data = real(src, no_validator=True, base="HEAD")
    assert "сбой прогона базы" in data["base"]["error"]
    assert any(l.startswith("✗ --base HEAD:") for l in lines)
    assert len(made) == 1 and not made[0].exists()
    assert len(_git(src, "worktree", "list").splitlines()) == 1


def test_unknown_ref_reported_not_counted(tmp_path):
    src = _repo(tmp_path)
    lines, ready, data = tg.run_gate(src, no_validator=True, base="нет-такого")
    assert "не найден" in data["base"]["error"]
    assert data["blockers"] == sum(1 for r in data["lines"] if r["mark"] == "✗")


def test_without_base_output_unchanged_shape(tmp_path):
    # без ключа: ни строки «относительно базы», ни ключа base в данных
    lines, _r, data = tg.run_gate(make_src(tmp_path), no_validator=True)
    assert not any(l.startswith("относительно базы") for l in lines)
    assert "base" not in data


def test_report_section_full_list(tmp_path):
    src = _repo(tmp_path)
    base = _git(src, "rev-parse", "HEAD")
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md",
       _CARD.replace("../../../traceability-matrix.md", "../none.md"))
    _commit_all(src)
    _lines, _r, data = tg.run_gate(src, no_validator=True, base=base)
    rep = tmp_path / "r.md"
    tg.write_report(rep, src, tg.run_gate_table_lines(data), data)
    text = rep.read_text(encoding="utf-8")
    assert "## Сравнение с базой" in text and f"`{base[:8]}`" in text
    assert "| Критерий | Проверка | Результат | Почему новый |" in text


# ------------------------------------------------------------------ путь прогона — не признак блокера

def _docs_without_codeowners(tmp_path):
    from test_transfer_gate import make_docs_repo
    return git_commit(make_docs_repo(tmp_path, codeowners=False))


def test_run_path_in_text_is_not_a_new_blocker(tmp_path, monkeypatch):
    # «CODEOWNERS в <путь клона> отсутствует»: у временной копии базы путь другой, блокер тот же
    repo = _docs_without_codeowners(tmp_path)
    lines, ready, data = tg.run_gate(repo, no_validator=True, base="HEAD")
    assert not ready and any(ln.startswith(f"✗ [TECH-021] CODEOWNERS в {repo}") for ln in lines), lines
    assert data["base"]["new"] == [] and data["base"]["gone"] == 0, data["base"]
    # ключ --src относительный
    monkeypatch.chdir(repo)
    _l, _r, data = tg.run_gate(Path("."), no_validator=True, base="HEAD")
    assert data["base"]["new"] == [] and data["base"]["gone"] == 0, data["base"]


def test_baseline_of_another_clone_is_comparable(tmp_path):
    import shutil
    repo = _docs_without_codeowners(tmp_path / "a")
    report = tmp_path / "r1.md"
    subprocess.run([sys.executable, str(Path(tg.__file__)), "--src", str(repo), "--docs", ".", "--no-validator",
                    "--report", str(report)], capture_output=True)
    assert "CODEOWNERS в" in report.read_text(encoding="utf-8")
    other = tmp_path / "b" / "docs-y"
    shutil.copytree(repo, other)
    for src in (repo, other):
        _l, _r, data = tg.run_gate(src, no_validator=True, baseline=report)
        assert data["new_blockers"] == 0, data


def test_blocker_gone_and_new_are_still_seen(tmp_path):
    """Несрабатывание: блокер появился или ушёл — путь в его тексте этого не скрывает."""
    repo = _docs_without_codeowners(tmp_path)
    _w(repo / "CODEOWNERS", "* @team-x\n")
    _commit_all(repo)
    _l, _r, data = tg.run_gate(repo, no_validator=True, base="HEAD~1")
    assert data["base"]["gone"] == 1 and data["base"]["new"] == [], data["base"]
    (repo / "CODEOWNERS").unlink()
    _l, _r, data = tg.run_gate(repo, no_validator=True, base="HEAD")
    assert [n["criterion"] for n in data["base"]["new"]] == ["TECH-021"], data["base"]


def test_without_roots_keeps_the_rest_of_the_path():
    r = ["C:\\tmp\\docs-x" if sys.platform == "win32" else "/tmp/docs-x"]
    sep = "\\" if sys.platform == "win32" else "/"
    assert tg.without_roots(f"нет {r[0]}{sep}srs{sep}a.md", r) == f"нет <корень>{sep}srs{sep}a.md"
    assert tg.without_roots(f"нет {r[0].replace(sep, '/')}/a.md", r) == "нет <корень>/a.md"
    for other in (f"{r[0]}2{sep}a.md", f"{r[0]}-old{sep}a.md", f"srs{sep}docs-x{sep}a.md"):
        assert tg.without_roots(other, r) == other
    assert tg.without_roots("в . нет", ["."]) == "в . нет"
