# app/scripts/CI/platform_yo.py
#
# Обвязка над копией скрипта платформы AI Factory (platform/, обновляет platform_sync.py) —
# один модуль на гейт переноса и на утилиту исправления yo_fix.py. Решения владельца 12.12.2026:
# проверка буквы «ё» в гейте включается ключом --yo, по умолчанию выключена; проверку делает
# ядро платформы (russian_yo копии) со словарём копии; копия скрипта остаётся побайтной.
#
# ДВА РЕЖИМА.
# 1. Обёртка запуска скрипта платформы (гейт вызывает её подпроцессом):
#      python -I platform_yo.py <validate_analytics_docs.py> <ключи скрипта…>
#    Каталог скрипта добавляется в путь поиска (под -I его там нет, и v0.14.0 не находит
#    соседний модуль russian_yo); изоляция от текущего каталога остаётся. До запуска функции
#    поиска находок «ё» в модуле russian_yo подменяются пустыми: находки «ё» никогда не
#    занимают мест среди 200 находок скрипта (предел --max-findings), полный счёт «ё» гейт
#    берёт сам, режимом 2. Скрипт без russian_yo (прежние копии) запускается как есть.
#    В этом режиме модуль импортирует только стандартную библиотеку.
# 2. Полный счёт «ё» (импорт модулем): yo_findings() вызывает validate() скрипта копии на том
#    же снимке, что видит скрипт, и оставляет находки E_RUSSIAN_YO_*: состав файлов, разбор
#    frontmatter, OpenAPI/AsyncAPI, замена табуляции в JSON, каталоги людей по раскладке и
#    кратность одинаковых находок — ровно как у платформы, своей копии правил здесь нет.
#
# КАТАЛОГ tasks/ (замечание владельца 12.12): проверка «ё» его не читает — находки «ё» в файлах
# tasks/ не считаются и не выводятся. tasks/ — только каталог в корне репозитория или в корне
# комплекта: правило human_owned скрипта копии с тем же набором корней (kit_roots); вложенный
# каталог с таким именем проверяется как обычный. Прочие находки скрипта в tasks/ — как были.
#
# КАВЫЧКИ (норма 12.12, «Change режим»): пары в одной строке — «…» с вложенностью, „…“, “…”,
# прямые "…" парами слева направо; одинарные не считаются, кавычки через перенос строки не
# считаются. Кавычки-разделители значения — синтаксис, а не цитата: в .yaml, .yml и во
# frontmatter .md не считается только внешняя пара скаляра (первая и последняя кавычка, ' или "),
# прямые " внутри значения — цитата; в .json прямые " — всегда разделители. Экранированные \" в
# значении — позиция не определена (разбор ненадёжен, не угадываем). Находка «внутри», если её
# слово лежит внутри любой пары. Ядро позиций не даёт:
# позицию находит проверка ядром — замена в месте-кандидате принимается, только если
# scan_line по строке даёт на одну находку меньше. Не нашлась — «позиция не определена»
# (отдельный счёт, входит в сумму).

import functools
import importlib.util
import re
import runpy
import sys
from pathlib import Path
from typing import Dict, Iterator, List, NamedTuple, Optional, Sequence, Tuple

PLATFORM_DIR = Path(__file__).resolve().parent / "platform"
VALIDATOR_NAME = "validate_analytics_docs.py"
YO_PREFIX = "E_RUSSIAN_YO_"
MISSING = "E_RUSSIAN_YO_MISSING"
EXCEPTION = "E_RUSSIAN_YO_EXCEPTION"
UNCHECKED = "E_RUSSIAN_YO_UNCHECKED"
# место находки в строке
OUTSIDE, INSIDE, UNKNOWN = "вне кавычек", "внутри кавычек", "позиция не определена"
# Поле title шапки карточки .md — дословное наименование страницы-источника (create-artifact.md,
# «Порядок», шаг 1): буквой «ё» не правится никогда (решение владельца 12.12). Находки в нём —
# отдельный счёт; в строку ✗ гейта и в код возврата yo_fix не входят. Только title верхнего
# уровня шапки .md: info.title OpenAPI и вложенный title шапки — обычный текст.
TITLE = "в названии карточки (title)"


# --- режим 1: обёртка запуска --------------------------------------------------------

def _no_findings(*_args, **_kwargs):
    return iter(())


def run_wrapped(validator: Path, argv: Sequence[str]) -> None:
    """Запустить скрипт платформы как __main__ с выключенными находками «ё»."""
    sys.path.insert(0, str(validator.resolve().parent))
    try:
        import russian_yo  # type: ignore  # noqa: F401 — модуль из каталога копии
    except ImportError:
        russian_yo = None  # прежняя копия без ядра «ё» — запуск как есть
    if russian_yo is not None:
        russian_yo.markdown_findings = _no_findings
        russian_yo.structured_findings = _no_findings
    sys.argv = [str(validator), *argv]
    runpy.run_path(str(validator), run_name="__main__")


# --- режим 2: полный счёт «ё» ядром копии -----------------------------------------------

class Platform(NamedTuple):
    core: object       # модуль russian_yo копии
    validator: object  # модуль validate_analytics_docs копии
    forms: Dict[str, str]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    # dataclass при `from __future__ import annotations` ищет свой модуль в sys.modules
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
    finally:
        sys.modules.pop(name, None)
    return mod


def load_platform(platform_dir: Path = PLATFORM_DIR) -> Platform:
    """Ядро, скрипт и словарь копии. Каждый вызов — свежие модули: раскладка (apply_layout)
    меняет глобальные переменные скрипта и не должна переходить между прогонами."""
    scripts = platform_dir / "scripts"
    core = _load("platform_russian_yo", scripts / "russian_yo.py")
    prev = sys.modules.get("russian_yo")
    sys.modules["russian_yo"] = core  # скрипт делает `from russian_yo import …`
    try:
        validator = _load("platform_validate_analytics_docs", scripts / VALIDATOR_NAME)
    finally:
        if prev is None:
            sys.modules.pop("russian_yo", None)
        else:
            sys.modules["russian_yo"] = prev
    forms = core.load_forms(platform_dir / "rules" / "russian-yo.json")
    return Platform(core, validator, forms)


@functools.lru_cache(maxsize=None)
def exact_re(platform_dir: Path = PLATFORM_DIR):
    """Выражение пометки точной цитаты `<!-- yo-exact: {…} -->` — EXACT ядра копии (не
    переписанное). Копия не загрузилась — None: исключения из правил формы нет."""
    try:
        return _load("platform_russian_yo_exact", platform_dir / "scripts" / "russian_yo.py").EXACT
    except Exception:  # noqa: BLE001
        return None


def is_yo_exact(comment: str, platform_dir: Path = PLATFORM_DIR) -> bool:
    """HTML-комментарий целиком — пометка yo-exact в одной строке (EXACT ядра копии)."""
    rx = exact_re(platform_dir)
    return bool(rx is not None and "\n" not in comment and rx.fullmatch(comment))


class YoFinding(NamedTuple):
    path: str     # путь от корня снимка, через «/»
    line: int
    code: str
    detail: str   # как у платформы: «счет → счёт (вхождение 1)»
    word: str     # слово без «ё» в нижнем регистре ('' — не пропуск «ё»)
    place: str    # OUTSIDE / INSIDE / UNKNOWN (для неразобранного файла — UNKNOWN)
    fix: Optional[Tuple[int, int, str]] = None  # место замены в строке: (начало, конец, замена)
    quoted: str = ""  # для INSIDE — фрагмент в самых внутренних кавычках целиком, с кавычками
    field: str = ""   # «title» — находка в значении title верхнего уровня шапки .md, иначе ''


TASKS_DIR = "tasks"
# прямые кавычки " — синтаксис строки, а не цитата
_STRUCTURED_SUFFIXES = (".json", ".yaml", ".yml")


def root_tasks_filter(validator, files) -> "callable":
    """Предикат «файл в корневом tasks/»: human_owned скрипта копии с набором каталогов
    {tasks} и корнями комплектов kit_roots по тем же файлам снимка."""
    roots = validator.kit_roots(set(files))
    saved = validator.HUMAN_DIRS

    def in_root_tasks(path: str) -> bool:
        validator.HUMAN_DIRS = (TASKS_DIR,)
        try:
            return validator.human_owned(path, roots)
        finally:
            validator.HUMAN_DIRS = saved
    return in_root_tasks


def quote_spans(line: str, straight_quotes: bool = True) -> List[Tuple[int, int]]:
    """Пары кавычек в одной строке: (позиция открывающей, позиция закрывающей).
    straight_quotes=False — прямые " не считаются (JSON, YAML)."""
    spans: List[Tuple[int, int]] = []
    guil: List[int] = []   # «…» с вложенностью
    low: List[int] = []    # „…“ (закрывается “ или ”)
    eng: List[int] = []    # “…”
    straight: Optional[int] = None
    for i, ch in enumerate(line):
        if ch == "«":
            guil.append(i)
        elif ch == "»":
            if guil:
                spans.append((guil.pop(), i))
        elif ch == "„":
            low.append(i)
        elif ch == "“":
            if low:
                spans.append((low.pop(), i))
            else:
                eng.append(i)
        elif ch == "”":
            if eng:
                spans.append((eng.pop(), i))
            elif low:
                spans.append((low.pop(), i))
        elif ch == '"' and straight_quotes:
            if straight is None:
                straight = i
            else:
                spans.append((straight, i))
                straight = None
    return spans


def _with_case(src: str, form: str) -> str:
    if src.isupper() and len(src) > 1:
        return form.upper()
    if src[:1].isupper():
        return form[:1].upper() + form[1:]
    return form


def fix_candidates(core, forms: Dict[str, str], line: str, word: str) -> List[Tuple[int, int, str]]:
    """Места слова в строке, где замена на форму с «ё» снимает ровно одну находку ядра:
    (начало, конец, замена). Своих правил маскирования нет — решает scan_line ядра."""
    form = forms.get(word)
    if form is None:
        return []
    base = sum(1 for _ in core.scan_line(line, forms))
    out = []
    for m in core.WORD.finditer(line):
        src = m.group()
        if src.lower().replace("ё", "е") != word or src.lower() == form:
            continue
        rep = _with_case(src, form)
        cand = line[:m.start()] + rep + line[m.end():]
        if sum(1 for _ in core.scan_line(cand, forms)) == base - 1:
            out.append((m.start(), m.end(), rep))
    return out


def _place(pos: int, spans: List[Tuple[int, int]]) -> Tuple[str, Optional[Tuple[int, int]]]:
    inner = [(a, b) for a, b in spans if a < pos < b]
    if not inner:
        return OUTSIDE, None
    return INSIDE, min(inner, key=lambda s: s[1] - s[0])


_YAML_KEY_RE = re.compile(r"^(\s*(?:-\s+)?)([^\s#'\"][^:#]*?):(?:\s+|$)")

def title_lines(lines: List[str], fm_end: int) -> set:
    """Строки файла (с 1), на которых лежит значение title верхнего уровня шапки .md, —
    разбором шапки (yaml.compose), в том числе многострочный скаляр. Шапка не разбирается —
    пустое множество (её брак показывает скрипт платформы)."""
    if fm_end < 2:
        return set()
    try:
        import yaml
        root = yaml.compose("\n".join(lines[1:fm_end - 1]))
    except Exception:  # noqa: BLE001
        return set()
    out: set = set()
    if root is None or not hasattr(root, "value") or not isinstance(root.value, list):
        return out
    for item in root.value:
        if not (isinstance(item, tuple) and getattr(item[0], "value", None) == "title"):
            continue
        val = item[1]
        first, last = val.start_mark.line, val.end_mark.line
        if last > first and val.end_mark.column == 0:
            last -= 1
        out.update(range(first + 2, last + 3))  # строка 1 файла — «---»
    return out


def _yaml_spans(line: str) -> Tuple[List[Tuple[int, int]], bool]:
    """Пары кавычек строки YAML: внешняя пара скаляра (разделители) не считается, прямые "
    внутри значения — цитата. (пары, разбор ненадёжен — экранированные \\" в значении)."""
    m = _YAML_KEY_RE.match(line)
    vs = m.end() if m else len(line) - len(line.lstrip(" -"))
    masked = list(line)
    unreliable = False
    if vs < len(line) and line[vs] in "'\"":
        q = line[vs]
        masked[vs] = " "
        i = vs + 1
        while i < len(line):
            if q == "'" and line[i] == "'" and line[i + 1:i + 2] == "'":
                i += 2
                continue
            if q == '"' and line[i] == "\\":
                if line[i + 1:i + 2] == '"':
                    unreliable = True
                i += 2
                continue
            if line[i] == q:
                masked[i] = " "
                break
            i += 1
    return quote_spans("".join(masked), True), unreliable


def _line_spans(line: str, kind: str) -> Tuple[List[Tuple[int, int]], bool]:
    if kind == "yaml":
        return _yaml_spans(line)
    if kind == "json":
        return quote_spans(line, False), '\\"' in line
    return quote_spans(line, True), False


def _frontmatter_end(lines: List[str]) -> int:
    """Номер строки (с 1) закрывающей «---» frontmatter; 0 — frontmatter нет."""
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return i + 1
    return 0


def classify(core, forms: Dict[str, str], text: str,
             found: List[Tuple[int, str, str]], path: str = "") -> List[tuple]:
    """(строка, код, деталь, слово, место, замена, фрагмент в кавычках) для находок файла."""
    low = path.lower()
    structured = low.endswith(_STRUCTURED_SUFFIXES)
    lines = text.splitlines()
    fm_end = 0 if structured else _frontmatter_end(lines)
    titles = title_lines(lines, fm_end) if low.endswith(".md") else set()
    by_line: Dict[Tuple[int, str], List[int]] = {}
    out: List[list] = []
    for idx, (ln, code, detail) in enumerate(found):
        word = detail.split(" → ", 1)[0].strip() if code == MISSING else ""
        out.append([ln, code, detail, word, UNKNOWN, None, "", "title" if ln in titles else ""])
        if word:
            by_line.setdefault((ln, word), []).append(idx)
    for (ln, word), idxs in by_line.items():
        if not 1 <= ln <= len(lines):
            continue
        line = lines[ln - 1]
        kind = ("json" if low.endswith(".json") else "yaml" if structured or ln <= fm_end
                else "body")
        spans, unreliable = _line_spans(line, kind)
        if unreliable:
            continue  # экранированные кавычки в значении — позиция не определена
        cands = fix_candidates(core, forms, line, word)
        for idx, cand in zip(idxs, cands):
            place, span = _place(cand[0], spans)
            out[idx][4], out[idx][5] = place, cand
            out[idx][6] = line[span[0]:span[1] + 1] if span else ""
    return [tuple(r) for r in out]


def yo_findings(snapshot_root: Path, layout: Optional[Path] = None,
                platform_dir: Path = PLATFORM_DIR, ref: Optional[str] = "HEAD"
                ) -> List[YoFinding]:
    """Полный счёт «ё» ядром копии на снимке комплекта: git-репозиторий (ref — коммит, как у
    скрипта в гейте) или рабочее дерево (ref=None). Без предела 200. Файлы корневого
    tasks/ не проверяются."""
    pl = load_platform(platform_dir)
    v = pl.validator
    v.apply_layout(layout)
    snap = v.GitSnapshot(snapshot_root, ref) if ref else v.WorktreeSnapshot(snapshot_root)
    in_root_tasks = root_tasks_filter(v, snap.list_files())
    found = [f for f in v.validate(snap, pl.forms)
             if f.code.startswith(YO_PREFIX) and not in_root_tasks(f.path)]
    by_path: Dict[str, List] = {}
    for f in found:
        by_path.setdefault(f.path, []).append(f)
    out: List[YoFinding] = []
    for path in sorted(by_path):
        fs = sorted(by_path[path], key=lambda f: (f.line, f.code, f.detail))
        try:
            text = snap.read_bytes(path).decode("utf-8")
        except (OSError, UnicodeDecodeError):
            text = ""
        rows = classify(pl.core, pl.forms, text, [(f.line, f.code, f.detail) for f in fs], path)
        out.extend(YoFinding(path, *row) for row in rows)
    return out


def summary(found: List[YoFinding]) -> dict:
    """Счёт для гейта: всего, по месту, по кодам (корневой tasks/ уже исключён)."""
    def count(items):
        return {"total": len(items),
                MISSING: sum(f.code == MISSING for f in items),
                EXCEPTION: sum(f.code == EXCEPTION for f in items),
                UNCHECKED: sum(f.code == UNCHECKED for f in items),
                OUTSIDE: sum(f.code == MISSING and f.place == OUTSIDE for f in items),
                INSIDE: sum(f.code == MISSING and f.place == INSIDE for f in items),
                UNKNOWN: sum(f.code == MISSING and f.place == UNKNOWN for f in items),
                TITLE: sum(f.code == MISSING and f.field == "title" for f in items)}
    rest = [f for f in found if not is_title(f)]
    files: Dict[str, int] = {}
    for f in rest:
        files[f.path] = files.get(f.path, 0) + 1
    return {"all": count(found), "rest": count(rest),
            "files": sorted(files.items(), key=lambda kv: (-kv[1], kv[0])),
            "title_files": len({f.path for f in found if is_title(f)}),
            "unchecked_files": sorted({f.path for f in rest if f.code == UNCHECKED})}


def is_title(f: YoFinding) -> bool:
    """Пропуск «ё» в title шапки карточки — не правится, в ✗ и в код возврата не входит."""
    return f.code == MISSING and f.field == "title"


def iter_place_lines(found: List[YoFinding]) -> Iterator[str]:
    for f in found:
        yield f"{f.path}:{f.line}: {f.detail} [{f.place}]"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("использование: python -I platform_yo.py <validate_analytics_docs.py> <ключи скрипта…>",
              file=sys.stderr)
        sys.exit(2)
    run_wrapped(Path(sys.argv[1]), sys.argv[2:])
