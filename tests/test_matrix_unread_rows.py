# tests/test_matrix_unread_rows.py
"""Строка выводимой таблицы матрицы, которую пересборка не узнала, не пропадает (17.12.2026): `--write`
переносит её как есть рядом с прежней соседней строкой, `--check`, самопроверка и гейт называют её ⚠,
снятые строки `--write` называет поимённо. Прежде «ТР-07» уходила из «Реестра ID» молча."""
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

TR = "| ТР-07 | Маршрут заявки | `brd/business-rules.md` |"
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
    TR, "| [ТР-07](brd/business-rules.md#tr-07) | Маршрут | `brd/business-rules.md` |",
    "| прочие правила | описаны в BRD | — |", "| ТР-07, заменяет FUN-CL-01 | Маршрут | — |",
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
    put(docs, first + "\n", "| ТР-01 | Первая | — |\n| ТР-02 | Вторая | — |\n" + first + "\n")
    rebuild(docs)
    _report, got = written(docs)
    assert after(got, "---", "| ТР-01 | Первая | — |") and after(got, "ТР-01", "| ТР-02 | Вторая | — |"), got


def test_row_keeps_the_fourth_column(tmp_path):
    docs = kit(tmp_path)
    t = text(docs).replace("\r\n", "\n")
    a, b = t.index("## Реестр ID"), t.index("## Покрытие: функции")
    reg = "\n".join(ln + (f" {ms.REGISTRY_EXT_COL} |" if ln.startswith("| ID") else "---|" if
                          re.match(r"\|\s*-", ln) else " — |") if ln.startswith("|") else ln
                    for ln in t[a:b].split("\n"))
    row = "| ТР-07 | Маршрут | `brd/business-rules.md` | [репо](https://git.example/x) |"
    reg = reg.rstrip("\n") + "\n" + row + "\n\n"
    (docs / ms.MATRIX).write_bytes((t[:a] + reg + t[b:]).encode("utf-8"))
    rebuild(docs)
    _report, got = written(docs)
    assert re.sub(r"\s+", " ", row) in re.sub(r"[ ]+", " ", got), got


@pytest.mark.parametrize("near, row, title", [
    (FUN, "| Функция отчёта | вне комплекта | — | — | — | — | — | — |", "Покрытие: функции → артефакты"),
    (PROC, "| ПР-9 | старый процесс | — | — | — | — | — | — | — | — |", "Покрытие: процессы → артефакты"),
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
                                 "распознала:") and "ТР-07" in lines[1], lines
    src = make_src(tmp_path / "b", matrix=_MATRIX.replace("\n## Покрытие: функции",
                                                           TR + "\n\n## Покрытие: функции", 1))
    lines, ready, _d = tg.run_gate(src, no_validator=True)
    assert ready and any(ln.startswith("⚠ [TECH-025] «Реестр ID»: строки, которые пересборка не распознала "
                                       "×1: ТР-07") for ln in lines), "\n".join(lines)
