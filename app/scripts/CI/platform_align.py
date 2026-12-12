# app/scripts/CI/platform_align.py
#
# Разовое выравнивание таблиц комплекта скриптом платформы (12.12.2026). Владелец решил выравнивать
# таблицы комплекта отдельным коммитом при подключении к платформе: правка содержания с
# выравниванием не смешивается. Утилита даёт этот коммит и проверку перед ним.
#
# АЛГОРИТМ — скрипт платформы skills/manual-writing/scripts/align_tables.py из копии
# platform/manual-writing/ (обновляет platform_sync.py, профиль manual-writing; правок в копии
# нет). Скрипт импортируется модулем: берутся его ROW, is_aligned и align, цикл по строкам файла
# повторяет main() скрипта (тест сверяет результат с запуском `python align_tables.py <файл>` на
# образцах). Поведение скрипта сохраняется: таблицы в цитатах и с отступом выравниваются с тем же
# префиксом; строка из одной строки-таблицы не трогается; короткие строки дополняются пустыми
# ячейками; «:» разделителя сохраняется.
#
# БЛОКИ КОДА (решение 12.12.2026): в отличие от скрипта платформы, строки внутри
# огороженного блока кода выравниваются, только если язык блока — markdown или md (регистр не
# важен): это образцы документа. Блок с другим языком и блок без языка не трогаются — в комплекте
# там диаграммы (дорожки PlantUML «|Пользователь|») и сообщения обмена; невыровненный образец
# безвреден, изменённая диаграмма — нет. Незакрытый блок до конца файла не трогается. Границы
# блоков — kitcheck.fence (``` и ~~~, закрытие того же вида не короче открытия); внутри блока
# markdown вложенные блоки размечаются тем же правилом: plantuml в образце markdown не трогается.
# Сколько таблиц в блоках кода осталось невыровненными — строкой «i» отчёта, с местами. Проверка
# скрипта платформы --check на файле с такой таблицей сообщит «не выровнено» — это ожидаемо.
#
# ОБХОД. Файлы *.md под --docs. Вне обхода — каталоги sources/ (выгрузка источника), bpm/ и
# tech_docs/ (каталоги людей), tasks/ (постановки) на любой глубине, и каталоги с точкой в начале
# имени (.git, .claude…). Каталог с таким именем глубже корня тоже пропускается: не выровнять
# таблицу безопаснее, чем переписать чужой файл.
#
# СТОРОЖ СОХРАННОСТИ. Для каждой таблицы, которую меняет скрипт, ячейки до и после сверяются
# независимым разбором (kitcheck.md.table_cells): то же число строк, тот же префикс строки
# (цитата, отступ), те же ячейки по строкам без хвостовых пустых (скрипт дополняет короткие строки
# пустыми ячейками — это не потеря), у разделителя — тот же вид ячейки (двоеточия, дефисы любой
# длины, пустая ячейка = «-»). Расхождение — файл не пишется, отказ с именем файла и строкой.
#
# ФАЙЛ. Читается байтами: BOM, переводы строк (как у скрипта: CRLF, если в файле есть «\r\n»,
# иначе LF) и кодировка UTF-8 сохраняются. Файл не в UTF-8 — пропускается строкой «i». Файл,
# который скрипт не меняет, не перезаписывается; повторный --write ничего не меняет.
#
# Запуск:
#   python platform_align.py --docs <корень комплекта> [--check | --write] [--list]
# --check (по умолчанию) — ничего не пишет: код 1, если есть невыровненные таблицы или отказы.
# --write — пишет выровненные файлы; код 1, если был отказ сторожа (такие файлы не записаны).
# --list — перечень файлов, которые меняются (или изменены).
# Код 2 — нет каталога комплекта или копии скрипта платформы.

import argparse
import importlib.util
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import List, NamedTuple, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from kitcheck import fence  # noqa: E402
    from kitcheck.md import table_cells  # noqa: E402
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .kitcheck import fence  # type: ignore  # noqa: E402
    from .kitcheck.md import table_cells  # type: ignore  # noqa: E402

ALIGN_SCRIPT = (Path(__file__).resolve().parent / "platform" / "manual-writing" / "scripts"
                / "align_tables.py")
SKIP_DIRS = frozenset({"sources", "bpm", "tech_docs", "tasks"})
MARKDOWN_LANGS = frozenset({"markdown", "md"})
BOM = "﻿"
_PREFIX_RE = re.compile(r"^(\s*(?:>\s?)*)")
_SEP_CELL_RE = re.compile(r"^:?-+:?$")


class GuardError(Exception):
    pass


def load_script(path: Path = ALIGN_SCRIPT):
    """Модуль скрипта платформы (свежий; в sys.modules не остаётся)."""
    spec = importlib.util.spec_from_file_location("platform_align_tables", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


class Block(NamedTuple):
    start: int        # номер первой строки таблицы (от нуля)
    before: List[str]
    after: List[str]


def frozen_lines(lines: List[str]) -> List[bool]:
    """По строке: True — строка блока кода, который не выравнивается (язык не markdown/md,
    блок без языка, незакрытый блок; вложенный блок внутри блока markdown — тем же правилом)."""
    flags = [False] * len(lines)

    def mark(lo: int, hi: int) -> None:   # строки lo..hi-1
        for b in fence.blocks(lines[lo:hi]):
            s, e = lo + b.start, lo + b.end
            info = fence.fence_of(lines[s])
            lang = info[2].split()[0].lower() if info and info[2] else ""
            if b.closed and lang in MARKDOWN_LANGS:
                mark(s + 1, e)            # содержимое образца: вложенные блоки — тем же правилом
            else:
                for k in range(s, e + 1):
                    flags[k] = True
    mark(0, len(lines))
    return flags


def align_lines(script, lines: List[str]) -> Tuple[List[str], List[Block], List[int]]:
    """Цикл main() скрипта платформы, строки замороженных блоков кода — как есть:
    (строки результата, изменённые таблицы, начала невыровненных таблиц в блоках кода)."""
    frozen = frozen_lines([ln.lstrip(BOM) for ln in lines])
    result: List[str] = []
    changed: List[Block] = []
    in_code: List[int] = []
    block: List[str] = []
    start = 0
    for n, line in enumerate(lines + [None]):  # type: ignore[operator]
        cold = line is not None and frozen[n]
        if line is not None and script.ROW.match(line) and (not block or cold == frozen[start]):
            if not block:
                start = n
            block.append(line)
            continue
        if block:
            if len(block) < 2 or script.is_aligned(block):
                result.extend(block)
            elif frozen[start]:
                result.extend(block)      # таблица в блоке кода не markdown — не трогается
                in_code.append(start + 1)
            else:
                out = script.align(block)
                result.extend(out)
                if out != block:
                    changed.append(Block(start, block, out))
            block = []
        if line is not None:
            if script.ROW.match(line):    # строка таблицы по другую сторону границы блока
                start = n
                block = [line]
            else:
                result.append(line)
    return result, changed, in_code


def _cells(line: str) -> Tuple[str, List[str]]:
    prefix = _PREFIX_RE.match(line).group(1)
    cells = table_cells(line[len(prefix):])
    while cells and cells[-1] == "":
        cells.pop()
    return prefix, cells


def _sep_kind(cell: str) -> str:
    c = cell or "-"
    return (":" if c.startswith(":") else "") + "-" + (":" if c.endswith(":") else "")


def guard(block: Block) -> None:
    """Сторож сохранности: ячейки таблицы до и после одинаковы (см. шапку). Иначе GuardError."""
    if len(block.before) != len(block.after):
        raise GuardError(f"строк в таблице было {len(block.before)}, стало {len(block.after)}")
    for n, (a, b) in enumerate(zip(block.before, block.after)):
        pa, ca = _cells(a)
        pb, cb = _cells(b)
        if pa.rstrip() != pb.rstrip() or pa.count(">") != pb.count(">"):
            raise GuardError(f"строка {block.start + n + 1}: префикс строки изменился")
        if n == 1 and all(_SEP_CELL_RE.match(c) for c in cb if c):
            if all(_SEP_CELL_RE.match(c) for c in ca if c):
                ka = [_sep_kind(c) for c in ca]
                kb = [_sep_kind(c) for c in cb][:len(ka)]
                if ka != kb:
                    raise GuardError(f"строка {block.start + n + 1}: разделитель изменился")
                continue
        if ca != cb:
            raise GuardError(f"строка {block.start + n + 1}: ячейки до и после различаются")


class FileResult(NamedTuple):
    path: Path
    changed: List[Block]
    refused: Optional[str]   # текст отказа сторожа
    data: Optional[bytes]    # новые байты (None — файл не меняется)
    in_code: List[int]       # номера строк (от 1) невыровненных таблиц в блоках кода


def align_file(script, path: Path) -> FileResult:
    raw = path.read_bytes()
    source = raw.decode("utf-8")  # UnicodeDecodeError — решает вызывающий
    newline = "\r\n" if "\r\n" in source else "\n"
    lines = source.split(newline)
    result, changed, in_code = align_lines(script, lines)
    if not changed:
        return FileResult(path, [], None, None, in_code)
    for b in changed:
        try:
            guard(b)
        except GuardError as e:
            return FileResult(path, changed, str(e), None, in_code)
    return FileResult(path, changed, None, newline.join(result).encode("utf-8"), in_code)


def walk(docs: Path) -> List[Path]:
    out: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(docs):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        out.extend(Path(dirpath) / f for f in sorted(filenames) if f.lower().endswith(".md"))
    return out


def _write_bytes(path: Path, data: bytes) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".align-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def run(docs: Path, write: bool = False, listing: bool = False, script_path: Path = ALIGN_SCRIPT,
        out=print) -> int:
    if not docs.is_dir():
        out(f"✗ нет каталога комплекта: {docs}")
        return 2
    if not script_path.is_file():
        out(f"✗ нет копии скрипта платформы: {script_path} — обновить копию: "
            f"platform_sync.py --kb <клон design-knowledge-base>")
        return 2
    t0 = time.monotonic()
    script = load_script(script_path)
    files = walk(docs)
    results: List[FileResult] = []
    skipped: List[str] = []
    for p in files:
        try:
            results.append(align_file(script, p))
        except UnicodeDecodeError:
            skipped.append(p.relative_to(docs).as_posix())
    touched = [r for r in results if r.changed]
    refused = [r for r in touched if r.refused]
    ok = [r for r in touched if not r.refused]
    tables = sum(len(r.changed) for r in touched)
    in_code = [(r.path, n) for r in results for n in r.in_code]
    if write:
        for r in ok:
            _write_bytes(r.path, r.data)  # type: ignore[arg-type]
    rel = lambda p: p.relative_to(docs).as_posix()  # noqa: E731
    verb = "записано" if write else "к записи"
    out(f"{'✓' if not touched or (write and not refused) else '✗'} таблицы комплекта {docs}: "
        f"файлов просмотрено {len(files)}, с невыровненными таблицами {len(touched)} "
        f"(таблиц {tables}); {verb} {len(ok)}, отказов сторожа {len(refused)}; "
        f"{time.monotonic() - t0:.1f} с")
    if in_code:
        out(f"i таблиц в блоках кода не выровнено: {len(in_code)} — "
            + ", ".join(f"{rel(p)}:{n}" for p, n in in_code[:20])
            + (" …" if len(in_code) > 20 else ""))
    for r in refused:
        out(f"✗ отказ, файл не {'записан' if write else 'будет записан'}: {rel(r.path)}: {r.refused}")
    for s in skipped:
        out(f"i не UTF-8, пропущен: {s}")
    if listing:
        for r in ok:
            out(f"   {rel(r.path)} — таблиц {len(r.changed)}")
    if write:
        return 1 if refused else 0
    return 1 if touched else 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Разовое выравнивание таблиц комплекта скриптом "
                                             "платформы (align_tables.py)")
    ap.add_argument("--docs", required=True, type=Path, help="корень комплекта")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="ничего не писать (по умолчанию)")
    mode.add_argument("--write", action="store_true", help="записать выровненные файлы")
    ap.add_argument("--list", action="store_true", help="перечень изменяемых файлов")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return run(a.docs.resolve(), write=a.write, listing=a.list)


if __name__ == "__main__":
    sys.exit(main())
