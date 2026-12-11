#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка карточек функций на соответствие формату create-function (anti-dump).

Только чтение каталогов docs; отчёт пишется в файл ``--out``.
Код выхода 2 — при наличии хотя бы одной находки P0.

Пример::

    python _meta/tools/validate_functions.py --docs <корень комплекта> --out reports/validate-functions.md
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

SCRIPT_REF = "_meta/tools/validate_functions.py"

FRONT_TYPE_RE = re.compile(r"^type:\s*function\s*$", re.M)
ID_RE = re.compile(r"^id:\s*(\S+)", re.M)
# Шаблон function.md нумерует разделы («## 1. Назначение»), номер необязателен —
# та же форма, что у самопроверки (kitcheck/checks/card_steps.py, _BEHAVIOR_HEAD).
_SEC_NUM = r"(?:\d+\.\s*)?"
HAS_PURPOSE_RE = re.compile(r"^##\s+" + _SEC_NUM + r"Назначение\b", re.M)
HAS_AVAIL_RE = re.compile(r"^##\s+" + _SEC_NUM + r"Доступность\b", re.M)
HAS_CALL_RE = re.compile(r"^##\s+" + _SEC_NUM + r"Вызов функции\b", re.M)
HAS_BEHAVIOR_RE = re.compile(r"^##\s+" + _SEC_NUM + r"Поведение\b", re.M)
# Каталог карточек функций по норме — function/ (docs-readme.md); прежнее имя functions/
# тоже читается. Отбор по имени каталога в пути, а не по подстроке.
FUN_DIR_NAMES = frozenset({"function", "functions"})
NO_CARDS_LINE = (
    "карточек функций не найдено: каталогов function/ с карточками type: function "
    "под --docs нет, проверка ничего не проверила"
)
CONFLUENCE_LAYOUT_RE = re.compile(
    r"^#\s*(Описание|Общие требования|Доступность функции)\b",
    re.M,
)
BROKEN_TABLE_RE = re.compile(
    r"(?m)^(?:№|Название параметра|Тип|Обязательность)\s*$"
)
# Сырой путь Confluence / вложенные скобки в href markdown-ссылки
CONFLUENCE_HREF_RE = re.compile(
    r"\]\("
    r"(?:[^)]*(?:\.\./)+\[|"
    r"[^)]*/download/attachments/|"
    r"[^)]*\[[A-ZА-Я0-9_][^\]]*\])"
    r"[^)]*\)"
)
EMPTY_AVAIL_RE = re.compile(
    r"(?ms)^##\s+" + _SEC_NUM + r"Доступность\s*\n\s*[—\-]\s*$"
)


def in_fun_dir(f: Path, root: Path) -> bool:
    """Среди каталогов пути файла (от корня --docs, включая сам корень) есть function/ или functions/."""
    try:
        dirs = list(f.relative_to(root).parent.parts)
    except ValueError:
        dirs = list(f.parent.parts)
    dirs.append(root.name)
    return any(d.lower() in FUN_DIR_NAMES for d in dirs)


def collect_fun_files(docs_roots: list[Path]) -> list[tuple[Path, Path]]:
    out: list[tuple[Path, Path]] = []
    seen: set[Path] = set()
    for root in docs_roots:
        if not root.exists():
            continue
        for f in root.rglob("*.md"):
            if not in_fun_dir(f, root):
                continue
            if f.name.lower() == "readme.md":
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
            if not FRONT_TYPE_RE.search(text[:900]):
                continue
            id_m = ID_RE.search(text[:900])
            sid = id_m.group(1) if id_m else ""
            if sid.endswith("-000"):
                continue
            rp = f.resolve()
            if rp in seen:
                continue
            seen.add(rp)
            out.append((f, root))
    return out


def analyze_file(path: Path, docs_root: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        rel = str(path.relative_to(docs_root)).replace("\\", "/")
    except ValueError:
        rel = path.name

    issues: list[dict] = []

    if not HAS_PURPOSE_RE.search(text):
        issues.append(
            {
                "file": rel,
                "code": "no_purpose",
                "severity": "P0",
                "detail": "нет раздела «## Назначение»",
            }
        )

    if CONFLUENCE_LAYOUT_RE.search(text) and not HAS_PURPOSE_RE.search(text):
        issues.append(
            {
                "file": rel,
                "code": "confluence_layout",
                "severity": "P0",
                "detail": "Confluence-layout без skill-разделов",
            }
        )

    if re.search(r"(?m)^#\s+Описание\s*$", text):
        issues.append(
            {
                "file": rel,
                "code": "confluence_layout",
                "severity": "P0",
                "detail": "раздел «# Описание» (dump Confluence)",
            }
        )

    hrefs = CONFLUENCE_HREF_RE.findall(text)
    if hrefs:
        issues.append(
            {
                "file": rel,
                "code": "confluence_href",
                "severity": "P0",
                "detail": (
                    f"сырой Confluence path в ссылке ({len(hrefs)} шт.), "
                    f"пример: {hrefs[0][:100]}"
                ),
            }
        )

    if BROKEN_TABLE_RE.search(text) and "| - |" not in text[
        text.find("Входные") if "Входные" in text else 0 :
    ]:
        if re.search(
            r"(?ms)##\s+Правила вызова.*?(?:^№\s*$|^Название параметра\s*$)",
            text,
        ):
            issues.append(
                {
                    "file": rel,
                    "code": "broken_param_table",
                    "severity": "P0",
                    "detail": "параметры не в markdown-таблице (сломанная сетка)",
                }
            )
        elif BROKEN_TABLE_RE.search(text):
            issues.append(
                {
                    "file": rel,
                    "code": "broken_param_table",
                    "severity": "P0",
                    "detail": "признаки сломанной таблицы параметров (заголовки вне pipe)",
                }
            )

    if EMPTY_AVAIL_RE.search(text):
        issues.append(
            {
                "file": rel,
                "code": "empty_availability",
                "severity": "P1",
                "detail": "«Доступность» пустая (—)",
            }
        )

    if not HAS_AVAIL_RE.search(text):
        issues.append(
            {
                "file": rel,
                "code": "no_availability",
                "severity": "P1",
                "detail": "нет раздела «## Доступность»",
            }
        )
    if not HAS_CALL_RE.search(text):
        issues.append(
            {
                "file": rel,
                "code": "no_call_section",
                "severity": "P1",
                "detail": "нет раздела «## Вызов функции»",
            }
        )
    if not HAS_BEHAVIOR_RE.search(text):
        issues.append(
            {
                "file": rel,
                "code": "no_behavior",
                "severity": "P1",
                "detail": "нет раздела «## Поведение»",
            }
        )

    return issues


def write_report(
    out: Path, docs_roots: list[Path], issues: list[dict], file_count: int
) -> None:
    by_sev: dict[str, list[dict]] = defaultdict(list)
    for i in issues:
        by_sev[i["severity"]].append(i)
    p0 = len(by_sev["P0"])
    p1 = len(by_sev["P1"])
    roots_str = ", ".join(str(p) for p in docs_roots)
    if file_count == 0:
        verdict = "нет карточек"
    else:
        verdict = "PASS" if p0 == 0 else "FAIL"
    lines = [
        "---",
        "title: Function skill-shape validation",
        f"date: {date.today().isoformat()}",
        "---",
        "",
        "# Валидация функций (create-function)",
        "",
        f"Скрипт: `{SCRIPT_REF}`. Дата: {date.today().isoformat()}.",
        "",
        "## Сводка",
        "",
        "| Метрика | Значение |",
        "| - | - |",
        f"| docs roots | {roots_str} |",
        f"| Карточек FUN (leaf) | {file_count} |",
        f"| P0 | {p0} |",
        f"| P1 | {p1} |",
        f"| Вердикт | {verdict} |",
        "",
        "## Находки",
        "",
        "| Severity | Code | Файл | Деталь |",
        "| - | - | - | - |",
    ]
    if not issues:
        lines.append("| — | — | — | нет |")
    else:
        for sev in ("P0", "P1"):
            for i in by_sev[sev]:
                detail = i["detail"].replace("|", "\\|")
                lines.append(
                    f"| {i['severity']} | `{i['code']}` | `{i['file']}` | {detail} |"
                )
    lines.append("")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--docs",
        type=Path,
        nargs="+",
        required=True,
        help="Корень(и) docs/ комплекта",
    )
    ap.add_argument("--out", type=Path, required=True, help="Путь к markdown-отчёту")
    args = ap.parse_args()
    docs_roots = [p.resolve() for p in args.docs]
    for root in docs_roots:
        if not root.is_dir():
            print(f"не каталог: {root}", file=sys.stderr)
            return 1
    files = collect_fun_files(docs_roots)
    all_issues: list[dict] = []
    for f, root in files:
        all_issues.extend(analyze_file(f, root))
    out = args.out
    write_report(out, docs_roots, all_issues, len(files))
    p0 = sum(1 for i in all_issues if i["severity"] == "P0")
    if not files:
        # сервис без функций законен — код 0, но молчаливого «PASS» нет
        print(NO_CARDS_LINE)
    print(
        f"wrote {out}: files={len(files)} P0={p0} "
        f"P1={sum(1 for i in all_issues if i['severity'] == 'P1')}"
    )
    return 2 if p0 else 0


if __name__ == "__main__":
    sys.exit(main())
