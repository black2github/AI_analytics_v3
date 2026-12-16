# tests/test_matrix_sources_section.py
"""Раздел матрицы «Источники миграции» нужен рабочему репозиторию с номерами страниц в карточках
(решение владельца 2026-12-16). Нужен и отсутствует — ⚠ утилиты и самопроверки, ✗ гейта, `--write`
добавляет. Не нужен и отсутствует — строка i, остальные разделы сверяются. При переносе (`--out`) и
ключом `--drop-sources` раздел снимается; в рабочем репозитории с номерами страниц ключ отказывает."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import delta_report as dr  # noqa: E402
import matrix_sync as ms  # noqa: E402
import selfcheck as sc  # noqa: E402
import transfer_gate as tg  # noqa: E402
from tests.test_matrix_sync import fm, kit, w  # noqa: E402
from tests.test_transfer_gate import (  # noqa: E402,F401 — platform_catalog: сервис X платформенный
    _CARD, _MATRIX, git_commit, make_src, platform_catalog)

SEC_RE = re.compile(r"## Источники миграции\n.*?(?=## )", re.S)
ADD = "⚠ нет раздела «Источники миграции» — --write добавит"
NOT_NEEDED = "i раздела «Источники миграции» нет, он не нужен: "


def matrix(docs: Path) -> str:
    return (docs / ms.MATRIX).read_bytes().decode("utf-8")


def put(docs: Path, text: str) -> None:
    (docs / ms.MATRIX).write_bytes(text.encode("utf-8"))


def lf(docs: Path) -> str:
    """Матрица тестового комплекта с переводами LF (запись фикстуры на Windows даёт CRLF)."""
    put(docs, matrix(docs).replace("\r\n", "\n"))
    return matrix(docs)


def without_pages(docs: Path) -> Path:
    for p in docs.rglob("*.md"):
        t = p.read_text(encoding="utf-8")
        if "confluence_page_ids" in t:
            w(p, re.sub(r"confluence_page_ids:.*\n", "", t))
    return docs


def make(tmp_path: Path, pages=True, docs_repo=False, section=False) -> Path:
    """Комплект: рабочий (docs/) или репозитория документации (матрица в корне клона)."""
    docs = kit(tmp_path)
    if not pages:
        without_pages(docs)
    if docs_repo:
        docs = docs.rename(tmp_path / "docs-svc")
        (docs / ".git").mkdir()
    text = lf(docs)
    if not pages:
        text = text.replace("| 2166860001 | SCR-CL-01 | — |\n", "")
    put(docs, text if section else SEC_RE.sub("", text))
    return docs


class _Ctx:
    def __init__(self, docs, role=None):
        self.docs, self.role = docs, role


# ---------------------------------------------------------------- --check и самопроверка

@pytest.mark.parametrize("pages, docs_repo, line, warn", [
    (True, False, ADD, True),
    (False, False, NOT_NEEDED + "номеров страниц в карточках нет", False),
    (True, True, NOT_NEEDED + "репозиторий документации (матрица трассировки в корне)", False),
    (False, True, NOT_NEEDED + "номеров страниц в карточках нет", False),
])
def test_missing_section_by_kit(tmp_path, pages, docs_repo, line, warn):
    docs = make(tmp_path, pages, docs_repo)
    report, got = ms.check(docs)
    assert got is warn and any(ln.startswith(line) for ln in report), report
    assert not any("структура матрицы" in ln for ln in report), report
    lines, ok = sc._kc_matrix_sync(_Ctx(docs))
    assert ok and any(line in ln for ln in lines) and "пропущена" not in "\n".join(lines), lines


@pytest.mark.parametrize("pages, docs_repo", [(True, False), (False, False), (True, True)])
def test_other_sections_are_compared_without_the_section(tmp_path, pages, docs_repo):
    docs = make(tmp_path, pages, docs_repo)
    w(docs / "srs/screen-form/scr-cl-02.md", fm("SCR-CL-02", "screen-form", "Список"))
    assert "нет строки для ID из документов ×1: SCR-CL-02" in "\n".join(ms.check(docs)[0])
    lines, _ok = sc._kc_matrix_sync(_Ctx(docs))
    assert lines[0].startswith("⚠") and "SCR-CL-02" in "\n".join(lines), lines


def test_empty_section_without_pages_is_not_an_error(tmp_path):
    report, warn = ms.check(make(tmp_path, pages=False, section=True))
    assert not warn and not any("Источники" in ln for ln in report), report


@pytest.mark.parametrize("docs_repo", [False, True])
def test_present_section_is_compared_in_any_repository(tmp_path, docs_repo):
    docs = make(tmp_path, docs_repo=docs_repo, section=True)
    assert not ms.check(docs)[1]
    put(docs, matrix(docs).replace("| 2166860001 | SCR-CL-01 | — |\n", ""))
    report, warn = ms.check(docs)
    assert warn and any("«Источники миграции» расходится" in ln for ln in report), report


def test_sources_folder_without_pages_does_not_require_the_section(tmp_path):
    docs = make(tmp_path, pages=False)
    w(tmp_path / "sources" / "task.md", "# Постановка\n\nconfluence_page_ids: нет\n")
    assert not ms.check(docs)[1]


def test_role_is_taken_from_the_caller_for_a_staged_copy(tmp_path):
    docs = make(tmp_path)
    role = ms.KitRole(True, "передан гейтом")
    assert not ms.check(docs, role=role)[1]
    lines, _ok = sc._kc_matrix_sync(_Ctx(docs, role))
    assert any("передан гейтом" in ln for ln in lines), lines


# ---------------------------------------------------------------- --write

@pytest.mark.parametrize("form", ["lf", "crlf", "bom", "appendix", "brd", "last"])
def test_write_adds_the_section_at_its_place_once(tmp_path, form):
    docs = make(tmp_path)
    text = matrix(docs)
    if form == "appendix":
        text += "\n## Приложение. Пояснения\n\nТекст.\n"
    elif form == "brd":
        text = text.replace("## Долги по ссылкам", "## BRD-1. Правила\n\nТекст.\n\n## Долги по ссылкам")
    elif form == "last":                                    # раздел API стоит последним
        api = text[text.index("## Покрытие: API"):text.index("## Долги по ссылкам")]
        text = text.replace(api, "").rstrip("\n") + "\n\n" + api.rstrip("\n") + "\n"
    if form in ("crlf", "bom"):
        text = text.replace("\n", "\r\n")
    put(docs, ("\ufeff" if form == "bom" else "") + text)
    report, code = ms.write(docs)
    got = matrix(docs)
    assert code == 0 and any("раздел «Источники миграции» добавлен, строк 1" in ln for ln in report), report
    assert "в истории git" in "\n".join(report)
    assert got.startswith("\ufeff") is (form == "bom")
    assert (got.count("\r\n") == got.count("\n")) if form in ("crlf", "bom") else "\r" not in got
    plain = got.lstrip("\ufeff").replace("\r\n", "\n")
    keys = [s.key for s in ms.parse_matrix(plain)]
    assert keys[keys.index("api") + 1] == "sources" and keys.count("sources") == 1, keys
    assert re.search(r"\| 2166860001 +\| SCR-CL-01 +\| — +\|", plain), plain
    # вне раздела текст прежний, лишних и недостающих пустых строк нет
    cut = re.sub(r"\n## Источники миграции\n\n(?:\|.*\n)+", "", plain)
    assert cut == text.replace("\r\n", "\n") and "\n\n\n" not in plain, plain
    assert ms.write(docs)[0][0].startswith("✓ выводимые разделы совпадают") and matrix(docs) == got


@pytest.mark.parametrize("pages, docs_repo", [(False, False), (True, True)])
def test_write_does_not_add_the_section_that_is_not_needed(tmp_path, pages, docs_repo):
    docs = make(tmp_path, pages, docs_repo)
    w(docs / "srs/screen-form/scr-cl-02.md", fm("SCR-CL-02", "screen-form", "Список"))
    _report, code = ms.write(docs)
    assert code == 0 and "SCR-CL-02" in matrix(docs) and "Источники миграции" not in matrix(docs)


def test_write_refuses_without_another_section(tmp_path):
    docs = make(tmp_path)
    text = matrix(docs)[:matrix(docs).index("## Долги по ссылкам")]
    put(docs, text)
    assert any("--write добавит после исправления структуры" in ln for ln in ms.check(docs)[0])
    report, code = ms.write(docs)
    assert code == 2 and "нет раздела «Долги по ссылкам»" in "\n".join(report) and matrix(docs) == text


# ---------------------------------------------------------------- --drop-sources

BASED = "| 2166860777 | — | страница-оглавление, артефакта нет |\n"


def with_based(docs: Path) -> str:
    put(docs, matrix(docs).replace("| 2166860001 | SCR-CL-01 | — |\n",
                                   "| 2166860001 | SCR-CL-01 | — |\n" + BASED)
        .replace("## Источники миграции\n", "## Источники миграции\n\nСтраницы среза 11.11.\n"))
    return matrix(docs)


@pytest.mark.parametrize("pages, docs_repo", [(True, True), (False, False)])
@pytest.mark.parametrize("eol", ["\n", "\r\n"])
def test_drop_keeps_other_bytes_and_names_what_is_gone(tmp_path, pages, docs_repo, eol):
    docs = make(tmp_path, pages, docs_repo, section=True)
    before = matrix(docs)
    if pages:
        with_based(docs)
    put(docs, "\ufeff" + matrix(docs).replace("\n", eol))
    report, code = ms.drop_sources(docs)
    assert code == 0 and matrix(docs) == "\ufeff" + SEC_RE.sub("", before).replace("\n", eol)
    if pages:
        text = "\n".join(report)
        assert "строк 2, из них с заполненным «Основанием» 1" in text, text
        assert "2166860777 | — | страница-оглавление" in text and "Страницы среза 11.11." in text, text
    assert ms.drop_sources(docs) == (["✓ раздела «Источники миграции» нет — снимать нечего"], 0)


def test_drop_of_the_last_section_leaves_one_final_newline(tmp_path):
    docs = make(tmp_path, docs_repo=True, section=True)
    sec = SEC_RE.search(matrix(docs)).group(0)
    put(docs, SEC_RE.sub("", matrix(docs)) + "\n" + sec.rstrip("\n") + "\n")
    assert ms.drop_sources(docs)[1] == 0
    assert matrix(docs).endswith("|\n") and not matrix(docs).endswith("\n\n")


def test_drop_refuses_in_the_working_repository_with_pages(tmp_path):
    docs = make(tmp_path, section=True)
    before = matrix(docs)
    report, code = ms.drop_sources(docs)
    assert code == 2 and "рабочий репозиторий (комплект в каталоге docs/)" in "\n".join(report)
    assert matrix(docs) == before


LINK = "Происхождение — [источники](../../traceability-matrix.md#источники-миграции).\n"


def add_link(docs: Path, link: str = LINK) -> None:
    p = docs / "srs/data-model/ent-001.md"
    w(p, p.read_text(encoding="utf-8") + "\n" + link)


def test_drop_refuses_while_the_kit_links_to_the_section(tmp_path):
    docs = make(tmp_path, docs_repo=True, section=True)
    before = matrix(docs)
    add_link(docs)
    report, code = ms.drop_sources(docs)
    assert code == 2 and "srs/data-model/ent-001.md:" in "\n".join(report) and matrix(docs) == before


@pytest.mark.parametrize("link", [
    LINK.replace("#источники-миграции", "#долги-по-ссылкам"),
    LINK.replace("../../traceability-matrix.md", "../../README.md"),
    "```\n" + LINK + "```\n"])
def test_other_links_do_not_stop_the_drop(tmp_path, link):
    docs = make(tmp_path, docs_repo=True, section=True)
    add_link(docs, link)
    assert ms.drop_sources(docs)[1] == 0


def test_round_trip_restores_the_rows_from_cards(tmp_path):
    work = make(tmp_path / "a", section=True)
    full = with_based(work)
    cut, _rep = ms.cut_sources(full.encode("utf-8"))
    put(work, cut.decode("utf-8"))
    assert ms.write(work)[1] == 0
    rows = [r for s in ms.parse_matrix(matrix(work)) if s.key == "sources" for r in s.rows]
    assert rows == [["2166860001", "SCR-CL-01", "—"]]        # строка с «Основанием» — в истории git


# ---------------------------------------------------------------- гейт переноса

PAGE_CARD = _CARD.replace("---\n\n", "confluence_page_ids: ['2166860001']\n---\n\n", 1)
SOURCES = _MATRIX[_MATRIX.index("## Источники миграции"):_MATRIX.index("## Долги по ссылкам")]
CARD_ID = re.search(r"^id: (\S+)", _CARD, re.M).group(1)


def src_kit(tmp_path: Path, pages=True, section=True) -> Path:
    body = SOURCES.rstrip("\n") + f"\n| 2166860001 | {CARD_ID} | перенесена частично |\n\n" if pages else SOURCES
    src = make_src(tmp_path, matrix=_MATRIX.replace(SOURCES, body if section else ""))
    if pages:
        assert PAGE_CARD != _CARD
        w(src / "docs/srs/function/client/fun-cl-01-f1.md", PAGE_CARD)
    return src


def gate(src: Path, **kw):
    kw.setdefault("no_validator", True)
    return tg.run_gate(src, **kw)


def test_gate_requires_the_section_in_the_working_repository(tmp_path):
    src = src_kit(tmp_path, section=False)
    lines, ready, _d = gate(src)
    hit = [ln for ln in lines if ln.startswith("✗ [TECH-018] нет раздела «Источники миграции»")]
    assert not ready and hit and "--write" in hit[0], "\n".join(lines)
    lines, ready, _d = gate(src, after_step=True)
    assert any(ln.startswith("⚠ [TECH-018] нет раздела «Источники миграции»") for ln in lines), lines


@pytest.mark.parametrize("section", [True, False])
def test_gate_without_pages_is_ready_with_and_without_the_section(tmp_path, section):
    lines, ready, _d = gate(src_kit(tmp_path, pages=False, section=section))
    assert ready, "\n".join(lines)
    assert any("i [TECH-018] раздела «Источники миграции» нет, он не нужен" in ln for ln in lines) is not section


def test_gate_in_the_docs_repository_does_not_require_the_section(tmp_path):
    src = src_kit(tmp_path, section=False)
    docs = (src / "docs").rename(tmp_path / "docs-svc")
    (docs / ".git").mkdir()
    lines, _ready, data = gate(docs)
    assert data["docs_repo"] and any("он не нужен: репозиторий документации" in ln for ln in lines), lines
    assert not any("нет раздела «Источники миграции»" in ln for ln in lines), lines


def test_out_writes_the_matrix_without_the_section(tmp_path):
    src = git_commit(src_kit(tmp_path))
    out = tmp_path / "docs-x"
    w(out / "CODEOWNERS", "* @x\n")
    w(out / "gpb-manifest.json", '{"name": "docs-x"}\n')
    before = (src / "docs" / ms.MATRIX).read_bytes()
    keep = tmp_path / "keep"
    lines, ready, _d = gate(src, out=out, keep=keep)
    text = "\n".join(lines)
    assert ready and "матрица без раздела: раздел «Источники миграции» снят, строк 1, из них с " \
                     "заполненным «Основанием» 1" in text and "перенесена частично" in text, text
    assert "Источники миграции" not in (out / ms.MATRIX).read_text(encoding="utf-8")
    assert (keep / ms.MATRIX).read_bytes() == (out / ms.MATRIX).read_bytes()
    assert (src / "docs" / ms.MATRIX).read_bytes() == before
    assert "confluence_page_ids" in (out / "srs/function/client/fun-cl-01-f1.md").read_text(encoding="utf-8")


def test_link_to_the_section_stops_only_the_transfer(tmp_path):
    src = src_kit(tmp_path)
    readme = src / "docs/README.md"
    w(readme, readme.read_text(encoding="utf-8") + "\n[Источники](traceability-matrix.md#источники-миграции)\n")
    git_commit(src)
    out = tmp_path / "docs-x"
    w(out / "CODEOWNERS", "* @x\n")
    w(out / "gpb-manifest.json", '{"name": "docs-x"}\n')
    lines, ready, _d = gate(src)
    assert ready and any(ln.startswith("⚠ [TECH-018] ссылки на раздел «Источники миграции» ×1: README.md:")
                         for ln in lines), "\n".join(lines)
    lines, ready, _d = gate(src, out=out)
    assert not ready and any(ln.startswith("✗ [TECH-018] ссылки на раздел") for ln in lines), lines
    assert not (out / ms.MATRIX).exists()


def test_selfcheck_inside_the_gate_knows_whose_kit_it_is(tmp_path, monkeypatch):
    got = []
    real = sc.run
    monkeypatch.setattr(sc, "run", lambda *a, **kw: (got.append(kw["role"]), real(*a, **kw))[1])
    gate(src_kit(tmp_path, pages=False))
    assert got and got[0].docs_repo is False, got


# ---------------------------------------------------------------- отчёт дельты

def test_delta_counts_the_removed_section_instead_of_listing():
    other = ["| FUN-CL-01 | Сохранение | — |"]
    based = "| Page ID | Целевые артефакты | Основание |\n| --- | --- | --- |\n| 2166860001 | ENT-001 | — |\n| 2166860002 | — | оглавление |\n"
    base = "# М\n\n## Источники миграции\n\n" + based + "\n## Долги по ссылкам\n"
    rows = ["| 2166860001 | ENT-001 | — |", "| 2166860002 | — | оглавление |"]
    m = {"changed": True, "added": dr._classify_rows([]), "removed": dr._classify_rows(other + rows)}
    dr.fold_removed_sources(m, base, "# М\n\n## Долги по ссылкам\n")
    assert m["removed"]["links"] == other
    assert m["sources_removed"] == {"title": "Источники миграции", "rows": 2, "based": 1}
    # раздел на месте, снята одна строка — она остаётся в перечне
    m = {"changed": True, "added": dr._classify_rows([]), "removed": dr._classify_rows(rows[:1])}
    dr.fold_removed_sources(m, base, base.replace(rows[0] + "\n", ""))
    assert m["removed"]["links"] == rows[:1] and "sources_removed" not in m
