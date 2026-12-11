# -*- coding: utf-8 -*-
"""validate_functions.py (слово владельца 11.12): карточки функций отбираются по каталогу
function/ (прежнее имя functions/) на любой глубине под --docs, а не по подстроке «functions»
в пути; номер в заголовке раздела необязателен («## 1. Назначение» = «## Назначение»), как у
самопроверки (kitcheck/checks/card_steps.py, _BEHAVIOR_HEAD); ноль карточек — строка в выводе
и «нет карточек» в отчёте вместо «PASS», код выхода 0."""
import subprocess
import sys
from pathlib import Path

from app.scripts.CI import validate_functions as vf

SCRIPT = Path(vf.__file__)


def _fm(fid: str = "FUN-CL-01") -> str:
    return f"---\nid: {fid}\ntype: function\ntitle: 'Функция'\n---\n\n"


NUMBERED = _fm() + (
    "## 1. Назначение\n\nПросмотр.\n\n"
    "## 2. Доступность\n\nКлиент ЮЛ.\n\n"
    "## 3. Вызов функции\n\nКнопка «Открыть».\n\n"
    "## 5. Поведение\n\n1. Показать форму.\n"
)
PLAIN = _fm() + (
    "## Назначение\n\nПросмотр.\n\n"
    "## Доступность\n\nКлиент ЮЛ.\n\n"
    "## Вызов функции\n\nКнопка «Открыть».\n\n"
    "## Поведение\n\n1. Показать форму.\n"
)


def _write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _picked(root: Path) -> list[str]:
    return sorted(
        f.relative_to(r).as_posix() for f, r in vf.collect_fun_files([root])
    )


def _codes(tmp_path: Path, text: str) -> list[tuple[str, str]]:
    p = _write(tmp_path, "srs/function/client/fun-cl-01.md", text)
    return [(i["code"], i["severity"]) for i in vf.analyze_file(p, tmp_path)]


# --- отбор ---------------------------------------------------------------


def test_pick_function_client(tmp_path):
    _write(tmp_path, "srs/function/client/fun-cl-01.md", NUMBERED)
    assert _picked(tmp_path) == ["srs/function/client/fun-cl-01.md"]


def test_pick_subservice_nested_function_folder(tmp_path):
    rel = "srs/sub-a/function/system/fun-sys-02/fun-sys-02.md"
    _write(tmp_path, rel, _fm("FUN-SYS-02") + "## Назначение\n")
    assert _picked(tmp_path) == [rel]


def test_pick_legacy_functions_dir(tmp_path):
    _write(tmp_path, "srs/functions/fun-cl-03.md", _fm("FUN-CL-03"))
    assert _picked(tmp_path) == ["srs/functions/fun-cl-03.md"]


def test_skip_readme_and_group_card(tmp_path):
    _write(tmp_path, "srs/function/README.md", _fm())
    _write(tmp_path, "srs/function/client/fun-cl-000.md", _fm("FUN-CL-000"))
    assert _picked(tmp_path) == []


def test_skip_word_functions_outside_function_dir(tmp_path):
    # НЕсрабатывание: слово functions в имени файла вне каталога function/ — не карточка
    _write(tmp_path, "srs/process/prc-functions-overview.md", _fm("PRC-01"))
    _write(tmp_path, "srs/process/functions-map.md", _fm("PRC-02"))
    assert _picked(tmp_path) == []


def test_skip_file_without_type_function(tmp_path):
    # НЕсрабатывание: файл в function/ без type: function не отбирается
    _write(tmp_path, "srs/function/client/notes.md", "---\nid: X-1\ntype: process\n---\n")
    _write(tmp_path, "srs/function/client/plain.md", "# Заметки\n")
    assert _picked(tmp_path) == []


def test_root_itself_function_dir(tmp_path):
    # --docs указывает прямо на каталог function/ — карточки не теряются
    root = tmp_path / "function"
    _write(root, "client/fun-cl-01.md", NUMBERED)
    assert _picked(root) == ["client/fun-cl-01.md"]


# --- заголовки -----------------------------------------------------------


def test_numbered_sections_no_issues(tmp_path):
    assert _codes(tmp_path, NUMBERED) == []


def test_plain_sections_no_issues(tmp_path):
    assert _codes(tmp_path, PLAIN) == []


def test_no_purpose_numbered(tmp_path):
    text = NUMBERED.replace("## 1. Назначение\n\nПросмотр.\n\n", "")
    assert _codes(tmp_path, text) == [("no_purpose", "P0")]


def test_no_purpose_plain(tmp_path):
    text = PLAIN.replace("## Назначение\n\nПросмотр.\n\n", "")
    assert _codes(tmp_path, text) == [("no_purpose", "P0")]


def test_empty_availability_numbered(tmp_path):
    text = NUMBERED.replace("## 2. Доступность\n\nКлиент ЮЛ.\n", "## 2. Доступность\n—\n")
    assert _codes(tmp_path, text) == [("empty_availability", "P1")]


def test_number_not_part_of_other_heading(tmp_path):
    # НЕсрабатывание: номер необязателен, но слово раздела то же — «## 1. Назначения»
    # разделом «Назначение» не засчитывается
    text = NUMBERED.replace("## 1. Назначение", "## 1. Назначения")
    assert ("no_purpose", "P0") in _codes(tmp_path, text)


# --- ноль карточек и запуск ----------------------------------------------


def _run(docs: Path, out: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--docs", str(docs), "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8",
    )


def test_empty_kit_no_cards_line_and_verdict(tmp_path):
    docs = tmp_path / "docs"
    _write(docs, "srs/process/prc-01.md", "# Процесс\n")
    out = tmp_path / "rep" / "functions-audit.md"
    r = _run(docs, out)
    assert r.returncode == 0
    assert vf.NO_CARDS_LINE in r.stdout
    assert "files=0 P0=0 P1=0" in r.stdout
    rep = out.read_text(encoding="utf-8")
    assert "| Вердикт | нет карточек |" in rep and "PASS" not in rep


def test_cards_present_verdict_pass_without_no_cards_line(tmp_path):
    docs = tmp_path / "docs"
    _write(docs, "srs/function/client/fun-cl-01.md", NUMBERED)
    out = tmp_path / "rep.md"
    r = _run(docs, out)
    assert r.returncode == 0 and "files=1 P0=0 P1=0" in r.stdout
    assert vf.NO_CARDS_LINE not in r.stdout
    assert "| Вердикт | PASS |" in out.read_text(encoding="utf-8")


def test_card_without_purpose_exit_2(tmp_path):
    docs = tmp_path / "docs"
    _write(docs, "srs/function/client/fun-cl-01.md",
           NUMBERED.replace("## 1. Назначение\n\nПросмотр.\n\n", ""))
    out = tmp_path / "rep.md"
    r = _run(docs, out)
    assert r.returncode == 2 and "files=1 P0=1 P1=0" in r.stdout
    assert "| Вердикт | FAIL |" in out.read_text(encoding="utf-8")
