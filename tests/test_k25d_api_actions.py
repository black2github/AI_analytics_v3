"""К-25d: трассируемые технические адреса и сохранность действий функции."""

from app.scripts.CI.kitcheck.checks.card_passport import check_heavy_pair_structure


_ROWS = (
    ("POST", "/sample/documents/view", "view document"),
    ("POST", "/sample/documents/export", "export document"),
    ("POST", "/sample/statements/view", "view statement"),
    ("POST", "/sample/statements/export", "export statement"),
)
_CARD = ("---\nid: FUN-CL-01\ntype: function\n---\n\n## Behavior\n\n"
         "- **Step 1.** Open the report screen.\n"
         "- **Step 2.** Run the selected action.\n"
         "  - For the document:\n"
         "    - View document\n"
         "    - Export document\n"
         "  - For the statement:\n"
         "    - View statement\n"
         "    - Export statement\n")


def _source(rows=_ROWS, label="Technical operations", extra=""):
    cell = "".join(f"<p>{method} {path} - {action}</p>"
                   for method, path, action in rows) + extra
    return f"<table><tr><td>{label}</td><td>{cell}</td></tr></table>"


def _matrix(rows=_ROWS, consumer="FUN-CL-01"):
    return ("| Operation | SRS artifacts |\n| --- | --- |\n"
            + "".join(f"| `{method} {path.replace('/sample/', '/sample/v2/', 1)}` | {consumer} |\n"
                      for method, path, _action in rows))


def _check(card=_CARD, source=None, matrix=None, action_text=None):
    return check_heavy_pair_structure(
        card, _source() if source is None else source,
        api_matrix_section=_matrix() if matrix is None else matrix,
        consumer_id="FUN-CL-01", action_text=action_text)


def test_traced_operations_and_all_actions_pass():
    report, ok = _check()
    assert ok, report
    assert any("действия в функции ×4" in line for line in report), report


def test_removed_action_fails_with_action_diagnostic():
    card = _CARD.replace("    - Export statement\n", "")
    report, ok = _check(card=card)
    assert not ok
    assert any("действие 'export statement' не найдено" in line
               and "✗ НИЖЕ ПОРОГА" in line for line in report), report


def test_missing_or_unrelated_matrix_row_does_not_waive():
    for matrix in (_matrix(_ROWS[:-1]), _matrix(consumer="FUN-CL-02"),
                   _matrix().replace("/sample/v2/statements/export",
                                     "/other/v2/statements/export")):
        report, ok = _check(matrix=matrix)
        assert not ok and any("расходится с эталоном" in line for line in report), report


def test_versioned_source_path_must_match_exact_version():
    rows = list(_ROWS)
    rows[0] = ("POST", "/sample/v1/documents/view", "view document")
    report, ok = _check(source=_source(rows))
    assert not ok and any("расходится с эталоном" in line for line in report), report


def test_technical_label_does_not_hide_substantive_condition():
    source = _source(label="[DEV] Technical operations",
                     extra="<p>If consent is missing, stop the action.</p>")
    report, ok = _check(source=source)
    assert not ok and any("расходится с эталоном" in line for line in report), report


def test_action_in_other_group_card_does_not_satisfy_function():
    own = _CARD.replace("    - Export statement\n", "")
    combined = own + "\n## Other card\n\n- Export statement\n"
    report, ok = _check(card=combined, action_text=own)
    assert not ok and any("export statement' не найдено" in line for line in report), report


def test_parent_action_and_child_object_are_kept_together():
    rows = list(_ROWS)
    rows[2] = ("POST", "/sample/statements/view", "prepare statement")
    card = (_CARD.replace("**Step 2.** Run the selected action.",
                          "**Step 2.** Prepare the selected report.")
            .replace("    - View statement\n", "    - Generate statement\n"))
    report, ok = _check(card=card, source=_source(rows))
    assert ok, report


def test_path_case_mismatch_is_not_traced():
    rows = list(_ROWS)
    rows[0] = ("POST", "/sample/Documents/view", "view document")
    report, ok = _check(source=_source(rows))
    assert not ok and any("расходится с эталоном" in line for line in report), report


def test_mixed_cell_keeps_condition_without_api_paths():
    condition = "If consent is missing, stop the action."
    source = _source(extra=f"<p>{condition}</p>")
    report, ok = _check(card=_CARD + "\n" + condition + "\n", source=source)
    assert ok, report


def test_trailing_slash_mismatch_is_not_traced():
    rows = list(_ROWS)
    rows[0] = ("POST", "/sample/documents/view/", "view document")
    report, ok = _check(source=_source(rows))
    assert not ok and any("расходится с эталоном" in line for line in report), report
