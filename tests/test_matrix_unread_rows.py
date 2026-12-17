# tests/test_matrix_unread_rows.py
"""Строка выводимой таблицы матрицы, которую пересборка не узнала, не пропадает (17.12.2026): `--write`
переносит её как есть рядом с прежней соседней строкой, `--check`, самопроверка и гейт называют её ⚠,
снятые строки `--write` называет поимённо. Прежде «ПР-07» уходила из «Реестра ID» молча."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import matrix_sync as ms  # noqa: E402
import selfcheck as sc  # noqa: E402
import transfer_gate as tg  # noqa: E402
from tests.test_matrix_sync import fm, kit, w  # noqa: E402
from tests.test_transfer_gate import (  # noqa: E402,F401 — platform_catalog: сервис X платформенный
    _MATRIX, make_src, platform_catalog)

TR = "| ПР-07 | Маршрут заявки | `brd/business-rules.md` |"
PAGE = "| 2166860001 | SCR-CL-01 | — |"
FUN = "| FUN-CL-01 | Сохранение | — | SCR-CL-01 | ENT-001 | CTL-GRP-1 | — | — |"
PROC = "| PROC-001 | Обработка | — | FUN-CL-01 | — | — | — | — | — | — |"
UNREAD = "пересборка не распознала, --write переносит как есть"


def text(docs: Path) -> str:
    return (docs / ms.MATRIX).read_bytes().decode("utf-8")


def put(docs: Path, old: str, new: str, eol: str = "\n") -> None:
    t = text(docs).replace("\r\n", "\n")
    assert t.count(old) == 1, old
    (docs / ms.MATRIX).write_bytes(t.replace(old, new).replace("\n", eol).encode("utf-8"))


def rebuild(docs: Path) -> None:
    """Расхождение, из-за которого таблицы пересобираются: новый экран, вызываемый функцией."""
    w(docs / "srs/screen-form/scr-cl-02.md", fm("SCR-CL-02", "screen-form", "Список",
                                                "confluence_page_ids: ['2166860002']\n")
      + "Вызывает [FUN-CL-01](../function/fun-cl-01.md).\n")


def written(docs: Path):
    report, code = ms.write(docs)
    assert code == 0, report
    got = text(docs)
    again, code = ms.write(docs)
    assert code == 0 and again[0].startswith("✓ выводимые разделы совпадают") and text(docs) == got, again
    return report, got


def after(got: str, first: str, second: str) -> bool:
    """Строка second стоит сразу за строкой, которая начинается ячейкой first."""
    rows = [re.sub(r"\s+", " ", ln) for ln in got.replace("\r\n", "\n").split("\n")]
    n = rows.index(re.sub(r"\s+", " ", second))
    return rows[n - 1].startswith(f"| {first} |")


@pytest.mark.parametrize("eol", ["\n", "\r\n"])
@pytest.mark.parametrize("row", [
    TR, "| [ПР-07](brd/business-rules.md#pr-07) | Маршрут | `brd/business-rules.md` |",
    "| прочие правила | описаны в BRD | — |", "| ПР-07, заменяет FUN-CL-01 | Маршрут | — |",
    "| — | без идентификатора | `README.md` |"])
def test_unread_registry_row_stays_at_its_place(tmp_path, row, eol):
    docs = kit(tmp_path)
    put(docs, "| FUN-CL-01 | Сохранение | `srs/function/fun-cl-01.md` |\n",
        "| FUN-CL-01 | Сохранение | `srs/function/fun-cl-01.md` |\n" + row + "\n", eol)
    report, warn = ms.check(docs)
    hit = [ln for ln in report if UNREAD in ln]
    assert warn and len(hit) == 1 and hit[0].startswith("⚠ «Реестр ID»") and "×1" in hit[0], report
    assert not any("расходится" in ln for ln in report), report
    rebuild(docs)
    report, got = written(docs)
    assert after(got, "FUN-CL-01", row) and "| SCR-CL-02 |" in re.sub(r" +", " ", got), got
    assert any(UNREAD in ln for ln in report), report
    assert (got.count("\r\n") == got.count("\n")) if eol == "\r\n" else "\r" not in got


def test_several_rows_keep_their_order_and_the_first_stays_first(tmp_path):
    docs = kit(tmp_path)
    first = next(ln for ln in text(docs).replace("\r\n", "\n").split("\n") if ln.startswith("| ") and "`srs/" in ln)
    put(docs, first + "\n", "| ПР-01 | Первая | — |\n| ПР-02 | Вторая | — |\n" + first + "\n")
    rebuild(docs)
    _report, got = written(docs)
    assert after(got, "---", "| ПР-01 | Первая | — |") and after(got, "ПР-01", "| ПР-02 | Вторая | — |"), got


def test_row_keeps_the_fourth_column(tmp_path):
    docs = kit(tmp_path)
    t = text(docs).replace("\r\n", "\n")
    a, b = t.index("## Реестр ID"), t.index("## Покрытие: функции")
    reg = "\n".join(ln + (f" {ms.REGISTRY_EXT_COL} |" if ln.startswith("| ID") else "---|" if
                          re.match(r"\|\s*-", ln) else " — |") if ln.startswith("|") else ln
                    for ln in t[a:b].split("\n"))
    row = "| ПР-07 | Маршрут | `brd/business-rules.md` | [репо](https://git.example/x) |"
    reg = reg.rstrip("\n") + "\n" + row + "\n\n"
    (docs / ms.MATRIX).write_bytes((t[:a] + reg + t[b:]).encode("utf-8"))
    rebuild(docs)
    _report, got = written(docs)
    assert re.sub(r"\s+", " ", row) in re.sub(r"[ ]+", " ", got), got


@pytest.mark.parametrize("near, row, title", [
    (FUN, "| Функция отчёта | вне комплекта | — | — | — | — | — | — |", "Покрытие: функции → артефакты"),
    (PROC, "| ПР-09 | старый процесс | — | — | — | — | — | — | — | — |", "Покрытие: процессы → артефакты"),
    (PAGE, "| без страницы | FUN-CL-01 | создано без источника |", "Источники миграции"),
    (PAGE, "| 2166860999 | — | — |", "Источники миграции"),
    (PAGE, "| 2166860001 | SCR-CL-01 | вторая выгрузка страницы |", "Источники миграции"),
    (PAGE, "| 2166860001, 2166860998 | SCR-CL-01 | одна форма |", "Источники миграции")])
def test_unread_row_of_other_tables_stays(tmp_path, near, row, title):
    docs = kit(tmp_path)
    put(docs, near + "\n", near + "\n" + row + "\n")
    assert any(ln.startswith(f"⚠ «{title}»") and UNREAD in ln for ln in ms.check(docs)[0]), ms.check(docs)
    rebuild(docs)
    _report, got = written(docs)
    assert after(got, near.split(" | ")[0].strip("| "), row), got


def test_removed_rows_are_named(tmp_path):
    docs = kit(tmp_path)
    put(docs, FUN + "\n", FUN + "\n" + FUN.replace("FUN-CL-01 |", "FUN-CL-77 |", 1) + "\n" + FUN + "\n")
    report, got = written(docs)
    line = next(ln for ln in report if "снятые строки" in ln)
    assert "×2: FUN-CL-77; FUN-CL-01 (повтор)" in line and "FUN-CL-77" not in got, report


def test_pipe_inside_the_reason_is_not_cut(tmp_path):
    docs = kit(tmp_path)
    put(docs, PAGE, "| 2166860001 | SCR-CL-01 | вкладка А | вкладка Б |")
    rebuild(docs)
    _report, got = written(docs)
    assert r"вкладка А \| вкладка Б" in got, got


def test_placeholder_row_of_dashes_is_not_data(tmp_path):
    """Несрабатывание: строка из прочерков в пустой таблице — заглушка, не потеря."""
    docs = kit(tmp_path)
    put(docs, FUN + "\n", FUN + "\n| — | — | — | — | — | — | — | — |\n")
    report, warn = ms.check(docs)
    assert not warn, report
    report, got = written(docs)
    assert "| — | — | — | — | — | — | — | — |" not in re.sub(r" +", " ", got)
    assert not any("снятые" in ln for ln in report), report


def test_no_warning_while_the_structure_blocks_the_rebuild(tmp_path):
    """Несрабатывание: --write отказывает по структуре — строка и так останется."""
    docs = kit(tmp_path)
    put(docs, "\n\n## Покрытие: функции", "\n" + TR + "\n\n## Покрытие: функции")
    put(docs, "## Долги по ссылкам", "## Фича-флаги\n\nтекст\n\n## Долги по ссылкам")
    report, _warn = ms.check(docs)
    assert "структура" in report[0] and not any("не распознала" in ln for ln in report), report


def test_rebuilt_form_is_always_read_back(tmp_path):
    """Несрабатывание: снятые и плановые строки, ID иной формы и ссылка вокруг ID распознаются."""
    docs = kit(tmp_path)
    w(docs / "srs/function/seq.md", fm("API-ASYNC-SEQ", "function", "Очередь"))
    ms.write(docs)
    report, warn = ms.check(docs)
    assert not warn, report
    put(docs, "`srs/data-model/ent-001.md`", "[док](srs/data-model/ent-001.md)")
    assert not any("не распознала" in ln for ln in ms.check(docs)[0])


def test_selfcheck_and_gate_warn_and_keep_the_verdict(tmp_path):
    docs = kit(tmp_path / "a")
    put(docs, "| PROC-001 | Обработка | `srs/process/proc-001.md` |\n",
        "| PROC-001 | Обработка | `srs/process/proc-001.md` |\n" + TR + "\n")
    lines, warn = sc._matrix_sync_report(docs)
    assert warn and lines[0] == ("⚠ выводимые разделы матрицы (matrix_sync): строки, которые пересборка не "
                                 "распознала:") and "ПР-07" in lines[1], lines
    src = make_src(tmp_path / "b", matrix=_MATRIX.replace("\n## Покрытие: функции",
                                                           TR + "\n\n## Покрытие: функции", 1))
    lines, ready, _d = tg.run_gate(src, no_validator=True)
    assert ready and any(ln.startswith("⚠ [TECH-025] «Реестр ID»: строки, которые пересборка не распознала "
                                       "×1: ПР-07") for ln in lines), "\n".join(lines)


# ---------------------------------------------------------------- ячеек больше, чем колонок

@pytest.mark.parametrize("old, new, title, what", [
    ("| ENT-001 | Заявка | `srs/data-model/ent-001.md` |",
     "| ENT-001 | Заявка | `srs/data-model/ent-001.md` | сверить с владельцем |", "Реестр ID",
     "ENT-001: «сверить с владельцем»"),
    (FUN, FUN + " пояснение |", "Покрытие: функции → артефакты", "FUN-CL-01: «пояснение»")])
def test_content_beyond_the_columns_is_named(tmp_path, old, new, title, what):
    docs = kit(tmp_path)
    put(docs, old, new)
    hit = [ln for ln in ms.check(docs)[0] if "ячеек больше, чем колонок" in ln]
    assert len(hit) == 1 and hit[0].startswith(f"⚠ «{title}»") and what in hit[0], ms.check(docs)
    if old is FUN:      # в реестре последняя ячейка ещё и «файл расходится» — заголовок прежний
        assert sc._matrix_sync_report(docs)[0][0] == (
            "⚠ выводимые разделы матрицы (matrix_sync): ячеек больше, чем колонок:")
    report, code = ms.write(docs)
    assert code == 0 and any(what in ln for ln in report), report
    assert not any("ячеек больше" in ln for ln in ms.check(docs)[0])


def test_empty_extra_cell_and_carried_rows_are_not_named(tmp_path):
    """Несрабатывание: пустая лишняя ячейка; ручная строка и «Основание» переносятся целиком."""
    docs = kit(tmp_path)
    put(docs, FUN, FUN + "  |")
    put(docs, PAGE, "| 2166860001 | SCR-CL-01 | вкладка А | вкладка Б |")
    put(docs, "| SCR-CL-09 | Будущая форма | — |", "| SCR-CL-09 | Будущая | форма | — |")
    assert not any("ячеек больше" in ln for ln in ms.check(docs)[0]), ms.check(docs)


# ---------------------------------------------------------------- таблицы решений ТР-NN

def rules(docs: Path, body: str, **more: str) -> None:
    w(docs / "brd/business-rules.md", fm("BR-000", "business-rules", "Правила") + body)
    for name, text_ in more.items():
        w(docs / f"brd/{name}.md", fm(f"BRQ-{len(name)}", "business-requirements", name) + text_)


def reg_row(docs: Path, rid: str):
    sec = next(s for s in ms.parse_matrix(text(docs).replace("\r\n", "\n")) if s.key == "registry")
    return [r for r in sec.rows if r[0] == rid]


@pytest.mark.parametrize("body, name", [
    ("**ТР-01 — Маршрут заявки** · Hit policy: U\n\n| Условие | Исход |\n|---|---|\n| а | б |\n", "Маршрут заявки"),
    ("### ТР-01\n**ТР-01 — Маршрут заявки** · Hit policy: First *(способность)*\n", "Маршрут заявки"),
    ("### ТР-01 — Маршрут заявки · Hit policy: **U** (Unique)\n", "Маршрут заявки"),
    ("| ID | Название |\n|---|---|\n| ТР-01 | Маршрут заявки |\n", "Маршрут заявки")])
def test_decision_table_is_derived_like_a_business_rule(tmp_path, body, name):
    docs = kit(tmp_path)
    rules(docs, "## Таблицы решений\n\n" + body)
    report, warn = ms.check(docs)
    assert warn and any("нет строки для ID из документов" in ln and "ТР-01" in ln for ln in report), report
    written(docs)
    assert reg_row(docs, "ТР-01") == [["ТР-01", name, "`brd/business-rules.md`"]], text(docs)
    assert not ms.check(docs)[1], ms.check(docs)


@pytest.mark.parametrize("body", [
    "Лимит не превышает старшего типа (см. ТР-03).\n", "ТР-03 и ТР-04 уточняют правила.\n",
    "**ТР-03** применяется при отказе.\n", "- **ТР-03 — маршрут** описан в другом комплекте\n",
    "| Правила | Фичи |\n|---|---|\n| BR-01, ТР-03 | F-CL-01 |\n", "```\n**ТР-03 — Пример** · Hit policy: U\n```\n"])
def test_mention_is_not_a_definition(tmp_path, body):
    docs = kit(tmp_path)
    rules(docs, "## Правила\n\n" + body)
    assert not any("ТР-03" in ln for ln in ms.check(docs)[0]), ms.check(docs)


def test_definition_wins_over_a_trace_table_of_another_document(tmp_path):
    docs = kit(tmp_path)
    rules(docs, "**ТР-01 — Маршрут заявки** · Hit policy: U\n",
          approach="| Правило | Фича |\n|---|---|\n| ТР-01 | F-CL-01 |\n")
    written(docs)
    assert reg_row(docs, "ТР-01") == [["ТР-01", "Маршрут заявки", "`brd/business-rules.md`"]], text(docs)


def test_registry_name_and_link_of_decision_table_are_kept(tmp_path):
    docs = kit(tmp_path)
    rules(docs, "**ТР-01 — Маршрут заявки** · Hit policy: U\n")
    ms.write(docs)
    row = reg_row(docs, "ТР-01")[0]
    t = text(docs).replace("\r\n", "\n")
    line = next(ln for ln in t.split("\n") if ln.startswith("| ТР-01 "))
    put(docs, line, "| ТР-01 | Куда уходит заявка | [brd/business-rules.md](brd/business-rules.md) |")
    assert row[1] == "Маршрут заявки" and not ms.check(docs)[1], ms.check(docs)
    rebuild(docs)
    _report, got = written(docs)
    assert "| Куда уходит заявка" in got


def test_gate_requires_decision_tables_in_the_registry(tmp_path):
    src = make_src(tmp_path)
    w(src / "docs/brd/business-rules.md", fm("BR-000", "business-rules", "Правила")
      + "**ТР-01 — Маршрут** · Hit policy: U\n")
    lines, ready, _d = tg.run_gate(src, no_validator=True)
    hit = [ln for ln in lines if ln.startswith("✗ [TECH-025] «Реестр ID» расходится") and "ТР-01" in ln]
    assert not ready and hit and "--write" in hit[0], "\n".join(lines)
