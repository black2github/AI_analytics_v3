"""FB-48: разные теговые имена с одинаковым началом различаются К-32."""

import pytest

from app.scripts.CI.kitcheck.checks.card_clean import check_source_tag_mentions, source_tag_mentions
from app.scripts.CI.kitcheck.checks.card_deviation import _counts


SHORT = "[АЛЬФА] Функция выдачи списка"
LONG = "[БЕТА] Функция выдачи списка договоров"


@pytest.mark.parametrize("names", [(SHORT, LONG), (LONG, SHORT)])
@pytest.mark.parametrize("kept", [SHORT, LONG])
def test_other_tagged_name_does_not_cause_false_defacement(names, kept):
    src = "\n".join(names) + "\n"
    rep, ok = check_source_tag_mentions(kept + "\n", src)
    assert ok, rep
    assert not any("дефейс" in line for line in rep), rep
    missing = LONG if kept == SHORT else SHORT
    assert any("не найдено" in line and missing in line for line in rep), rep


@pytest.mark.parametrize("names", [(SHORT, LONG), (LONG, SHORT)])
def test_full_untagged_name_still_causes_defacement(names):
    src = "\n".join(names) + "\n"
    rep, ok = check_source_tag_mentions(SHORT + "\nФункция выдачи списка договоров\n", src)
    assert not ok, rep
    assert any("дефейс" in line and "договоров" in line for line in rep), rep


def test_single_full_untagged_name_still_causes_defacement():
    rep, ok = check_source_tag_mentions("Функция выдачи списка договоров\n", LONG + "\n")
    assert not ok, rep
    assert any("дефейс" in line and "договоров" in line for line in rep), rep


def test_removing_one_shared_prefix_mention_counts_once():
    original = SHORT + "\n" + LONG + "\n"
    assert len(source_tag_mentions(original)) == 2
    assert _counts(original, SHORT + "\n")[1] == 1
    assert _counts(original, LONG + "\n")[1] == 1


def test_link_to_longer_name_does_not_hide_short_bare_name():
    src = SHORT + "\n" + LONG + "\n"
    linked_long = "[FUN-CL-02 Функция выдачи списка договоров](fun-cl-02.md)"
    rep, ok = check_source_tag_mentions(linked_long + "\nФункция выдачи списка\n", src)
    assert not ok, rep
    assert any("дефейс" in line and SHORT in line for line in rep), rep


def test_link_to_longer_name_does_not_count_as_short_name():
    src = SHORT + "\n" + LONG + "\n"
    rep, ok = check_source_tag_mentions(
        "[FUN-CL-02 Функция выдачи списка договоров](fun-cl-02.md)\n", src)
    assert ok, rep
    assert any("не найдено" in line and SHORT in line for line in rep), rep


def test_same_tag_does_not_shadow_separate_bare_short_name():
    short = SHORT
    long = "[АЛЬФА] Функция выдачи списка договоров"
    rep, ok = check_source_tag_mentions(
        long + "\nФункция выдачи списка\n", short + "\n" + long + "\n")
    assert not ok, rep
    assert any("дефейс" in line and short in line for line in rep), rep
