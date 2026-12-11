"""Пометка точной цитаты платформы в карточке (К-02, решение владельца 12.12.2026): сторож формы
(kitcheck/checks/card_form.py, К-13 «HTML-коммент в чистовике») пропускает комментарий
`<!-- yo-exact: {"text":…,"reason":…} -->` в одной строке — признак берётся из ядра копии
скрипта платформы (EXACT в platform/scripts/russian_yo.py), а не переписывается. Любой другой
HTML-комментарий и многострочная пометка — брак, как прежде."""
import re

import pytest

from app.scripts.CI import platform_yo as pyo
from app.scripts.CI.kitcheck.checks import card_form
from app.scripts.CI.kitcheck.checks.card_run import check_file

needs_core = pytest.mark.skipif(pyo.exact_re() is None, reason="нет ядра «ё» в копии платформы")
FM = "---\nid: SCR-CL-02\ntitle: 'Э'\ntype: screen-form\n---\n\n"
MARK = '<!-- yo-exact: {"text":"Счет клиента","reason":"название страницы источника"} -->'


def _check(tmp_path, body):
    p = tmp_path / "f.md"
    p.write_text(FM + body, encoding="utf-8")
    return check_file(p)


def _html(rep):
    return [r for r in rep if "HTML-коммент" in r]


@needs_core
def test_yo_exact_mark_in_line_not_flagged(tmp_path):
    rep, ok = _check(tmp_path, f"Раздел «Счет клиента» {MARK}\n")
    assert _html(rep) == [] and ok, rep


@needs_core
def test_other_comment_still_flagged(tmp_path):
    # НЕсрабатывание исключения: любой другой комментарий — брак, пометка рядом не спасает
    rep, ok = _check(tmp_path, f"Раздел «Счет клиента» {MARK}\n\n<!-- selfcheck-coverage: Назад -->\n")
    assert not ok and any("HTML-коммент в чистовике ×1" in r and "selfcheck-coverage" in r
                          for r in rep), rep
    rep, ok = _check(tmp_path, "текст <!-- yo-exactly: что-то -->\n")
    assert not ok and _html(rep), rep


@needs_core
def test_multiline_yo_exact_flagged(tmp_path):
    rep, ok = _check(tmp_path, 'Счет <!-- yo-exact: {"text":"Счет",\n"reason":"цитата"} -->\n')
    assert not ok and any("HTML-коммент в чистовике ×1" in r for r in rep), rep


@needs_core
def test_sign_is_core_expression_not_copy():
    # признак — выражение ядра копии, своего литерала у сторожа нет
    core = pyo.load_platform().core
    assert pyo.exact_re().pattern == core.EXACT.pattern
    src = card_form.__file__
    text = open(src, encoding="utf-8").read()
    assert "yo-exact" in text and core.EXACT.pattern not in text
    assert not re.search(r"re\.compile\([^)]*yo-exact", text)
    assert pyo.is_yo_exact(MARK) and not pyo.is_yo_exact("<!-- yo-exact: x\n-->")


def test_no_core_no_exemption(tmp_path, monkeypatch):
    # копия без ядра «ё» — исключения нет, комментарий бракуется (асимметрия ошибок)
    monkeypatch.setattr(card_form._pyo, "exact_re", lambda *_a, **_k: None)
    rep, ok = _check(tmp_path, f"Раздел {MARK}\n")
    assert not ok and _html(rep), rep
