# app/scripts/CI/kitcheck/checks/card_model.py
# Слой: миграция
"""Сверка карточки модели данных со страницей источника в записи чистовика (2026-12-16).

Шаблон `data-model.md` и нотация техбука (§2, §7) меняют запись, а не содержание: номер строки не
переносится, «Обязательность / Уникальность» — две колонки, `<Атрибут>` пишется
`ENT-NNN.«Атрибут»`, ссылка на страницу сущности — ссылкой на её карточку с ID. Здесь — сравнение,
для которого обе записи равны, и сверка того, что равенство текста не показывает:

- `ModelText.covers` — фрагмент источника есть в карточках в записи чистовика. `<X>` без сущности
  равно `ENT-NNN.«X»`, названная сущность сверяется: ссылка источника, ведущая на страницу, равна
  ссылке карточки, у которой эта страница стоит в `confluence_page_ids`; страница не принадлежит ни
  одной карточке — равны названия без тега сервиса. `==` равно `=`. Имя атрибута — целиком.
- `check_attribute_rows` — строка атрибута карточки находится по названию: обязательность и
  уникальность равны частям составной ячейки источника, реквизит условия приписан той же сущности.
  Колонки источника — составная «Обязательность / Уникальность» или две раздельные; заголовок группы
  реквизитов атрибутом не считается. Одноимённых строк на странице больше, чем в карточке, — потеря.
- `same_names_of_pages` — тот же счёт в сумме страниц карточки: предупреждение.
- `blocks_not_inside` — то же для ячеек, которых сторож тяжёлых ячеек не нашёл в таблицах карточки:
  блок засчитывается и внутри более длинного элемента, целиком и по границе.
- `lost_passport_blocks` — абзацы и пункты ячейки паспорта, которых нет среди элементов карточки.

Слов источника и названий сервисов здесь нет: признаки — заголовок колонки, адрес страницы, форма
записи."""
import html as _html
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, FrozenSet, List, NamedTuple, Optional, Set, Tuple
from urllib.parse import unquote

from .. import fs as _fs
from ..columns import (
    _is_section_row, is_number_column, is_pair_column, is_row_number, is_uniqueness_column,
    obligation_title
)
from ..html import (
    BeautifulSoup, _BR_RE, _fm_head, _norm_cell, _title_key, cell_text, expand_grid,
    find_top_tables, link_spans, parse_md_tables, protect_token_tags
)
from ..md import (
    _HTML_TAG_BODY_RE, blank_code, frontmatter_split, strip_html_comments, table_cells
)
from .card_passport import _card_elements, _has_element, _point_key, _shown_block
from .card_source import (
    _COVER_EXAMPLE_RE, _COVER_SPLIT_RE, _cmp_text, _fold_homoglyphs, _frontmatter_title,
    pair_tail, pair_value, split_pair
)

# служебные знаки сравнения (частная область Юникода — в текстах не встречаются)
_AO, _AC = "\ue001", "\ue002"                      # границы имени атрибута
_LO, _LM, _LC = "\ue003", "\ue005", "\ue004"       # ссылка на карточку: ID, название, конец
_PO, _PC, _FREE = "\ue010", "\ue011", "\ue012"     # метка ссылки источника; атрибут без сущности

_ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+(?:\.\d+)*"
_LABEL_ID_RE = re.compile(rf"^\s*({_ID})(?:\.?\s+(.*))?$", re.S)
_BARE_REF_RE = re.compile(rf"(?<![\w-])({_ID})\s*\.\s*(?=«)")
_QUOTED_NAME_RE = re.compile(r"«([^«»]*(?:«[^«»]*»[^«»]*)*)»")
_ANGLE_RE = re.compile(r"\\?<(?![/!])([^<>\n]+?)\\?>")
_TAG_RE = re.compile(r"\[[^\[\]]+\]")
_QUOTES_RE = re.compile(r"[\"“”„«»]")
_DASH_RE = re.compile(r"[–—−]")
_PAGE_URL_RE = re.compile(r"(?:pageId=|/pages/)(\d+)")


def _squash(text: str) -> str:
    """Общая часть нормальной формы: разметка, регистр, тире, `==`, двойники и пробелы сняты."""
    t = _DASH_RE.sub("-", _norm_cell(text))
    return _fold_homoglyphs(t.replace("==", "=")).replace(" ", "")


def _name(text: str) -> str:
    """Имя атрибута или сущности: без кавычек внутри."""
    return _squash(_QUOTES_RE.sub("", text))


# ── адрес ссылки источника → карточка ──

class Targets:
    """Страница по адресу ссылки источника и ID карточек, у которых она в confluence_page_ids."""

    def __init__(self, source_path: Optional[Path] = None,
                 page_cards: Optional[Dict[str, Set[str]]] = None):
        self.base = Path(source_path).parent if source_path is not None else None
        self.page_cards = page_cards or {}
        self._seen: Dict[str, Optional[str]] = {}

    def page(self, href: str) -> Optional[str]:
        if href not in self._seen:
            self._seen[href] = self._page(href)
        return self._seen[href]

    def _page(self, href: str) -> Optional[str]:
        m = _PAGE_URL_RE.search(href)
        if m:
            return m.group(1)
        path = href.split("#", 1)[0].strip()
        if self.base is None or not path.endswith(".md") or "://" in path:
            return None
        for variant in dict.fromkeys((path, unquote(path), re.sub(r"\\(\W)", r"\1", path))):
            target = os.path.abspath(os.path.join(str(self.base), variant))
            if os.name == "nt" and not target.startswith("\\\\?\\"):
                target = "\\\\?\\" + target       # имена страниц длиннее предела пути Windows
            try:
                head = _fm_head(_fs.read_text(target, encoding="utf-8", errors="replace"))
            except (OSError, ValueError):
                continue
            m = re.search(r"^confluence_page_id:\s*['\"]?(\d+)", head, re.M)
            return m.group(1) if m else None
        return None

    def cards(self, href: str) -> Set[str]:
        page = self.page(href)
        return self.page_cards.get(page, set()) if page else set()


# ── карточка в записи для сравнения ──

@_fs.memoize()
def _card_canon(text: str) -> str:
    """Текст карточки: ссылки и `ENT-NNN.` — с ID карточки, имена в «…» и <…> — с границами."""
    out: List[str] = []
    for ln in text.splitlines():
        pos, buf = 0, []
        for start, end, label, _url in link_spans(ln):
            m = _LABEL_ID_RE.match(label)
            buf.append(ln[pos:start])
            buf.append(f"{_LO}{m.group(1)}{_LM}{_QUOTES_RE.sub('', m.group(2) or '')}{_LC}"
                       if m else label)
            pos = end
        s = "".join(buf) + ln[pos:]
        s = _BARE_REF_RE.sub(lambda m: f"{_LO}{m.group(1)}{_LM}{_LC}.", s)
        s = _QUOTED_NAME_RE.sub(
            lambda m: _AO + _QUOTES_RE.sub("", m.group(1)) + _AC, s)
        s = _ANGLE_RE.sub(
            lambda m: m.group(0) if _HTML_TAG_BODY_RE.fullmatch(m.group(1))
            else _AO + _QUOTES_RE.sub("", m.group(1)) + _AC, s)
        out.append(_squash(_QUOTES_RE.sub("", s)))
    return "\n".join(out)


# ── источник: ячейка с метками ссылок и имён ──

class _Link(NamedTuple):
    cards: Set[str]
    tag: str
    name: str


class _Marked:
    """Ячейка источника с метками: ссылки пронумерованы, `<X>` — имя атрибута с границами."""

    def __init__(self, cell: str, targets: Targets):
        self.links: List[_Link] = []
        self.shown: Dict[str, str] = {}      # имя атрибута в записи для сравнения → как в источнике
        pos, buf = 0, []
        for start, end, label, url in link_spans(cell):
            label = label.replace("\\[", "[").replace("\\]", "]")
            m = re.match(r"\s*((?:\[[^\[\]]+\]\s*)+)(?=\S)", label)
            buf.append(cell[pos:start])
            buf.append(f"{_PO}{len(self.links)}{_PC}")
            self.links.append(_Link(
                {c.upper() for c in targets.cards(url)},
                _squash(m.group(1)) if m else "", _name(label[m.end():] if m else label)))
            pos = end
        self._raw_labels = [lb for _s, _e, lb, _u in link_spans(cell)]
        text = _html.unescape("".join(buf) + cell[pos:])
        # «ссылка <X>» и «ссылка. <X>» — реквизит названной сущности
        text = re.sub(rf"{_PC}([\"“”»]?)\s*\.?\s*(?=\\?<)", lambda m: _PC + m.group(1) + ".", text)

        def attr(m: "re.Match[str]") -> str:
            if _HTML_TAG_BODY_RE.fullmatch(m.group(1)):
                return m.group(0)
            inner = re.sub(rf"{_PO}(\d+){_PC}", lambda k: self._raw_labels[int(k.group(1))],
                           m.group(1))
            head = text[:m.start()]
            self.shown.setdefault(re.sub(r"\[[^\]]*\]", "", _name(inner)), inner.strip())
            named = re.search(rf"{_PC}[\"“”»]?\.$", head) is not None
            return ("" if named else _FREE) + _AO + _name(inner) + _AC
        self.text = _ANGLE_RE.sub(attr, text)

    def refs(self) -> List[Tuple[Optional[_Link], str]]:
        """[(ссылка на сущность или None, имя атрибута)] реквизитов ячейки."""
        out: List[Tuple[Optional[_Link], str]] = []
        for m in re.finditer(rf"(?:{_PO}(\d+){_PC}[\"“”»]?\.|{_FREE}){_AO}([^{_AC}]*){_AC}", self.text):
            out.append((self.links[int(m.group(1))] if m.group(1) is not None else None, m.group(2)))
        return out

    def pattern(self, piece: str) -> str:
        """Шаблон поиска фрагмента в записи карточки."""
        out: List[str] = []
        i, tagged = 0, False
        while i < len(piece):
            ch = piece[i]
            if ch == _PO:
                j = piece.index(_PC, i)
                ln = self.links[int(piece[i + 1:j])]
                name = re.escape(ln.name)
                tag = f"(?:{re.escape(ln.tag)})?" if ln.tag else ""
                # название страницы карточка вправе взять в «…» (§7, имя вне ссылки)
                out.append(f"[{_AO}{_AC}]?")
                if ln.cards:
                    ids = "|".join(re.escape(_squash(c)) for c in sorted(ln.cards))
                    out.append(f"(?:{_LO}(?:{ids}){_LM}[^{_LC}]*{_LC}|(?<!{_LM}){tag}{name})")
                else:
                    out.append(f"(?:{_LO}[^{_LM}]*{_LM})?{tag}{name}{_LC}?")
                out.append(f"[{_AO}{_AC}]?")
                i = j + 1
                continue
            if ch == _FREE:
                out.append(rf"(?:{_LO}[^{_LC}]*{_LC}\.)?")
            elif ch == _AO:
                j = piece.index(_AC, i)
                name = piece[i + 1:j]
                tag = "" if name.startswith("[") else r"(?:\[[^\]]*\])?"
                # тег внутри имени («ID "[Тег] Сущность"») источник пишет не всегда
                inner = re.escape(name) if "[" in name else _tags_allowed(name)
                out.append(_AO + tag + inner + _AC)
                i = j + 1
                continue
            elif ch == '"':
                out.append(f"[{_AO}{_AC}]?")
            elif ch == "[" and _TAG_RE.match(piece, i):
                m = _TAG_RE.match(piece, i)
                out.append(f"(?:{re.escape(m.group(0))}|{_LO}[^{_LM}]*{_LM})")
                tagged = True
                i = m.end()
                continue
            else:
                if tagged and not ch.isalnum():
                    out.append(f"{_LC}?")
                out.append(re.escape(ch))
            i += 1
        if tagged:
            out.append(f"{_LC}?")
        return "".join(out)


def _tags_allowed(name: str) -> str:
    """Имя, внутри которого карточка вправе дописать тег сервиса перед словом: тег ставится
    только один и только там, где начинается слово (граница слова в слитной записи не видна —
    допускается любое место, но сам текст имени обязан совпасть целиком)."""
    tag = rf"(?:\[[^\]{_AO}{_AC}]*\])?"
    return "".join((tag if k else "") + re.escape(c) for k, c in enumerate(name))


def _pieces(marked_chunk: str) -> List[str]:
    """Фрагменты ячейки между <br> по границам предложений и «:» — нарезка та же, что у сторожа
    полноты ячеек; хвост-пример отрезан, слишком короткое не сверяется."""
    t = _DASH_RE.sub("-", _norm_cell(re.sub(r"[“”„«»]", '"', marked_chunk)))
    t = _COVER_EXAMPLE_RE.sub("", t)
    out = []
    for part in _COVER_SPLIT_RE.split(t):
        part = _fold_homoglyphs(part.replace("==", "=")).replace(" ", "").strip('.,;:-')
        if part:
            out.append(part)
    return out


def _has_notation(raw: str) -> bool:
    return ("=" in raw or bool(link_spans(raw))
            or any(not _HTML_TAG_BODY_RE.fullmatch(m.group(1)) for m in _ANGLE_RE.finditer(raw)))


class ModelText:
    """Карточки модели данных в записи для сравнения и адреса ссылок источника."""

    def __init__(self, texts: List[str], targets: Targets):
        self.targets = targets
        self._canon = "\n".join(_card_canon(strip_html_comments(t)) for t in texts)
        self._hits: Dict[str, bool] = {}

    def _found(self, pattern: str) -> bool:
        if pattern not in self._hits:
            self._hits[pattern] = re.search(pattern, self._canon) is not None
        return self._hits[pattern]

    def covers(self, raw: str) -> bool:
        """Все фрагменты текста источника (ячейка или её часть между <br>) есть в карточках. Текст
        без ссылки, `<X>` и сравнения чистовик записывает так же — для него второй записи нет."""
        return _has_notation(raw) and not self.lost(raw)

    def lost(self, raw: str) -> List[str]:
        return [p for chunk in _BR_RE.split(raw) for p in self._lost_in(chunk)]

    def _lost_in(self, chunk: str) -> List[str]:
        mk = _Marked(chunk, self.targets)
        return [p for p in _pieces(mk.text) if not self._found(mk.pattern(p))]


# ── строки атрибутов ──

class AttrRow(NamedTuple):
    name: str                     # ключ названия
    title: str                    # название как записано
    pair: Tuple[Optional[str], Optional[str]]   # обязательность, уникальность карточки
    line: str                     # строка карточки в записи для сравнения
    raw: str                      # строка карточки как записана
    other: Tuple[str, ...] = ()   # ключи прочих имён строки: техническое, физическое имя
    table: FrozenSet[str] = frozenset()   # названия всех строк той же таблицы карточки


def _name_columns(hdr: List[str]) -> List[int]:
    """Колонки названия атрибута; колонок бывает несколько (русское и техническое название,
    название под объединённой шапкой с подномером)."""
    return [i for i, k in enumerate(_title_key(h) for h in hdr)
            if any(w in k for w in ("атрибут", "наимен", "назван", "поле"))
            and "бд" not in k and not is_pair_column(hdr[i])]


def _row_names(hdr: List[str], row: List[str]) -> List[str]:
    """Названия атрибута в строке источника — без подномеров («5.1») и повторов."""
    return list(dict.fromkeys(row[i] for i in _name_columns(hdr)
                              if i < len(row) and not is_row_number(row[i])))


def attr_keys(title: str) -> List[str]:
    """Ключи названия атрибута: как записано, первая строка, без тегов сервиса."""
    first = _BR_RE.split(title)[0]
    return list(dict.fromkeys((_attr_key(title), _attr_key(first), _bare_key(_attr_key(first)))))


def _attr_key(title: str) -> str:
    t = _CARD_ID_IN_LINK_RE.sub("[", title)
    return re.sub(r"[\"'“”„«»]", "", _cmp_text(t))


_CARD_ID_IN_LINK_RE = re.compile(rf"\[{_ID}\.?\s+")


def _bare_key(key: str) -> str:
    """Название без тегов сервиса — второй заход, если полное не нашлось."""
    return re.sub(r"\s+", " ", re.sub(r"\[[^\[\]]*\]", " ", key)).strip()


@_fs.memoize(copy=list)
def card_attr_rows(text: str) -> List[AttrRow]:
    """Строки таблиц атрибутов карточки: таблица с колонкой названия и колонкой обязательности."""
    out: List[AttrRow] = []
    for hdr, rows in parse_md_tables(strip_html_comments(text)):
        cols = _name_columns(hdr)
        keys = [_title_key(h) for h in hdr]
        phys = next((i for i, k in enumerate(keys) if "физ" in k), None)
        both = next((i for i, h in enumerate(hdr) if is_pair_column(h)), None)
        obl = next((i for i, k in enumerate(keys) if "обяз" in k and i != both), None)
        uni = next((i for i, k in enumerate(keys) if "уник" in k and i != both), None)
        if not cols or (obl is None and both is None):
            continue
        table = _table_names(cols, rows)
        for r in rows:
            # колонок названия бывает две, и техническое имя карточки вправе быть пустым
            named = [i for i in cols if i < len(r) and r[i].strip()]
            if not named or _is_section_row(r):
                continue
            n = named[0]
            if both is not None:
                pair = split_pair(hdr[both], r[both]) if both < len(r) else None
                pair = pair or (None, None)
            else:
                pair = tuple(pair_value(r[i]) if i is not None and i < len(r) else None
                             for i in (obl, uni))
            out.append(AttrRow(_attr_key(r[n]), r[n].strip(), pair, _card_canon(" | ".join(r)),
                               " | ".join(r), tuple(_attr_key(r[i]) for i in dict.fromkeys(named[1:] + (
                                   [phys] if phys is not None and phys < len(r) else []))), table))
    return out


def _source_attr_tables(source_text: str) -> List[Tuple[List[str], List[List[str]]]]:
    out = [(h, r) for h, r in parse_md_tables(source_text)]
    for t in find_top_tables(source_text):
        grid = expand_grid(t)
        if len(grid) > 1:
            out.append((grid[0], grid[1:]))
    return [(h, r) for h, r in out if _name_columns(h)]


_CARD_REF_RE = re.compile(rf"(?:{_LO}([^{_LM}]*){_LM}[^{_LC}]*{_LC}\.)?{_AO}([^{_AC}]*){_AC}")


def _foreign_refs(row: List[str], card: AttrRow, targets: Targets, own_ids: Set[str],
                  own_names: Set[str], has_attr: Callable[[str, str], bool],
                  titles: Dict[str, Set[str]]) -> List[str]:
    """Реквизиты строки источника, которые карточка в той же строке приписала другой сущности или
    заменила другими: верная фраза в соседней строке ошибку этой строки не закрывает.

    titles — ID карточки → её название: источник вправе назвать сущность текстом, без ссылки
    («"Накладная". <Номер>»), и тогда название стоит прямо перед реквизитом."""
    card_refs: Dict[str, List[str]] = {}
    for m in _CARD_REF_RE.finditer(card.line):
        card_refs.setdefault(re.sub(r"\[[^\]]*\]", "", m.group(2)), []).append(m.group(1) or "")
    plain_line = re.sub(rf"[{_AO}{_AC}{_LO}{_LM}{_LC}]", "", card.line)
    if not card_refs:
        return []
    marked = [_Marked(c, targets) for c in row]
    letters = [_plain_chars(c) for c in row]
    src_text = re.sub(rf"[{_AO}{_AC}]", "", "".join(_squash(_QUOTES_RE.sub("", mk.text)) for mk in marked))
    shown = {re.sub(r"\[[^\]]*\]", "", _name(m.group(1))): m.group(1)
             for m in _QUOTED_NAME_RE.finditer(card.raw)}
    added = [a for a, ids in card_refs.items() if any(ids) and a not in src_text]
    near = {_squash(c) for mk in marked for ln in mk.links for c in ln.cards}
    out: List[str] = []
    for mk in marked:
        for link, attr in mk.refs():
            attr = re.sub(r"\[[^\]]*\]", "", attr)
            ids = card_refs.get(attr)
            if not ids and added and attr not in plain_line:
                out.append(f"реквизита «{mk.shown.get(attr, attr)}» в строке карточки нет, вместо него "
                           f"«{shown.get(added[0], added[0])}»")
                continue
            if not ids or "" in ids:
                continue              # имени в строке нет или оно без сущности — судит полнота
            if link is not None and link.cards:
                good = {_squash(c) for c in link.cards}
            elif link is not None:
                continue              # страница не принадлежит карточкам комплекта
            else:
                good = own_ids | near
                if attr not in own_names:
                    good |= {i for i in ids if has_attr(i, attr)}
                good |= {i for i in ids if any(t + _plain_chars(attr) in x
                                               for t in titles.get(i, ()) for x in letters)}
            if not good & set(ids):
                where = (", в источнике — " + "/".join(sorted(link.cards))
                         if link is not None and link.cards else "")
                out.append(f"реквизит «{mk.shown.get(attr, attr)}» приписан {ids[0].upper()}{where}")
    return out


def _table_names(cols: List[int], rows: List[List[str]]) -> FrozenSet[str]:
    """Названия строк таблицы атрибутов — первая непустая колонка названия, буквы и цифры."""
    out = set()
    for r in rows:
        name = next((r[i] for i in cols if i < len(r) and not is_row_number(r[i])), "")
        out.add(_plain_chars(_bare_key(_attr_key(_BR_RE.split(name)[0]))))
    return frozenset(out - {""})


def _same_table(a: FrozenSet[str], b: FrozenSet[str]) -> float:
    """Доля общих названий двух таблиц атрибутов: одноимённые строки («Код», «Наименование») стоят
    в таблицах нескольких справочников одной карточки."""
    return len(a & b) / len(a | b) if a or b else 0.0


# ── раздельные колонки «Обязательность» и «Уникальность» источника

def _split_columns(hdr: List[str]) -> Tuple[Optional[int], Optional[int]]:
    return (next((i for i, h in enumerate(hdr) if obligation_title(h) == "obl"), None),
            next((i for i, h in enumerate(hdr) if is_uniqueness_column(h)), None))


def _is_group_row(hdr: List[str], row: List[str]) -> bool:
    """Заголовок группы реквизитов: название протянуто на колонки обязательности и уникальности либо
    на все остальные (тип, описание). Не протянуто — атрибут: у «Дата» с типом «Дата» описание своё
    или пустое, у строки с одной обязательностью колонки типа и описания пусты. Строка без номера,
    где нет ничего, кроме названия, — тоже заголовок."""
    cols = _name_columns(hdr)
    name = next((_norm_cell(row[i]) for i in cols if i < len(row) and _norm_cell(row[i])), "")
    judged = {i for i in _split_columns(hdr) if i is not None} | {
        i for i, h in enumerate(hdr) if "крат" in _title_key(h)}
    cells = {i: _norm_cell(c) for i, c in enumerate(row) if i < len(hdr) and _norm_cell(c)}
    if any(cells.get(i) == name for i in judged):
        return True
    others = [i for i, h in enumerate(hdr) if i not in judged and i not in cols
              and not is_number_column(h)]
    filled = [cells[i] for i in others if i in cells and not is_row_number(cells[i])]
    if filled:
        return set(filled) == {name} and len(filled) >= min(2, len(others))
    return not any(i in cells for i in judged) and not _row_no(row)


def _row_no(row: List[str]) -> str:
    """Номер строки источника: «3.4», «**19**»; номера нет — пусто."""
    v = next((re.sub(r"[\s*_]+", "", c) for c in row if c.strip()), "")
    return v.rstrip(".") if v and is_row_number(v) else ""


_GROUP_LINE_RE = re.compile(r"#{2,6}\s+(?:\d+(?:\.\d+)*\.?\s+)?(.+?)\s*#*$|\*\*(.+?)\*\*")


@_fs.memoize(copy=set)
def _group_names(text: str) -> Set[str]:
    """Названия групп реквизитов карточки: заголовки, жирное начало абзаца, строки-разделы таблиц."""
    body = strip_html_comments(frontmatter_split(text)[1])
    out: Set[str] = set()
    for ln in blank_code(body, inline=False).splitlines():
        m = _GROUP_LINE_RE.match(ln.strip())
        if m:
            out.add(_plain_chars(m.group(1) or m.group(2)))
    for _h, rows in parse_md_tables(body):
        for r in rows:
            if _is_section_row(r):
                out.add(_plain_chars(next(c for c in r if not is_row_number(c))))
    return out - {""}


def _is_dash(value: Optional[str]) -> bool:
    return value is not None and _DASH_RE.sub("-", value).strip() == "-"


class _RowIndex:
    """Строки атрибутов по названию: как записано, без тега сервиса, по прочим именам строки, затем
    по одним буквам и цифрам — «КлиентБанка» двух соседних ссылок источника равно «Клиент Банка»,
    «Вес (weight)» — строке «Вес» с физическим именем `weight`."""

    def __init__(self, rows: List[AttrRow]):
        self._exact: Dict[str, List[AttrRow]] = {}
        self._letters: Dict[str, List[AttrRow]] = {}
        for r in rows:
            for k in dict.fromkeys((r.name, _bare_key(r.name))):
                self._exact.setdefault(k, []).append(r)
        for r in rows:
            for k in r.other:
                if len(k) > 1 and k not in self._exact:
                    self._exact[k] = [r]
            names = (_plain_chars(r.name), _plain_chars(_bare_key(r.name)))
            for k in dict.fromkeys(names + tuple(n + _plain_chars(o) for n in names for o in r.other)):
                if k:
                    self._letters.setdefault(k, []).append(r)

    def find(self, names: List[str]) -> Tuple[Optional[str], str, List[AttrRow]]:
        """(ключ, название источника, строки карточек); не нашлось — (None, первое название, [])."""
        for norm, index in ((str, self._exact), (_plain_chars, self._letters)):
            for x in names:
                for k in map(norm, attr_keys(x)):
                    if k in index:
                        return k, x, index[k]
        return None, names[0], []


class RowsResult(NamedTuple):
    report: List[str]
    ok: bool


@dataclass(eq=False)
class Claim:
    """Строка атрибута источника, для которой в карточке есть строки с её названием."""
    title: str
    page: str                      # название страницы источника
    found: Tuple[int, ...]         # номера строк карточек с этим названием
    group: bool = False            # похожа на группу: есть подпункты, название — заголовок карточки
    renamed: Tuple[int, ...] = ()  # строки карточек с новым названием по заметке об исправлении
    note: str = ""                 # строка отчёта об этом переименовании
    named: bool = False            # потеря в строке с этим названием уже названа полнотой ячеек
    cells: Dict[str, str] = field(default_factory=dict)   # колонка → ячейка источника, без номера
    bad: List[str] = field(default_factory=list)
    foreign: List[str] = field(default_factory=list)


class Settled(NamedTuple):
    claims: List[Claim]            # атрибуты источника: без групп, переименованные — при новом названии
    crowded: List[List[Claim]]     # по названиям: строк источника больше, чем строк карточки
    groups: List[Claim]
    moved: List[str]               # строки отчёта о переименованных


def _settle(claims: List[Claim]) -> Settled:
    """Счёт одноимённых строк: источник против карточки. Признак группы и заметка о переименовании
    действуют, только когда строк источника больше: иначе каждая строка сверена со своей."""
    by: Dict[Tuple[int, ...], List[Claim]] = {}
    for c in claims:
        by.setdefault(c.found, []).append(c)
    groups: List[Claim] = []
    moved: List[str] = []
    for found in list(by):
        if len(by[found]) <= len(found):
            continue
        groups += [c for c in by[found] if c.group]
        by[found] = [c for c in by[found] if not c.group]
        for c in list(by[found]):
            if (len(by[found]) > len(found) and c.renamed
                    and len(by.get(c.renamed, ())) < len(c.renamed)):
                by[found].remove(c)
                by.setdefault(c.renamed, []).append(c)
                c.found, c.renamed = c.renamed, ()
                moved.append(c.note)
    return Settled([c for own in by.values() for c in own],
                   [own for found, own in by.items() if len(own) > len(found)], groups, moved)


def _distinct(claims: List[Claim]) -> int:
    """Сколько разных атрибутов среди одноимённых строк: строки, у которых ячейки общих колонок
    равны, — один (таблица страницы повторена, в том числе с меньшим числом колонок)."""
    kinds: List[Dict[str, str]] = []
    for c in claims:
        if not any(all(c.cells[h] == k[h] for h in c.cells.keys() & k.keys()) for k in kinds):
            kinds.append(c.cells)
    return len(kinds)


def same_names_of_pages(pages: List[List[Claim]]) -> List[str]:
    """Одноимённые атрибуты страниц одной карточки: в сумме строк источника больше, чем строк
    карточки. Предупреждение, не ✗: две страницы вправе описывать один атрибут. Превышение внутри
    одной страницы уже названо ✗ в check_attribute_rows."""
    res = _settle([c for claims in pages for c in claims])
    items: List[str] = []
    for own in res.crowded:
        ids = {id(c) for c in own}
        per = [(p[0].page, n) for p in pages if p for n in [sum(id(c) in ids for c in p)] if n]
        if max(n for _p, n in per) > len(own[0].found):
            continue
        items.append(f"«{own[0].title}» — в источнике {len(own)} ("
                     + ", ".join(f"«{p}» — {n}" for p, n in per) + f"), в карточке {len(own[0].found)}")
    out = list(res.moved)
    if items:
        out.append(f"предупреждение: одноимённые атрибуты страниц карточки — строк в источнике больше, "
                   f"чем в карточке ×{len(items)}: {'; '.join(items[:12])}"
                   + (f"; … и ещё {len(items) - 12}" if len(items) > 12 else "")
                   + " — потеряна строка, либо страницы описывают один атрибут")
    if res.groups:
        out.append(f"i заголовки групп реквизитов источника, не атрибуты ×{len(res.groups)} "
                   f"({'; '.join(c.title for c in res.groups)})")
    return out


def check_attribute_rows(source_text: str, cards: List[Tuple[str, str]], targets: Targets,
                         catalogue: List[Tuple[str, str]],
                         corrected=None, page_cards: Optional[Set[str]] = None,
                         claims: Optional[List[List[Claim]]] = None,
                         lost_names: FrozenSet[str] = frozenset()) -> RowsResult:
    """Строки атрибутов источника против строк карточки, найденных по названию.

    cards — [(ID, текст)] карточек группы, catalogue — [(ID, текст)] каталога модели данных.
    page_cards — ID карточек, у которых страница стоит в confluence_page_ids. Строки атрибута нет в
    карточках группы — ✗ с названием; имя в тексте карточки строку не заменяет. Строка, перенесённая
    в другую карточку каталога, — i с её ID: перенос виден по странице в шапке той карточки.
    Одноимённый атрибут другой сущности («Комментарий», «Идентификатор записи») потерю не закрывает.
    corrected — card_deviation.Corrections: расхождение в строке атрибута, названного заметкой об
    исправлении, — предупреждение.
    Одноимённых строк на странице больше, чем в карточках, — ✗ с обоими числами; расхождения со
    строкой «тёзки» печатаются при нём, а не отдельными ✗. claims — куда сложить сверенные строки
    страницы для счёта по всем страницам карточки (same_names_of_pages). lost_names — начала названий
    строк, потерю в которых назвала полнота ячеек: второго ✗ о такой строке нет."""
    rows: List[AttrRow] = [r for _i, t in cards for r in card_attr_rows(t)]
    index = _RowIndex(rows)
    order = {id(r): k for k, r in enumerate(rows)}
    page_name = _frontmatter_title(source_text) or ""
    own: List[Claim] = []

    def numbers(found_rows: List[AttrRow]) -> Tuple[int, ...]:
        return tuple(sorted(order[id(x)] for x in found_rows))

    groups: Set[str] = set().union(*(_group_names(t) for _i, t in cards)) if cards else set()
    group_texts = {t for _i, t in cards}
    others = [(i, _RowIndex(card_attr_rows(t))) for i, t in catalogue if t not in group_texts]
    names_of = {_squash(i): {_name(re.sub(r"\[[^\[\]]*\]", "", r.title)) for r in card_attr_rows(t)}
                for i, t in catalogue if i}
    own_ids = {_squash(i) for i, _t in cards if i}
    own_names = set().union(*(names_of.get(i, set()) for i in own_ids)) if own_ids else set()

    titles: Dict[str, Set[str]] = {}
    for i, t in catalogue:
        m = re.search(r"^title:\s*(.+)$", _fm_head(t), re.M)
        if i and m and _plain_chars(_TAG_RE.sub("", m.group(1))):
            titles.setdefault(_squash(i), set()).add(_plain_chars(_TAG_RE.sub("", m.group(1))))

    def has_attr(card_id: str, attr: str) -> bool:
        return attr in names_of.get(card_id, set())

    used: Set[int] = set()
    fixed: List[str] = []
    absent: List[str] = []
    moved: List[str] = []
    unread: List[str] = []
    skipped: List[str] = []
    dashes: List[str] = []
    pluses: List[str] = []
    checked = 0
    explained: List[str] = []
    group_text = "".join(_plain_chars(t) for _i, t in cards)
    for hdr, src_rows in _source_attr_tables(source_text):
        pair_col = next((i for i, h in enumerate(hdr) if is_pair_column(h)), None)
        apart = _split_columns(hdr) if pair_col is None else (None, None)
        if pair_col is None and apart == (None, None):
            continue
        src_table = _table_names(_name_columns(hdr), src_rows)
        for n, r in enumerate(src_rows):
            names = [x for x in _row_names(hdr, r) if _norm_cell(x)]
            if not names or [_title_key(c) for c in r] == [_title_key(h) for h in hdr]:
                continue
            if _is_section_row(r):
                skipped.append(_shown_name(_BR_RE.split(names[0])[0]))
                continue
            key, named, found = index.find(names)
            title = _BR_RE.split(named)[0]
            note = corrected.of(title) if corrected is not None else None
            if key is None and note is not None:
                # атрибут переименован по решению: строка карточки — по адресу заметки
                key, _new, found = index.find([note.attr])
                if key is not None:
                    fixed.append(note.warning(f"название — {_shown_name(title)}"))
            judged = [pair_col] if pair_col is not None else [i for i in apart if i is not None]
            if any(i < len(r) and r[i].strip() and _title_key(r[i]) == _title_key(hdr[i])
                   for i in judged):
                continue                  # вторая строка шапки: заголовок накрыл её rowspan
            shown = _shown_name(title)
            number = _row_no(r)
            group = bool(number) and any(
                _row_no(x).startswith(number + ".") for x in src_rows[n + 1:]) and any(
                _plain_chars(k) in groups for x in names for k in attr_keys(x))
            if pair_col is not None:
                cell = r[pair_col] if pair_col < len(r) else ""
                want = split_pair(hdr[pair_col], cell)
                tail = pair_tail(cell)
            else:
                if _is_group_row(hdr, r) or (key is None and group):
                    skipped.append(shown)
                    continue
                parts = [r[i] if i is not None and i < len(r) else "" for i in apart]
                cell = " / ".join(c.strip() for c in parts)
                want = tuple(pair_value(c) or None for c in parts)
                tail = " ".join(x for x in map(pair_tail, parts) if x)
            if key is None:
                if want is None:
                    continue
                same = [i for i, ix in others if i and ix.find(names)[0] is not None]
                where = [i for i in same if i in (page_cards or ())]
                if where:
                    moved.append(f"{shown} — {', '.join(where[:3])}")
                else:
                    # и при заметке об исправлении: она меняет строку, а не снимает её
                    absent.append(f"«{shown}»" + (
                        f" — одноимённый есть в {', '.join(same[:3])}, но страницы нет в "
                        "confluence_page_ids этой карточки" if same else ""))
                continue
            # одноимённых строк несколько: первой — из таблицы карточки, ближайшей по составу;
            # строка, уже отданная другой строке источника, — в последнюю очередь; при равенстве — та,
            # в которой больше ячеек источника (тип, описание): порядок «тёзок» в карточке свой
            texts = [t for i, c in enumerate(r) if i < len(hdr) and i not in judged
                     and i not in _name_columns(hdr) and not is_number_column(hdr[i])
                     for t in [_plain_chars(c)] if t]
            row = min(found, key=lambda x: (
                id(x) in used, -_same_table(x.table, src_table),
                -sum(t in _plain_chars(x.line) for t in texts) if len(found) > 1 else 0))
            used.add(id(row))
            renamed = index.find([note.attr])[2] if note is not None else []
            claim = Claim(shown, page_name, numbers(found), group,
                          numbers(renamed) if numbers(renamed) != numbers(found) else (),
                          note.warning(f"название — {shown}") if note is not None else "",
                          any(_norm_cell(x)[:40] in lost_names for x in names),
                          {_title_key(h): re.sub(r"\s+", "", _cmp_text(c)) for c, h in zip(r, hdr)
                           if not is_number_column(h)})
            own.append(claim)
            if want is None:
                if cell.strip():
                    unread.append(f"{shown}: {cell.strip()[:40]!r}")
            else:
                checked += 1
                # пояснение к значениям («Да / Да (код + наименование)» — составной ключ): стоит в
                # карточке — значение колонки вправе отличаться, смысл несёт пояснение
                if tail and _plain_chars(tail) not in group_text:
                    text = f"пояснение «{_norm_cell(tail)}» не найдено"
                    if note is not None:
                        fixed.append(note.warning(text))
                    else:
                        claim.bad.append(f"«{shown}»: {text}")
                for label, src_v, card_v in zip(("обязательность", "уникальность"), want, row.pair):
                    if src_v is None:
                        continue          # колонки в источнике нет или она пуста
                    if pair_col is None:
                        # знаки источника вместо слов (объявленная словарная эвристика, реестр в
                        # README прибора канона): «+» — «да», прочерк — «нет» или прочерк
                        if src_v == "+" and card_v == "да":
                            pluses.append(f"{shown} — {label}")
                            continue
                        if _is_dash(src_v) and (card_v is None or _is_dash(card_v)):
                            continue
                        if _is_dash(src_v) and card_v == "нет":
                            dashes.append(f"{shown} — {label}")
                            continue
                    if card_v is not None and _fold_homoglyphs(card_v) == _fold_homoglyphs(src_v):
                        continue
                    if tail and _plain_chars(tail) in group_text:
                        explained.append(f"{shown} — {label}")
                        continue
                    text = (f"«{shown}»: {label} в источнике «{src_v}», в карточке "
                            + ("— нет колонки" if card_v is None else f"«{card_v}»"))
                    if note is not None:
                        fixed.append(note.warning(f"{label} — {src_v}"))
                    else:
                        claim.bad.append(text)
            for text in _foreign_refs(r, row, targets, own_ids, own_names, has_attr, titles):
                if note is not None:
                    fixed.append(note.warning(text))
                else:
                    claim.foreign.append(f"строка «{shown}»: {text}")
    res = _settle(own)
    if claims is not None:
        claims.append(res.claims)
    skipped += [c.title for c in res.groups]
    # строка источника без своей строки карточки сверена с «тёзкой»: расхождения — при счёте
    tight = {id(c) for group_claims in res.crowded for c in group_claims} | {id(c) for c in res.groups}
    bad = [t for c in own if id(c) not in tight for t in c.bad]
    foreign = [t for c in own if id(c) not in tight for t in c.foreign]
    crowded: List[str] = []
    known: List[str] = []
    repeated: List[str] = []
    for same in res.crowded:
        text = (f"«{same[0].title}»: строк в источнике {len(same)}"
                + (f" (страница «{page_name}»)" if page_name else "")
                + f", в карточке {len(same[0].found)}")
        diffs = [t for c in same for t in c.bad + c.foreign]
        if _distinct(same) <= len(same[0].found) and not diffs:
            repeated.append(text)         # строки источника не различаются: различие не потеряно
            continue
        (known if any(c.named for c in same) else crowded).append(
            text + (f"; с оставшейся строкой расходится — {'; '.join(diffs)}" if diffs else ""))
    report: List[str] = list(fixed) + res.moved
    if bad:
        report.append(f"обязательность и уникальность атрибутов расходятся с источником ×{len(bad)} "
                      f"(сверено {checked}) ✗ НИЖЕ ПОРОГА")
        report += [f"      {t}" for t in bad[:12]]
    elif checked:
        report.append(f"i обязательность и уникальность атрибутов: сверено {checked}, расхождений нет")
    if foreign:
        report.append(f"реквизиты в строках атрибутов расходятся с источником ×{len(foreign)} — другая "
                      "сущность или другой реквизит ✗ НИЖЕ ПОРОГА")
        report += [f"      {t}" for t in foreign[:12]]
    if explained:
        report.append(f"i обязательность и уникальность с пояснением в источнике, пояснение есть в "
                      f"карточке ×{len(explained)} ({'; '.join(explained[:4])})")
    if absent:
        report.append(f"атрибуты источника без строки в карточках модели данных ×{len(absent)} "
                      "✗ НИЖЕ ПОРОГА")
        report += [f"      {t}" for t in absent[:12]]
    if crowded:
        report.append(f"одноимённые атрибуты источника без своей строки в карточке ×{len(crowded)} "
                      "✗ НИЖЕ ПОРОГА")
        report += [f"      {t}" for t in crowded[:12]]
    if repeated:
        report.append("предупреждение: одноимённые атрибуты — строки источника не различаются, в "
                      f"карточке их меньше ×{len(repeated)}: {'; '.join(repeated)} — повтор таблицы "
                      "либо потеряна строка")
    if known:
        report.append("i одноимённые атрибуты: строк в карточке меньше, потеря названа выше полнотой "
                      f"ячеек ×{len(known)} ({'; '.join(known)})")
    if moved:
        report.append(f"i обязательность и уникальность не сверены: строка атрибута — в другой карточке "
                      f"модели данных ×{len(moved)} ({'; '.join(moved[:5])})")
    if pluses:
        report.append(f"i знак «+» источника прочитан как «да» ×{len(pluses)} ({'; '.join(pluses[:5])})")
    if dashes:
        report.append(f"i прочерк источника записан в карточке словом «нет» ×{len(dashes)} "
                      f"({'; '.join(dashes[:5])}) — прочерк может значить и «не задано»")
    if skipped:
        report.append(f"i заголовки групп реквизитов источника, не атрибуты ×{len(skipped)} "
                      f"({'; '.join(skipped)})")
    if unread:
        report.append(f"i обязательность и уникальность не разобраны в ячейке источника ×{len(unread)} "
                      f"({'; '.join(unread[:3])})")
    return RowsResult(report, not bad and not foreign and not absent and not crowded)


def _plain_chars(text: str) -> str:
    """Только буквы и цифры — сверка пояснения: скобки, пробелы и кавычки не в счёт."""
    return re.sub(r"[\W_]+", "", _fold_homoglyphs(_norm_cell(text)))


def _shown_name(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\*\*", "", "".join(
        title[p:s] + lb for p, s, lb in _with_labels(title)))).strip()[:80]


def _with_labels(title: str) -> List[Tuple[int, int, str]]:
    out, pos = [], 0
    for s, e, lb, _u in link_spans(title):
        out.append((pos, s, lb))
        pos = e
    return out + [(pos, len(title), "")]


# ── ячейка паспорта ──

def lost_passport_blocks(cell_html: str, texts: List[str], targets: Targets,
                         outside_tables: bool = False) -> List[str]:
    """Абзацы и пункты ячейки источника, которых нет среди целых элементов карточек группы
    (пункты, абзацы, ячейки таблиц и их части между <br>). Запись чистовика равна источнику.
    outside_tables — строки таблиц карточки не в счёт."""
    if outside_tables:
        texts = ["\n".join(ln for ln in t.splitlines() if not ln.lstrip().startswith("|"))
                 for t in texts]
    soup = BeautifulSoup(protect_token_tags(cell_html), "html.parser")
    elements: set = set()
    canon: Set[str] = set()
    for t in texts:
        elements |= _card_elements(t)
        canon |= _canon_elements(t)
    lost: List[str] = []
    for block in _BR_RE.split(cell_text(soup)):
        block = re.sub(r"^(?:&nbsp;)+", "", block)
        key = _point_key(block)
        if not key[1] or _has_element(key, elements):
            continue
        mk = _Marked(block, targets)
        t = _DASH_RE.sub("-", _norm_cell(re.sub(r"[“”„«»]", '"', mk.text)))
        piece = _fold_homoglyphs(t.replace("==", "=")).replace(" ", "").strip('.,;:-"')
        if not piece:
            continue
        pat = re.compile(mk.pattern(piece))
        if any(pat.fullmatch(e) for e in canon):
            continue
        lost.append(_shown_block(_norm_labels(block)))
    return lost


def blocks_not_inside(cell_html: str, texts: List[str], targets: Targets
                      ) -> Tuple[List[str], List[str]]:
    """(блоки ячейки, которых нет в карточках; блоки, стоящие внутри более длинного элемента).

    Внутри — целиком: слева граница слова, справа конец или знак препинания, кроме «(». Элемент,
    равный другому блоку той же ячейки, не в счёт: остался «X (Этап 1)» — удалённый «X» не найден."""
    lost = lost_passport_blocks(cell_html, texts, targets)
    if not lost:
        return [], []
    cell = cell_text(BeautifulSoup(protect_token_tags(cell_html), "html.parser"))
    blocks: Set[str] = set()
    for b in _BR_RE.split(cell):
        key = _inside_key(_norm_labels(re.sub(r"^(?:&nbsp;)+", "", b)))
        blocks |= {key, _drop_first_tag(key)}
    elements = {e for t in texts for e in _inside_elements(t)} - blocks
    gone: List[str] = []
    inside: List[str] = []
    for b in lost:
        key = _inside_key(b)
        # без тега — только там, где у элемента карточки перед названием нет другого тега
        pat = re.compile(rf"(?<![^\W_])(?:{re.escape(key)}|(?<!\])(?<!\] ){re.escape(_drop_first_tag(key))})"
                         r"(?=$|\s*[.,;:)»\"—-])")
        (inside if any(pat.search(e) for e in elements) else gone).append(b)
    return gone, inside


def _inside_key(text: str) -> str:
    t = _fold_homoglyphs(_DASH_RE.sub("-", _norm_cell(_CARD_ID_IN_LINK_RE.sub("[", text))))
    return re.sub(r"\s+", " ", _QUOTES_RE.sub("", t)).strip(" .,;:-")


def _drop_first_tag(key: str) -> str:
    return re.sub(r"^\[[^\[\]]*\]\s*(?=\S)", "", key)


@_fs.memoize(copy=set)
def _inside_elements(text: str) -> Set[str]:
    """Абзацы, пункты и части ячеек карточки с пробелами — для поиска блока внутри элемента."""
    body = blank_code(strip_html_comments(frontmatter_split(text)[1]), inline=False)
    out: Set[str] = set()
    for ln in body.splitlines():
        s = ln.strip()
        if s and not s.startswith("#"):
            for part in (table_cells(s) if s.startswith("|") else [s]):
                out |= {_inside_key(x) for x in _BR_RE.split(part)}
    return out - {""}


def _norm_labels(block: str) -> str:
    return "".join(block[p:s] + lb for p, s, lb in _with_labels(block))


@_fs.memoize(copy=set)
def _canon_elements(text: str) -> Set[str]:
    """Целые элементы карточки в записи для сравнения: абзацы, пункты, ячейки и их части."""
    out: Set[str] = set()
    body = blank_code(strip_html_comments(frontmatter_split(text)[1]), inline=False)
    for ln in body.splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        for part in (table_cells(s) if s.startswith("|") else [re.sub(r"^(?:>\s*)*(?:[-+*]|\d+[.)])\s+", "", s)]):
            for piece in [part] + _BR_RE.split(part):
                v = _card_canon(piece).strip(".,;:-")
                if v:
                    out.add(v)
    return out
