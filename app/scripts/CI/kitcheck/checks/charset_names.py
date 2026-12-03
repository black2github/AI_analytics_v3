# app/scripts/CI/kitcheck/checks/charset_names.py
"""Сторож имён наборов символов в записи «Допустимый алфавит» (шаблон data-model.md, правило
«Стандартные наборы символов в типе «Строка»»; ADR-006, решение владельца 02.12.2026; постановка
прибору 2026-12-02 и поправки «Точек» А–В).

Норма: запись «Допустимый алфавит» называет наборы символов; имя набора пишется текстом, без ссылки;
перечень имён и ссылка на каталог наборов стоят в абзаце раздела «Обозначения» обзора модели данных
части. Своего списка имён у прибора нет — перечень читается из комплекта.

Перечень части: обзор `srs/<часть>/data-model/README.md`, если у части есть каталог `data-model`;
иначе (и для документов вне `srs/<часть>/`) — `srs/data-model/README.md`. В обзоре — раздел с
заголовком «Обозначения» (любой уровень), в нём абзац, где название записи стоит в кавычках
«Допустимый алфавит» и есть слова «наборы символов:»; имена — до конца первого предложения, через
запятую вне скобок.

Запись — «Допустимый алфавит» вне кавычек как подпись: с заглавной — за ним двоеточие, `<br>`, конец
ячейки или строки; строчными — только с двоеточием (строчное название в конце ячейки или заголовка —
имя контроля). Запись без элементов не считается. Граница записи — конец ячейки или строки, подпись
следом (по форме: слово с заглавной и двоеточие в пределах 60 знаков без запятых и скобок —
«Допустимые значения:»; жирное слово со строчной или с двоеточием — «**то**», «**Логика:**»), конец
предложения (точка после буквы, скобки или кавычки). Пустая запись в конце строки — имена пунктами
списка глубже строки записи.

Элемент записи: HTML-сущности раскрываются; символы в кавычках ('x', "x", «x», “x” — до трёх знаков;
`…`) вырезаются до разбора скобок; `<br>` делит сегменты; маркер пункта списка в начале сегмента
(«- », «* », «+ », «• » и текст следом) — не часть элемента; запятые вне скобок делят элементы. Голова
элемента — текст до первой скобки верхнего уровня. Не имя: голова без букв, диапазон «x-y» из одиночных
знаков, формула канона «в постановке не задано» (дом — _meta/migration/reference.md, «Источник
молчит»). Имя совпадает с перечнем без учёта регистра и пробелов — целиком со скобками, иначе голова
(скобки — пояснение).

Находки — только ⚠, вердикт не меняется:
- имя набора не из перечня — строкой на документ;
- имя набора со ссылкой (текст ссылки — имя из перечня) — строкой на документ;
- перечень наборов не объявлен — строкой на часть, где записи есть, а абзаца нет; имена не сверяются;
  абзац о наборах в обзоре вне раздела «Обозначения» — строка называет заголовок, под которым он стоит;
- документ вне data-model с записью без строки-указателя (ссылки на `data-model/README.md` своей части с
  якорем «Обозначения») — строкой на часть с перечнем файлов; только у части с объявленным перечнем, у
  части без абзаца — одна строка «не объявлен» (доработка 2 «Точек» 02.12).

Вне проверки: блоки кода, HTML-комментарии, frontmatter. Слой — ядро: читает только комплект."""
import html as _html
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from kitcheck import fs as _fs
    from kitcheck.md import _kit_md, code_line_flags, frontmatter_end
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .. import fs as _fs  # type: ignore
    from ..md import _kit_md, code_line_flags, frontmatter_end  # type: ignore

CANON_SILENT = "в постановке не задано"  # формула канона «Источник молчит» (reference.md)

# запись: название вне кавычек — подпись: с заглавной, следом двоеточие, <br>, конец ячейки или строки;
# строчными — только с двоеточием («входит в допустимый алфавит: …»). Строчное название в конце ячейки
# или заголовка — имя контроля («Комментарий: допустимый алфавит»), не запись.
# Закрывающая разметка выделения между подписью и двоеточием («**Допустимый алфавит**: …») — та же
# подпись (доработка 1 «Точек» 02.12).
_RECORD_RE = re.compile(r"(?<![«`\"“„'])(?:Допустимый алфавит(?:\*{1,2}|_{1,2})?\s*(?::|(?=<br\s*/?>|\||$))"
                        r"|(?i:допустимый алфавит)(?:\*{1,2}|_{1,2})?\s*:)(?![»`\"”'])")
_BR_RE = re.compile(r"<br\s*/?>", re.I)
_QUOTED_RE = re.compile(r"`[^`]*`|'[^'\n]{1,3}?'|\"[^\"\n]{1,3}?\"|«[^»\n]{1,3}?»|“[^”\n]{1,3}?”")
_MD_ESC_RE = re.compile(r"\\([^\w\s])")
_SENT_END_RE = re.compile(r"(?:(?<=[^\W\d_])|(?<=[)»\"'`-]))\.(?=\s|$)")
# подпись следом — конец записи: слово с заглавной и двоеточие («Допустимые значения:») или жирное
# слово в начале сегмента со строчной или с двоеточием («**то** проверка пройдена», «**Логика:**») —
# по форме, без списка слов; жирное имя с заглавной («**Цифры**») — элемент записи
_LABEL_RE = re.compile(r"^\s*(?:[А-ЯЁA-Z][^:,()«»\"'\n]{0,60}?:|\*\*(?:[а-яёa-z][^*\n]*|[^*\n]*:)\*\*)")
_RANGE_RE = re.compile(r"^\S-\S$")
_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
_HEAD_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_LIST_ITEM_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
# маркер пункта списка в начале сегмента записи внутри ячейки («Допустимый алфавит:<br>- Цифры<br>- …»;
# постановка «Точек» 03.12): один знак, за ним пробел и непустой текст — по форме, как у списка вне ячейки
_SEG_ITEM_RE = re.compile(r"^\s*[-*+•]\s+(?=\S)")
_PUA = 0xE000  # вырезанный символ в кавычках — знак частной области (не буква), номер — индекс
_PUA_N = 0xF000  # то же для кавычек не с одним знаком («`A-Z`»): отдельный блок, номер тот же
_PUA_RE = re.compile("[-]")


# отдельный символ с пояснением перед скобками («дефис (`-`)», «круглые скобки (`(`, `)`)»; решение
# владельца 02.12: оба порядка равнозначны): одна пара скобок верхнего уровня до конца элемента, в скобках
# только символы в кавычках по одному знаку, запятые и пробелы. По форме — голова не разбирается.
_SYMBOL_GLOSS_RE = re.compile(r"^[^()]*\(\s*[\ue000-\uefff](?:[\s,]*[\ue000-\uefff])*[\s,]*\)\s*$")


def _pua_index(ch: str) -> int:
    o = ord(ch)
    return o - (_PUA_N if o >= _PUA_N else _PUA)


def norm(s: str) -> str:
    """Сравнение имён: без регистра и пробелов."""
    return re.sub(r"\s+", "", s).casefold()


def _split_top(s: str, sep: str = ",") -> List[str]:
    out, depth, cur = [], 0, []
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return out


def _head(item: str) -> str:
    """Голова элемента — текст до первой скобки."""
    i = item.find("(")
    return item if i == -1 else item[:i]


def _sets_para(p: str) -> Optional["re.Match[str]"]:
    """Абзац о наборах: название записи в кавычках «Допустимый алфавит» и слова «наборы символов:»;
    совпадение — по словам «наборы символов:» (имена — за ними)."""
    if "«Допустимый алфавит»" not in p:
        return None
    return re.search(r"наборы символов:\s*", p)


def stray_sets_heading(readme_text: str) -> Optional[str]:
    """Абзац о наборах вне раздела «Обозначения» (подсказка к строке «перечень наборов не объявлен»;
    постановка «Точек» 03.12): текст заголовка, под которым абзац стоит; '' — абзац до первого заголовка;
    None — такого абзаца нет. Раздел «Обозначения» — от заголовка «Обозначения» любого уровня до
    заголовка не глубже; абзацы в нём не считаются. Блоки кода, комментарии и frontmatter не читаются."""
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), readme_text, flags=re.S)
    lines = text.splitlines()
    flags = code_line_flags(lines)
    start = frontmatter_end(lines)
    head = ""
    des_level: Optional[int] = None  # уровень открытого раздела «Обозначения»
    para: List[str] = []
    for ln, code in zip(lines[start:] + [""], flags[start:] + [False]):
        if code:
            continue
        m = _HEAD_RE.match(ln)
        if m or not ln.strip():
            if para and des_level is None and _sets_para(" ".join(para)):
                return head
            para = []
            if m:
                title = m.group(2).strip().strip("#").strip()
                level = len(m.group(1))
                if des_level is not None and level <= des_level:
                    des_level = None
                if des_level is None and title == "Обозначения":
                    des_level = level
                head = title
            continue
        para.append(ln.strip())
    return None


def declared_sets(readme_text: str) -> Optional[List[str]]:
    """Имена наборов из абзаца раздела «Обозначения» обзора модели данных; None — абзаца нет."""
    lines = readme_text.splitlines()
    flags = code_line_flags(lines)
    level = None
    para: List[str] = []
    paras: List[str] = []
    for ln, code in zip(lines[frontmatter_end(lines):], flags[frontmatter_end(lines):]):
        if code:
            continue
        m = _HEAD_RE.match(ln)
        if m:
            if level is not None and len(m.group(1)) <= level:
                break
            if level is None and m.group(2).strip().strip("#").strip() == "Обозначения":
                level = len(m.group(1))
            continue
        if level is None:
            continue
        if ln.strip():
            para.append(ln.strip())
        elif para:
            paras.append(" ".join(para))
            para = []
    if para and level is not None:
        paras.append(" ".join(para))
    for p in paras:
        m = _sets_para(p)
        if not m:
            continue
        rest = p[m.end():]
        e = _SENT_END_RE.search(rest)
        names = [n.strip() for n in _split_top(rest[:e.start()] if e else rest)]
        names = [n for n in names if n]
        if names:
            return names
    return None


def _record_text(line: str, start: int) -> str:
    """Текст записи до конца ячейки (неэкранированная «|») или строки."""
    rest = line[start:]
    if line.lstrip().startswith("|"):
        m = re.search(r"(?<!\\)\|", rest)
        if m:
            rest = rest[:m.start()]
    return rest


def _list_items(lines: List[str], flags: List[bool], i: int) -> List[str]:
    """Пункты списка глубже строки записи i — до первой строки не глубже записи или пустой."""
    indent = len(lines[i]) - len(lines[i].lstrip())
    out: List[str] = []
    for ln, code in zip(lines[i + 1:], flags[i + 1:]):
        if code or not ln.strip():
            break
        m = _LIST_ITEM_RE.match(ln)
        if not m or len(m.group(1)) <= indent:
            break
        out.append(m.group(2))
    return out


def elements(record: str) -> List[Tuple[str, bool, str]]:
    """Элементы записи: [(текст элемента, был ли текстом ссылки, текст для отчёта)]. Символы в кавычках
    вырезаны (знак частной области с номером); в тексте для отчёта возвращены."""
    s = _html.unescape(record)
    s = _MD_ESC_RE.sub(r"\1", s)
    quoted: List[str] = []

    def _cut(m):
        quoted.append(m.group(0))
        return chr((_PUA if len(m.group(0)) == 3 else _PUA_N) + len(quoted) - 1)

    s = _QUOTED_RE.sub(_cut, s)
    e = _SENT_END_RE.search(s)
    if e:
        s = s[:e.start()]
    out: List[Tuple[str, bool, str]] = []
    for seg in _BR_RE.split(s):
        stop = False
        seg = _SEG_ITEM_RE.sub("", seg, count=1)
        for el in _split_top(seg):
            if _LABEL_RE.match(el):
                stop = True  # подпись следом («Допустимые значения:») — конец записи
                break
            link = _LINK_RE.search(el)
            txt = _LINK_RE.sub(lambda m: m.group(1), el).strip().strip("*_").strip()
            if txt:
                shown = _PUA_RE.sub(lambda m: quoted[_pua_index(m.group(0))], txt)
                out.append((txt, bool(link), shown))
        if stop:
            break
    return out


def classify(el: str, declared: List[str]) -> str:
    """'skip' — не имя; 'ok' — имя из перечня; 'bad' — имя вне перечня."""
    head = _head(el).strip().rstrip(".").strip()
    if not re.search(r"[^\W\d_]", head):
        return "skip"
    if _RANGE_RE.match(head):
        return "skip"
    if norm(el) == norm(CANON_SILENT):
        return "skip"
    names = {norm(n) for n in declared}
    if norm(el) in names or norm(head) in names:
        return "ok"
    if _SYMBOL_GLOSS_RE.match(el):
        return "skip"
    return "bad"


def _records(text: str) -> List[str]:
    """Тексты записей «Допустимый алфавит» документа (вне блоков кода, комментариев, frontmatter)."""
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    lines = text.splitlines()
    flags = code_line_flags(lines)
    out: List[str] = []
    for i in range(frontmatter_end(lines), len(lines)):
        if flags[i]:
            continue
        ln = lines[i]
        for m in _RECORD_RE.finditer(ln):
            rec = _record_text(ln, m.end())
            if not re.sub(r"(?i)<br\s*/?>", "", rec).strip() and not ln.lstrip().startswith("|"):
                items = _list_items(lines, flags, i)
                rec = "<br>".join(items)
            out.append(rec)
    return out


def _overview(docs: Path, md: Path) -> Path:
    rel = md.relative_to(docs).parts
    root = docs / "srs" / "data-model" / "README.md"
    if len(rel) > 2 and rel[0] == "srs" and rel[1] != "data-model":
        part_dm = docs / "srs" / rel[1] / "data-model"
        if part_dm.is_dir():
            return part_dm / "README.md"
    return root


def _points_to_designations(text: str, overview: Path, md: Path) -> bool:
    """Ссылка на data-model/README.md обзора своей части с якорем раздела «Обозначения»."""
    for m in _LINK_RE.finditer(text):
        target = m.group(2).strip()
        path, _, anchor = target.partition("#")
        if not path.endswith("README.md") or "обозначения" not in anchor.casefold():
            continue
        try:
            if (md.parent / path).resolve() == overview.resolve():
                return True
        except OSError:
            continue
    return False


def check_charset_names(docs: Path) -> Tuple[List[str], Dict[str, int]]:
    """Строки отчёта (только ⚠ и ✓) и счёт для сдачи: записей, имён вне перечня, со ссылкой, частей без
    перечня, документов вне data-model с записью и без указателя на «Обозначения»."""
    cache: Dict[Path, Optional[List[str]]] = {}
    undeclared: Dict[Path, int] = {}
    outside: Dict[Path, list] = {}  # обзор части → [документов вне data-model с записью, без указателя]
    bad_rows: List[str] = []
    link_rows: List[str] = []
    cnt = {"records": 0, "bad": 0, "linked": 0, "undeclared_parts": 0, "outside_dm": 0,
           "outside_dm_no_pointer": 0}
    for md in _kit_md(docs):
        try:
            text = _fs.read_text(md, encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "лфавит" not in text:
            continue
        recs = [r for r in _records(text) if elements(r)]
        if not recs:
            continue
        cnt["records"] += len(recs)
        ov = _overview(docs, md)
        if "data-model" not in md.relative_to(docs).parts:
            cnt["outside_dm"] += 1
            outside.setdefault(ov, [0, []])[0] += 1
            if not _points_to_designations(text, ov, md):
                cnt["outside_dm_no_pointer"] += 1
                outside[ov][1].append(md.relative_to(docs).as_posix())
        if ov not in cache:
            try:
                cache[ov] = declared_sets(_fs.read_text(ov, encoding="utf-8", errors="replace"))
            except OSError:
                cache[ov] = None
        declared = cache[ov]
        if declared is None:
            undeclared[ov] = undeclared.get(ov, 0) + len(recs)
            continue
        bad: List[str] = []
        linked: List[str] = []
        for rec in recs:
            for el, is_link, shown in elements(rec):
                kind = classify(el, declared)
                if kind == "bad":
                    bad.append(shown)
                elif kind == "ok" and is_link:
                    linked.append(shown)
        rel = md.relative_to(docs).as_posix()
        ov_rel = ov.relative_to(docs).as_posix()
        if bad:
            cnt["bad"] += len(bad)
            uniq = list(dict.fromkeys(bad))
            bad_rows.append(f"   ⚠ {rel}: имя набора не из перечня: "
                            + "; ".join(f"«{x}»" for x in uniq) + f" (перечень — {ov_rel})")
        if linked:
            cnt["linked"] += len(linked)
            uniq = list(dict.fromkeys(linked))
            link_rows.append(f"   ⚠ {rel}: имя набора со ссылкой: " + "; ".join(f"«{x}»" for x in uniq)
                             + " — имя набора пишется текстом, без ссылки")
    if not cnt["records"]:
        return [], cnt
    cnt["undeclared_parts"] = len(undeclared)
    rows = []
    for ov, n in sorted(undeclared.items()):
        part, ov_rel = ov.relative_to(docs).parent.parent.as_posix(), ov.relative_to(docs).as_posix()
        try:
            stray = stray_sets_heading(_fs.read_text(ov, encoding="utf-8", errors="replace"))
        except OSError:
            stray = None
        if stray is None:
            rows.append(f"   ⚠ {part}: перечень наборов не объявлен — записей «Допустимый алфавит» {n}, "
                        f"абзаца в «Обозначениях» {ov_rel} нет; имена не сверялись")
        else:
            where = f"под заголовком «{stray}»" if stray else "до первого заголовка"
            rows.append(f"   ⚠ {part}: перечень наборов не объявлен — записей «Допустимый алфавит» {n}; "
                        f"абзац о наборах в {ov_rel} стоит вне раздела «Обозначения» ({where}) — нужен "
                        "раздел с заголовком «Обозначения»; имена не сверялись")
    # строка-указатель (доработка 2 «Точек» 02.12): только у части с объявленным перечнем — у части без
    # абзаца одна причина даёт одну строку «перечень наборов не объявлен»
    ptr_rows = [f"   ⚠ {ov.relative_to(docs).parent.parent.as_posix()}: документов вне data-model с записью "
                f"«Допустимый алфавит» {n}, без указателя на «Обозначения» {ov.relative_to(docs).as_posix()} "
                f"{len(miss)}: " + ", ".join(miss)
                for ov, (n, miss) in sorted(outside.items()) if miss and ov not in undeclared]
    cnt["pointer_rows"] = len(ptr_rows)
    head_ok = not (bad_rows or link_rows or rows or ptr_rows)
    mark = "✓" if head_ok else "⚠"
    head = (f"{mark} имена наборов символов («Допустимый алфавит»): записей {cnt['records']}, имён вне "
            f"перечня {cnt['bad']}, со ссылкой {cnt['linked']}, частей без перечня {len(undeclared)}, "
            f"частей с документами без указателя {len(ptr_rows)}")
    return [head] + rows + ptr_rows + bad_rows + link_rows, cnt
