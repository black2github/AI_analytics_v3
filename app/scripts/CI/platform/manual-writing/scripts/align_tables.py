"""Выравнивает пробелами таблицы markdown, в том числе в блоках кода и цитатах.

Запуск: python align_tables.py <файл.md> [--check]

Скрипт дополняет каждую ячейку пробелами до ширины самой широкой ячейки колонки и
заполняет строку-разделитель дефисами на ту же ширину. Таблицы, в которых границы
колонок уже стоят на одних местах, скрипт не трогает. С ключом --check файл не
меняется: код выхода 1 — есть невыровненные таблицы, 0 — все таблицы выровнены.
"""
import argparse
import re
import sys

ROW = re.compile(r"^(\s*(?:>\s?)*)(\|.*)$")
SEPARATOR_CELL = re.compile(r"^:?-+:?$")
PIPE = "\x00"


def split_row(row):
    row = row.strip().replace("\\|", PIPE)
    cells = row.strip("|").split("|")
    return [c.strip().replace(PIPE, "\\|") for c in cells]


def separator(cell, width):
    left, right = cell.startswith(":"), cell.endswith(":")
    return (":" if left else "") + "-" * (width - left - right) + (":" if right else "")


def pipe_positions(line):
    row = ROW.match(line).group(2).rstrip().replace("\\|", PIPE + PIPE)
    return [i for i, ch in enumerate(row) if ch == "|"]


def is_aligned(block):
    """Таблица выровнена, если границы колонок стоят на одних местах во всех строках."""
    first = pipe_positions(block[0])
    return all(pipe_positions(line) == first for line in block[1:])


def align(block):
    prefix = ROW.match(block[0]).group(1)
    rows = [split_row(ROW.match(line).group(2)) for line in block]
    columns = max(len(r) for r in rows)
    rows = [r + [""] * (columns - len(r)) for r in rows]
    is_sep = [n == 1 and all(SEPARATOR_CELL.match(c) for c in r if c) for n, r in enumerate(rows)]
    widths = [
        max([3] + [len(r[i]) for r, s in zip(rows, is_sep) if not s])
        for i in range(columns)
    ]
    out = []
    for r, s in zip(rows, is_sep):
        cells = [separator(c or "-", w) if s else c.ljust(w) for c, w in zip(r, widths)]
        out.append(prefix + "| " + " | ".join(cells) + " |")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("path")
    parser.add_argument("--check", action="store_true", help="только проверить")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    with open(args.path, encoding="utf-8", newline="") as f:
        source = f.read()
    newline = "\r\n" if "\r\n" in source else "\n"
    lines = source.split(newline)

    result, block = [], []
    for line in lines + [None]:
        if line is not None and ROW.match(line):
            block.append(line)
            continue
        if block:
            result.extend(block if len(block) < 2 or is_aligned(block) else align(block))
            block = []
        if line is not None:
            result.append(line)

    changed = result != lines
    if args.check:
        print("Есть невыровненные таблицы" if changed else "Все таблицы выровнены")
        sys.exit(1 if changed else 0)
    if changed:
        with open(args.path, "w", encoding="utf-8", newline="") as f:
            f.write(newline.join(result))
    print("Таблицы выровнены" if changed else "Изменений нет")


if __name__ == "__main__":
    main()
