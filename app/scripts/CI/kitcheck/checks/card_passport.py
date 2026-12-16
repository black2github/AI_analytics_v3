# app/scripts/CI/kitcheck/checks/card_passport.py
"""Проверки карточки: паспортные и тяжёлые ячейки, лейбл-секции.

Перенесено из `normalize_tables.py` дословно (Д-50, 2026-10-30); `normalize_tables`
сохраняет прежние имена (переходный реэкспорт на один релиз)."""
import html
import re
from typing import Dict, List, Optional, Tuple
from ..html import BeautifulSoup, _norm_cell, html_fragment_to_markdown, passport_cell_html
from ..md import blank_code, frontmatter_split, strip_html_comments, table_cells
from .card_common import _LAYOUT_ROW_RE, is_layout_label


def _fragment_profile(html: str) -> List[str]:
    """Структурный профиль фрагмента: ['p', 'li0', 'li1', …] — типы и
    глубины в порядке следования (замены текстов ссылок профиль не
    меняют — сверка структуры без ложняков на правиле трёх случаев)."""
    md = html_fragment_to_markdown(html)
    return _md_profile(md.splitlines())


def _md_profile(lines: List[str]) -> List[str]:
    out: List[str] = []
    for ln in lines:
        if not ln.strip():
            continue
        mq = re.match(r"^((?:>\s*)+)", ln)
        if mq:
            out.append(f"q{mq.group(1).count('>')}")
            continue
        m = re.match(r"^( *)[-+*]\s", ln)
        if m:
            out.append(f"li{len(m.group(1)) // 2}")
        else:
            out.append("p")
    return out


# К-29 (2026-08-18): ИНВАРИАНТ вместо детекторов макета. Три обойдённых
# вариации обкладки за день (th / td+двоеточие / структура p-абзацами
# без ul) показали: перечислять макеты кодом — гонка вооружений
# (решение аналитика: сторожа — от инвариантов; семантика поиска полей —
# у исполнителя, он находит их безошибочно). Инвариант: ТЯЖЁЛАЯ ячейка
# источника не коллапсирует в |-строку карточки, каков бы ни был её
# лейбл и разметка. Порог тяжести — рычаг «строгость/скорость»:
# короткие правило-ячейки параметрических таблиц легитимно живут в
# строках и не флагуются.
_HEAVY_LEN = 600
_HEAVY_BLOCKS = 3


def heavy_source_pairs(src_text: str) -> List[Tuple[str, str]]:
    """Тяжёлые ЗНАЧЕНИЯ ПАР «лейбл → значение»: строка <tr> ровно из
    двух ячеек (паспорт и подобные), второе — структурное/длинное.
    Ячейки многоколонных таблиц ДАННЫХ (описания параметров) легитимно
    живут в строках карточек и не собираются (боевой контроль: 26
    флагов первой версии — ложняки на колонках «Описание»)."""
    out: List[Tuple[str, str]] = []
    for m in re.finditer(
            r"<tr[^>]*>\s*<t[hd][^>]*>((?:(?!</?t[dr]).)*?)</t[hd]>\s*"
            r"<td([^>]*)>((?:(?!</td>).)*)</td>\s*</tr>",
            src_text, re.S):
        label, attrs, cell = m.group(1), m.group(2), m.group(3)
        # Пара «лейбл → значение» требует НЕПУСТОГО лейбла и значения без
        # colspan. Строка вида <td></td><td colspan="4">…</td> — это
        # растянутая строка многоколонной таблицы ДАННЫХ (образцы вызова
        # под строкой кода результата), а не паспорт: собирать её пары
        # функция не должна — см. абзац про ложняки на колонках «Описание».
        m_span = re.search(r'colspan\s*=\s*"?(\d+)', attrs)
        if not re.sub(r"<[^>]+>", "", label).strip():
            continue
        if m_span and int(m_span.group(1)) > 1:
            continue
        # ячейка макетов (Figma/размерности) — структурная сверка не
        # применяется (решение 2026-08-31, README/main): ссылки макетов
        # живут в НЕсверяемом README-оглавлении группы, дословные ярлыки
        # («Размер XL - ссылка») ценности не несут; НАЛИЧИЕ ссылок в
        # README держит сторож figma-ссылок группы (selfcheck)
        # (FB-03 сервиса «Обновление сведений», 2026-11-18: и по ярлыку «Макеты ЭФ» —
        # ссылки Zeplin; число снятого только ярлыком — i-строкой check_source_tables)
        if _LAYOUT_ROW_RE.search(cell) or is_layout_label(label):
            continue
        blocks = len(re.findall(r"<(?:p|ul|ol)\b", cell))
        if ("<ul" in cell or "<ol" in cell or len(cell) > _HEAVY_LEN
                or blocks >= _HEAVY_BLOCKS):
            out.append((label, cell))
    return out


def heavy_source_cells(src_text: str) -> List[str]:
    """Тяжёлые значения пар без лейблов (см. heavy_source_pairs)."""
    return [c for _l, c in heavy_source_pairs(src_text)]


def _pair_label(label_html: str) -> str:
    lbl = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", label_html))).strip()
    return lbl.strip(":").strip()


def _flat_lines(text: str) -> str:
    """Все строки текста (и таблиц), нормализованные как пробы тяжёлой ячейки."""
    out = []
    for ln in text.splitlines():
        t = _norm_cell(re.sub(r"^[ \t]*[-+*] ", "", re.sub(r"^[ \t]*(?:>[ \t]*)+", "", ln)))
        if t:
            out.append(t)
    return " ".join(out)


def _heavy_in_call(probes: List[str], call_texts: List[Tuple[str, str]]) -> str:
    """Класс Б (постановка «Точек» 18.11, шаг 2.57 КК): все пробы тяжёлой ячейки стоят в одной
    карточке вызова — содержимое потребителя вынесено по правилу границы (шаблон
    contract-call.md, раздел A). Имя карточки или "". Пробы не видят потери между ними, поэтому
    засчитывает ячейку не эта функция, а сверка всех блоков (`_lost_blocks`, `_points_in_calls`)."""
    for name, text in call_texts:
        flat = _flat_lines(text)
        if all(p in flat for p in probes):
            return name
    return ""


def _is_link_list(cell: str) -> bool:
    """Ячейка — перечень точек: есть список, и текст каждого его пункта целиком — одна ссылка
    (кавычки вокруг и знак в конце не мешают). Признак — содержимое, лейбл безразличен."""
    items = 0
    soup = BeautifulSoup(cell, "html.parser")
    for li in soup.find_all("li"):
        def own(el) -> str:
            # текст самого пункта, без вложенных списков
            return "".join(str(s) for s in el.find_all(string=True) if s.find_parent("li") is li)
        text = re.sub(r"[\s\"«»“”„.;,]", "", own(li))
        if not text:
            continue
        links = [a for a in li.find_all("a") if a.find_parent("li") is li]
        if len({a.get("href") for a in links}) != 1:
            return False
        if re.sub(r"[\s\"«»“”„.;,]", "", "".join(own(a) for a in links)) != text:
            return False
        items += 1
    return items > 0


_POINT_MARK_RE = re.compile(r"^\s*(?:>\s*)*(?:(?:[-+*]|\d+[.)])\s+)?")
_POINT_ID_RE = re.compile(r"^[a-z]{2,}(?:-[a-z]+)*-\d+(?:\.\d+)*(?:\.\s*|\s+)")
_POINT_TAG_RE = re.compile(r"^((?:\[[^\[\]]+\]\s*)+)(?=\S)")


def _point_trim(t: str) -> str:
    """Без кавычек вокруг и знака в конце."""
    prev = None
    while prev != t:
        prev = t
        t = t.strip().rstrip(".;,").strip("\"«»“”„ ")
    return t


def _point_key(text: str) -> Tuple[str, str]:
    """(тег сервиса, текст) элемента: без разметки ссылки, маркера списка, кавычек, знака в конце
    и ID карточки в начале («PROC-005. …»). Тега нет — ""."""
    if text.count("\\[") == text.count("\\]"):
        # парный экранированный тег внутри ссылки («[FUN-CL-08 \\[ТЕГ\\] …](…)») — те же скобки
        text = text.replace("\\[", "[").replace("\\]", "]")
    t = _point_trim(_norm_cell(_POINT_MARK_RE.sub("", text)))
    t = _point_trim(_POINT_ID_RE.sub("", t))
    m = _POINT_TAG_RE.match(t)
    if m is None:
        return "", t
    return re.sub(r"\s+", "", m.group(1)), _point_trim(t[m.end():])


def _card_elements(text: str) -> set:
    """Целые элементы карточки — пункты списков, абзацы, ячейки таблиц (и строки ячейки между
    <br>) — ключами `_point_key`. Шапка, заголовки, блоки кода и комментарии не входят."""
    out: set = set()
    body = blank_code(strip_html_comments(frontmatter_split(text)[1]))
    for ln in body.splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        for part in (table_cells(s) if s.startswith("|") else [s]):
            for piece in [part] + re.split(r"<br\s*/?>", part, flags=re.I):
                key = _point_key(piece)
                if key[1]:
                    out.add(key)
    return out


def _has_element(key: Tuple[str, str], elements: set) -> bool:
    """Блок равен целому элементу: с тем же тегом сервиса или без тега."""
    return key in elements or ("", key[1]) in elements


def _shown_block(line: str) -> str:
    """Блок для сообщения: текст как в источнике, без маркера, жирного и кавычек вокруг."""
    t = _POINT_MARK_RE.sub("", line).replace("**", "").strip().rstrip(".;,")
    whole = re.fullmatch(r"[\"«“„](.+)[\"»”“]", t)
    if whole and not (whole.group(1).count('"') % 2
                      or whole.group(1).count("«") != whole.group(1).count("»")):
        return whole.group(1)
    return t


def _lost_blocks(md: str, call_texts: List[Tuple[str, str]]
                 ) -> Tuple[str, List[Tuple[Tuple[str, str], str]], int]:
    """Карточка вызова, в которой стоит больше всего блоков ячейки (абзацев и пунктов списков),
    ненайденные в ней блоки [(ключ, текст)] и число найденных (2026-12-15). Блок найден, если
    равен целому элементу карточки."""
    blocks: Dict[Tuple[str, str], str] = {}
    for ln in md.splitlines():
        key = _point_key(ln)
        if key[1]:
            blocks.setdefault(key, _shown_block(ln))
    best: Tuple[str, List[Tuple[Tuple[str, str], str]], int] = ("", list(blocks.items()), 0)
    for name, text in call_texts:
        elements = _card_elements(text)
        lost = [(k, t) for k, t in blocks.items() if not _has_element(k, elements)]
        if len(blocks) - len(lost) > best[2]:
            best = (name, lost, len(blocks) - len(lost))
    return best


def _points_in_calls(cell: str, call_texts: List[Tuple[str, str]]
                     ) -> Optional[List[Tuple[bool, str, List[str]]]]:
    """Ячейка-перечень, точки которой разложены по карточкам вызова нескольких потребителей
    (2026-12-15): каждый пункт и каждый абзац ячейки равен ЦЕЛОМУ элементу одной из карточек.
    Подстрока не засчитывается: удалённая точка «… (115)» нашлась бы внутри «… (115) (Этап 1)».

    Элемент без тега сервиса равен пункту с тегом, с другим тегом — нет. Пункты, равные без тега:
    элемент без тега засчитывается одному из них на карточку, остальные — по тегу или в другой
    карточке. Возвращает [(это пункт, текст, имена карточек)]; имён нет — не найден.
    Не перечень — None."""
    if not _is_link_list(cell):
        return None
    points: Dict[Tuple[str, str], Tuple[bool, str]] = {}
    for ln in html_fragment_to_markdown(cell).splitlines():
        key = _point_key(ln)
        if key[1]:
            points.setdefault(key, (re.match(r"\s*- ", ln) is not None, _shown_block(ln)))
    cards = [(name, _card_elements(text)) for name, text in call_texts]
    found: Dict[Tuple[str, str], List[str]] = {}
    for key in points:
        found[key] = [name for name, els in cards if key[0] and key in els]
    for body in {b for _t, b in points}:
        same = [k for k in points if k[1] == body]
        free = [name for name, els in cards if ("", body) in els]
        if len(same) == 1:
            found[same[0]] = [n for n, _e in cards if n in found[same[0]] or n in free]
            continue
        for key in same:
            if not found[key] and free:
                found[key] = [free.pop(0)]
    return [(is_item, text, found[key]) for key, (is_item, text) in points.items()]


def _table_widths(lines: List[str]) -> List[int]:
    """Для каждой |-строки — число колонок её таблицы (по первой строке блока |-строк)."""
    widths: List[int] = []
    cur = 0
    prev_table = False
    for ln in lines:
        is_table = ln.lstrip().startswith("|")
        if is_table:
            if not prev_table:
                cur = len(table_cells(ln.strip()))
            widths.append(cur)
        prev_table = is_table
    return widths


def passport_row_keys(cards: List[Tuple[str, str]]) -> Dict[str, str]:
    """Строки двухколоночных таблиц карточек (тип, текст) → тип карточки, которой строка
    принадлежит (К-29: строка паспорта законна по типу своей карточки, не главной в группе)."""
    keys: Dict[str, str] = {}
    for ctype, text in cards:
        lines = text.splitlines()
        rows = [ln for ln in lines if ln.lstrip().startswith("|")]
        for ln, w in zip(rows, _table_widths(lines)):
            if w == 2:
                keys.setdefault(_norm_cell(ln), ctype)
    return keys


def check_heavy_cells(card_text: str,
                      src_text: str,
                      passport_rows_ok: bool = False,
                      card_type: str = "",
                      passport_rows: Optional[Dict[str, str]] = None,
                      lost_blocks=None,
                      inside_blocks=None) -> Tuple[List[str], bool]:
    """К-29: начало/середина содержимого тяжёлой ячейки не должны жить
    внутри одной |-строки карточки (пробы по трём смещениям — замена
    текста ссылки в одной из зон не прячет коллапс).

    Расплющивание — когда в ОДНОЙ |-строке найдены две пробы и больше, либо
    проба найдена в |-строке, а вне таблиц содержимого ячейки нет (ни одной
    пробы). Одна проба в строке при содержимом вне таблиц — совпадение
    фрагмента (имя метода в правиле заполнения, строка «Потребители»), а не
    коллапс: i-строка. Ложный ✗ на базовом контракте EXTINT-SVFE-002 (проба —
    имя метода из правила §2), замечание 2026-11-08.

    passport_rows_ok — карточка, у которой тяжёлая ячейка паспорта законно
    остаётся строкой двухколоночной таблицы «лейбл | значение» (карточки контрактов —
    базовый контракт внешней АС, внутренний контракт, карточка вызова: шаблон
    contract-call.md, раздел A — «ячейки §1 в подразделы ради прибора не выводятся»).
    Тогда расплющивание в строке таблицы из двух колонок — i-строка с типом карточки
    (card_type); в таблицах параметров и справочников (три колонки и больше) — ✗.
    passport_rows — строки двухколоночных таблиц карточек этих типов внутри группы сверки
    (`passport_row_keys`) → тип: строка законна и тогда, когда главная карточка группы —
    другого типа (функция), а строка стоит в паспорте контракта той же группы.

    lost_blocks — ячейка → абзацы и пункты, которых нет в карточках модели данных группы
    (card_model.lost_passport_blocks). Строка паспорта карточки типа `data-model` законна (шаблон
    data-model.md: паспорт переносится таблицей) только вместе с полнотой: ненайденный абзац — ✗ с
    его текстом (2026-12-16). Хватает одной пробы: остальные рвёт снятый тег сервиса.

    inside_blocks — ячейка → (блоки, которых нет; блоки внутри более длинного элемента) карточек
    модели данных (card_model.blocks_not_inside): ячейки, которые сторож иначе пропускает — без
    единой пробы в таблицах и короче порога, — сверяются на полноту, уровень ⚠."""
    heavy = heavy_source_cells(src_text)
    if not heavy:
        return [], True
    lines = card_text.splitlines()
    table_lines = [_norm_cell(ln) for ln in lines
                   if ln.lstrip().startswith("|")]
    if not table_lines and inside_blocks is None:
        return [], True
    widths = _table_widths(lines)
    # текст вне таблиц одной строкой: пробы режутся по схлопнутому
    # содержимому и пересекают границы абзацев (как в check_heavy_pair_structure)
    flat_body = " ".join(
        t for t in (_norm_cell(re.sub(r"^[ \t]*[-+*] ", "", ln))
                    for ln in lines if not ln.lstrip().startswith("|"))
        if t)
    bad = 0
    sample = ""
    single = 0
    single_sample = ""
    passport = 0
    passport_sample = ""
    passport_types: set = set()
    model_rows = 0
    model_lost: List[str] = []
    part_lost: List[str] = []
    gone: List[str] = []
    within: List[str] = []

    def completeness(cell: str) -> None:
        if inside_blocks is not None:
            no, yes = inside_blocks(cell)
            gone.extend(b for b in no if b not in gone)
            within.extend(b for b in yes if b not in within)

    whole_outside = False
    for cell in heavy:
        plain = _norm_cell(re.sub(r"^[ \t]*[-+*] ", "",
                                  html_fragment_to_markdown(cell),
                                  flags=re.M))
        if len(plain) < 120:
            completeness(cell)
            continue
        probes = [p for p in (plain[0:40], plain[40:80],
                              plain[len(plain) // 2:len(plain) // 2 + 40])
                  if len(p) >= 30]
        in_rows = [sum(1 for p in probes if p in tl) for tl in table_lines]
        hits = [p for p in probes if any(p in tl for tl in table_lines)]
        if not hits:
            completeness(cell)
            continue
        multi = [k for k, cnt in enumerate(in_rows) if cnt >= 2]
        own = passport_rows or {}
        in_model = [k for k, cnt in enumerate(in_rows)
                    if cnt and widths[k] == 2 and own.get(table_lines[k]) == "data-model"]
        # одна проба при содержимом вне таблиц — совпадение фрагмента, как у прочих типов (ниже)
        if lost_blocks is not None and in_model and all(k in in_model for k in multi) \
                and (multi or not any(p in flat_body for p in probes)):
            model_rows += 1
            model_lost += [b for b in lost_blocks(cell) if b not in model_lost]
        elif multi and all(widths[k] == 2 and (passport_rows_ok or own.get(
                table_lines[k], "data-model") != "data-model")
                         for k in multi):
            passport += 1
            passport_sample = hits[0]
            if not passport_rows_ok:
                passport_types.add(own[table_lines[multi[0]]])
        elif multi and lost_blocks is not None and not lost_blocks(cell, outside_tables=True):
            # ячейка целиком разложена вне таблиц; в строке таблицы — упоминание той же страницы
            # (длинное название накрывает две пробы), не расплющивание
            single += 1
            whole_outside = True
            single_sample = hits[0]
        elif multi and lost_blocks is not None and any(p in flat_body for p in probes):
            # разложена по разделам, но не вся: называется недостающее, а не «расплющена»
            part_lost += [b for b in lost_blocks(cell, outside_tables=True) if b not in part_lost]
        elif multi or not any(p in flat_body for p in probes):
            bad += 1
            sample = hits[0]
        else:
            single += 1
            single_sample = hits[0]
    notes: List[str] = []
    if passport:
        kinds = sorted(passport_types | ({card_type} if passport_rows_ok and card_type else set()))
        kind = f"; тип {', '.join(kinds)}" if kinds else ""
        notes.append(f"i тяжёлая ячейка паспорта остаётся строкой двухколоночной таблицы: {passport} "
                     f"(фрагмент: …{passport_sample[:50]!r}…) — решение 2026-11-08, контур A шаблона "
                     f"contract-call{kind}")
    if model_rows:
        notes.append(f"i паспорт модели данных — строкой двухколоночной таблицы: тяжёлых ячеек {model_rows}, "
                     + (f"не найдено абзацев и пунктов {len(model_lost)}" if model_lost
                        else "все абзацы и пункты на месте"))
    if single:
        notes.append(f"i К-29: фрагмент тяжёлой ячейки источника в строке md-таблицы ×{single} "
                     f"(фрагмент: …{single_sample[:50]!r}…) — {'содержимое ячейки целиком' if whole_outside else 'одна проба из трёх, содержимое ячейки'} "
                     "есть вне таблиц: совпадение, не расплющивание")
    if within:
        notes.append(f"i паспорт модели данных: блоки ячеек источника внутри более длинных пунктов карточки "
                     f"×{len(within)} ({'; '.join(b[:60] for b in within[:4])})")
    if gone:
        notes.append(f"предупреждение: паспорт модели данных — в карточке не найдены абзацы и пункты ячеек "
                     f"источника ×{len(gone)}: " + "; ".join(repr(b[:160]) for b in gone[:8]))
    if model_lost:
        notes.append(f"паспорт модели данных: в карточке нет абзацев и пунктов ячейки источника "
                     f"×{len(model_lost)} ✗ НИЖЕ ПОРОГА")
        notes += [f"      не найдено: {b[:160]!r}" for b in model_lost[:8]]
    if part_lost:
        notes.append("тяжёлая ячейка источника разложена по разделам карточки не целиком: нет абзацев и "
                     f"пунктов ×{len(part_lost)} ✗ НИЖЕ ПОРОГА")
        notes += [f"      не найдено: {b[:160]!r}" for b in part_lost[:8]]
    if bad:
        return (notes + [f"тяжёлая ячейка источника расплющена строкой md-таблицы "
                         f"×{bad} (фрагмент: …{sample[:50]!r}…) — содержимое "
                         "разворачивается в соответствующий РАЗДЕЛ ШАБЛОНА по "
                         "эталону конвертера (--cell-to-md «<лейбл ячейки>»), не "
                         "строкой таблицы ✗ НИЖЕ ПОРОГА"],
                False)
    return notes, not model_lost and not part_lost


# маркер контура в тексте пункта: «[O2+NEW]», «[КК_ВК]», «[ОНБ_2021]»
_CONTOUR_MARK_RE = re.compile(r"\[([^\[\]\n]{1,30})\]")
_LI_RE = re.compile(r"<li\b[^>]*>(?:(?!<li\b|</li>).)*</li>", re.S | re.I)


def _drop_foreign_items(cell: str, own: str) -> Tuple[str, int]:
    """Пункты списка ячейки страницы-копии метода, у которых первый маркер контура — не
    этого сервиса (основа маркера до «_» ≠ own), снимаются: чужие точки вызова (Р-1,
    решение владельца канона 2026-11-02; КК CALL-EXT-024/025). Пункт без маркера и со своим
    маркером остаётся. Вложенный пункт снимается вместе с родителем, сам по себе — нет."""
    n = 0

    def repl(m: "re.Match[str]") -> str:
        nonlocal n
        mark = _CONTOUR_MARK_RE.search(re.sub(r"<[^>]+>", "", m.group(0)))
        if mark and mark.group(1).split("_")[0].strip().upper() != own:
            n += 1
            return ""
        return m.group(0)

    return _LI_RE.sub(repl, cell), n


_API_PATH_RE = re.compile(r"(?i)\b(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s*(/[^\s`]+)")
_API_LINE_RE = re.compile(
    r"(?i)^(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s*(/[^\s]+)\s+[-–—]\s+(.+)$")
_API_VERSION_RE = re.compile(r"/v\d+(?:\.\d+)?(?=/|$)")


def _same_api_path(source_path: str, matrix_path: str) -> bool:
    """Версия, добавленная в матрице к пути без версии в источнике, допустима."""
    if source_path == matrix_path:
        return True
    return (not _API_VERSION_RE.search(source_path)
            and source_path == _API_VERSION_RE.sub("", matrix_path))


def _traced_api_actions(md: str, matrix_section: str, consumer_id: str
                        ) -> Optional[Tuple[List[str], str]]:
    """Подтверждённые операции и остаток ячейки для обычной сверки К-25d.

    Недостаточно одного совпадения: каждая техническая строка должна быть
    привязана к этой функции в разделе API матрицы.
    """
    if not matrix_section or not consumer_id:
        return None
    covered = []
    own_id = re.compile(r"(?<![\w.-])" + re.escape(consumer_id) + r"(?![\w.-])")
    for line in matrix_section.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = table_cells(line.strip())
        if len(cells) < 2 or not own_id.search(cells[1]):
            continue
        match = _API_PATH_RE.search(cells[0])
        if match:
            covered.append((match.group(1).upper(), match.group(2)))
    if not covered:
        return None
    actions = []
    remainder = []
    for line in md.splitlines():
        candidate = re.sub(r"^[ \t]*[-+*]\s+", "", line.strip()).replace("`", "")
        match = _API_LINE_RE.fullmatch(candidate)
        if match is None:
            remainder.append(line)
            continue
        if not any(match.group(1).upper() == method
                   and _same_api_path(match.group(2), path) for method, path in covered):
            return None
        actions.append(match.group(3))
    return (actions, "\n".join(remainder).strip()) if actions else None


def _action_words(text: str) -> List[str]:
    return re.findall(r"\w+", _norm_cell(text).replace("_", " ").replace("-", " "))


def _ordered_words(need: List[str], have: List[str]) -> bool:
    pos = 0
    for word in have:
        if word == need[pos]:
            pos += 1
            if pos == len(need):
                return True
    return False


def _missing_api_action(card_text: str, actions: List[str]) -> str:
    """У каждой операции должен быть свой конечный пункт действия в функции.

    Контекст родительских пунктов учитывается: действие может быть названо в
    шаге, а объект — во вложенном пункте. Соседние ветви не смешиваются.
    """
    leaves = []
    stack = []
    for line in card_text.splitlines():
        if line.startswith("#"):
            stack.clear()
        bullet = re.match(r"^(\s*)[-+*]\s+(.+)$", line)
        if bullet:
            indent = len(bullet.group(1).expandtabs(2))
            while stack and stack[-1][0] >= indent:
                stack.pop()
            if stack:
                leaves[stack[-1][2]][2] = False
            words = _action_words(bullet.group(2))
            context = [word for _level, parent, _idx in stack for word in parent] + words
            idx = len(leaves)
            leaves.append([words, context, True])
            stack.append((indent, words, idx))
        elif line.strip() and not line.lstrip().startswith("|"):
            words = _action_words(line)
            leaves.append([words, words, True])
    candidates = []
    for action in actions:
        need = _action_words(action)
        if not need:
            return action
        obj = need[1:] or need
        choices = []
        for idx, (words, context, leaf) in enumerate(leaves):
            if not leaf or len(words) < len(obj):
                continue
            if (any(words[i:i + len(obj)] == obj
                    for i in range(len(words) - len(obj) + 1))
                    and _ordered_words(need, context)):
                choices.append(idx)
        if not choices:
            return action
        candidates.append(choices)
    order = sorted(range(len(actions)), key=lambda i: len(candidates[i]))
    owner = {}

    def assign(action: int, seen: set) -> bool:
        for leaf in candidates[action]:
            if leaf in seen:
                continue
            seen.add(leaf)
            previous = owner.get(leaf)
            if previous is None or assign(previous, seen):
                owner[leaf] = action
                return True
        return False

    for action in order:
        if not assign(action, set()):
            return actions[action]
    return ""


def check_heavy_pair_structure(card_text: str,
                               src_text: str,
                               own_contour: str = "",
                               call_texts: Optional[List[Tuple[str, str]]] = None,
                               api_matrix_section: str = "", consumer_id: str = "",
                               action_text: Optional[str] = None
                               ) -> Tuple[List[str], bool]:
    """К-25d (обобщение): профиль КАЖДОЙ лейбл-секции тяжёлой пары
    (найденной по началу содержимого, лейбл безразличен) обязан
    начинаться профилем эталона конвертера — склейка абзацев в
    простыню видна как усечение профиля.

    own_contour — основа маркера сервиса (например «КК») у страницы-копии метода: пункты
    списков с чужим маркером контура из эталона снимаются (i-строка с числом).

    call_texts — карточки вызова потребителей базового контракта (--call). Ячейка, ни одна проба
    которой не найдена в контракте, сверяется с карточками всеми блоками — абзацами и пунктами
    списков; блок найден, если равен целому элементу карточки. Список лейблов не ведётся:
    признак — содержимое.
    Все блоки в одной карточке — i-строка с лейблом и именем карточки (`_lost_blocks`).
    Перечень ссылок (`_points_in_calls`) может быть разложен по карточкам нескольких
    потребителей: каждая точка ищется во всех, все найдены — i-строка с именами карточек.
    Ненайденный блок — ✗ с его текстом; у ячейки, которой в карточке меньше половины и пробы
    которой не прошли, — прежняя общая строка. Блок обычной ячейки, стоящий целым элементом в
    самом контракте, не потерян; точка и абзац перечня засчитываются только по карточке: дом точки
    вызова — карточка потребителя. Без call_texts — как прежде.

    api_matrix_section и consumer_id подтверждают техническую адресацию
    собственных операций; action_text ограничивает сверку действий самой
    карточкой функции, без соседних файлов группы."""
    pairs = heavy_source_pairs(src_text)
    heavy = [c for _l, c in pairs]
    labels = [_pair_label(lb) for lb, _c in pairs]
    if not heavy:
        return [], True
    dropped = 0
    if own_contour:
        cleaned = []
        for cell in heavy:
            c, k = _drop_foreign_items(cell, own_contour.upper())
            dropped += k
            cleaned.append(c)
        heavy = cleaned
    lines = card_text.splitlines()
    # пробы режутся по СХЛОПНУТОМУ содержимому ячейки и могут пересекать
    # границы абзацев эталона («Функция вызывается:» + список — проба
    # склейка двух блоков): построчный поиск требовал склеивать первые
    # строки секций и противоречил профилю — исполнитель подгонял текст
    # под прибор (дозаход 5.5-фикс, 2026-08-19). Ищем в конкатенате
    # не-табличных строк с маппингом позиции → строка старта.
    _offs: List[Tuple[int, int]] = []
    _parts: List[str] = []
    _pos = 0
    for _i, _ln in enumerate(lines):
        if _ln.lstrip().startswith("|"):
            continue
        # маркеры списков срезаются как при нарезке проб — иначе
        # проба «p+li» не совпадает со строкой «- …»
        _t = _norm_cell(re.sub(r"^[ \t]*[-+*] ", "", _ln))
        if not _t:
            continue
        _offs.append((_pos, _i))
        _parts.append(_t)
        _pos += len(_t) + 1
    flat_body = " ".join(_parts)
    bad = 0
    sample = ""
    lost_action = ""
    lost_content = ""
    report_notes: List[str] = []
    moved: List[Tuple[str, str]] = []
    lost_points: List[str] = []
    if dropped:
        report_notes.append(f"i чужие точки вызова страницы-копии: {dropped} снято (Р-1) — пункты "
                            "с маркером контура не этого сервиса в карточке не требуются")
    for hi, cell in enumerate(heavy):
        md = html_fragment_to_markdown(cell)
        traced = _traced_api_actions(md, api_matrix_section, consumer_id)
        if traced is not None:
            actions, remainder = traced
            own_text = action_text if action_text is not None else card_text
            missing = _missing_api_action(own_text, actions)
            own_flat = _flat_lines(own_text)
            missing_content = next(
                (probe for line in remainder.splitlines()
                 if (probe := _flat_lines(line)) and probe not in own_flat), "")
            if missing or missing_content:
                bad += 1
                sample = missing or missing_content
                lost_action = missing
                lost_content = missing_content
                continue
            report_notes.append(
                f"i К-25d: пути собственных операций в матрице, "
                f"действия в функции ×{len(actions)}")
            if not remainder:
                continue
            md = remainder
        expected = _md_profile(md.splitlines())
        if len(expected) < 3:
            continue
        # маркеры цитат «> » (перевод margin-left выгрузки) срезаются
        # при нарезке проб, как маркеры списков: в карточке цитаты
        # запрещены (вложенность — списками), и проба с «> » не
        # находилась никогда — quote-first ячейка сверялась по одной
        # средней пробе и падала при любой законной раскладке (FB-44
        # КК, fun-cl-33). Профиль expected берётся из md как есть.
        plain = _norm_cell(re.sub(r"^[ \t]*[-+*] ", "",
                                  re.sub(r"^[ \t]*(?:>[ \t]*)+", "", md,
                                         flags=re.M),
                                  flags=re.M))
        probes = [p for p in (plain[:40], plain[40:80],
                              plain[len(plain) // 2:len(plain) // 2 + 40])
                  if len(p) >= 30]
        if not probes:
            continue
        # сверка с ЛУЧШИМ вхождением, не с первым: начало ячейки
        # легитимно дублируется в «Назначении» (первые предложения
        # дословно — решение аналитика), полное содержимое — в
        # «Поведении»; сверка с первым вхождением флагала дубль и
        # спровоцировала подстройку формы (пилот 5.5, fun-sys-03)
        starts: List[int] = []
        for pr in probes:
            j = flat_body.find(pr)
            while j != -1:
                k = max((idx for off, idx in _offs if off <= j),
                        default=None)
                if k is not None and k not in starts:
                    starts.append(k)
                j = flat_body.find(pr, j + 1)
        starts.sort()
        start = starts[0] if starts else None
        if start is None:
            # ни одна проба не найдена вне таблиц: либо контент в
            # |-строке (зона check_heavy_cells), либо ПОТЕРЯН
            rows = [_norm_cell(ln) for ln in lines if ln.lstrip().startswith("|")]
            in_table = any(pr in tl for pr in probes for tl in rows)
            points = _points_in_calls(cell, call_texts) if call_texts else None
            if in_table and points is not None:
                # в таблице контракта названа одна из точек (например, в «Потребителях»), а не
                # стоит вся ячейка строкой паспорта — точки сверяются с карточками
                in_table = any(all(_point_key(p[1])[1] in tl for p in points) for tl in rows)
            if not in_table:
                if points is not None:
                    lost = [(f"точка вызова „{text}“ не найдена" if is_item else
                             f"абзац „{text}“ не найден")
                            + f" ни в одной из {len(call_texts)} переданных карточек вызова"
                            for is_item, text, names in points if not names]
                    common = [n for n, _t in call_texts if all(n in p[2] for p in points)]
                    if lost:
                        lost_points.append(f"точки вызова ячейки «{labels[hi]}»: " + "; ".join(lost)
                                           + " ✗ НИЖЕ ПОРОГА")
                    elif common:
                        moved.append((labels[hi], common[0]))
                    else:
                        items = [(text, names) for is_item, text, names in points if is_item]
                        report_notes.append(
                            f"i точки вызова ячейки паспорта — в карточках вызова: «{labels[hi]}», "
                            f"точек {len(items)} — "
                            + "; ".join(f"„{text}“ ({', '.join(names)})" for text, names in items))
                    continue
                if call_texts:
                    # содержимое владельца: блок, стоящий целым элементом в контракте, не потерян
                    own_elements = _card_elements(card_text)
                    in_card, missing_blocks, hits = _lost_blocks(md, call_texts)
                    missing_blocks = [(k, t) for k, t in missing_blocks
                                      if not _has_element(k, own_elements)]
                    if hits and not missing_blocks:
                        moved.append((labels[hi], in_card))
                        continue
                    # совпали только служебные строки («Иначе», «Шаг 1») — ячейка в карточку не
                    # вынесена, сообщение прежнее
                    if hits and (hits >= len(missing_blocks) or _heavy_in_call(probes, call_texts)):
                        lost_points.append(
                            f"содержимое тяжёлых пар расходится с карточкой вызова: ячейка «{labels[hi]}» "
                            f"стоит в {in_card} не целиком, нет: "
                            + "; ".join(f"„{t[:160]}{'…' if len(t) > 160 else ''}“" for _k, t in missing_blocks)
                            + " ✗ НИЖЕ ПОРОГА")
                        continue
                bad += 1
                sample = probes[0]
            continue
        # граница секции — только заголовок или таблица: строки «**…**»
        # НЕ граница (внутри секций легитимны жирные «**ИНАЧЕ**» и
        # т.п. — ложная граница усекала профиль и спровоцировала обход
        # невидимым U+200B; сравнение префиксное, лишний хвост безвреден)
        matched = False
        listy = False
        for st in starts:
            section: List[str] = []
            for ln in lines[st:]:
                if ln.startswith("#") or ln.lstrip().startswith("|"):
                    break
                section.append(ln)
            actual = _md_profile(section)
            if (len(actual) >= len(expected)
                    and actual[:len(expected)] == expected):
                matched = True
                break
            # раскладка markdown-списком (решение владельца 2026-08-29,
            # README SCR-CL-01): канонная форма вложенности — списки с
            # жирной нотацией, а эталон конвертера несёт quote-абзацы
            # (перевод margin-left выгрузки) — профили расходятся
            # ЗАКОННО. Профильная сверка уступает: склейку в простыню
            # теперь ловят сторожа сплющивания (≥2 «если»/шаги/длина),
            # содержимое — сверка ячеек и литералов.
            if (sum(1 for a in actual[:max(len(expected), 1)]
                    if a.startswith("li")) >= len(expected) // 2):
                listy = True
        if listy and not matched:
            report_notes.append(
                "i тяжёлая пара разложена markdown-списком — профиль "
                "эталона конвертера (quote-абзацы) не требуется "
                "(решение 2026-08-29: канонная форма вложенности — "
                "списки); полноту держат сторожа содержимого")
            continue
        if not matched:
            bad += 1
            sample = probes[0]
    if moved:
        report_notes.append(
            f"i тяжёлая ячейка паспорта — в карточке вызова: {len(moved)} — "
            + "; ".join(f"«{lb}» ({n})" for lb, n in moved)
            + " (в контракте ни одной пробы, в карточке все; шаблон contract-call, раздел A)")
    report_notes.extend(lost_points)
    if bad:
        detail = (f"действие {lost_action!r} не найдено; " if lost_action else
                  f"фрагмент {lost_content!r} не найден; " if lost_content else "")
        return (report_notes
                + [f"содержимое/структура тяжёлых пар расходится с "
                   f"эталоном конвертера ×{bad} ({detail}пример: "
                   f"…{sample[:45]!r}…) — содержимое ячейки "
                   "раскладывается в соответствующий раздел шаблона с "
                   "абзацами и уровнями КАК В ЭТАЛОНЕ "
                   "(--cell-to-md «<лейбл>») ✗ НИЖЕ ПОРОГА"], False)
    return report_notes, not lost_points


def check_passport_cell_structure(card_text: str,
                                  src_text: str) -> Tuple[List[str], bool]:
    """К-25: лейбл-секция «Что делает функция» обязана структурно
    совпадать с эталонной конвертацией ячейки источника (профиль
    «абзац/пункт@уровень» в порядке следования)."""
    # К-25d (2026-08-18): ul-ограничение снято — p-абзацные ячейки
    # сверяются тоже (fun-sys-03: шесть абзацев источника склеены в
    # один; профиль [p×6] vs [p×1] ловит склейку тривиально)
    cell = passport_cell_html(src_text)
    if cell is None:
        return [], True
    # секция: от отдельной строки-лейбла до следующего заголовка/таблицы
    lines = card_text.splitlines()
    start = next((i for i, ln in enumerate(lines)
                  if "Что делает функция" in ln
                  and not ln.lstrip().startswith("|")), None)
    if start is None:
        return [], True  # отсутствие/таблица — ветки К-24/К-24b
    section: List[str] = []
    for ln in lines[start + 1:]:
        if ln.startswith("#") or ln.lstrip().startswith("|"):
            break
        section.append(ln)
    expected = _fragment_profile(cell)
    actual = _md_profile(section)
    if expected != actual:
        def _short(p: List[str]) -> str:
            s = ",".join(p[:12])
            return s + ("…" if len(p) > 12 else "")
        return [f"структура секции «Что делает функция» расходится с "
                f"ячейкой источника: эталон {len(expected)} элементов "
                f"[{_short(expected)}], в карточке {len(actual)} "
                f"[{_short(actual)}] — эталон даёт конвертер "
                "нормализатора (--cell-to-md) ✗ НИЖЕ ПОРОГА"], False
    return [], True


# --- К-34 (2026-08-19): лейбл-секции паспорта в карточках функций ---
#
# Решение аудита 2026-08-18: у шаблона function нет слота «паспорт» —
# лейблы ячеек источника («Что делает функция», «Как вызывается
# функция», «Доступность функции»…) НЕ переносятся, содержимое
# раскладывается по штатным разделам шаблона. Сторожа содержимого
# (пробы/профиль) размещение не видели — карточки со свалкой паспорта
# в «Назначении» стояли зелёными (вопрос аналитика по fun-sys-02).
# Инвариант — ПРОИСХОЖДЕНИЕ, не жирность: флагуется строка, дословно
# совпадающая с лейблом двухъячеечной пары источника (жирным абзацем
# или парой-таблицей); жирный текст ВНУТРИ значения ячейки
# («ПРИМЕЧАНИЯ!») — контент, переносится как есть и не флагуется.
# Только type: function — у data-model паспорт-таблица легитимна (Э-1).

_PAIR_LABEL_RE = re.compile(
    r"<tr[^>]*>\s*<t[hd][^>]*>((?:(?!</?t[dr]).)*?)</t[hd]>\s*<td",
    re.S | re.I)


def source_pair_labels(src_text: str) -> set:
    labels = set()
    for m in _PAIR_LABEL_RE.finditer(src_text):
        lbl = re.sub(r"<[^>]+>", " ", m.group(1))
        lbl = re.sub(r"\s+", " ", lbl).strip().strip(":").strip()
        if len(lbl) >= 6:
            labels.add(lbl)
    return labels


def check_label_sections(card_text: str,
                         src_text: str) -> Tuple[List[str], bool]:
    labels = source_pair_labels(src_text)
    if not labels:
        return [], True
    bad: List[str] = []
    for ln in card_text.splitlines():
        s = ln.strip()
        m = re.fullmatch(r"\*\*([^*]+?)\*\*", s)
        if m is None:
            m = re.match(r"\|\s*\*\*([^*|]+?)\*\*\s*\|", s)
        if m is None:
            continue
        t = m.group(1).strip().strip(":").strip()
        if t in labels:
            bad.append(t)
    if not bad:
        return [], True
    uniq = sorted(set(bad))
    return [f"К-34 лейбл-секции паспорта источника ×{len(bad)} "
            f"({', '.join(repr(t) for t in uniq[:4])}) — лейблы ячеек "
            "источника в карточку функции не переносятся (ни жирной "
            "строкой, ни парой-таблицей): содержимое раскладывается в "
            "соответствующий РАЗДЕЛ ШАБЛОНА ✗ НИЖЕ ПОРОГА"], False
