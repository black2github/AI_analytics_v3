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
# считаются. В .json, .yaml, .yml прямые кавычки — синтаксис строки, а не цитата: там считаются
# только «…», „…“, “…”. Находка «внутри», если её слово лежит внутри любой пары. Ядро позиций не даёт:
# позицию находит проверка ядром — замена в месте-кандидате принимается, только если
# scan_line по строке даёт на одну находку меньше. Не нашлась — «позиция не определена»
# (отдельный счёт, входит в сумму).

import functools
import importlib.util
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


def _place(pos: int, spans: List[Tuple[int, int]]) -> str:
    return INSIDE if any(a < pos < b for a, b in spans) else OUTSIDE


def classify(core, forms: Dict[str, str], text: str,
             found: List[Tuple[int, str, str]], path: str = ""
             ) -> List[Tuple[int, str, str, str, str]]:
    """(строка, код, деталь, слово, место) для находок одного файла."""
    straight = not path.lower().endswith(_STRUCTURED_SUFFIXES)
    lines = text.splitlines()
    by_line: Dict[Tuple[int, str], List[int]] = {}
    out: List[List[str]] = []
    for idx, (ln, code, detail) in enumerate(found):
        word = detail.split(" → ", 1)[0].strip() if code == MISSING else ""
        out.append([ln, code, detail, word, UNKNOWN])
        if word:
            by_line.setdefault((ln, word), []).append(idx)
    for (ln, word), idxs in by_line.items():
        if not 1 <= ln <= len(lines):
            continue
        line = lines[ln - 1]
        spans = quote_spans(line, straight)
        cands = fix_candidates(core, forms, line, word)
        for idx, (start, _end, _rep) in zip(idxs, cands):
            out[idx][4] = _place(start, spans)
    return [tuple(r) for r in out]  # type: ignore[misc]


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
        out.extend(YoFinding(path, ln, code, det, word, place)
                   for ln, code, det, word, place in rows)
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
                UNKNOWN: sum(f.code == MISSING and f.place == UNKNOWN for f in items)}
    files: Dict[str, int] = {}
    for f in found:
        files[f.path] = files.get(f.path, 0) + 1
    return {"all": count(found),
            "files": sorted(files.items(), key=lambda kv: (-kv[1], kv[0])),
            "unchecked_files": sorted({f.path for f in found if f.code == UNCHECKED})}


def iter_place_lines(found: List[YoFinding]) -> Iterator[str]:
    for f in found:
        yield f"{f.path}:{f.line}: {f.detail} [{f.place}]"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("использование: python -I platform_yo.py <validate_analytics_docs.py> <ключи скрипта…>",
              file=sys.stderr)
        sys.exit(2)
    run_wrapped(Path(sys.argv[1]), sys.argv[2:])
