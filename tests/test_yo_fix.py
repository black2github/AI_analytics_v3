"""yo_fix.py (К-02, решения владельца 12.12.2026): исправление буквы «ё» ядром платформы. Набор
файлов — как у гейта с --yo; без --fix ничего не пишет; --fix правит вне кавычек, --fix --quoted —
и внутри, кроме помеченных yo-exact; позиция — проверкой ядром; якоря заголовков и ссылки на них
согласованы; байты (CRLF, BOM) сохраняются; tasks/, sources/, блоки кода не трогаются."""
import re
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import platform_yo as pyo  # noqa: E402
import transfer_gate as tg  # noqa: E402
import yo_fix as yf  # noqa: E402
from tests.test_transfer_gate import _CARD, _w, make_src, platform_catalog  # noqa: E402,F401

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None or not (pyo.PLATFORM_DIR / "scripts/russian_yo.py").is_file(),
    reason="нужны git и копия скрипта платформы с ядром «ё»")

CARD = "srs/function/client/fun-cl-01-f1.md"
BODY = ("Счет клиента и кнопка «Открыть счет».\n\n"
        "```\nсчет в коде\n```\n\nКод `счет` и [отчет](../../../traceability-matrix.md).\n")
MARK = '<!-- yo-exact: {"text":"Счет банка","reason":"название страницы источника"} -->'


def _kit(tmp_path, body=BODY, card=_CARD):
    src = make_src(tmp_path)
    _w(src / "docs" / CARD, card.replace("см.", body + "\nсм."))
    return src, src / "docs"


def _run(docs, *args, capsys=None):
    rc = yf.main(["--docs", str(docs), *args])
    return rc


def _files(docs):
    return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in docs.rglob("*") if p.is_file()}


def test_report_writes_nothing_and_count_equals_gate(tmp_path, capsys):
    src, docs = _kit(tmp_path)
    before = _files(docs)
    rc = _run(docs)
    out = capsys.readouterr().out
    assert rc == 1 and _files(docs) == before
    m = re.search(r"Находок ядра (\d+): пропусков «ё» \d+ — вне кавычек (\d+), внутри кавычек (\d+)", out)
    lines, _, _ = tg.run_gate(src, yo=True)
    g = next(l for l in lines if l.startswith("i [ВАЛИДАТОР] буква «ё»: находок ядра"))
    gm = re.search(r"находок ядра (\d+) — пропусков \d+ \(вне кавычек (\d+), внутри кавычек (\d+)", g)
    assert m.groups() == gm.groups() == ("3", "2", "1")


def test_fix_outside_then_quoted(tmp_path, capsys):
    _src, docs = _kit(tmp_path)
    p = docs / CARD
    assert _run(docs, "--fix") == 0  # вне кавычек не осталось
    t = p.read_text(encoding="utf-8")
    assert "Счёт клиента" in t and "[отчёт](" in t
    assert "«Открыть счет»" in t  # внутри кавычек — до --quoted
    assert "```\nсчет в коде\n```" in t and "`счет`" in t  # код не трогается
    out = capsys.readouterr().out
    assert "«Открыть счет» — счет → счёт" in out  # перечень с фрагментом в кавычках
    assert _run(docs, "--fix", "--quoted") == 0
    t = p.read_text(encoding="utf-8")
    assert "«Открыть счёт»" in t and "`счет`" in t
    assert _run(docs) == 0  # повторный счёт — находок нет


def test_yo_exact_kept_by_quoted_fix(tmp_path):
    _src, docs = _kit(tmp_path, body=f"Страница «Счет банка» {MARK} и «Новый счет».\n")
    assert _run(docs, "--fix", "--quoted") == 0
    t = (docs / CARD).read_text(encoding="utf-8")
    assert "«Счет банка»" in t and MARK in t and "«Новый счёт»" in t


def test_bytes_crlf_bom_and_untouched_files(tmp_path):
    _src, docs = _kit(tmp_path)
    p = docs / CARD
    p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes().replace(b"\n", b"\r\n"))
    other = docs / "glossary.md"
    st = other.stat().st_mtime_ns
    assert _run(docs, "--fix") == 0
    raw = p.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")
    assert "Счёт клиента".encode("utf-8") in raw
    assert other.stat().st_mtime_ns == st  # файл без находок не перезаписан


def test_anchor_links_fixed_in_other_files(tmp_path):
    _src, docs = _kit(tmp_path, body="## Счет клиента\n\nТекст.\n")
    _w(docs / "srs/function/client/fun-cl-02-f2.md",
       "---\nid: FUN-CL-02\ntitle: 'Ф2'\ntype: function\nservice: X\n---\n\n# Ф2\n\n"
       "См. [раздел](fun-cl-01-f1.md#счет-клиента) и [он же](fun-cl-01-f1.md#%D1%81%D1%87%D0%B5%D1%82-%D0%BA%D0%BB%D0%B8%D0%B5%D0%BD%D1%82%D0%B0).\n")
    _w(docs / "srs/README2.md", "# Н\n\n[в карточке](function/client/fun-cl-01-f1.md#счет-клиента)\n")
    rc = _run(docs, "--fix")
    assert rc == 0
    f2 = (docs / "srs/function/client/fun-cl-02-f2.md").read_text(encoding="utf-8")
    assert "(fun-cl-01-f1.md#счёт-клиента)" in f2
    assert "#%D1%81%D1%87%D1%91%D1%82-%D0%BA%D0%BB%D0%B8%D0%B5%D0%BD%D1%82%D0%B0)" in f2
    assert "(function/client/fun-cl-01-f1.md#счёт-клиента)" in (docs / "srs/README2.md").read_text(
        encoding="utf-8")
    assert "## Счёт клиента" in (docs / CARD).read_text(encoding="utf-8")


def test_root_tasks_and_sources_untouched(tmp_path):
    _src, docs = _kit(tmp_path)
    task = docs / "tasks/task-001.md"
    _w(task, "---\nid: TASK-001\ntype: task\n---\n\nСчет открыт.\n")
    srcs = docs / "sources/x.md"
    _w(srcs, "Счет\n")
    nested = docs / "srs/tasks/n.md"
    _w(nested, "---\nid: N-1\ntype: note\n---\n\nСчет.\n")
    keep = {p: p.read_bytes() for p in (task, srcs)}
    assert _run(docs, "--fix") == 0
    assert {p: p.read_bytes() for p in keep} == keep
    assert "Счёт." in nested.read_text(encoding="utf-8")  # вложенный tasks — обычный каталог


def test_openapi_only_human_fields(tmp_path):
    _src, docs = _kit(tmp_path, body="Текст.\n")
    api = docs / "srs/x-openapi.yaml"
    _w(api, "openapi: 3.0.1\ninfo:\n  title: Счет\n  description: Отчет клиента\n"
            "paths: {}\ncomponents:\n  schemas:\n    A:\n      type: string\n"
            "      enum: [счет]\n      example: отчет\n")
    yf.main(["--docs", str(docs), "--fix"])
    t = api.read_text(encoding="utf-8")
    assert "title: Счёт" in t and "description: Отчёт клиента" in t
    assert "enum: [счет]" in t and "example: отчет" in t


def test_unknown_position_not_fixed_and_rc1(tmp_path, monkeypatch, capsys):
    _src, docs = _kit(tmp_path, body="Счет клиента.\n")
    monkeypatch.setattr(pyo, "fix_candidates", lambda *a, **k: [])
    before = (docs / CARD).read_bytes()
    assert _run(docs, "--fix") == 1
    assert (docs / CARD).read_bytes() == before
    out = capsys.readouterr().out
    assert "Не правится утилитой" in out and "E_RUSSIAN_YO_MISSING" in out


def test_report_file_written(tmp_path):
    _src, docs = _kit(tmp_path)
    rep = tmp_path / "out" / "yo.md"
    yf.main(["--docs", str(docs), "--report", str(rep)])
    t = rep.read_text(encoding="utf-8")
    assert t.startswith("# Буква «ё»") and "### Внутри кавычек" in t and "«Открыть счет»" in t


def _places(tmp_path, title, sub):
    _src, docs = _kit(tmp_path / sub, body="Текст.\n", card=_CARD.replace("title: 'Ф'", title))
    found, _ = yf.collect(docs, None)
    return sorted((f.place, f.field, f.word) for f in found if f.path == CARD), docs


def test_frontmatter_quotes_delimiters_vs_citation(tmp_path):
    # шапка .md (поправка «Change режим» 12.12): внешняя пара скаляра — разделители YAML,
    # прямые " внутри значения — цитата; экранированные — позиция не определена
    T = "title"
    assert _places(tmp_path, 'title: "Счет клиента"', "a")[0] == [(pyo.OUTSIDE, T, "счет")]
    assert _places(tmp_path, "title: '[КК] ПФ \"Отчет по карте\"'", "b")[0] == [(pyo.INSIDE, T, "отчет")]
    assert _places(tmp_path, 'title: "ПФ \\"Отчет\\""', "c")[0] == [(pyo.UNKNOWN, T, "отчет")]
    assert _places(tmp_path, "title: '«Счет» клиента'", "d")[0] == [(pyo.INSIDE, T, "счет")]
    assert _places(tmp_path, "title: Ф\ndescription: 'ПФ \"Счет\" и отчет'", "e")[0] == [
        (pyo.OUTSIDE, "", "отчет"), (pyo.INSIDE, "", "счет")]


def test_yaml_file_inner_quotes_are_citation():
    assert pyo._yaml_spans('  description: Номер "Счет" и отчет')[0] == [(21, 26)]
    assert pyo._yaml_spans("  description: 'Номер \"Счет\"'")[0] == [(22, 27)]
    assert pyo._yaml_spans('  title: "А"')[0] == []
    assert pyo._line_spans('"description": "А \\"Счет\\""', "json")[1] is True


def test_title_lines_by_parsing_not_by_regex():
    # значение title верхнего уровня, в том числе многострочное; вложенный title — не он
    lines = ["---", "id: X", "title: >-", "  Счет", "  клиента", "meta:", "  title: Отчет", "---"]
    assert pyo.title_lines(lines, 8) == {3, 4, 5}
    assert pyo.title_lines(["---", "title: [", "---"], 3) == set()  # не разобрана — пусто


def test_title_never_fixed_h1_and_rest_fixed(tmp_path, capsys):
    card = _CARD.replace("title: 'Ф'", "title: 'Счет клиента'\ndescription: 'Отчет'\n"
                         "extra:\n  title: Отчет").replace("# Ф\n", "# Счет клиента\n")
    src, docs = _kit(tmp_path, body="Текст.\n", card=card)
    p = docs / CARD
    line = [l for l in p.read_bytes().split(b"\n") if l.startswith(b"title:")][0]
    assert _run(docs, "--fix") == 0  # title на код возврата не влияет
    assert _run(docs, "--fix", "--quoted") == 0
    t = p.read_text(encoding="utf-8")
    assert [l for l in p.read_bytes().split(b"\n") if l.startswith(b"title:")][0] == line
    assert "# Счёт клиента" in t and "description: 'Отчёт'" in t
    # вложенные поля шапки ядро платформы не читает (scalar_nodes: только верхний уровень) —
    # не находка, не правится
    assert "  title: Отчет" in t
    out = capsys.readouterr().out
    assert "в названии карточки (title) — 1 в 1 файлах: не правится" in out
    assert "### В названии карточки (title) — не правится: дословное наименование" in out


def test_gate_title_only_is_pass_with_count(tmp_path):
    src, _docs = _kit(tmp_path, body="Текст.\n", card=_CARD.replace("title: 'Ф'", "title: 'Счет'"))
    lines, ready, _ = tg.run_gate(src, yo=True)
    assert ready, "\n".join(lines)
    assert any(l == "✓ [ВАЛИДАТОР] буква «ё»: находок нет" for l in lines)
    assert any(l.startswith("i [ВАЛИДАТОР] буква «ё»: находок ядра 1")
               and "в названии карточки (title) 1 в 1 файлах — не правится" in l for l in lines)


def test_gate_title_not_in_blocker_line(tmp_path):
    src, _docs = _kit(tmp_path, body="Счет клиента.\n",
                      card=_CARD.replace("title: 'Ф'", "title: 'Счет'"))
    lines, ready, _ = tg.run_gate(src, yo=True)
    x = [l for l in lines if l.startswith("✗ [ВАЛИДАТОР] буква «ё»")]
    assert len(x) == 1 and "пропусков 1 (вне кавычек 1," in x[0]


def test_source_compare_yo_insensitive():
    # сверка с выгрузкой (пишет «е») не различает «ё»: исправленный комплект остаётся дословным;
    # другое слово по-прежнему различается
    from app.scripts.CI.kitcheck.html import _norm_cell
    assert _norm_cell("Отчёт по счёту") == _norm_cell("Отчет по счету")
    assert _norm_cell("Отчёт по счёту") != _norm_cell("Отчет по карте")


def test_step_literals_yo_insensitive():
    from app.scripts.CI.kitcheck.checks.card_steps import _step_literals_kept
    assert _step_literals_kept(["Вызов «Экспорт отчета по счету»"], ["Вызов «Экспорт отчёта по счёту»"])
    assert not _step_literals_kept(["Вызов «Экспорт отчета по счету»"], ["Вызов «Экспорт отчёта по карте»"])
