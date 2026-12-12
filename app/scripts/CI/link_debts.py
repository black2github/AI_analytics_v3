# app/scripts/CI/link_debts.py
#
# Сторож долгов ссылок: URL несёт два смысла — семантический (связь) и
# навигационный (переход). Семантику держит матрица трассировки; навигацию
# восстанавливает заход-создатель цели (правило create-artifact «закрытие
# входящих долгов»). Утилита проверяет, что механизм не молчит:
#
#   1) ПРОСРОЧКА: долг, чья цель уже существует в комплекте, — брак
#      (заход-создатель не закрыл входящие долги: ссылка не проставлена).
#   2) ИСПОЛНИМОСТЬ: дословное имя долга находится в документе-ожидателе
#      (иначе долг нельзя закрыть механической заменой «имя → ссылка» —
#      нарушена дословность упоминания, чинить в документе).
#
# Формат строки долга в матрице (create-artifact, «Границы скоупа»):
#   | <FROM-ID[, FROM-ID…]> | — | нет целевого артефакта <тип> «<дословное имя>» — требуется заход <скилл> |
# Имя опционально для однофайловых типов (rbac): существование проверяется
# по типу в реестре ID. Диапазоны FROM («FUN-BNK-01…05») разворачиваются.
#
# Второй формат (решение 2026-10-14, комментарии платформы AI Factory: реестр
# долгов должен включать все известные проблемы, не только отсутствующие
# ссылки) — долг БЕЗ отсутствующей цели:
#   | <FROM-ID[, …]> | — | долг <вид>: «<формулировка>» — причина: <…>; ответственный: <кто>;
#     ограничение: <какое поведение нельзя разрабатывать>; закрытие: <условие>[; источник: OQ-NNN] |
# Виды — закрытый перечень: открытый вопрос, противоречие, правило на
# изображении, источник недоступен. Поля ответственный / ограничение /
# закрытие обязательны; у вида «открытый вопрос» обязателен источник OQ-NNN
# (журнал open-questions.md в docs-репозиторий не переезжает — вопрос должен
# жить в строке целиком). Просрочка и исполнимость к таким строкам не
# применяются (цели нет); сторожится полнота полей и наличие FROM-ID в
# реестре. Раньше такие строки раздел тихо игнорировал.
#
# Вид «вне плана» (FB-29 КК, решение владельца канона 2026-10-20): цель
# ссылки не появится по решению — подсервис вне плана миграции; долг
# остаётся видимым, снятия открытого долга нет:
#   | <FROM-ID> | — | долг вне плана: «<дословное имя>» — причина: подсервис <слаг>
#     вне плана миграции (OQ-NNN); ответственный: владелец комплекта;
#     ограничение: <…>; закрытие: включение подсервиса в план |
# OQ-NNN обязателен (решение владельца комплекта записано). Ограничитель:
# видом нельзя спрятать исполнимый долг — слаг из причины сверяется с
# подсервисами migration-plan.md комплекта (только ⚠).
#
# Закрытие долга (решение владельца 2026-11-20): в разделе долгов стоят только
# открытые долги; закрытый долг снимается из матрицы — строка удаляется (ключ
# --close для долга без цели). След закрытия — коммит и, если у долга был
# источник OQ-NNN, запись журнала (закрывается по своей норме). Прежние формы
# закрытой строки — ID цели во второй колонке и приписка «; закрыт: <дата>, …» —
# распознаются, в счёт открытых и в разбор долгов не входят (ни здесь, ни у гейта
# и других потребителей разбора) и печатаются предупреждением «к удалению: N»;
# снимает их режим --prune-closed (без --write — перечень). Строку формы «цель
# во второй колонке», чья цель — голый ID вне реестра матрицы, чистка не трогает:
# закрытие не подтверждено, перечень — отдельно. Долг вида «открытый вопрос»
# сверяется с записью журнала open-questions.md (адрес — find_kit_file): долг
# открыт, а запись закрыта по норме — ⚠; закрытая строка, пока не снята, —
# ⚠ при открытой записи. Записи, закрытые до нормы в прежних формах, не
# сверяются; журнала нет (docs-репозиторий) — строка i.
#
# Стадии запуска (одна утилита, три рубежа): самопроверка агента в заходе →
# приёмка эксперта → CI docs-репо (после переезда комплекта).
#
# Мягкий гейт: код 0 и отчёт; --strict — код 2 при нарушениях.

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
try:
    from kitcheck import fs as _fs  # noqa: E402
    from kitcheck.fence import code_flags as fence_code_flags, issues as fence_issues  # noqa: E402
    from kitcheck.md import blank_code, in_human_dir, split_cells, stray_table_lines  # noqa: E402
    from kitcheck.checks.review_guards import (  # noqa: E402
        OQ_CLOSE_FORM_SINCE, OQ_ENTRY_RE, oq_close_ref, oq_closed_new_form, oq_status_class,
        oq_statuses)
    from source_coverage import (  # noqa: E402
        artifact_page_ids, find_kit_file, plan_slugs, read_inventory)
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .kitcheck import fs as _fs  # type: ignore  # noqa: E402
    from .kitcheck.fence import code_flags as fence_code_flags, issues as fence_issues  # type: ignore  # noqa: E402
    from .kitcheck.md import blank_code, in_human_dir, split_cells, stray_table_lines  # type: ignore  # noqa: E402
    from .kitcheck.checks.review_guards import (  # type: ignore  # noqa: E402
        OQ_CLOSE_FORM_SINCE, OQ_ENTRY_RE, oq_close_ref, oq_closed_new_form, oq_status_class,
        oq_statuses)
    from .source_coverage import (  # type: ignore  # noqa: E402
        artifact_page_ids, find_kit_file, plan_slugs, read_inventory)

_DEBT_RE = re.compile(
    r"нет целевого артефакта\s+([\w./-]+)(?:\s+«([^»]+)»)?", re.IGNORECASE)
# Межсервисный долг: цель принадлежит другому сервису Экосистемы —
# владелец указывается в строке долга («…«имя» у владельца <service-id>…»,
# create-artifact «Недостающая цель ссылки», микро-волна 2026-08-23).
# Локальная просрочка для таких долгов не проверяется (цель живёт в
# чужом репозитории), исполнимость имени — как обычно.
_OWNER_RE = re.compile(r"»\s+у\s+владельца\s+([\w.-]+)", re.IGNORECASE)
_ROW_RE = re.compile(r"^\|(.+)\|\s*$")
OUT_OF_PLAN_KIND = "вне плана"
ISSUE_KINDS = ("открытый вопрос", "противоречие", "правило на изображении",
               "источник недоступен", OUT_OF_PLAN_KIND)
# слаг подсервиса в причине долга «вне плана»: «подсервис bc-widget» / «зона bc-widget»
_CAUSE_SLUG_RE = re.compile(r"(?:подсервис|зона)\s+`?([a-z0-9][a-z0-9-]*)", re.IGNORECASE)
_OQ_ANY_RE = re.compile(r"\bOQ-\d+\b")
_ISSUE_RE = re.compile(
    r"долг\s+(" + "|".join(ISSUE_KINDS) + r")\s*:\s*«([^»]+)»", re.IGNORECASE)
_ISSUE_FIELD_RES = {
    "cause": re.compile(r"причина:\s*([^;|]+)", re.IGNORECASE),
    "responsible": re.compile(r"ответственный:\s*([^;|]+)", re.IGNORECASE),
    "constraint": re.compile(r"ограничение:\s*([^;|]+)", re.IGNORECASE),
    "closure": re.compile(r"закрытие:\s*([^;|]+)", re.IGNORECASE),
    # OQ-NNN — журнал рабочего репозитория; T-<JIRA-ID>[-NN] — постановка
    # tasks/<JIRA-ID>.md режима C (в docs-репозитории журнала нет; полигон 15.10)
    # ссылка на карточку комплекта («[RBAC-001](srs/rbac.md#2)» или «rbac.md#2») — вопрос решён
    # содержимым карточки (постановка 2026-11-09, П-4: такая ссылка не распознавалась, строка
    # получала ✗ «нет полей источник»); признак — путь .md, свободный текст источником не считается
    "source": re.compile(r"источник:\s*(OQ-\d+|T-[A-Z][A-Z0-9]*-\d+(?:-\d+)?"
                         r"|\[[^\]]+\]\([^)\s]+\.md(?:#[^)\s]*)?\)|[\w./-]+\.md(?:#[\w.-]+)?)",
                         re.IGNORECASE),
}
ISSUE_REQUIRED = {"responsible": "ответственный", "constraint": "ограничение",
                  "closure": "закрытие"}
# приписка закрытия долга без цели (прежняя форма, до 2026-11-20): «; закрыт: <дата>,
# <коммит/тег>» — «закрыт» с двоеточием сразу после слова, поле «закрытие:» под неё не
# подходит; внутри «…» (формулировка, цитата) приписка не ищется
_ISSUE_CLOSED_RE = re.compile(
    r"(?:^|[;|])\s*закрыт:\s*(\d{4}-\d{2}-\d{2}|\d{2}\.\d{2}\.\d{4})([^;|]*)", re.IGNORECASE)
_GUILLEMET_SPAN_RE = re.compile(r"«[^«»]*»")


def _blank_guillemets(s: str) -> str:
    """Текст в «…» (с вложенными) заменён пробелами той же длины."""
    prev = None
    while prev != s:
        prev, s = s, _GUILLEMET_SPAN_RE.sub(lambda m: " " * len(m.group(0)), s)
    return s


def issue_closed(row: str) -> Optional[str]:
    """Приписка закрытия долга без цели («закрыт: <дата>, …») или None — долг открыт."""
    m = _ISSUE_CLOSED_RE.search(_blank_guillemets(row))
    return (row[m.start(1):m.end(2)]).strip().rstrip(",") if m else None

# Третий формат — пробел НФТ (шаблон nfr.md, скилл create-nfr): это не
# отсутствующий артефакт, а ячейка/пункт с «не выявлено» / «требует
# уточнения» (или заголовок скелета) на странице типа:
#   | nfr-<код> | — | «<дословный фрагмент со страницы>» |
# Просрочка «цель уже существует» к пробелу не применяется — тексту и
# положено стоять на странице. Исполнимость та же: цитата находится в
# файле страницы типа.
_GAP_RE = re.compile(r"—\s+«([^»]+)»\s*$")

# Четвёртый формат — обязательный долг настраиваемого параметра (скилл
# create-artifact: «параметр <ключ> не зафиксирован — требуется дозаход
# create-data-model»). До 2026-10-15 раздел такие строки молча пропускал
# (ЗК-29 реестра замечаний ОНБ-В: матрица ОНБ-В:227). Просрочка — ключ уже
# есть в data-model/dictionaries.md; исполнимость — ключ назван в
# документе-ожидателе.
_PARAM_DEBT_RE = re.compile(r"параметр\s+(.+?)\s+не\s+зафиксирован", re.IGNORECASE)
_DEBTS_HEADING = "Долги по ссылкам"
# раздел узнаётся и под нестандартным именем («Долги ссылок» у КК, 16.10):
# иначе строки не сторожатся и гейт показывает ложную чистоту; отклонение
# имени от нормы — отдельное предупреждение (имя раздела — структурный факт,
# по нему раздел читают гейт переноса и платформа)
_DEBTS_HEADING_RE = re.compile(r"долг\w*\s+(?:по\s+)?ссыл", re.IGNORECASE)
_SEP_CELL_RE = re.compile(r"^:?-{3,}:?$")
# закрытый долг: во 2-й колонке ID появившейся цели — голый или markdown-ссылкой
# «[ID](путь)» / «[ID Название](путь)» (форма 5; КК 16.10 — 43 строки ссылками)
_CLOSED_TARGET_RE = re.compile(
    r"^\[?(?:[A-ZА-Я]{2,}[-\w]*|nfr(?:-[a-z]{3}(?:-\d{3})?)?)(?:\.\d+)*(?:\.\.\d+)?(?:[^\]]*\])?(?:\([^)]*\))?$")
_LINK_ONLY_RE = re.compile(r"^(?:\[[^\]]+\]\([^)]+\)\s*,?\s*)+$")


def _closed_debt(cells: List[str]) -> bool:
    """Закрытый долг (цель появилась): во 2-й колонке ID цели — голый, ссылкой,
    перечнем или диапазоном (`FUN-SYS-07, FUN-SYS-08`, `EXTINT-F1-008..013`);
    либо «—» во 2-й и только ссылки на карточки в 3-й (КК, 16.10)."""
    if len(cells) < 2:
        return False
    if cells[1] != "—":
        toks = [t.strip() for t in cells[1].split(",") if t.strip()]
        return bool(toks) and all(_CLOSED_TARGET_RE.match(t) for t in toks)
    return len(cells) >= 3 and bool(_LINK_ONLY_RE.match(cells[2]))
# базовый контракт внешней АС (docs-external-contracts): «нет базового контракта
# «<имя>» [у владельца <код АС>] — требуется контур base» — форма 1 с типом
# base-contract; владелец — внешняя система, в каталоге сервисов её нет
_BASE_DEBT_RE = re.compile(r"нет\s+базового\s+контракта\s+«([^»]+)»", re.IGNORECASE)


# Волна 9 ОНБ-В (ЗК-10, ЗК-11): долг «требуется заход create-data-model /
# create-internal-contracts» на цель, которая похоже принадлежит другому сервису или
# внешней системе (команда ОНБ-В завела 9 таких долгов на чужие данные и 8 — на чужие
# методы; формула «у владельца» не применялась). Только ⚠: квалификацию цели делает
# аналитик (create-artifact, правило долга).
_FOREIGN_SKILL_RE = re.compile(r"требуется\s+заход\s+(create-data-model|create-internal-contracts)",
                               re.IGNORECASE)
_FOREIGN_DM_WORDS = ("справочник", "подразделени", "классификатор", "внешн")
_FOREIGN_STOP = {"сервис", "сервиса", "система", "системы", "банк", "банка", "банке",
                 "функция", "функции", "концепция"}
# общие основы, которые в каталоге редки, но в именах целей обычны («Заявка на управление …»)
_FOREIGN_STOP_STEMS = {"управ"}
_LETTER = r"A-Za-zА-Яа-яЁё"


def _word_re(tok: str):
    return re.compile(r"(?<![" + _LETTER + r"])" + re.escape(tok) + r"(?![" + _LETTER + r"])",
                      re.IGNORECASE)


def _stem(word: str) -> str:
    """Основа слова для сравнения форм («заявка», «заявки», «заявок» → «заявк»)."""
    return word.lower().replace("ё", "е")[:5]


def foreign_target_signs(catalog: Optional[List[dict]], own: Optional[str]):
    """Признаки чужих сервисов из каталога: ([(регулярка, признак, service-id)], теги
    своего сервиса). Слово названия значимо, если длиной от 5 букв, не общее и его
    основа встречается в названии только одного сервиса каталога; тег в квадратных
    скобках — от 3 букв. Свой сервис (`service:` комплекта — код или ключ каталога)
    признаков не даёт."""
    if not catalog:
        return [], set()
    names = [(s.get("code") or "", s.get("key") or "", s.get("name") or "")
             for s in catalog if isinstance(s, dict)]
    freq: Dict[str, int] = {}
    for _c, _k, nm in names:
        for st in {_stem(w) for w in re.findall(r"[" + _LETTER + r"]{5,}", nm)}:
            freq[st] = freq.get(st, 0) + 1
    out = []
    own_tags = set()
    for code, key, nm in names:
        if not code:
            continue
        if own and own in (code, key):
            own_tags |= {t.strip() for t in re.findall(r"\[([^\]]+)\]", nm)}
            continue
        out.append((_word_re(code), f"код сервиса {code}", code))
        if len(key) >= 2:
            out.append((_word_re(key), f"ключ сервиса {key} ({code})", code))
        for tag in re.findall(r"\[([^\]]{3,})\]", nm):
            out.append((_word_re(tag.strip()), f"тег сервиса [{tag.strip()}] ({code})", code))
        for w in {w for w in re.findall(r"[" + _LETTER + r"]{5,}", nm)}:
            if (w.lower() not in _FOREIGN_STOP and _stem(w) not in _FOREIGN_STOP_STEMS
                    and freq.get(_stem(w), 0) <= 1):
                rx = re.compile(r"(?<![" + _LETTER + r"])" + re.escape(_stem(w)) + r"[" + _LETTER + r"]*",
                                re.IGNORECASE)
                out.append((rx, f"слово «{w}» названия сервиса {code}", code))
    return out, own_tags


def _own_service(docs_root: Path) -> Optional[str]:
    """Код документируемого сервиса — самый частый `service:` в шапках комплекта."""
    seen: Dict[str, int] = {}
    for p in list(docs_root.rglob("*.md"))[:400]:
        try:
            head = _fs.read_text(p, encoding="utf-8", errors="replace")[:600]
        except OSError:
            continue
        m = re.search(r"^service:\s*['\"]?([\w.-]+)", head, re.M)
        if m:
            seen[m.group(1)] = seen.get(m.group(1), 0) + 1
    return max(seen, key=seen.get) if seen else None


def foreign_target_sign(name: str, skill: str, signs, own_tags=frozenset()) -> Optional[str]:
    """Первый признак чужой цели в имени долга либо None. Имя с тегом своего сервиса
    или его подсервиса («[КК]», «[КК_ЛК] …») — своя цель."""
    tag = re.match(r"\s*\[([^\]]+)\]", name)
    if tag and any(tag.group(1).strip() == t or tag.group(1).strip().startswith(t + "_")
                   for t in own_tags):
        return None
    # для данных сначала признаки внешней системы и справочника — они точнее слова
    # из названия чужого сервиса
    if skill.lower() == "create-data-model":
        if re.search(r"(?<![" + _LETTER + r"])АС\s", name):
            return "«АС » — внешняя система"
        low = name.lower()
        for w in _FOREIGN_DM_WORDS:
            if w in low:
                return f"слово «{w}…»"
    for rx, label, _code in signs:
        if rx.search(name):
            return label
    return None


# Вид долга формы 1 на замороженную цель (постановка 2026-11-09, П-9; прецедент КК PRN-15):
# «нет целевого артефакта <тип> «<имя>» — frozen (<задача>)[, вне SRS по профилю …]» — цель не
# создаётся до разморозки страницы задачей, заход не ставится. Строка остаётся формой 1 (просрочка
# и исполнимость — как прежде), отдельно считается; «frozen» без задачи и «frozen» вместе с
# «требуется заход» — ⚠.
_FROZEN_ANY_RE = re.compile(r"—\s*frozen\b", re.IGNORECASE)
_FROZEN_DEBT_RE = re.compile(r"—\s*frozen\s*\(([A-Z][A-Z0-9]*-\d+)\)", re.IGNORECASE)
_VISIT_RE = re.compile(r"требуется\s+(?:до)?заход", re.IGNORECASE)


# Ожидатель долга в карточке без строки долга в матрице (постановка 2026-11-09, П-3; КК 09.11:
# 12 карточек FUN-CL-10…21 несли формулу «нет целевого артефакта platform-function «[ЦРМ] Ролевая
# модель клиента» — требуется заход …», а FROM строки долга при регистрации собран неполно —
# нашлось глазами). Признак — по форме, объявленный перечень: формулы самих строк долга этой
# утилиты (форма 1 «нет целевого артефакта <тип>», базовый контракт «нет базового контракта «…»»,
# хвост «требуется контур base»), стоящие в теле карточки. Карточка с такой формулой и без строки
# раздела долгов, в FROM которой есть её ID (открытой, закрытой или нераспознанной), — ⚠: связь
# «карточка ждёт цель» матрица не видит, просрочку и исполнимость никто не проверит. Не ✗: долг
# может быть оформлен иначе (общей строкой от реестра, межсервисной формулой). README-реестры не
# читаются: их строки говорят о чужих карточках. HTML-комментарии и блоки кода не читаются.
AWAITER_FORMS = (
    ("нет целевого артефакта", re.compile(r"нет\s+целевого\s+артефакта\s+[\w./-]+", re.IGNORECASE)),
    ("нет базового контракта", _BASE_DEBT_RE),
    ("требуется контур base", re.compile(r"требуется\s+контур\s+base\b", re.IGNORECASE)),
)


def debt_section_from_ids(matrix_text: str) -> set:
    """ID из первой колонки всех строк раздела долгов (кроме шапки и разделителя), включая
    закрытые и нераспознанные: «строка долга с этим файлом в FROM» — любая такая строка."""
    out: set = set()
    for cells in _debt_section_rows(matrix_text):
        out.update(_expand_from(cells[0]))
    return out


def _debt_section_lines(matrix_text: str) -> List[Tuple[int, str, List[str]]]:
    """(номер строки с 1, строка, ячейки) строк раздела долгов без шапки и разделителя."""
    rows: List[Tuple[int, str, List[str]]] = []
    in_debts = header_seen = False
    for n, ln in enumerate(matrix_text.splitlines(), 1):
        if ln.startswith("#"):
            in_debts = bool(_DEBTS_HEADING_RE.search(ln))
            header_seen = False
            continue
        row = _ROW_RE.match(ln)
        if not (in_debts and row):
            continue
        cells = [c.strip() for c in split_cells(row.group(1))]
        if all(_SEP_CELL_RE.match(c) for c in cells if c):
            continue
        if not header_seen:
            header_seen = True
            continue
        rows.append((n, ln, cells))
    return rows


def _debt_section_rows(matrix_text: str) -> List[List[str]]:
    """Ячейки строк раздела долгов (без шапки и разделителя), в порядке матрицы."""
    return [cells for _n, _ln, cells in _debt_section_lines(matrix_text)]


_LINK_TOKEN_RE = re.compile(r"^\[[^\]]+\]\([^)\s]+\)$")


def closed_debt_rows(matrix_text: str,
                     registry: Optional[Dict[str, Tuple[str, str]]] = None) -> List[dict]:
    """Закрытые строки раздела долгов (прежние формы закрытия, до 2026-11-20): {line, form,
    raw, prunable, why}. form — «приписка» (долг без цели с «; закрыт: <дата>, …») или «цель»
    (ID цели во второй колонке, либо «—» и только ссылки в третьей). prunable — закрытие
    однозначно, режим чистки строку снимает: приписка; ссылка на цель; голый ID цели, который
    стоит в реестре матрицы. Голый ID вне реестра — закрытие не подтверждено (снятая карточка,
    опечатка, номер не того пространства), строку чистка не трогает; why — причина."""
    if registry is None:
        registry = parse_matrix_full(matrix_text)[0]
    out: List[dict] = []
    for n, ln, cells in _debt_section_lines(matrix_text):
        if issue_closed(" ".join(cells)) and issue_fields(" ".join(cells)):
            out.append({"line": n, "form": "приписка", "raw": ln.strip(), "prunable": True,
                        "why": ""})
            continue
        if not _closed_debt(cells):
            continue
        missing: List[str] = []
        if cells[1] != "—":
            for tok in (t.strip() for t in cells[1].split(",") if t.strip()):
                if _LINK_TOKEN_RE.match(tok):
                    continue
                base = tok.split("..", 1)[0]
                if base not in registry:
                    missing.append(tok)
        out.append({"line": n, "form": "цель", "raw": ln.strip(), "prunable": not missing,
                    "why": (f"цели {', '.join(missing)} нет в реестре матрицы — закрытие не "
                            "подтверждено") if missing else ""})
    return out


def awaiters_without_debt(matrix_text: str, docs_root: Path,
                          registry: Dict[str, Tuple[str, str]]) -> List[str]:
    """⚠-строки: карточки реестра матрицы с формулой-ожидателем долга в теле, ни один ID которых
    не стоит в FROM строки раздела долгов. Раздела долгов нет — проверка не выполняется."""
    if debts_heading(matrix_text) is None:
        return []
    from_ids = debt_section_from_ids(matrix_text)
    by_file: Dict[str, List[str]] = {}
    for cid, (_typ, fpath) in registry.items():
        by_file.setdefault(fpath.replace("\\", "/").lstrip("./"), []).append(cid)
    out: List[str] = []
    for fpath, ids in sorted(by_file.items()):
        p = docs_root / fpath
        if p.name.lower() in ("readme.md", "traceability-matrix.md") or not p.is_file():
            continue
        if any(i in from_ids for i in ids):
            continue
        text = blank_code(re.sub(r"<!--.*?-->", " ",
                                 _fs.read_text(p, encoding="utf-8", errors="replace"), flags=re.S))
        found = [(label, len(rx.findall(text))) for label, rx in AWAITER_FORMS if rx.search(text)]
        if found:
            forms = ", ".join(f"«{label}» ×{n}" for label, n in found)
            out.append(f"⚠ ожидатель долга без строки долга: {fpath} ({', '.join(ids[:3])}"
                       f"{'…' if len(ids) > 3 else ''}) — {forms} в теле, а FROM строк раздела "
                       f"«{_DEBTS_HEADING}» карточку не называет: дописать ID в FROM строки долга "
                       "или заменить формулу ссылкой на цель")
    if out:
        out.append(f"карточек с ожидателем долга без строки долга {len(out)} — ⚠, не брак: долг "
                   "мог быть оформлен иначе; проверить приёмкой")
    return out


# Ожидатель по паре «карточка, цель» (постановка 2026-11-10, п. 2; решение владельца 10.11 по трём
# развилкам). Прежний сторож видит карточку: если её ID стоит в FROM любой строки долга, формула по
# другой цели проходит молча (КК: пять карточек с формулой по «[ЦРМ] Ролевая модель клиента» при
# строке долга по иной цели). Здесь — каждая формула `AWAITER_FORMS` в строке карточки: пара есть,
# если в той же строке стоит дословное имя открытой строки долга с этой карточкой в FROM. Окно —
# строка карточки целиком (развилка 1). Имя строки долга — по форме: «…» в ячейках строки (и
# вложенные «…»), а также текст ячейки долга целиком; словаря имён нет. Пары нет — одна ⚠ на формулу
# с классом лечения:
#   - имя открытой строки долга, где карточки нет в FROM, — дописать карточку в FROM;
#   - имя закрытой строки долга (вторая колонка — цель) — долг закрыт, формула осталась (развилка 2);
#   - формула с именем цели («…» в строке перед формулой или сразу после неё, имя в скобках или
#     кавычках вплотную перед формулой), которого нет ни в одной строке долга, — завести строку;
#   - формула без дословного имени цели в строке — ⚠ отдельного вида (развилка 3).
# Карточки, которых прежний сторож уже назвал (ID нет ни в одном FROM), здесь не повторяются.
# README-реестры, HTML-комментарии и блоки кода не читаются; уровень ⚠, вердикт не меняется.
# Известное ограничение (приёмка 2026-11-10): именами строки долга считаются все «…» её ячеек,
# включая цитаты в пояснениях. Если такая цитата стоит в строке карточки из FROM рядом с формулой
# по другой цели, пара засчитывается и формула проходит молча. Смещение — в сторону молчания,
# не шума; на КК при сверке 28 строк с ручным разбором пропусков не найдено.
_AWAIT_NAME_RE = re.compile(r"«((?:[^«»]|«[^«»]*»)+)»")
_AWAIT_INNER_NAME_RE = re.compile(r"«([^«»]+)»")
_AWAIT_MD_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_AWAIT_NAMED_BEFORE_RE = re.compile(r"[»\]\"”]\s*[(—–-]?\s*$")
_AWAIT_MIN_NAME = 6


def _await_norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower().replace("ё", "е")


def _await_row_names(cells: List[str]) -> List[str]:
    """Имена цели строки долга по форме: «…» в ячейках после FROM (внешние и вложенные) и
    текст ячейки долга целиком (закрытая строка вида `| FROM | ID | <имя> |` кавычек не несёт)."""
    names: List[str] = []
    for c in cells[1:]:
        names += [_await_norm(n) for n in _AWAIT_NAME_RE.findall(c)]
        names += [_await_norm(n) for n in _AWAIT_INNER_NAME_RE.findall(c)]
    if len(cells) > 2:
        names.append(_await_norm(_AWAIT_MD_LINK_RE.sub(r"\1", cells[2])))
    return [n for n in dict.fromkeys(names) if n]


def awaiters_by_pair(matrix_text: str, docs_root: Path,
                     registry: Dict[str, Tuple[str, str]]) -> List[str]:
    """⚠-строки: формула-ожидатель в строке карточки без пары «карточка, цель» в разделе долгов,
    с классом лечения. Раздела долгов нет — проверка не выполняется."""
    if debts_heading(matrix_text) is None:
        return []
    rows = []
    for cells in _debt_section_rows(matrix_text):
        closed = len(cells) > 1 and cells[1] not in ("", "—", "-")
        rows.append((set(_expand_from(cells[0])), closed, cells[1] if closed else "",
                     _await_row_names(cells)))
    from_ids = {i for frm, _c, _t, _n in rows for i in frm}
    by_file: Dict[str, List[str]] = {}
    for cid, (_typ, fpath) in registry.items():
        by_file.setdefault(fpath.replace("\\", "/").lstrip("./"), []).append(cid)
    out: List[str] = []
    counts = {"from": 0, "closed": 0, "none": 0, "noname": 0}
    cards = set()
    for fpath, ids in sorted(by_file.items()):
        p = docs_root / fpath
        if p.name.lower() in ("readme.md", "traceability-matrix.md") or not p.is_file():
            continue
        own = set(ids)
        if not own & from_ids:
            continue                      # частный случай — строка прежнего сторожа
        text = re.sub(r"<!--.*?-->", lambda m: re.sub(r"[^\n]", " ", m.group(0)),
                      _fs.read_text(p, encoding="utf-8", errors="replace"), flags=re.S)
        lines = text.split("\n")
        flags = fence_code_flags(lines)
        for n_ln, (ln, in_code) in enumerate(zip(lines, flags), 1):
            if in_code:
                continue
            nline = _await_norm(ln)
            for label, rx in AWAITER_FORMS:
                for fm in rx.finditer(ln):
                    # имя строки с этой карточкой в FROM — любой длины («ОТАР»); имя чужой
                    # строки — не короче _AWAIT_MIN_NAME, иначе короткое слово даёт ложную пару
                    hits = [(frm, closed, target) for frm, closed, target, names in rows
                            if any(n in nline for n in names
                                   if frm & own or len(n) >= _AWAIT_MIN_NAME)]
                    if any(frm & own and not closed for frm, closed, _t in hits):
                        continue          # пара есть
                    closed_t = [t for frm, closed, t in hits if closed]
                    if any(frm & own and closed for frm, closed, _t in hits) or \
                            (closed_t and not any(not c for _f, c, _t in hits)):
                        kind, cls = "closed", ("долг закрыт, формула осталась — заменить "
                                               f"ссылкой на цель ({closed_t[0]})")
                    elif hits:
                        kind, cls = "from", ("цель в открытой строке долга, карточки нет в её "
                                             "FROM — дописать карточку в FROM строки долга")
                    else:
                        pre = ln[max(0, fm.start() - 200):fm.start()]
                        named = ("«" in pre or "«" in fm.group(0)
                                 or "«" in ln[fm.end():fm.end() + 3]
                                 or bool(_AWAIT_NAMED_BEFORE_RE.search(pre.rstrip(" ("))))
                        if named:
                            kind, cls = "none", ("строки долга по цели нет — завести строку "
                                                 "долга или поставить ссылку на цель")
                        else:
                            kind, cls = "noname", ("формула без дословного имени цели — "
                                                   "дописать имя «…» или заменить ссылкой")
                    counts[kind] += 1
                    cards.add(fpath)
                    out.append(f"⚠ формула-ожидатель без пары «карточка, цель»: {fpath}:{n_ln} "
                               f"({', '.join(ids[:3])}{'…' if len(ids) > 3 else ''}) — "
                               f"«{label}»: {cls}")
    if out:
        out.append(f"формул-ожидателей без пары «карточка, цель» {len(out)} в {len(cards)} "
                   f"карточках: дописать в FROM {counts['from']}, долг закрыт {counts['closed']}, "
                   f"строки долга нет {counts['none']}, без имени цели {counts['noname']} — ⚠, "
                   "не брак; проверить приёмкой")
    return out


def debts_heading(matrix_text: str) -> Optional[str]:
    """Фактический заголовок раздела долгов (текст без «#» и номера) или None."""
    for ln in matrix_text.splitlines():
        if ln.startswith("#") and _DEBTS_HEADING_RE.search(ln):
            return re.sub(r"^#+\s*(?:\d+\.\s*)?", "", ln).strip()
    return None


def _title_match(name: str, titles: List[str]) -> Optional[str]:
    """Титул страницы описи (дословно), с которым совпадает имя цели долга: дословно, без
    тега «[…]» или как хвост «…: <имя>» («ЭФ Клиента: X» у долга названа «[тег] X»).
    Только для ⚠ и признаков приёмки — широта совпадения допустима."""
    untag = lambda s: re.sub(r"^\[[^\]]+\]\s*", "", s)  # noqa: E731
    nn = _norm(name)
    for title in titles:
        t = _norm(title)
        if nn == t or untag(nn) == untag(t) or untag(t).endswith(": " + untag(nn)):
            return title
    return None


def issue_fields(row: str) -> Optional[dict]:
    """Поля строки долга без цели (None — строка не этого формата):
    kind, statement, cause, responsible, constraint, closure, source, missing
    (перечень обязательных полей, которых нет, русскими именами)."""
    m = _ISSUE_RE.search(row)
    if not m:
        return None
    out = {"kind": m.group(1).lower(), "statement": m.group(2).strip()}
    for key, rx in _ISSUE_FIELD_RES.items():
        fm = rx.search(row)
        out[key] = fm.group(1).strip() if fm else None
    missing = [name for key, name in ISSUE_REQUIRED.items() if not out[key]]
    if out["kind"] == "открытый вопрос" and not out["source"]:
        missing.append("источник OQ-NNN, T-<JIRA-ID> или ссылка на карточку")
    # «вне плана»: решение владельца комплекта записано в журнале — OQ-NNN в
    # строке обязателен (в причине «(OQ-NNN)» или полем «источник:»)
    if out["kind"] == OUT_OF_PLAN_KIND and not _OQ_ANY_RE.search(row):
        missing.append("источник OQ-NNN")
    out["missing"] = missing
    return out

_RANGE_RE = re.compile(r"^(.*?)(\d+)\s*(?:…|\.\.\.)\s*(\d+)$")
_TITLE_RE = re.compile(r"^title:\s*(.+?)\s*$")
_TYPE_RE = re.compile(r"^type:\s*['\"]?([a-z][a-z-]*)['\"]?\s*$")


# Буква «ё» в сверке имён не различается (К-02, 12.12): ядро платформы правит «е» → «ё» по
# месту, и упоминание в карточке-ожидателе и имя в строке долга могут разойтись одной буквой —
# строки с отступом ядро считает кодом и не правит, «ёлочки» правятся только с --quoted, title
# шапки не правится никогда. Имя то же — расхождение написания не нарушает дословность.
def _norm(s: str) -> str:
    s = re.sub(r"[«»\"'`]", "", s)
    return re.sub(r"\s+", " ", s).strip().lower().replace("ё", "е")


def _expand_from(cell: str) -> List[str]:
    ids: List[str] = []
    for tok in re.split(r"[,;]\s*", cell.strip()):
        tok = tok.strip().strip("*").strip()
        if not tok or tok in "—-":
            continue
        m = _RANGE_RE.match(tok)
        if m:
            prefix, a, b = m.group(1), m.group(2), m.group(3)
            width = len(a)
            ids.extend(f"{prefix}{i:0{width}d}"
                       for i in range(int(a), int(b) + 1))
        else:
            ids.append(tok)
    return ids


def _doc_title(path: Path) -> Optional[str]:
    """title из frontmatter; YAML-перенос длинного значения склеивается."""
    try:
        text = _fs.read_text(path, encoding="utf-8", errors="replace")
    except OSError:
        return None
    body = text.lstrip("﻿")
    if not body.startswith("---"):
        return None
    lines = body.splitlines()
    for i, ln in enumerate(lines[1:60], start=1):
        if ln.strip() == "---":
            return None
        m = _TITLE_RE.match(ln)
        if not m:
            continue
        v = m.group(1)
        q = v[0] if v and v[0] in "'\"" else None
        closed = (q is None or (len(v) >= 2 and v.endswith(q)
                                and not v.endswith(q * 2)))
        j = i + 1
        while not closed and j < len(lines) and lines[j].startswith(" "):
            v += " " + lines[j].strip()
            closed = v.endswith(q) and not v.endswith(q * 2)
            j += 1
        if q and len(v) >= 2 and v.endswith(q):
            v = v[1:-1]
            if q == "'":
                v = v.replace("''", "'")
        return v
    return None


def _doc_type(path: Path) -> str:
    """type из frontmatter карточки (матрица по шаблону канона колонки «Тип»
    в реестре не имеет — тип карточки берётся из её шапки)."""
    try:
        text = _fs.read_text(path, encoding="utf-8", errors="replace")
    except OSError:
        return ""
    body = text.lstrip("﻿")
    if not body.startswith("---"):
        return ""
    for ln in body.splitlines()[1:60]:
        if ln.strip() == "---":
            return ""
        m = _TYPE_RE.match(ln)
        if m:
            return m.group(1).lower()
    return ""


def parse_matrix(matrix_text: str):
    """(реестр: ID -> (тип, файл),
    долги: [(from_ids, тип, имя|None, владелец|None, строка)])."""
    registry, debts, _unrec = parse_matrix_full(matrix_text)
    return registry, debts


# Файл строки реестра: адрес локальной markdown-ссылки важнее её текста. Текст ссылки в
# реестрах комплектов — часто одно имя файла («[call-ext-014.md](srs/…/call-ext-014.md)»):
# взятый вместо адреса, он давал ложное «файл реестра не найден» у первого же долга от такой
# карточки (прогон /change 2026-12-07 — агент подогнал строку реестра под сторож, сняв
# ссылку). Внешний адрес («https://…/x.md» — колонка базового контракта) файлом не считается;
# адрес, выходящий из корня («../…»), путём от корня быть не может — по нему файл не берётся,
# остаётся прежний разбор текста ячейки.
_REG_LINK_TARGET_RE = re.compile(r"\]\(\s*<?([^)\s<>#]+\.md)(?:#[^)\s<>]*)?>?\s*\)")


def _registry_file(cell: str) -> Optional[str]:
    """Путь `.md` из ячейки реестра: адрес первой локальной ссылки, не выходящий из корня;
    такой ссылки нет — первый путь `.md` в тексте ячейки (прежнее поведение); пути нет — None."""
    for m in _REG_LINK_TARGET_RE.finditer(cell):
        target = re.sub(r"^(?:\./)+", "", m.group(1))
        if "://" not in target and not target.startswith("../"):
            return target
    fm = re.search(r"[\w./-]+\.md\b", cell)
    return fm.group(0) if fm else None


def parse_matrix_full(matrix_text: str):
    """То же плюс третий элемент — строки раздела «Долги по ссылкам», не
    подошедшие ни под один формат долга (без заголовка таблицы и
    разделителя). Раздел узнаётся по заголовку (имя раздела — структурный
    факт SF-02); вне раздела нераспознанные строки не собираются: в других
    разделах матрицы ячейка «—» законна (покрытие процессов). Молчаливый
    пропуск строки долга — потеря обязательства (ЗК-29 ОНБ-В, 2026-10-15)."""
    registry: Dict[str, Tuple[str, str]] = {}
    debts: List[Tuple[List[str], str, Optional[str], Optional[str], str]] = []
    unrecognized: List[str] = []
    in_debts = False
    header_seen = False
    for ln in matrix_text.splitlines():
        if ln.startswith("#"):
            in_debts = bool(_DEBTS_HEADING_RE.search(ln))
            header_seen = False
            continue
        row = _ROW_RE.match(ln)
        if not row:
            continue
        cells = [c.strip() for c in split_cells(row.group(1))]
        joined = " ".join(cells)
        if in_debts:
            if all(_SEP_CELL_RE.match(c) for c in cells if c):
                continue
            if not header_seen:
                header_seen = True
                continue
            # закрытый долг: во второй колонке — ID появившейся цели
            # (lk-mp, ОНБ-В: «| ENT-001 | FUN-CL-03 | <название> |»), долга
            # больше нет — строка не сторожится и не считается нераспознанной
            if _closed_debt(cells):
                continue
            # закрытый долг без цели (приписка «; закрыт: <дата>, …», прежняя форма): в
            # разбор долгов не входит — ни в счёт открытых, ни у гейта и других потребителей;
            # строку видит closed_debt_rows (к удалению)
            if issue_closed(joined) and issue_fields(joined):
                continue
        issue = issue_fields(joined)
        if issue:
            # долг без цели: тип — «долг:<вид>», имя — формулировка,
            # владелец — ответственный (межсервисным не считается)
            debts.append((_expand_from(cells[0]), "долг:" + issue["kind"],
                          issue["statement"], None, ln.strip()))
            continue
        gap = _GAP_RE.search(joined)
        if gap and cells[0].lower().startswith("nfr"):
            debts.append((_expand_from(cells[0]), "nfr-gap", gap.group(1),
                          None, ln.strip()))
            continue
        m = _DEBT_RE.search(joined)
        if m:
            owner = _OWNER_RE.search(joined)
            debts.append((_expand_from(cells[0]), m.group(1), m.group(2),
                          owner.group(1) if owner else None, ln.strip()))
            continue
        bm = _BASE_DEBT_RE.search(joined)
        if bm:
            owner = _OWNER_RE.search(joined)
            debts.append((_expand_from(cells[0]), "base-contract", bm.group(1).strip(),
                          owner.group(1) if owner else "внешняя АС", ln.strip()))
            continue
        pm = _PARAM_DEBT_RE.search(joined)
        if pm:
            debts.append((_expand_from(cells[0]), "параметр", pm.group(1).strip(),
                          None, ln.strip()))
            continue
        if in_debts:
            unrecognized.append(ln.strip())
            continue
        # реестр ID: первая ячейка — ID, любая другая несёт путь .md
        # (голый или внутри markdown-ссылки). Жёсткая 4-колонная форма
        # «| ID | Тип | Наименование | Файл |» видела 7 записей из ~40:
        # реальные реестры матрицы разноколонны («| ID | Название |
        # Файл |», у функций «| ID | page_id | Файл |») и пишут файл
        # ссылкой — слепая зона жила до первого именованного долга от
        # FUN-ID (пилот-3, 2026-08-19). Тип — только если ячейка после
        # ID выглядит словом типа (латиница с дефисом: data-model, rbac).
        # суб-ID с точкой (SCR-CL-01.0, SCR-BNK-05.1) — легальные ID
        # реестра (FRAME-01 2026-08-31: парсер их не принимал, и долги
        # групп нельзя было переписать на карточку-носитель); точка —
        # только перед цифрами, чтобы не принять имя файла за ID
        if (len(cells) >= 2
                and re.match(
                    # nfr / nfr-<код> / nfr-<код>-<номер> — строчные ID
                    # каталога НФТ (шаблон nfr.md); прежний класс [A-Z…]
                    # их не видел, и долг от страницы типа не находил свой
                    # файл в реестре
                    r"^(?:[A-ZА-Я]{2,}[-\w]*"
                    r"|nfr(?:-[a-z]{3}(?:-\d{3})?)?)"
                    r"(?:\.\d+)*$",
                    cells[0])):
            fpath = next((f for c in cells[1:]
                          for f in [_registry_file(c)] if f), None)
            if fpath:
                typ = (cells[1]
                       if re.fullmatch(r"[a-z][a-z-]*", cells[1]) else "")
                registry.setdefault(cells[0], (typ, fpath))
    return registry, debts, unrecognized


def _oq_close_mismatch(who: str, src: str, closed: Optional[str],
                       statuses: Dict[str, str]) -> List[str]:
    """Долг «открытый вопрос» против записи журнала: долг открыт, а запись закрыта по норме
    закрытия, или долг закрыт, а запись открыта — ⚠. Запись закрыта в прежней форме (до
    нормы) или её нет в журнале — не эта проверка."""
    by_num = {int(n): st for n, st in statuses.items()}
    st = by_num.get(int(src.split("-", 1)[1]))
    if st is None:
        return []
    d = oq_closed_new_form(st, OQ_CLOSE_FORM_SINCE)
    if closed is None and d is not None:
        ref = oq_close_ref(st) or "без коммита и тега"
        return [f"⚠ долг {who} по {src} открыт, а запись закрыта {d.isoformat()} ({ref}) — "
                "снимите строку долга (--close) или статус записи"]
    if closed is not None and (not st or oq_status_class(st) in ("открыт", "частично")):
        return [f"⚠ долг {who} по {src} закрыт припиской ({closed}), а запись журнала открыта "
                f"(«{st[:60]}») — закройте запись по норме или верните долг в открытые; после "
                "снятия строки открытую запись без долга покажет гейт переноса (TECH-008)"]
    return []


def check(matrix_path: Path, docs_root: Path,
          catalog_codes: Optional[set] = None,
          catalog: Optional[List[dict]] = None):
    """catalog_codes — коды сервисов каталога (`code` в services.json);
    None — каталог недоступен, владелец долга не сверяется. catalog — записи
    каталога (code, key, name) для признаков чужой цели долга (волна 9 ОНБ-В);
    без каталога признаки — только слова data-model."""
    foreign_signs, own_tags = foreign_target_signs(catalog, _own_service(docs_root))
    foreign: List[str] = []
    registry, debts, unrecognized = parse_matrix_full(
        _fs.read_text(matrix_path, encoding="utf-8", errors="replace"))
    dict_text = ""
    for dp in docs_root.rglob("dictionaries.md"):
        dict_text += _norm(_fs.read_text(dp, encoding="utf-8", errors="replace"))
    # титулы и типы существующих артефактов комплекта
    titles: Dict[Path, str] = {}
    for p in docs_root.rglob("*.md"):
        if in_human_dir(p, docs_root):
            continue  # каталоги людей (К-03) — не артефакты комплекта, целью долга не бывают
        t = _doc_title(p)
        if t:
            titles[p] = _norm(t)
    # тип карточки по файлу (из реестра матрицы) — для сверки с типом долга
    type_of: Dict[str, str] = {}
    for _id, (typ, fpath) in registry.items():
        if typ:
            type_of[fpath.replace("\\", "/").lstrip("./")] = typ.lower()

    def _card_type(path: Path) -> str:
        rel = path.relative_to(docs_root).as_posix()
        typ = next((t for f, t in type_of.items()
                    if rel == f or rel.endswith("/" + f)), "")
        # реестр по шаблону канона колонки «Тип» не несёт — тип из шапки
        # карточки (FB-23 КК: долг dictionary совпадал с моделью статусов
        # того же названия и ложно считался просроченным)
        return typ or _doc_type(path)
    types_present = {t for t, _f in registry.values()}
    report: List[str] = []
    ok = True
    cross: Dict[str, int] = {}
    n_issue = 0
    n_gap = 0
    n_param = 0
    unknown_owners: Dict[str, int] = {}
    n_out_of_plan = 0
    frozen_tasks: List[str] = []
    frozen_warn: List[str] = []
    out_of_plan_warn: List[str] = []
    plan = find_kit_file(docs_root, "migration-plan.md")
    slugs = plan_slugs(plan)[0] if plan is not None else set()
    # норма закрытия OQ: журнал — по адресу файлов комплекта (как опись); нет — не сверяется
    oq_file = find_kit_file(docs_root, "open-questions.md")
    oq_status = (oq_statuses(_fs.read_text(oq_file, encoding="utf-8", errors="replace"))
                 if oq_file is not None else None)
    n_oq_sourced = 0
    close_warn: List[str] = []
    # закрытые строки прежних форм (раздел ещё не чищен): в разбор долгов не входят; долг
    # «открытый вопрос» с припиской сверяется с журналом, пока строка не снята
    closed_rows = closed_debt_rows(_fs.read_text(matrix_path, encoding="utf-8",
                                                 errors="replace"), registry)
    for cr in closed_rows:
        if cr["form"] != "приписка":
            continue
        cf = issue_fields(cr["raw"]) or {}
        src = cf.get("source") or ""
        if cf.get("kind") == "открытый вопрос" and src.upper().startswith("OQ-"):
            n_oq_sourced += 1
            if oq_status is not None:
                cells = [c.strip() for c in split_cells(_ROW_RE.match(cr["raw"]).group(1))]
                close_warn.extend(_oq_close_mismatch(", ".join(_expand_from(cells[0])), src,
                                                     issue_closed(cr["raw"]), oq_status))
    for from_ids, typ, name, owner, raw in debts:
        if typ.startswith("долг:"):
            # долг без цели: полнота полей и FROM-ID в реестре; просрочка
            # и исполнимость не применяются — цели нет
            fields = issue_fields(raw) or {"missing": []}
            n_issue += 1
            src = fields.get("source") or ""
            if fields.get("kind") == "открытый вопрос" and src.upper().startswith("OQ-"):
                n_oq_sourced += 1
                if oq_status is not None:
                    close_warn.extend(_oq_close_mismatch(", ".join(from_ids), src, None,
                                                         oq_status))
            if fields["missing"]:
                report.append(f"долг без цели НЕПОЛОН: нет полей "
                              f"{', '.join(fields['missing'])} ✗ — {raw[:100]}")
                ok = False
            for fid in from_ids:
                if fid not in registry:
                    report.append(f"долг от {fid}: ID отсутствует в реестре "
                                  f"матрицы ✗ — {raw[:80]}")
                    ok = False
            if fields.get("kind") == OUT_OF_PLAN_KIND:
                n_out_of_plan += 1
                who = ", ".join(from_ids)
                sm = _CAUSE_SLUG_RE.search(fields.get("cause") or "")
                if sm and slugs and sm.group(1).lower() in slugs:
                    out_of_plan_warn.append(
                        f"⚠ долг «вне плана» от {who}: подсервис «{sm.group(1)}» есть в плане "
                        "миграции — вид не подходит, долг по ссылке формой 1")
                elif not sm:
                    out_of_plan_warn.append(
                        f"⚠ долг «вне плана» от {who}: причина не называет подсервис — "
                        "проверить приёмкой")
                elif plan is None:
                    out_of_plan_warn.append(
                        f"⚠ долг «вне плана» от {who}: план миграции (migration-plan.md) не "
                        "найден — проверить приёмкой")
                elif not slugs:
                    out_of_plan_warn.append(
                        f"⚠ долг «вне плана» от {who}: план миграции не называет подсервисов — "
                        "проверить приёмкой")
            continue
        # 1) просрочка: цель существует? (межсервисный долг — цель в
        # чужом репозитории, локальная просрочка не проверяется; пробел
        # НФТ — цели-артефакта нет, цитата обязана быть на странице)
        if typ == "nfr-gap":
            n_gap += 1
        elif typ == "параметр":
            n_param += 1
            if name and _norm(name) in dict_text:
                report.append(f"ПРОСРОЧЕН долг: параметр «{name}» уже зафиксирован в "
                              f"dictionaries.md, долг не снят ✗ — {raw[:100]}")
                ok = False
        elif owner is not None:
            cross[owner] = cross.get(owner, 0) + 1
            if (catalog_codes is not None and owner not in catalog_codes
                    and typ != "base-contract"):
                unknown_owners[owner] = unknown_owners.get(owner, 0) + 1
        else:
            if _FROZEN_ANY_RE.search(raw):
                who = ", ".join(from_ids)
                fz = _FROZEN_DEBT_RE.search(raw)
                if fz:
                    frozen_tasks.append(fz.group(1))
                else:
                    frozen_warn.append(f"⚠ долг {who} «{name or typ}»: «frozen» без задачи в скобках — "
                                       "форма «— frozen (<задача>)», по ней долг снимается при "
                                       "разморозке")
                if _VISIT_RE.search(raw):
                    frozen_warn.append(f"⚠ долг {who} «{name or typ}»: «frozen» и «требуется заход» "
                                       "в одной строке — заход по замороженной цели не ставится; "
                                       "оставить одно")
            fm = _FOREIGN_SKILL_RE.search(raw)
            sign = foreign_target_sign(name, fm.group(1), foreign_signs, own_tags) if (fm and name) else None
            if sign:
                foreign.append(f"⚠ долг {', '.join(from_ids)} «{name}» — похоже на чужую цель "
                               f"({sign}): данные/метод другого сервиса — формула «у владельца "
                               "<service-id>», справочник платформы — EXT в dictionaries.md, "
                               "внешняя АС — карточка вызова (create-artifact, правило долга)")
            target = None
            if name:
                # FB-02 common-dictionary (2026-10-14): «цель существует» —
                # карточка с ТЕМ ЖЕ заголовком (с тегом или без) и, если тип
                # известен, того же типа; поиск подстрокой ловил чужой
                # заголовок («…что пользователь является УЛ» для долга
                # data-model «Пользователь») и останавливал приёмку этапа
                nname = _norm(name)
                want = typ.lower()
                for p, t in titles.items():
                    tagless = re.sub(r"^\[[^\]]+\]\s*", "", t)
                    if t != nname and tagless != nname:
                        continue
                    ct = _card_type(p)
                    if ct and want and ct != want:
                        continue
                    target = p
                    break
            elif not name:
                target = typ if typ.lower() in {t.lower()
                                                for t in types_present} \
                    else None
            if target:
                report.append(f"ПРОСРОЧЕН долг: цель существует "
                              f"({target if isinstance(target, str) else target.name}), "
                              f"ссылка не проставлена ✗ — {raw[:100]}")
                ok = False
        # 2) исполнимость: имя находится в документах-ожидателях
        if not name:
            continue
        nname = _norm(name)
        for fid in from_ids:
            reg = registry.get(fid)
            if not reg:
                report.append(f"долг от {fid}: ID отсутствует в реестре "
                              f"матрицы ✗ — {raw[:80]}")
                ok = False
                continue
            doc = docs_root / reg[1]
            if not doc.is_file():
                report.append(f"долг от {fid}: файл реестра не найден "
                              f"({reg[1]}) ✗")
                ok = False
                continue
            body = _norm(_fs.read_text(doc, encoding="utf-8", errors="replace"))
            if nname not in body:
                report.append(
                    f"долг НЕИСПОЛНИМ: имя «{name}» не найдено дословно в "
                    f"{reg[1]} ✗ (замена «имя → ссылка» невозможна — "
                    "дословность упоминания нарушена)")
                ok = False
    if n_issue:
        report.append(f"долгов без отсутствующей цели {n_issue} (открытые "
                      "вопросы, противоречия, правила на изображении, "
                      "недоступные источники, вне плана) — сторожится полнота полей"
                      + (f"; из них «вне плана» {n_out_of_plan}" if n_out_of_plan else ""))
    prune = [c for c in closed_rows if c["prunable"]]
    if prune:
        n_t = sum(1 for c in prune if c["form"] == "цель")
        report.append(f"⚠ закрытых строк долга к удалению: {len(prune)} (ID цели во второй колонке "
                      f"— {n_t}, приписка «закрыт:» — {len(prune) - n_t}) — закрытый долг снимается "
                      "из матрицы; снять: link_debts.py --matrix … --docs … --prune-closed --write")
    kept = [c for c in closed_rows if not c["prunable"]]
    if kept:
        report.append(f"⚠ закрытых по форме строк долга без подтверждённой цели: {len(kept)} — "
                      "чистка их не трогает, проверить вручную (снять или вернуть в открытые): "
                      + "; ".join(f"строка {c['line']}: {c['why']}" for c in kept[:6])
                      + (f"; … и ещё {len(kept) - 6}" if len(kept) > 6 else ""))
    report.extend(close_warn)
    if n_oq_sourced and oq_status is None:
        report.append("i журнал open-questions.md не найден — закрытие долгов «открытый вопрос» "
                      "с записями OQ не сверяется")
    report.extend(out_of_plan_warn)
    if n_gap:
        report.append(f"пробелов НФТ {n_gap} («не выявлено» / скелет на страницах типов) "
                      "— просрочка не применяется, цитата сторожится")
    if frozen_tasks:
        report.append(f"долгов на замороженную цель {len(frozen_tasks)} («— frozen (<задача>)»: "
                      f"{', '.join(sorted(set(frozen_tasks)))}) — заход не требуется, цель появится "
                      "с разморозкой; просрочка и исполнимость — как у формы 1")
    report.extend(frozen_warn)
    if n_param:
        report.append(f"долгов параметров {n_param} («параметр … не зафиксирован») "
                      "— просрочка по dictionaries.md")
    report.extend(foreign)
    for owner_code, n in sorted(unknown_owners.items()):
        # переименование кода в каталоге без уведомления (ЗК-11 ОНБ-В:
        # shortLinkDirectory → short-link) оставляет долги на несуществующий код
        report.append(f"⚠ владелец «{owner_code}» ×{n}: кода нет в каталоге сервисов "
                      "(переименован или опечатка) — долг не адресуется")
    report.extend(awaiters_without_debt(
        _fs.read_text(matrix_path, encoding="utf-8", errors="replace"), docs_root, registry))
    report.extend(awaiters_by_pair(
        _fs.read_text(matrix_path, encoding="utf-8", errors="replace"), docs_root, registry))
    # строки таблиц матрицы, которых разбор не видит (П-6): ⚠ с номером строки
    for n_ln, ln_ in stray_table_lines(_fs.read_text(matrix_path, encoding="utf-8",
                                                     errors="replace")):
        report.append(f"⚠ строка вне таблицы: {matrix_path.name}:{n_ln} — без ведущего «|» или с "
                      f"BOM, разбор матрицы её не видит: {ln_.lstrip(chr(0xFEFF))[:100]}")
    heading = debts_heading(_fs.read_text(matrix_path, encoding="utf-8", errors="replace"))
    if heading is not None and heading.lower() != _DEBTS_HEADING.lower():
        report.append(f"⚠ раздел долгов назван «{heading}» — норма «{_DEBTS_HEADING}» "
                      "(имя раздела читают гейт переноса и платформа; шаблон матрицы)")
    for ln_ in unrecognized:
        report.append(f"⚠ строка раздела «{_DEBTS_HEADING}» не распознана ни одним "
                      f"форматом долга — не сторожится: {ln_[:120]}")
    if unrecognized:
        report.append(f"нераспознанных строк раздела долгов {len(unrecognized)} — "
                      "форматы: «нет целевого артефакта …», «долг <вид>: …», "
                      "«параметр … не зафиксирован», пробел НФТ «| nfr-<код> | — | «…» |»")
    if cross:
        report.append(
            f"межсервисных долгов {sum(cross.values())} "
            f"(владельцы: {', '.join(sorted(cross))}) — локальная "
            "просрочка не проверяется, дозакрытие при появлении "
            "комплекта владельца ✓")
    if ok:
        report.append(f"OK: долгов {len(debts)}, просроченных нет, "
                      "все имена находятся в документах-ожидателях ✓")
    return report, ok


# граница записи журнала OQ — одна со сторожем B9 и гейтом переноса; дом выражения —
# kitcheck/checks/review_guards.py (FB-39 КК, 2026-10-28)
_OQ_NUM_RE = OQ_ENTRY_RE

# Настраиваемые параметры: собственный ключ документируется в разделе параметров
# применимой модели данных; ключ другого сервиса подтверждается адресным долгом
# или записью внешней зависимости. Совпадение слов вне этих домов не засчитывается.
# пробелы вокруг точки допускаются: «БлокН2Н .h2h_out_path» — дефект
# набора источника прятал третий параметр от сторожа (src-locks)
_PARAM_MENTION_RE = re.compile(
    r"Настраиваемые параметры\W{0,4}\s+([\w-]+(?:\.[\w-]+)*)\s*\.\s*(\w+)")


def _config_catalog(path: Optional[Path]) -> List[dict]:
    if path is None:
        tool_dir = Path(__file__).resolve().parent
        path = tool_dir.parent / "services.json" if tool_dir.name == "tools" else None
    if path is None or not path.is_file():
        return []
    try:
        data = json.loads(_fs.read_text(path, encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [row for row in data if isinstance(row, dict) and row.get("code")]


def _config_aliases(row: dict) -> set:
    name = (row.get("name") or "").strip()
    tag = re.match(r"^\[([^]]+)\]\s*", name)
    names = {row.get("code") or "", row.get("key") or "", name}
    if tag:
        names.update((tag.group(1), name[tag.end():]))
    return {_norm(s) for s in names if s}


def _config_owner(label: str, catalog: List[dict]) -> Optional[str]:
    matches = {row["code"] for row in catalog if _norm(label) in _config_aliases(row)}
    return next(iter(matches)) if len(matches) == 1 else None


def _config_sections(text: str, heading: str) -> List[Tuple[str, str]]:
    """Только содержимое H2 с указанным именем; соседние разделы не засчитываются."""
    lines = text.splitlines()
    starts = [(i, _norm(m.group(1))) for i, line in enumerate(lines)
              if (m := re.match(r"^##\s+(.+)$", line))]
    prefix = re.compile(r"^\[?" + re.escape(heading) + r"\]?(?:\s|:|$)")
    return [(title, "\n".join(lines[start + 1:starts[n + 1][0] if n + 1 < len(starts) else len(lines)]))
            for n, (start, title) in enumerate(starts) if prefix.match(title)]


def _config_rows(section: str):
    """(заголовки, ячейки) только из таблиц раздела, без прозы и соседних таблиц."""
    headers = None
    for line in section.splitlines():
        if not line.lstrip().startswith("|"):
            headers = None
            continue
        cells = [c.strip() for c in split_cells(line.strip().strip("|"))]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        if headers is None:
            headers = [_norm(c) for c in cells]
        else:
            yield headers, cells


def _config_models(docs_root: Path, consumer: Path, text: str) -> List[Path]:
    srs = docs_root / "srs"
    out = [srs / "data-model" / "dictionaries.md"]
    try:
        rel = consumer.relative_to(srs)
    except ValueError:
        rel = Path()
    if len(rel.parts) > 1 and rel.parts[0] != "data-model":
        out.append(srs / rel.parts[0] / "data-model" / "dictionaries.md")
    # Ссылка из карточки на общую модель другой части делает её применимой;
    # без ссылки одинаковый ключ в посторонней части не снимает нарушение.
    for target in re.findall(r"\]\(([^)#]*dictionaries\.md)(?:#[^)]*)?\)", text):
        try:
            path = (consumer.parent / target).resolve()
            parts = path.relative_to(srs.resolve()).parts
        except ValueError:
            continue
        if (len(parts) in (2, 3) and parts[-2:] == ("data-model", "dictionaries.md")
                and path not in out):
            out.append(path)
    return [path for path in out if path.is_file()]


def _config_key(text: str, key: str) -> bool:
    return bool(re.search(r"(?<![\w-])" + re.escape(key) + r"(?![\w-])", text))


def _own_config_row(models: List[Path], label: str, key: str,
                    owner: Optional[str], catalog: List[dict]) -> bool:
    for model in models:
        text = _fs.read_text(model, encoding="utf-8", errors="replace")
        for title, section in _config_sections(text, "настраиваемые параметры"):
            # При неизвестном каталоге собственность набора подтверждает заголовок
            # модели. Одна строка с тем же кодом под общим заголовком не достаточна.
            section_set = _norm(re.sub(r"^\W*настраиваемые параметры\W*", "",
                                       title.replace("[", " ").replace("]", " ")))
            if section_set:
                if section_set != _norm(label) and (owner is None or
                        _config_owner(section_set, catalog) != owner):
                    continue
            elif owner is None:
                continue
            for headers, cells in _config_rows(section):
                code = next((i for i, h in enumerate(headers) if h in ("параметр", "код", "ключ")), None)
                value = next((i for i, h in enumerate(headers) if h == "значение"), None)
                purpose = next((i for i, h in enumerate(headers) if h in ("назначение", "описание")), None)
                if (None not in (code, value, purpose) and max(code, value, purpose) < len(cells)
                        and cells[code].strip("` ") == key
                        and cells[value].strip() not in ("", "—", "-")
                        and cells[purpose].strip() not in ("", "—", "-")):
                    return True
    return False


def _external_config_row(models: List[Path], label: str, key: str,
                         consumer_id: str, owner: str, catalog: List[dict]) -> bool:
    aliases = next((_config_aliases(row) for row in catalog if row["code"] == owner), set())
    for model in models:
        text = _fs.read_text(model, encoding="utf-8", errors="replace")
        for _title, section in _config_sections(text, "справочники и сущности платформы"):
            for headers, cells in _config_rows(section):
                idx = {h: i for i, h in enumerate(headers)}
                positions = [idx.get(_norm(h)) for h in ("id", "справочник", "где ведётся",
                                                         "использование в сервисе")]
                if None in positions or max(positions) >= len(cells):
                    continue
                ident, name, maintained, use = (cells[i] for i in positions)
                if (re.fullmatch(r"EXT-\d+", ident) and
                        _norm(name) in {_norm(label), _norm(f"[Настраиваемые параметры] {label}")} and
                        _norm(maintained) in aliases and
                        _config_key(use, key) and _config_key(use, consumer_id)):
                    return True
    return False


def _external_config_debt(matrix: str, label: str, key: str,
                          consumer_id: str, owner: str) -> bool:
    wanted = _norm(f"[Настраиваемые параметры] {label}")
    for _line, raw, cells in _debt_section_lines(matrix):
        if _closed_debt(cells) or issue_closed(raw):
            continue
        found = _DEBT_RE.search(raw)
        debt_owner = _OWNER_RE.search(raw)
        if (found and debt_owner and consumer_id in _expand_from(cells[0])
                and found.group(1).lower() == "data-model"
                and _norm(found.group(2) or "") == wanted
                and debt_owner.group(1) == owner
                and _config_key(raw[debt_owner.end():], key)):
            return True
    return False


def check_config_params(docs_root: Path,
                        catalog_path: Optional[Path] = None) -> Tuple[List[str], bool]:
    catalog = _config_catalog(catalog_path)
    own = _own_service(docs_root)
    matrix_path = docs_root / "traceability-matrix.md"
    matrix = (_fs.read_text(matrix_path, encoding="utf-8", errors="replace")
              if matrix_path.is_file() else "")
    missing: Dict[str, List[str]] = {}
    for p in docs_root.rglob("*.md"):
        if "data-model" in p.parts or in_human_dir(p, docs_root):
            continue
        text = _fs.read_text(p, encoding="utf-8", errors="replace")
        for m in _PARAM_MENTION_RE.finditer(text):
            label, key = m.groups()
            owner = _config_owner(label, catalog)
            models = _config_models(docs_root, p, text)
            ident = re.search(r"^id:\s*['\"]?([\w.-]+)", text[:800], re.M)
            consumer_id = ident.group(1) if ident else ""
            if owner is not None and owner != own:
                confirmed = bool(consumer_id) and (
                    _external_config_row(models, label, key, consumer_id, owner, catalog)
                    or _external_config_debt(matrix, label, key, consumer_id, owner))
            else:
                confirmed = _own_config_row(models, label, key,
                                            owner if owner == own else None, catalog)
            if not confirmed:
                missing.setdefault(key, []).append(p.name)
    if missing:
        return [f"настраиваемые параметры без строки в dictionaries "
                f"(conventions §5.2): "
                + "; ".join(f"{k} ({', '.join(sorted(set(v))[:2])})"
                            for k, v in sorted(missing.items()))
                + " ✗ — требуется дозаход create-data-model"], False
    return [], True


_FB_NUM_RE = re.compile(r"^##\s+FB-(\d+)\b", re.M)


def _fence_warnings(text: str, name: str) -> List[str]:
    """Предупреждения о блоках кода журнала, не закрытых по правилам GitLab
    (правило kitcheck/fence.py, решение владельца 2026-10-17): журнал читают
    люди, в платформу он не переезжает — сигнал, не брак."""
    out: List[str] = []
    for i in fence_issues(text.split("\n")):
        what = (f"закрыт ограждением с инфо-строкой (строка {i.close_line})"
                if i.kind == "close-with-info" else "не закрыт до конца файла")
        out.append(f"предупреждение: {name}: строка {i.line} — блок кода {what}: "
                   "в GitLab дальше всё код; закрыть голым ``` того же вида и длины")
    return out


def _check_register_order(path: Path, num_re, prefix: str,
                          name: str) -> Tuple[List[str], bool]:
    """Общий сторож append-only реестров записей «## <PREFIX>-NN»:
    номера монотонно возрастают по позиции в файле; вставка в середину
    и перемещение записей при правке — брак."""
    if not path.is_file():
        return [], True
    text = _fs.read_text(path, encoding="utf-8", errors="replace")
    warns = _fence_warnings(text, name)
    # заголовок-образец внутри блока кода записью не является (FB-04
    # «Корпоративных карт», 2026-09-15: пересозданный скелет с примером
    # формата давал «1 записей ✓» при нуле настоящих записей); границы
    # блоков — общее правило прибора (и ~~~, и ограждение с отступом)
    text = blank_code(text, repl="", inline=False)
    nums = [int(m.group(1)) for m in num_re.finditer(text)]
    bad = [(a, b) for a, b in zip(nums, nums[1:]) if b < a]
    if bad:
        return [f"{name}: порядок реестра нарушен (append-only): "
                + ", ".join(f"{prefix}-{b:03d} стоит после {prefix}-{a:03d}"
                            for a, b in bad[:3]) + " ✗"] + warns, False
    return [f"{name}: порядок реестра append-only соблюдён "
            f"({len(nums)} записей) ✓"] + warns, True


def check_oq_order(oq_path: Path) -> Tuple[List[str], bool]:
    """Реестр open-questions — append-only (трёхкратный инцидент,
    третий — src-locks 2026-08-15: закрытая запись переехала в конец)."""
    return _check_register_order(oq_path, _OQ_NUM_RE, "OQ",
                                 "open-questions")


def check_feedback_order(fb_path: Path) -> Tuple[List[str], bool]:
    """Реестр замечаний команды feedback.md (цикл обратной связи,
    модель принята 2026-08-17) — та же дисциплина, что у OQ: записи
    FB-NN append-only, статусы правятся на месте."""
    return _check_register_order(fb_path, _FB_NUM_RE, "FB", "feedback")


# Журнал координации (трек с координатором): запись — строка «- YYYY-MM-DD |
# тема | …» плюс её продолжения с отступом. Лимит длины записи — решение
# владельца 2026-10-09: четвёртая сессия координатора КК, журнал 340
# записей / 700 КБ (средняя 2 060 знаков, максимум 10 535) — «новая сессия
# поднимется с журнала» невыполнимо на любом окне контекста. Доказательства
# (выводы прибора, команд, диффы) живут в sandbox/ и файлах сдачи, запись на
# них ссылается. Сигнал — ⚠ (вердикт не трогает): журнал ведёт агент по
# отмашке, брак здесь не остановил бы ничего, а длинные записи до решения
# были нормой.
COORD_LOG_ENTRY_LIMIT = 600
_COORD_ENTRY_RE = re.compile(r"^- \d{4}-\d{2}-\d{2} \|")


def check_coordination_log(log_path: Path,
                           limit: int = COORD_LOG_ENTRY_LIMIT
                           ) -> Tuple[List[str], bool]:
    """Длина записей coordination-log.md: запись длиннее limit знаков —
    ⚠ с датой и темой; итог — число записей и сколько сверх лимита.
    Файла нет (трек без координатора) — пусто."""
    if not log_path.is_file():
        return [], True
    text = _fs.read_text(log_path, encoding="utf-8", errors="replace")
    warns = _fence_warnings(text, "coordination-log")
    text = blank_code(text, repl="", inline=False)
    entries: List[Tuple[str, int]] = []
    cur: Optional[str] = None
    size = 0
    for ln in text.splitlines():
        if _COORD_ENTRY_RE.match(ln):
            if cur is not None:
                entries.append((cur, size))
            cur, size = ln, len(ln)
        elif cur is not None and (ln.startswith(" ") or ln.startswith("\t")):
            size += len(ln.strip()) + 1
        elif cur is not None and ln.strip():
            # непустая строка без отступа — запись кончилась
            entries.append((cur, size))
            cur, size = None, 0
    if cur is not None:
        entries.append((cur, size))
    if not entries:
        return warns, True
    long = [(head, n) for head, n in entries if n > limit]
    out = [f"coordination-log: записей {len(entries)}, сверх лимита "
           f"{limit} знаков — {len(long)}" + (" ✓" if not long else "")]
    for head, n in long[-5:]:
        parts = [x.strip() for x in split_cells(head)]
        who = " | ".join(parts[:2]).lstrip("- ")[:60]
        out.append(f"предупреждение: запись журнала «{who}» — {n} знаков "
                   f"(лимит {limit}): факты и решение — в запись, "
                   "доказательства — ссылкой на отчёт в sandbox/ или файл "
                   "сдачи")
    if len(long) > 5:
        out.append(f"предупреждение: … и ещё {len(long) - 5} записей сверх "
                   "лимита (показаны последние пять)")
    return out + warns, True


# Закрытие долга без цели (постановка 2026-11-09, П-4; с 2026-11-20 — удаление строки, решение
# владельца): режим --close находит строку раздела долгов по FROM-ID (и, если переданы, дословной
# формулировке и номеру строки) и удаляет её; остальные байты файла (переводы строк, BOM,
# кодировка) не меняются. В вывод — удалённая строка целиком, дата и основание (--by, --target,
# --note): текст для сообщения коммита. Строка прежней формы с припиской «закрыт:» тоже удаляется.
# Несколько кандидатов без уточнения — отказ с перечнем, файл не трогается. Долг по ссылке
# («нет целевого артефакта …») ключом не закрывается: его закрывает заход-создатель цели —
# ссылка в карточке, строка удаляется.
def close_debt(matrix_path: Path, from_id: str, by: str, statement: Optional[str] = None,
               line_no: Optional[int] = None, targets: Optional[List[str]] = None,
               note: Optional[str] = None, day: Optional[str] = None) -> Tuple[List[str], bool]:
    """(строки отчёта, успех). Успех — строка удалена; отказ — строки нет, кандидатов несколько,
    формулировка расходится, форма строки не та или значения ломают строку отчёта. Файл
    перезаписывается только при удалении."""
    import datetime as _dt
    for label, val in (("--by", by), ("--note", note or ""), ("--target", ",".join(targets or []))):
        if "|" in val or "\n" in val:
            return [f"✗ {label}: символ «|» или перевод строки ломает строку таблицы — отказ"], False
    if not by.strip():
        return ["✗ --by пуст: нужен коммит, тег или «без изменений» — отказ"], False
    raw = matrix_path.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw[3:].decode("utf-8") if bom else raw.decode("utf-8")
    lines = text.splitlines(keepends=True)
    want = statement.strip().strip("«»").strip() if statement else None
    issue_rows: List[Tuple[int, str, dict]] = []
    other_rows: List[Tuple[int, str]] = []
    in_debts = header_seen = False
    for i, full in enumerate(lines, 1):
        ln = full.rstrip("\r\n")
        if ln.startswith("#"):
            in_debts = bool(_DEBTS_HEADING_RE.search(ln))
            header_seen = False
            continue
        row = _ROW_RE.match(ln)
        if not (in_debts and row):
            continue
        cells = [c.strip() for c in split_cells(row.group(1))]
        if all(_SEP_CELL_RE.match(c) for c in cells if c):
            continue
        if not header_seen:
            header_seen = True
            continue
        if from_id not in _expand_from(cells[0]):
            continue
        fields = issue_fields(" ".join(cells))
        if fields:
            issue_rows.append((i, ln, fields))
        else:
            other_rows.append((i, ln))
    if line_no is not None:
        issue_rows = [r for r in issue_rows if r[0] == line_no]
        other_rows = [r for r in other_rows if r[0] == line_no]
    if not issue_rows:
        if other_rows:
            return ([f"✗ строка долга от {from_id} не вида «долг <вид>: «…»» — ключ к ней не "
                     "применяется (долг по ссылке закрывает заход-создатель цели: ссылка в карточке, "
                     "строка удаляется):"]
                    + [f"   строка {n}: {r[:140]}" for n, r in other_rows]), False
        where = f" в строке {line_no}" if line_no is not None else ""
        return [f"✗ строки долга без цели от {from_id}{where} в разделе «{_DEBTS_HEADING}» нет"], False
    if want is not None:
        # формулировка с вложенными «…» разбором обрезается на первой «»» — дословность сверяется
        # и по вхождению «<формулировка>» в строку целиком
        same = [r for r in issue_rows if r[2]["statement"] == want or f"«{want}»" in r[1]]
        if not same:
            return ([f"✗ формулировка не совпадает дословно — отказ; передано: «{want}»"]
                    + [f"   строка {n}: «{f['statement']}»" for n, _r, f in issue_rows]), False
        issue_rows = same
    if len(issue_rows) > 1:
        return ([f"✗ строк долга от {from_id} несколько ({len(issue_rows)}) — уточните --statement "
                 "или --line:"]
                + [f"   строка {n}: «{f['statement'][:100]}»" for n, _r, f in issue_rows]), False
    n, ln, _f = issue_rows[0]
    done = issue_closed(ln)
    basis = f"{day or _dt.date.today().isoformat()}, {by.strip()}"
    if targets:
        basis += f", затронуто: {', '.join(t.strip() for t in targets if t.strip())}"
    if note and note.strip():
        basis += f", {note.strip()}"
    del lines[n - 1]
    out = "".join(lines).encode("utf-8")
    matrix_path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + out)
    return ([f"✓ строка {n} удалена: долг от {from_id} закрыт {basis}"
             + (f" (строка была закрыта припиской прежней формы: {done})" if done else "")]
            + [f"   удалённая строка: {ln.strip()}"]), True


def prune_closed(matrix_path: Path, write: bool = False) -> Tuple[List[str], bool]:
    """Разовая чистка закрытых строк раздела долгов прежних форм (решение 2026-11-20: закрытый
    долг снимается из матрицы). Снимаются только строки, закрытие которых однозначно
    (closed_debt_rows, prunable); голый ID цели вне реестра и нераспознанные строки не
    трогаются. Без write — перечень; с write — запись, прочие байты файла не меняются.
    Успех всегда (это не проверка)."""
    raw = matrix_path.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw[3:].decode("utf-8") if bom else raw.decode("utf-8")
    lines = text.splitlines(keepends=True)
    closed = closed_debt_rows(text)
    prune = [c for c in closed if c["prunable"]]
    kept = [c for c in closed if not c["prunable"]]
    total = len(_debt_section_lines(text))
    n_t = sum(1 for c in prune if c["form"] == "цель")
    rep: List[str] = []
    for c in prune:
        rep.append(f"{'удалена' if write else 'к удалению'}: строка {c['line']} "
                   f"({c['form']}): {c['raw']}")
    for c in kept:
        rep.append(f"не трогается: строка {c['line']} ({c['form']}) — {c['why']}: {c['raw'][:160]}")
    rep.append(f"{'удалено' if write else 'к удалению'} {len(prune)} (ID цели во второй колонке — "
               f"{n_t}, приписка «закрыт:» — {len(prune) - n_t}); не трогается {len(kept)}; строк "
               f"раздела долгов было {total}, останется {total - len(prune)}")
    if write and prune:
        drop = {c["line"] for c in prune}
        out = "".join(ln for i, ln in enumerate(lines, 1) if i not in drop).encode("utf-8")
        matrix_path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + out)
    elif not write and prune:
        rep.append("файл не изменён — запись ключом --write")
    return rep, True


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Сторож долгов ссылок: просрочка (цель существует, "
                    "ссылки нет) и исполнимость (имя находится дословно); "
                    "плюс порядок реестра open-questions (append-only).")
    ap.add_argument("--matrix", type=Path, required=True)
    ap.add_argument("--docs", type=Path, required=True,
                    help="корень docs/ комплекта")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--catalog", type=Path, default=None,
                    help="каталог сервисов services.json для определения владельца параметра; "
                         "по умолчанию — _meta/services.json рядом с прибором")
    ap.add_argument("--close", metavar="FROM-ID",
                    help="закрыть долг без цели от этого ID: удалить его строку из раздела долгов "
                         "и напечатать её с датой и основанием; остальные байты файла не меняются")
    ap.add_argument("--prune-closed", action="store_true",
                    help="разовая чистка: снять закрытые строки раздела долгов прежних форм (ID "
                         "цели во второй колонке, приписка «закрыт:»); без --write — перечень")
    ap.add_argument("--write", action="store_true", help="записать результат --prune-closed")
    ap.add_argument("--by", help="коммит, тег или «без изменений» для --close")
    ap.add_argument("--statement", help="дословная формулировка долга (между «»): сверяется, "
                                        "при расхождении — отказ")
    ap.add_argument("--line", type=int, help="номер строки матрицы с долгом (уточнение для --close)")
    ap.add_argument("--target", help="ID карточек через запятую: «затронуто: <ID>» в выводе --close")
    ap.add_argument("--note", help="пояснение в конец вывода --close")
    ap.add_argument("--date", help="дата закрытия ГГГГ-ММ-ДД (по умолчанию — сегодня)")
    args = ap.parse_args()
    if args.prune_closed:
        rep, _ok = prune_closed(args.matrix, write=args.write)
        for ln in rep:
            print(f"# {ln}")
        return 0
    if args.close:
        if not args.by:
            ap.error("--close требует --by")
        rep, ok = close_debt(args.matrix, args.close, args.by, statement=args.statement,
                             line_no=args.line,
                             targets=args.target.split(",") if args.target else None,
                             note=args.note, day=args.date)
        for ln in rep:
            print(f"# {ln}")
        return 0 if ok else 2
    report, ok = check(args.matrix, args.docs)
    oq = args.docs / "open-questions.md"
    if not oq.is_file():
        oq = args.docs.parent / "open-questions.md"
    oq_report, oq_ok = check_oq_order(oq)
    report.extend(oq_report)
    ok = ok and oq_ok
    # feedback.md живёт в корне репозитория (уровень сервиса, вне docs/)
    fb_report, fb_ok = check_feedback_order(
        args.docs.parent / "feedback.md")
    report.extend(fb_report)
    ok = ok and fb_ok
    cp_report, cp_ok = check_config_params(args.docs, args.catalog)
    report.extend(cp_report)
    ok = ok and cp_ok
    for ln in report:
        print(f"# {ln}")
    return 0 if ok or not args.strict else 2


if __name__ == "__main__":
    sys.exit(main())
