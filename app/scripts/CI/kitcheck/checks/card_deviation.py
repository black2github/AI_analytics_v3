# app/scripts/CI/kitcheck/checks/card_deviation.py
# Слой: миграция
"""Заметка о санкционированном отклонении снимает названные шаг, раздел и строку таблицы
источника из сверки (решение владельца 2026-11-11; постановка прибору того же дня, КК 2.17,
страница 2166861005: шаг 0 и строка паспорта «Привилегии» относятся к другому методу).

Норма канона (reference.md, «Санкционированное отклонение от источника») описывает заметку в
карточке. Прибор читает только заметку с явным перечнем:

    Не перенесено как санкционированное отклонение, решение <кого> <дата>: шаг 0; раздел «X»;
    строка «Y». <свободный текст>

- Формула канона: «санкционированное отклонение», «решение» и дата (ГГГГ-ММ-ДД или ДД.ММ.ГГГГ)
  в одном абзаце вне блоков кода. Перечень — после первого «:» за датой, до первой «.» вне
  «…» (точка между цифрами — часть номера); элементы через «;»: «шаг N» / «шаг №N» /
  «шаги N, M», «раздел «X»», «строка «X»».
- Снятие — вырезкой из текста источника группы ДО всех сверок: строки названного фрагмента
  заменяются пустыми (число строк сохраняется), проверки о заметке не знают. Литерал, который
  есть вне снятого, остаётся в сверке сам собой; номера шагов не сдвигаются.
  Шаг — от объявления «Шаг N» до следующего объявления или заголовка верхнего уровня (тот же
  разбор, что у сверки тел шагов). Раздел — md-заголовок с этим именем (без номера, разметки,
  регистра и «:» на конце) до следующего заголовка того же или старшего уровня. Строка —
  строка HTML-таблицы (<tr>…</tr>, в том числе на нескольких строках файла) или pipe-таблицы,
  у которой текст первой ячейки без тегов, разметки, регистра и «:» на конце равен имени. Первая
  ячейка — номер строки или пусто: строка адресуется ещё и первой следующей ячейкой с названием
  (2026-12-16); адрес по номеру («строка «6»») действует. Имя стоит в нескольких строках или
  таблицах страницы — снимаются все, их число — в отчёте.
- Страницы карточки (2026-12-16): элемент ищется на главной; на главной нет — снимается с
  единственной дополнительной, где он есть, её название — в отчёте; есть на нескольких
  дополнительных — не снимается ничего, предупреждение называет страницы. Страница названа —
  «строка «Комментарий» страницы «<title>»», так же «шаг» и «раздел», — снимается только с неё;
  такой страницы у карточки нет — предупреждение.
- Абзац заметки «Не перенесено … санкционированное отклонение …» вырезается из текстов
  карточек группы перед сверкой: ни его «шаг 0», ни его цитаты потерю не закрывают.
- Видимость: на группу — строка «предупреждение: санкционированное отклонение …» с элементами
  как в заметке, числом вырезанных строк по каждому и числом исключённых литералов и теговых
  упоминаний; группа без ✗ получает знак ⚠ (selfcheck), гейт переносит строку предупреждением.
  Не найденный элемент, шаг заметки, присутствующий в карточке, заметка без перечня, даты или
  слова «решение» — отдельные предупреждения, по ним ничего не снимается.
- «Исправлено как санкционированное отклонение, решение <кого> <дата> …» (2026-12-16) читается у
  карточки модели данных: адрес исправленного — `ENT-NNN.«Атрибут»` в пунктах списка под абзацем
  или в самом абзаце после даты (до «:» пункта; дальше — пояснение). Из источника ничего не
  вырезается: потеря в строке НАЗВАННОГО атрибута становится предупреждением с текстом источника,
  остальные строки судятся как прежде. Переименованный атрибут — `ENT-NNN.«Новое»: в источнике
  «Прежнее»`: строка источника сверяется со строкой «Новое». Без даты или слова «решение» заметка
  ничего не снимает — предупреждение; дата и решение есть, адреса атрибута нет (исправлен
  заголовок, литерал вне таблицы атрибутов) — строка i, форма законная. У карточек других типов
  заметка не разбирается.
- Без заметки ничего не вызывается: отчёт прежний до байта.

Слой — миграция: снятие действует только на сверку с выгрузкой."""
import html as _html
import re
from typing import Dict, List, Optional, Tuple

from ..columns import is_row_number
from ..html import _fm_body
from ..md import code_line_flags

DEVIATION_PREFIX = "предупреждение: санкционированное отклонение"

_SANCTIONED_RE = re.compile(r"санкционированн\w*\s+отклонени", re.I)
_NOT_MOVED_RE = re.compile(r"не\s+перенесен", re.I)
_DECISION_RE = re.compile(r"(?<![\w-])решени", re.I)
_DATE_RE = re.compile(r"(?<![\d.-])(\d{4}-\d{2}-\d{2}|\d{2}\.\d{2}\.\d{4})(?![\d-])")
_EL_STEP_RE = re.compile(r"^шаг(?:и)?\s+(№?\s*\d+(?:\.\d+)*(?:\s*,\s*№?\s*\d+(?:\.\d+)*)*)$", re.I)
_EL_NAMED_RE = re.compile(r"^(раздел|строка)\s+«([^«»]+|[^«»]*(?:«[^«»]*»[^«»]*)+)»$", re.I)
# «строка «Комментарий» страницы «[Сервис] Заявка»» — страница названа явно
_EL_PAGE_RE = re.compile(r"^(.*?»|шаг.*?)\s+страницы\s+«([^«»]*(?:«[^«»]*»[^«»]*)*)»$", re.I)
_NUM_RE = re.compile(r"\d+(?:\.\d+)*")
_MD_HEAD_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_TR_RE = re.compile(r"<tr\b[^>]*>.*?</tr\s*>", re.I | re.S)
_CELL_RE = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]\s*>", re.I | re.S)


class Note:
    """Разобранная заметка: карточка, дата решения, элементы [(вид, значение, как записан)]."""

    def __init__(self, card: str, date: str, elements: List[Tuple[str, str, str]]):
        self.card, self.date, self.elements = card, date, elements


def _paragraphs(text: str) -> List[Tuple[int, int, str]]:
    """[(первая строка, последняя строка, текст)] абзацев вне блоков кода."""
    lines = text.splitlines()
    flags = code_line_flags(lines)
    out: List[Tuple[int, int, str]] = []
    start: Optional[int] = None
    for i, ln in enumerate(lines + [""]):
        inside = i < len(lines) and not flags[i] and ln.strip() != ""
        if inside and start is None:
            start = i
        elif not inside and start is not None:
            out.append((start, i - 1, " ".join(x.strip() for x in lines[start:i])))
            start = None
    return out


def _is_removal_note(par: str) -> bool:
    return bool(_SANCTIONED_RE.search(par) and _NOT_MOVED_RE.search(par))


def _list_text(par: str, date_end: int) -> Optional[str]:
    """Перечень: после первого «:» за датой до первой «.» вне «…» (точка между цифрами — номер)."""
    colon = par.find(":", date_end)
    if colon < 0:
        return None
    depth, buf = 0, []
    s = par[colon + 1:]
    for k, ch in enumerate(s):
        if ch == "«":
            depth += 1
        elif ch == "»":
            depth = max(0, depth - 1)
        elif ch == "." and depth == 0 and not (k > 0 and s[k - 1].isdigit()
                                                and k + 1 < len(s) and s[k + 1].isdigit()):
            return "".join(buf)
        buf.append(ch)
    return "".join(buf)


def _split_page(raw: str) -> Tuple[str, Optional[str]]:
    """Элемент перечня → (элемент без страницы, название страницы или None)."""
    m = _EL_PAGE_RE.match(raw)
    return (m.group(1), m.group(2).strip()) if m else (raw, None)


def _split_list(lst: str) -> List[str]:
    """Элементы перечня через «;» вне «…»."""
    out, depth = [""], 0
    for ch in lst:
        depth = depth + 1 if ch == "«" else max(0, depth - 1) if ch == "»" else depth
        if ch == ";" and depth == 0:
            out.append("")
        else:
            out[-1] += ch
    return out


def parse_note(par: str) -> Optional[Tuple[str, List[Tuple[str, str, str]]]]:
    """(дата, элементы) или None — заметка без формулы, даты, слова «решение» или перечня."""
    if not (_SANCTIONED_RE.search(par) and _DECISION_RE.search(par)):
        return None
    dm = _DATE_RE.search(par)
    if not dm:
        return None
    lst = _list_text(par, dm.end())
    if not lst or not lst.strip():
        return None
    els: List[Tuple[str, str, str]] = []
    for raw in (x.strip() for x in _split_list(lst)):
        if not raw:
            continue
        element = _split_page(raw)[0]
        ms = _EL_STEP_RE.match(element)
        if ms:
            els.extend(("шаг", n, raw) for n in _NUM_RE.findall(ms.group(1)))
            continue
        mn = _EL_NAMED_RE.match(element)
        if mn:
            els.append((mn.group(1).lower(), mn.group(2).strip(), raw))
            continue
        return None   # нераспознанный элемент — перечень не разобран, ничего не снимается
    return (dm.group(1), els) if els else None


def find_notes(cards: List[Tuple[str, str]]) -> Tuple[List[Note], List[str]]:
    """(заметки с перечнем, предупреждения о заметках без перечня) по текстам карточек группы."""
    notes: List[Note] = []
    warns: List[str] = []
    for name, text in cards:
        for _a, _b, par in _paragraphs(text):
            if not _is_removal_note(par):
                continue
            parsed = parse_note(par)
            if parsed is None:
                warns.append(f"предупреждение: заметка об отклонении без перечня — из сверки ничего "
                             f"не снято ({name}: «{par[:90]}…»; форма: «Не перенесено как "
                             "санкционированное отклонение, решение <кого> <дата>: шаг N; раздел "
                             "«X»; строка «Y». …»)")
                continue
            notes.append(Note(name, parsed[0], parsed[1]))
    return notes, warns


_CORRECTED_RE = re.compile(r"исправлен", re.I)
_ATTR_ADDRESS_RE = re.compile(
    r"([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+(?:\.\d+)*)(?:\s[^\]«»]*\]\([^)]*\))?\s*\.\s*"
    r"«([^«»]*(?:«[^«»]*»[^«»]*)*)»")
# переименованный атрибут: прежнее название — в пояснении пункта, «в источнике «X»»
_SOURCE_NAME_RE = re.compile(r"в источнике\s*[-–—:]?\s*«([^«»]*(?:«[^«»]*»[^«»]*)*)»", re.I)
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-+*]|\d+[.)])\s+")


class Correction:
    """Исправленный атрибут: карточка с заметкой, ID, название, дата решения; source_names —
    названия источника, если атрибут переименован."""

    def __init__(self, card: str, date: str, card_id: str, attr: str, source_names=()):
        self.card, self.date, self.card_id, self.attr = card, date, card_id, attr
        self.source_names = tuple(source_names)

    def warning(self, source_text: str) -> str:
        return (f"{DEVIATION_PREFIX} (решение {self.date}, {self.card}): исправлено "
                f"{self.card_id}.«{self.attr}»; в источнике: «{source_text[:200]}»")


class Corrections:
    """Исправленные атрибуты карточек группы; `of` — исправление строки источника по названию."""

    def __init__(self, items: List[Correction], keys_of):
        self._keys_of = keys_of
        self._by_key = {}
        for c in items:
            for name in (c.attr,) + c.source_names:
                for k in keys_of(name):
                    self._by_key.setdefault(k, c)

    def __bool__(self) -> bool:
        return bool(self._by_key)

    def of(self, title: str) -> Optional[Correction]:
        return next((self._by_key[k] for k in self._keys_of(title) if k in self._by_key), None)


def _is_correction_note(par: str) -> bool:
    return bool(_SANCTIONED_RE.search(par) and _CORRECTED_RE.search(par)
                and not _NOT_MOVED_RE.search(par))


def _before_colon(item: str) -> str:
    """Адресная часть пункта — до первого «:» вне «…»."""
    depth = 0
    for k, ch in enumerate(item):
        if ch == "«":
            depth += 1
        elif ch == "»":
            depth = max(0, depth - 1)
        elif ch == ":" and depth == 0:
            return item[:k]
    return item


def _correction_spans(text: str) -> List[Tuple[int, int, str, List[str]]]:
    """[(первая строка, последняя строка, абзац, пункты списка под ним)] заметок об исправлении."""
    pars = _paragraphs(text)
    lines = text.splitlines()
    out: List[Tuple[int, int, str, List[str]]] = []
    for n, (a, b, _par) in enumerate(pars):
        head = [ln for ln in lines[a:b + 1]]
        cut = next((i for i, ln in enumerate(head) if _LIST_ITEM_RE.match(ln)), len(head))
        par = " ".join(x.strip() for x in head[:cut])
        if not _is_correction_note(par):
            continue
        tail, end = head[cut:], b
        if not tail:
            # список отделён пустой строкой; пункты могут идти и вразрядку
            for a2, b2, _p in pars[n + 1:]:
                if not _LIST_ITEM_RE.match(lines[a2]):
                    break
                tail, end = tail + lines[a2:b2 + 1], b2
        items: List[str] = []
        for ln in tail:
            if _LIST_ITEM_RE.match(ln):
                items.append(_LIST_ITEM_RE.sub("", ln).strip())
            elif items:
                items[-1] += " " + ln.strip()
        out.append((a, end, par, items))
    return out


def find_corrections(cards: List[Tuple[str, str]], own_ids) -> Tuple[List[Correction], List[str]]:
    """(исправленные атрибуты карточек own_ids, строки отчёта о заметках, которые ничего не снимают:
    без даты или слова «решение» — предупреждение, без адреса атрибута — i) по текстам карточек
    [(имя, текст)]."""
    out: List[Correction] = []
    warns: List[str] = []
    for name, text in cards:
        for _a, _b, par, items in _correction_spans(text):
            dm = _DATE_RE.search(par)
            parts = items or ([x for x in par[dm.end():].split(";")] if dm else [])
            found = []
            for x in parts:
                head = _before_colon(x) if items else x
                where = [m.groups() for m in _ATTR_ADDRESS_RE.finditer(head)]
                # прежнее название относится к адресу, только когда адрес в пункте один
                old = _SOURCE_NAME_RE.findall(x[len(head):]) if len(where) == 1 else []
                found += [(i, attr, old) for i, attr in where]
            if not (dm and _DECISION_RE.search(par)):
                warns.append(f"предупреждение: заметка об исправлении без даты или слова «решение» — "
                             f"ничего не снято ({name}: «{par[:90]}…»)")
                continue
            if not found:
                warns.append(f"i заметка об исправлении: адреса атрибута нет, из сверки ничего не снято "
                             f"({name}: «{par[:90]}…»)")
                continue
            out += [Correction(name, dm.group(1), i, attr, old) for i, attr, old in found if i in own_ids]
    return out, warns


def blank_corrections(text: str) -> str:
    """Заметки об исправлении — пустыми строками: цитата источника в заметке потерю не закрывает."""
    spans = _correction_spans(text)
    if not spans:
        return text
    lines = text.split("\n")
    for a, b, _p, _i in spans:
        for i in range(a, b + 1):
            lines[i] = "\r" if lines[i].endswith("\r") else ""
    return "\n".join(lines)


def blank_notes(text: str) -> str:
    """Абзацы заметок «Не перенесено … санкционированное отклонение …» — пустыми строками."""
    pars = [(a, b) for a, b, par in _paragraphs(text) if _is_removal_note(par)]
    if not pars:
        return text
    lines = text.split("\n")
    for a, b in pars:
        for i in range(a, b + 1):
            lines[i] = "\r" if lines[i].endswith("\r") else ""
    return "\n".join(lines)


def _plain_name(v: str) -> str:
    v = _html.unescape(re.sub(r"<[^>]+>", " ", v))
    v = re.sub(r"\*\*|__|`", "", v)
    v = re.sub(r"^\s*\d+(?:\.\d+)*\.?\s+", "", v)
    return re.sub(r"\s+", " ", v).strip().rstrip(":").strip().casefold()


def _body_start(text: str) -> int:
    body = _fm_body(text)
    return text[:len(text) - len(body)].count("\n") if body and text.endswith(body) else 0


def _step_spans(lines: List[str], start: int) -> Dict[str, List[Tuple[int, int]]]:
    from .card_steps import _STEP_DECL_RE, _TOP_HEADING_RE
    spans: Dict[str, List[Tuple[int, int]]] = {}
    cur: Optional[str] = None
    first = 0
    for i in range(start, len(lines) + 1):
        ln = lines[i] if i < len(lines) else None
        m = _STEP_DECL_RE.match(ln) if ln is not None else None
        top = ln is not None and _TOP_HEADING_RE.match(ln)
        if cur is not None and (ln is None or m or top):
            spans.setdefault(cur, []).append((first, i - 1))
            cur = None
        if m:
            cur, first = m.group(1), i
    return spans


def _section_spans(lines: List[str], start: int, name: str) -> List[Tuple[int, int]]:
    out: List[Tuple[int, int]] = []
    for i in range(start, len(lines)):
        m = _MD_HEAD_RE.match(lines[i])
        if not m or _plain_name(m.group(2)) != name:
            continue
        lvl, j = len(m.group(1)), i + 1
        while j < len(lines):
            mj = _MD_HEAD_RE.match(lines[j])
            if mj and len(mj.group(1)) <= lvl:
                break
            j += 1
        out.append((i, j - 1))
    return out


def _row_names(cells: List[str]) -> set:
    """Имена, по которым строку называет заметка: первая ячейка и, если она — номер строки или
    пуста, первая следующая ячейка с текстом, который не номер."""
    plain = [_plain_name(c.strip()) for c in cells]      # « 5 » — имя «5», а не номер перед пустотой
    names = set(plain[:1])
    if plain and is_row_number(plain[0]):
        names.add(next((p for p in plain[1:] if not is_row_number(p)), plain[0]))
    return names - {""}


def _row_spans(text: str, start: int, name: str) -> List[Tuple[int, int, int, int]]:
    """[(смещение начала, смещение конца, первая строка, последняя строка)] строк таблиц."""
    out = []
    off0 = sum(len(x) + 1 for x in text.split("\n")[:start])
    for m in _TR_RE.finditer(text, off0):
        if name in _row_names(_CELL_RE.findall(m.group(0))):
            out.append((m.start(), m.end(), text.count("\n", 0, m.start()),
                        text.count("\n", 0, m.end())))
    for i, ln in enumerate(text.split("\n")):
        if i < start or not ln.lstrip().startswith("|"):
            continue
        cells = ln.strip().strip("|").split("|")
        if name in _row_names(cells):
            off = sum(len(x) + 1 for x in text.split("\n")[:i])
            out.append((off, off + len(ln.rstrip("\r")), i, i))
    return out


def _counts(orig: str, pruned: str) -> Tuple[int, int]:
    from .card_clean import source_tag_mentions
    from .card_source import _quoted_occurrences
    lit = ({v for _m, v, _s, _e in _quoted_occurrences(orig)}
           - {v for _m, v, _s, _e in _quoted_occurrences(pruned)})
    men = set(source_tag_mentions(orig)) - set(source_tag_mentions(pruned))
    return len(lit), len(men)


class _Page:
    """Страница источника, из которой заметка снимает названное: строки вырезаются пустыми."""

    def __init__(self, key, text: str):
        from .card_source import _frontmatter_title
        self.key, self.text = key, text
        self.title = (_frontmatter_title(text) or "").strip()
        self._start = _body_start(text)
        self._lines = text.split("\n")
        self._steps = _step_spans(self._lines, self._start)

    def cut(self, kind: str, value: str, dry: bool = False) -> int:
        """Число непустых строк названного элемента; dry — только сосчитать."""
        if kind == "строка":
            cur, n = "\n".join(self._lines), 0
            for s, e, _a, _b in sorted(_row_spans(cur, self._start, _plain_name(value)), reverse=True):
                n += sum(1 for x in cur[s:e].split("\n") if x.strip())
                cur = cur[:s] + "\n" * cur.count("\n", s, e) + cur[e:]
            if not dry:
                self._lines = cur.split("\n")
            return n
        spans = (self._steps.get(value, []) if kind == "шаг"
                 else _section_spans(self._lines, self._start, _plain_name(value)))
        n = 0
        for a, b in spans:
            for i in range(a, b + 1):
                n += self._lines[i].strip() != ""
                if not dry:
                    self._lines[i] = ""
        return n

    def take_counts(self) -> Tuple[int, int]:
        """(литералов, теговых упоминаний), снятых с прошлого вызова."""
        now = "\n".join(self._lines)
        counts = _counts(self.text, now) if now != self.text else (0, 0)
        self.text = now
        return counts


def _title_name(title: str) -> str:
    return re.sub(r"[\"“”„«»]", "", _plain_name(title))


def _page_of(main: _Page, extras: List[_Page], kind: str, value: str, named: Optional[str]
             ) -> Tuple[Optional[_Page], str]:
    """(страница, из которой снимать; причина, если снимать не с чего).

    Страница названа в заметке — только она. Иначе главная; на главной элемента нет — единственная
    дополнительная, где он есть. На нескольких дополнительных — ничего: одноимённые строки разных
    страниц («Комментарий», «Код») — разные атрибуты, решение об одном другой не снимает."""
    if named is not None:
        same = [p for p in [main] + extras if p.title and _title_name(p.title) == _title_name(named)]
        if not same:
            return None, (f"страницы «{named}» у карточки нет, ничего не снято; страницы карточки: "
                          + "; ".join(f"«{p.title}»" for p in [main] + extras))
        if len(same) > 1:
            return None, f"страниц с названием «{named}» у карточки {len(same)}, ничего не снято"
        return same[0], ""
    if not extras or main.cut(kind, value, dry=True):
        return main, ""
    found = [p for p in extras if p.cut(kind, value, dry=True)]
    if len(found) > 1:
        return None, ("есть на нескольких дополнительных страницах, ничего не снято: "
                      + "; ".join(f"«{p.title}»" for p in found)
                      + " — назовите страницу: «… страницы «<название>»»")
    return (found[0] if found else main), ""


def apply_notes_to_pages(src_text: str, cards: List[Tuple[str, str]], card_steps: Optional[set] = None,
                         pages: Optional[list] = None) -> Tuple[str, List[str], bool, dict]:
    """apply_notes для всех страниц карточки (2026-12-16): pages — [(ключ, текст)] дополнительных
    страниц; четвёртое значение — {ключ: текст без снятого} изменённых дополнительных."""
    notes, report = find_notes(cards)
    if not notes:
        return src_text, report, False, {}
    main = _Page(None, src_text)
    extras = [_Page(key, text) for key, text in pages or []]
    changed: dict = {}
    removed_any = False
    for note in notes:
        done: List[str] = []
        for kind, value, raw in note.elements:
            if kind == "шаг" and card_steps and value in card_steps:
                report.append(f"предупреждение: заметка об отклонении ({note.card}): шаг {value} "
                              "есть в карточке — заметка устарела, шаг сверяется как прежде")
                continue
            page, why = _page_of(main, extras, kind, value, _split_page(raw)[1])
            if page is None:
                report.append(f"предупреждение: заметка об отклонении ({note.card}): «{raw}» — {why}")
                continue
            cut = page.cut(kind, value)
            if cut:
                where = "" if page is main else f"доп. страница «{page.title}», "
                done.append(f"{raw} ({where}строк источника {cut})")
                if page is not main:
                    changed[page.key] = page
            else:
                report.append(f"предупреждение: заметка об отклонении ({note.card}): «{raw}» — в "
                              "источнике не найдено, по этому элементу ничего не снято")
        if done:
            removed_any = True
            counts = [p.take_counts() for p in [main] + extras]
            report.append(f"{DEVIATION_PREFIX} (решение {note.date}, {note.card}): снято из сверки — "
                          + "; ".join(done)
                          + f"; исключено литералов {sum(c[0] for c in counts)}, "
                          f"теговых упоминаний {sum(c[1] for c in counts)}")
    return main.text, report, removed_any, {k: p.text for k, p in changed.items()}


def apply_notes(src_text: str, cards: List[Tuple[str, str]], card_steps: Optional[set] = None
                ) -> Tuple[str, List[str], bool]:
    """(источник без снятого, строки отчёта, снято ли что-нибудь). cards — [(имя, текст)]
    карточек группы; card_steps — номера шагов, объявленных в карточках группы (без заметок):
    шаг заметки, присутствующий в карточке, — предупреждение «заметка устарела»."""
    return apply_notes_to_pages(src_text, cards, card_steps)[:3]
