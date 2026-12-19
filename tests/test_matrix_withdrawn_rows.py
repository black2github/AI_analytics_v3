# tests/test_matrix_withdrawn_rows.py
"""Строка снятого ID в таблице документа (19.12.2026). При переходе на API First файл карточки удаляется,
её строка в README-реестре получает пометку «снята <дата>: …», в «Реестре ID» матрицы стоит ручная строка
«снят <дата>: …» с файлом «—». Строка с пометкой ID не определяет; настоящее переиспользование номера
ловится как прежде."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import matrix_sync as ms  # noqa: E402
from tests.test_matrix_sync import fm, kit, w  # noqa: E402
from tests.test_matrix_unread_rows import put, rebuild, reg_row, text, written  # noqa: E402

MARK = "снята 2026-12-19: перешла в контракт, операция `receiveSingle`"
MANUAL = f"| INTC-001 | {MARK} | — |"
CARD = "srs/internal-contract/system/intc-001.md"


def registry_readme(docs: Path, *rows: str) -> None:
    w(docs / "srs/internal-contract/README.md", fm("INTC-000", "internal-contract", "Контракты")
      + "| ID | Операция | Действие | Файл |\n|---|---|---|---|\n" + "".join(r + "\n" for r in rows))


def row(last: str = MARK, rid: str = "INTC-001", name: str = "Приём запроса") -> str:
    return f"| {rid} | {name} | receive | {last} |"


def service(tmp_path: Path, *rows: str, manual: str = MANUAL) -> Path:
    """Комплект после снятия карточки: README с переданными строками и строка матрицы."""
    docs = kit(tmp_path)
    registry_readme(docs, *rows)
    put(docs, "| PROC-001 | Обработка | `srs/process/proc-001.md` |",
        "| INTC-000 | Контракты | `srs/internal-contract/README.md` |\n" + (manual + "\n" if manual else "")
        + "| PROC-001 | Обработка | `srs/process/proc-001.md` |")
    return docs


def found(docs: Path) -> dict:
    sec = next(s for s in ms.parse_matrix(text(docs)) if s.key == "registry")
    return dict(ms.registry_findings(sec, ms.Kit(docs, docs / ms.MATRIX)))


@pytest.mark.parametrize("word", ["снят", "снята", "снято", "сняты", "Снята"])
def test_marked_row_does_not_define_the_id(tmp_path, word):
    docs = service(tmp_path, row(f"{word} 2026-12-19: перешла в контракт"))
    kit_ = ms.Kit(docs, docs / ms.MATRIX)
    assert "INTC-001" not in kit_.defs and "INTC-001" not in kit_.table_defs
    assert "INTC-001" not in kit_.derived_registry()
    assert found(docs) == {}
    report, warn = ms.check(docs)
    assert not warn, report


@pytest.mark.parametrize("line", [
    row(name="Приём запроса — снята 2026-12-19: перешла в контракт", last="—"),       # в ячейке названия
    row(name="Приём запроса (снята 2026-12-19)", last="—"),
    row(name="~~Приём запроса~~ снята 2026-12-19", last="—"),
    row(name="Приём запроса<br>**Снята** 2026-12-19", last="—"),
    "| **INTC-001** | Приём запроса | receive | **снята 2026-12-19**: перешла |"])
def test_mark_is_read_in_any_cell_after_the_first(tmp_path, line):
    assert found(service(tmp_path, line)) == {}


def test_neighbour_rows_of_the_same_table_still_define_ids(tmp_path):
    docs = service(tmp_path, row(), row("—", "INTC-002", "Приём ответа"))
    assert found(docs) == {ms.REG_MISSING: ["INTC-002"]}


@pytest.mark.parametrize("eol", ["\n", "\r\n"])
def test_manual_row_survives_a_rebuild_byte_for_byte(tmp_path, eol):
    docs = service(tmp_path, row())
    put(docs, MANUAL, MANUAL, eol)
    rebuild(docs)
    _report, got = written(docs)
    assert got.split(eol).count(MANUAL) == 1
    assert len(reg_row(docs, "INTC-001")) == 1


def test_document_with_the_withdrawn_id_is_a_reuse(tmp_path):
    docs = service(tmp_path, row())
    w(docs / CARD, fm("INTC-001", "internal-contract", "Другая операция"))
    assert found(docs) == {ms.REG_REUSED: ["INTC-001"]}


def test_heading_with_the_withdrawn_id_is_a_reuse(tmp_path):
    docs = service(tmp_path, row() + "\n\n## INTC-001. Другая операция")
    assert found(docs) == {ms.REG_REUSED: ["INTC-001"]}


def test_second_row_without_the_mark_is_a_reuse(tmp_path):
    docs = service(tmp_path, row(), row("—", name="Другая операция"))
    assert found(docs) == {ms.REG_REUSED: ["INTC-001"]}


@pytest.mark.parametrize("line", [
    row("—"),                                                       # пометки нет
    row("снята: перешла в контракт"),                               # без даты
    row("снята по `T-01`"),
    row("снята 19.12.2026: перешла в контракт"),                    # дата не по форме
    row("перешла в контракт 2026-12-19, карточка снята"),           # дата не за словом
    row("действует; подконтроль снят 2026-12-01 по решению"),       # фраза не об ID строки
    row("не снята 2026-12-19"),
    row("снята 2026-12-190"),
    row("—", name="Отчёт о снятых ограничениях 2026-12-19"),        # слово внутри названия
    "| INTC-001 снята 2026-12-19 | Приём запроса | receive | — |",  # пометка в первой ячейке
])
def test_row_without_the_template_mark_is_not_exempt(tmp_path, line):
    cells = ms._split_row(line)
    assert not ms.withdrawn_row(cells)
    docs = service(tmp_path, line)
    if ms.TABLE_DEF_RE.match(line):
        assert found(docs) == {ms.REG_REUSED: ["INTC-001"]}


def test_id_of_an_unmarked_row_is_still_derived(tmp_path):
    docs = service(tmp_path, row("—", name="Отчёт о снятых ограничениях"), manual="")
    written(docs)
    assert reg_row(docs, "INTC-001") == [
        ["INTC-001", "Отчёт о снятых ограничениях", "`srs/internal-contract/README.md`"]]


def test_matrix_row_left_with_the_file_of_a_withdrawn_card_is_named(tmp_path):
    # карточку удалили и пометили в README, а строку матрицы не перевели в ручную: номер не теряется —
    # сверка называет строку, запись отказывает
    docs = service(tmp_path, row(), manual=f"| INTC-001 | Приём запроса | `{CARD}` |")
    assert found(docs) == {ms.REG_STALE: ["INTC-001"]}
    before = text(docs)
    report, code = ms.write(docs)
    assert code == 2 and text(docs) == before, report


def test_withdrawn_id_in_a_coverage_cell_is_named(tmp_path):
    # покрытие всё ещё называет снятую карточку — молча это не проходит
    docs = service(tmp_path, row())
    t = text(docs)
    line = next(ln for ln in t.splitlines() if ln.startswith("| FUN-CL-01 | Сохранение | —"))
    put(docs, line, line.replace("| Сохранение | — |", "| Сохранение | INTC-001 |"))
    report, warn = ms.check(docs)
    assert warn and any("INTC-001" in ln for ln in report), report
