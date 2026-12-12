# app/scripts/CI/kitcheck/checks/attachments_trace.py
# Слой: миграция
"""Сторож «вложение источника без следа в комплекте» (шаблон attachments-block.md, правило 6;
постановка прибору 2026-12-12 по замеру 12.12). Работает только при сверке с выгрузкой (--sources).

Перечень вложений страницы-источника:
- ссылки `/download/attachments/<pid>/<имя>` в тексте страниц из `confluence_page_ids` карточек
  (имя после декодирования адреса). Вложение — пара (страница-владелец из адреса, имя): ссылка на
  вложение другой страницы и одна ссылка с двух страниц — одна запись; карточки вложения —
  карточки страниц, в тексте которых стоит ссылка;
- файлы вложений выгрузки с владельцем по описи (`source_inventory.scan_attachments`: не-markdown
  файлы вне img/, страница-владелец по конвенции экспортёра).
Картинки вне проверки — их ведёт check_image_trace (изображения источника без следа): снимается
вложение, стоящее на странице встраиванием изображения (`<img …>`, `![…](…)` — признак
check_image_trace, по форме записи, без перечня расширений); ссылка на файл-картинку обычной ссылкой
— вложение, как любое другое.

След вложения в комплекте — одно из четырёх (имя сравнивается точно, без учёта регистра;
нормализации пробелов и знаков нет — на замере Е она ничего не добавила):
1. файл с тем же именем в каталоге `files/` или `examples/` комплекта;
2. строка раздела «Долги по ссылкам» матрицы, где названо имя файла;
3. открытый вопрос (open-questions.md комплекта или уровнем выше), где названо имя файла;
4. строка блока «Приложенные артефакты» карточки страницы без ссылки, с ролью
   `не переносится: <причина>`.
Страница нескольких карточек — след в любой из них закрывает вложение. Имя, названное только в
тексте карточки, следом не считается: такое вложение считается отдельно («названо в тексте»).

Вывод: одна строка ⚠ на комплект — число вложений без следа, из них названных только в тексте
карточек, первые имена; полный перечень (карточки, страница, имя) — в файл --out. Строка блока
«не переносится» без причины после двоеточия — ⚠ с карточкой и именем. Вердикт не меняется."""
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import unquote

try:
    from kitcheck import fs as _fs
    from kitcheck.md import _kit_md, code_line_flags, page_ids, read_frontmatter, table_cells
    import source_inventory as _si  # опись выгрузки: владелец вложения по конвенции экспортёра
    from kitcheck.checks.card_source import _SRC_IMG_RE  # встраивание изображения (check_image_trace)
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .. import fs as _fs  # type: ignore
    from ..md import _kit_md, code_line_flags, page_ids, read_frontmatter, table_cells  # type: ignore
    from ... import source_inventory as _si  # type: ignore
    from .card_source import _SRC_IMG_RE  # type: ignore

_LINK_RE = re.compile(r"/download/attachments/(\d+)/([^)\"'?\s#<>|]+)")
_APPENDIX_H_RE = re.compile(r"^##\s+Приложенные артефакты\s*$")
_NOT_MOVED_RE = re.compile(r"^не переносится\s*:\s*(.*)$", re.I)
OUT_ONLY = "   · "   # строки только для --out (как selfcheck.OUT_ONLY)
FIRST = 5


def source_attachments(idx: Dict[str, Path], sources: Path, pids: Set[str]
                       ) -> Dict[Tuple[str, str], Tuple[str, Set[str]]]:
    """Вложения страниц pids (без встроенных изображений): (страница-владелец, имя в нижнем регистре) →
    (имя, страницы pids, где вложение стоит). Владелец — page_id из адреса ссылки (ссылка может
    вести на вложение другой страницы) или страница описи; одно вложение по ссылкам с двух страниц
    — одна запись."""
    out: Dict[Tuple[str, str], Tuple[str, Set[str]]] = {}
    texts: Dict[str, str] = {}
    for pid in sorted(pids):
        if pid in idx:
            try:
                texts[pid] = _fs.read_text(idx[pid], encoding="utf-8", errors="replace")
            except OSError:
                continue
    # встроенные изображения — по всем страницам до сбора ссылок: картинка, встроенная на одной
    # странице и упомянутая ссылкой на другой, — та же картинка
    embedded = {(o, unquote(r).strip().casefold())
                for t in texts.values() for m in _SRC_IMG_RE.finditer(t)
                for o, r in _LINK_RE.findall(m.group(0))}
    for pid, text in texts.items():
        for owner, raw in _LINK_RE.findall(_SRC_IMG_RE.sub(" ", text)):
            name = unquote(raw).strip()
            if name and (owner, name.casefold()) not in embedded:
                out.setdefault((owner, name.casefold()), (name, set()))[1].add(pid)
    rows, _n_img = _si.scan_attachments(sources)
    for r in rows:
        name = Path(r[_si._ATT_COLS[0]]).name
        pid = r[_si._ATT_COLS[1]]
        if pid in pids and not name.startswith(".") and (pid, name.casefold()) not in embedded:
            out.setdefault((pid, name.casefold()), (name, set()))[1].add(pid)
    return out


def _appendix_rows(text: str) -> List[Tuple[str, str]]:
    """Строки блока «Приложенные артефакты» без ссылки с ролью «не переносится…»:
    (ячейка «Файл» как есть, причина после двоеточия — может быть пустой)."""
    lines = text.splitlines()
    code = code_line_flags(lines)
    out: List[Tuple[str, str]] = []
    inside = False
    for ln, c in zip(lines, code):
        if c:
            continue
        if ln.startswith("## "):
            inside = bool(_APPENDIX_H_RE.match(ln.rstrip()))
            continue
        if not inside or not ln.lstrip().startswith("|"):
            continue
        cells = table_cells(ln)
        if len(cells) < 3 or "](" in cells[0]:
            continue
        m = _NOT_MOVED_RE.match(cells[-1].strip())
        if m:
            out.append((cells[0].strip().strip("`").strip(), m.group(1).strip()))
    return out


def _named(text_low: str, name_low: str) -> bool:
    """Имя файла названо в тексте — с границей: перед именем и после него нет знака имени файла
    (буква, цифра, «_», «-», «.»), иначе «a.xml» нашлось бы внутри «data.xml» ложным следом.
    Точка после имени, за которой пробел или конец строки, — граница (конец предложения)."""
    if name_low not in text_low:
        return False
    return re.search(r"(?<![\w.\-])" + re.escape(name_low) + r"(?![\w\-])(?!\.[\w\-])",
                     text_low) is not None


def check_attachments_trace(docs: Path, sources: Optional[Path], idx: Dict[str, Path]
                            ) -> List[str]:
    if sources is None or not idx:
        return []
    cards_of: Dict[str, List[Path]] = defaultdict(list)
    texts: Dict[Path, str] = {}
    for p in _kit_md(docs):
        fm = read_frontmatter(p) or {}
        pids = page_ids(fm)
        if not pids:
            continue
        try:
            texts[p] = _fs.read_text(p, encoding="utf-8", errors="replace")
        except OSError:
            continue
        for pid in pids:
            if p not in cards_of[pid]:
                cards_of[pid].append(p)
    if not cards_of:
        return []
    att = source_attachments(idx, sources, set(cards_of))
    if not att:
        return []
    # следы уровня комплекта: файлы files/ и examples/, долги матрицы, открытые вопросы
    kit_files = {p.name.casefold() for p in docs.rglob("*")
                 if p.is_file() and {"files", "examples"} & set(p.relative_to(docs).parts[:-1])}
    mx = docs / "traceability-matrix.md"
    mtext = _fs.read_text(mx, encoding="utf-8", errors="replace") if mx.is_file() else ""
    debts = (mtext.split("## Долги по ссылкам", 1)[1].split("\n## ", 1)[0]
             if "## Долги по ссылкам" in mtext else "").casefold()
    oq = ""
    for cand in (docs / "open-questions.md", docs.parent / "open-questions.md"):
        if cand.is_file():
            oq = _fs.read_text(cand, encoding="utf-8", errors="replace").casefold()
            break
    rep: List[str] = []
    not_moved: Dict[Path, Dict[str, str]] = {}
    for p, t in texts.items():
        rows = _appendix_rows(t)
        not_moved[p] = {n.casefold(): why for n, why in rows}
        for n, why in rows:
            if not why:
                rep.append(f"⚠ вложения источника: {p.relative_to(docs).as_posix()}: строка "
                           f"«не переносится» без причины после двоеточия — {n} (attachments-block, "
                           "правило 6: причина словами аналитика)")
    lost: List[Tuple[str, str, List[Path], bool]] = []   # (владелец, имя, карточки, названо в тексте)
    for (owner, low), (name, where) in sorted(att.items()):
        cards = sorted({c for pid in where for c in cards_of[pid]})
        if (low in kit_files or _named(debts, low) or _named(oq, low)
                or any(low in not_moved.get(c, {}) for c in cards)):
            continue
        named = any(_named(texts[c].casefold(), low) for c in cards)
        lost.append((owner, name, cards, named))
    if lost:
        n_named = sum(1 for x in lost if x[3])
        first = "; ".join(name for _pid, name, _c, _n in lost[:FIRST])
        rep.insert(0, f"⚠ вложения источника без следа в комплекте: {len(lost)} (из них названы только "
                      f"в тексте карточек: {n_named}) — нет ни файла в files/ или examples/, ни строки "
                      "долга, ни открытого вопроса, ни строки «не переносится» блока «Приложенные "
                      f"артефакты» (attachments-block, правило 6); первые: {first}"
                      + ("; перечень — в --out" if len(lost) > FIRST else ""))
        for pid, name, cards, named in lost:
            rep.append(f"{OUT_ONLY}{name} — страница {pid}; "
                       + ", ".join(c.relative_to(docs).as_posix() for c in cards)
                       + ("; названо в тексте карточки" if named else ""))
    return rep
