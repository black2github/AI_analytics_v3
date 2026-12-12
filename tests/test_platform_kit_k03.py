"""К-03 (постановка 12.12.2026): утилиты канона не отказывают комплекту, созданному по правилам
платформы AI Factory — каталоги людей bpm/ и tech_docs/, заглушка сборки HelloWorld.java, тип
feature-flag, четвёртая колонка «Реестра ID», префикс EXT-FLAG, выноска в ролевой модели, папка
состава подписываемых полей. И НЕсрабатывание: рабочий скрипт в корне, вложенный bpm/, неизвестный
тип, запись EXT, выноска в карточке другого типа, фантомный FLAG."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import matrix_sync as ms  # noqa: E402
import selfcheck as sc  # noqa: E402
import transfer_gate as tg  # noqa: E402
from tests.test_transfer_gate import _CARD, _MATRIX, _README, platform_catalog  # noqa: E402,F401

FF = """---
id: FLAG-000
type: feature-flag
service: X
---

## Список флагов

| ID | Наименование флага | Слои | Зоны FE | Что закрывает |
| --- | --- | --- | --- | --- |
| [FLAG-001](#flag-001-eco_x_new_button) | `eco_x_new_button` | FE | — | [FUN-CL-01](function/client/fun-cl-01-f1.md) |

## FLAG-001. eco_x_new_button

| # | Поле | Содержание |
| --- | --- | --- |
| 1 | Наименование флага | `eco_x_new_button` |
| 7 | Что закрывает | [FUN-CL-01](function/client/fun-cl-01-f1.md) |

## Внешние флаги (потребитель)

| ID | Наименование флага | Владелец | ID карточки владельца | Что закрывает у потребителя | Карточка владельца |
| --- | --- | --- | --- | --- | --- |
| EXT-FLAG-001 | `eco_y_limits` | svc-y | FLAG-004 | [FUN-CL-01](function/client/fun-cl-01-f1.md) | [FLAG-004](https://gitlab.example/y/srs/feature-flags.md) |
"""

RBAC = """---
id: RBAC-001
title: 'Ролевая модель'
type: rbac
service: X
---

# Ролевая модель и доступ (RBAC)

Как читать таблицы:

> Все коды привилегий сервиса ниже даны с опущенным общим префиксом пространства `x.`.
>
> **Колонка «Функция и привилегия»:** название функции и код привилегии.

## 1. Ролевая модель Клиента

| Функция и привилегия | `ADMIN`<br>(`CL`) |
|---|---|
| [Ф](function/client/fun-cl-01-f1.md)<br>`view` | ✓ |
"""

SF_DIR = "srs/data-model/signed-fields/sf-001-paydoc"
SF_README = ("---\nid: SF-001\ntype: data-model\nservice: X\n---\n\n"
             "# SF-001. Состав подписываемых полей: платёжное поручение\n\n"
             "| Версия | Файл | Изменения с предыдущей версии |\n|---|---|---|\n"
             "| 1 | [sf-001-paydoc-v01.md](sf-001-paydoc-v01.md) | первая версия |\n")
SF_V01 = ("---\npartOf: SF-001\ntype: data-model\nservice: X\n---\n\n"
          "# SF-001. Состав подписываемых полей: платёжное поручение, версия 1\n\n"
          "Карточка СПП — [README.md](README.md).\n")

EXT_COL = " | Ссылка на внешний репозиторий"
REG = [("FUN-CL-01", "Ф", "`srs/function/client/fun-cl-01-f1.md`", "—"),
       ("VIS-001", "В", "`service-vision.md`", "—"),
       ("GLO-001", "Г", "`glossary.md`", "—"),
       ("RBAC-001", "Ролевая модель", "`srs/rbac.md`", "—"),
       ("FLAG-000", "Файл Feature-flag", "[feature-flags.md](srs/feature-flags.md)", "—"),
       ("FLAG-001", "eco_x_new_button",
        "[feature-flags.md](srs/feature-flags.md#flag-001-eco_x_new_button)", "—"),
       ("EXT-FLAG-001", "eco_y_limits",
        "[feature-flags.md](srs/feature-flags.md#внешние-флаги-потребитель)",
        "[FLAG-004](https://gitlab.example/y/srs/feature-flags.md)"),
       ("SF-001", "Состав подписываемых полей: платёжное поручение", f"`{SF_DIR}/README.md`", "—")]
_OLD_REG = _MATRIX[_MATRIX.index("| ID | Название | Файл |"):_MATRIX.index("\n\n## Покрытие: функции")]


def _w(p: Path, text) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    (p.write_bytes(text) if isinstance(text, bytes) else p.write_text(text, encoding="utf-8"))


def registry(rows=REG, ext=True) -> str:
    head = "| ID | Название | Файл" + (EXT_COL if ext else "") + " |\n"
    sep = "| --- | --- | ---" + (" | ---" if ext else "") + " |\n"
    rows = sorted(rows, key=lambda r: ms.id_sort_key(r[0]))  # порядок --write
    return head + sep + "\n".join("| " + " | ".join(r if ext else r[:3]) + " |" for r in rows)


def build(root: Path, ext=True, rows=REG, platform=True) -> Path:
    """Комплект платформы в корне репозитория документации (под git)."""
    _w(root / "README.md", _README)
    _w(root / "service-vision.md", "---\nid: VIS-001\ntype: vision\n---\n# В\n")
    _w(root / "glossary.md", "---\nid: GLO-001\ntype: glossary\n---\n# Г\n")
    _w(root / "srs/function/client/fun-cl-01-f1.md", _CARD)
    _w(root / "CODEOWNERS", "* @owner\n")
    _w(root / "traceability-matrix.md",
       _MATRIX.replace(_OLD_REG, registry(rows, ext)) if platform else _MATRIX)
    if platform:
        _w(root / "srs/feature-flags.md", FF)
        _w(root / "srs/rbac.md", RBAC)
        _w(root / SF_DIR / "README.md", SF_README)
        _w(root / SF_DIR / "sf-001-paydoc-v01.md", SF_V01)
        _w(root / "bpm/README.md", "# Схемы\n\n> выноска людей\n")
        _w(root / "bpm/scheme.vsdx", b"PK\x03\x04vsdx")
        _w(root / "tech_docs/guide.md", "# Руководство\n\n> выноска людей, без шапки\n")
        _w(root / "HelloWorld.java", "public class HelloWorld {}\n")
    return root


def commit(root: Path) -> Path:
    for args in (("init", "-q"), ("config", "user.email", "t@local"), ("config", "user.name", "t"),
                 ("config", "core.autocrlf", "false"), ("add", "-A"), ("commit", "-q", "-m", "k")):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)
    return root


def selfcheck(root: Path):
    rep, ok = sc.run(root, None)
    return rep, ok


def gate(root: Path):
    lines, ready, _ = tg.run_gate(commit(root), docs_name=".", no_validator=True)
    return lines, ready


def _x(lines):
    return [l for l in lines if l.lstrip("# ").startswith("✗")]


# --- положительные: комплект платформы без отказов по шести пунктам ------------------------

def test_platform_kit_selfcheck_clean(tmp_path):
    rep, ok = selfcheck(build(tmp_path / "kit"))
    assert ok, "\n".join(_x(rep))
    assert any("i каталоги людей — вне сверки" in l and "bpm/ (файлов 2)" in l
               and "tech_docs/ (файлов 1)" in l for l in rep)
    assert any(l.endswith("i заглушка сборки платформы: HelloWorld.java") for l in rep)
    assert not any("tech_docs" in l and "frontmatter" in l for l in rep)  # не читается


def test_platform_kit_matrix_sync_clean(tmp_path):
    root = build(tmp_path / "kit")
    rep, warn = ms.check(root)
    assert not warn, "\n".join(rep)


def test_platform_kit_gate_ready(tmp_path):
    lines, ready = gate(build(tmp_path / "kit"))
    assert ready, "\n".join(l for l in lines if l.startswith("✗"))
    assert not any("TECH-029" in l and "feature-flag" in l and l.startswith("✗") for l in lines)


def test_feature_flag_in_platform_types():
    from app.scripts.CI.kitcheck.checks.ids_domain import PLATFORM_TYPES
    assert "feature-flag" in PLATFORM_TYPES and "platform-function" in PLATFORM_TYPES


def test_ext_flag_prefix_before_ext():
    assert ms.id_prefix("EXT-FLAG-001") == "EXT-FLAG"
    assert ms.id_prefix("EXT-FLAG-PAY-001") == "EXT-FLAG"
    assert ms.id_prefix("EXT-001") == "EXT"  # НЕсрабатывание: запись EXT остаётся EXT
    assert "EXT" in ms.COL_PREFIXES["data"]


def test_registry_ext_column_write_keeps_column_and_values(tmp_path):
    # новая карточка без строки реестра: --write добавляет строку с «—» в четвёртой колонке
    root = build(tmp_path / "kit", rows=[r for r in REG if r[0] != "FLAG-001"])
    rep, code = ms.write(root)
    assert code == 0, rep
    t = (root / "traceability-matrix.md").read_text(encoding="utf-8")
    # с 12.12.2026 выводимые таблицы пишутся выровненными — сравнение по ячейкам
    from tests.test_matrix_sync import has_row, squash
    assert has_row("| ID | Название | Файл | Ссылка на внешний репозиторий |", t)
    assert "[FLAG-004](https://gitlab.example/y/srs/feature-flags.md)|" in squash(t)
    flag1 = next(l for l in t.splitlines() if l.startswith("| FLAG-001 "))
    assert ms.table_cells(flag1)[-1] == "—" and "eco_x_new_button" in flag1
    assert has_row("| FLAG-000 | Файл Feature-flag |", t)
    rep, warn = ms.check(root)
    assert not warn, rep
    before = (root / "traceability-matrix.md").read_bytes()
    ms.write(root)
    assert (root / "traceability-matrix.md").read_bytes() == before  # идемпотентно


def test_registry_three_columns_unchanged(tmp_path):
    # шаблон канона (три колонки) — прежний результат байт в байт
    root = build(tmp_path / "kit", ext=False)
    before = (root / "traceability-matrix.md").read_bytes()
    rep, code = ms.write(root)
    assert code == 0, rep
    assert (root / "traceability-matrix.md").read_bytes() == before


def test_flag_file_name_derived():
    # FLAG-000 — файл без title и H1: название строки реестра «Файл Feature-flag»
    assert ms.FLAG_FILE_NAME == "Файл Feature-flag"


def test_signed_fields_readme_is_card(tmp_path):
    from app.scripts.CI.kitcheck.md import is_signed_fields_card
    root = build(tmp_path / "kit")
    assert is_signed_fields_card(root / SF_DIR / "README.md")
    assert not is_signed_fields_card(root / "srs/data-model/signed-fields/README.md")
    assert not ms._is_registry_file(root / SF_DIR / "README.md")
    kit = ms.Kit(root, root / "traceability-matrix.md")
    assert "SF-001" not in kit.registry_ids
    assert kit.derived_registry()["SF-001"][1] == "Состав подписываемых полей: платёжное поручение"


def test_removed_flag_manual_row_accepted(tmp_path):
    # п. 9: ручная строка снятого флага «снят <дата>: флаг удалён, не переиспользовать», файл «—»
    rows = REG + [("FLAG-002", "снят 2026-12-01: флаг удалён, не переиспользовать", "—", "—")]
    root = build(tmp_path / "kit", rows=rows)
    rep, warn = ms.check(root)
    assert not warn, rep
    before = (root / "traceability-matrix.md").read_bytes()
    ms.write(root)
    assert (root / "traceability-matrix.md").read_bytes() == before


# --- НЕсрабатывание -------------------------------------------------------------------------

def test_work_script_in_root_still_junk(tmp_path):
    root = build(tmp_path / "kit")
    _w(root / "build.js", "console.log(1)\n")
    rep, ok = selfcheck(root)
    assert not ok and any("посторонние файлы ×1 (build.js)" in l for l in rep)


def test_nested_bpm_is_checked(tmp_path):
    root = build(tmp_path / "kit")
    _w(root / "srs/bpm/x.md", "---\nid: FUN-CL-09\ntype: function\nservice: X\n---\n\n# Х\n\n"
                              "> выноска в карточке\n")
    rep, ok = selfcheck(root)
    assert any("srs\\bpm\\x.md" in l or "srs/bpm/x.md" in l for l in rep)
    assert not ok and any("blockquote «>»" in l for l in rep)


def test_unknown_type_still_undescribed(tmp_path):
    root = build(tmp_path / "kit")
    _w(root / "srs/widget.md", "---\nid: WGT-001\ntype: widget\nservice: X\n---\n\n# В\n")
    lines, ready = gate(root)
    assert any(l.startswith("✗ [TECH-029]") and "widget" in l for l in lines)


def test_blockquote_in_other_type_rejected(tmp_path):
    root = build(tmp_path / "kit")
    p = root / "srs/function/client/fun-cl-01-f1.md"
    p.write_text(_CARD.replace("# Ф\n", "# Ф\n\n> выноска\n"), encoding="utf-8")
    rep, ok = selfcheck(root)
    assert not ok and any("blockquote «>»" in l for l in rep)


def test_phantom_flag_rejected(tmp_path):
    rows = REG + [("FLAG-009", "eco_x_ghost",
                   "[feature-flags.md](srs/feature-flags.md#flag-009-eco_x_ghost)", "—")]
    root = build(tmp_path / "kit", rows=rows)
    rep, warn = ms.check(root)
    assert warn and any("строка без документа" in l and "FLAG-009" in l for l in rep)
    lines, ready = gate(root)
    assert not ready and any(l.startswith("✗ [TECH-025]") and "FLAG-009" in l for l in lines)


def test_tech_docs_and_bpm_not_read_by_link_debts_titles(tmp_path):
    from app.scripts.CI.kitcheck.md import in_human_dir
    root = build(tmp_path / "kit")
    assert in_human_dir(root / "bpm/README.md", root)
    assert in_human_dir(root / "tech_docs/guide.md", root)
    assert not in_human_dir(root / "srs/bpm/x.md", root)
    assert not in_human_dir(root / "HelloWorld.java", root)
