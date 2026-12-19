# app/scripts/CI/matrix_sync.py
"""Выводимые разделы матрицы трассировки (пакет 2 замечаний ОНБ-В, задача 10,
шаг 2; решения владельца канона 2026-10-16).

Матрица состоит из выводимых и ручных разделов. Выводимые — реестр ID,
покрытие функций, покрытие процессов, источники миграции — собираются из
тел документов (conventions §5.3 п.2: «матрица производна от тел»). Ручные —
покрытие API ↔ SRS, долги по ссылкам, бизнес-слой BRD (`## BRD-…`) и
приложения (`## Приложение. …`, после разделов шаблона; решение владельца
пилота 2026-10-18) — ведёт аналитик.

Режим `--check` (по умолчанию) печатает расхождения выводимых разделов с
документами и ничего не пишет. Код 0 — расхождений нет, 1 — есть ⚠.

Режим `--write` пересобирает таблицы выводимых разделов; текст разделов вне
таблиц, ручные разделы и ручные строки реестра переносятся байт в байт;
переносы строк и BOM сохраняются; запись атомарная (временный файл и
замена); неизменённый файл не перезаписывается; ячейка, где факт тот же
(название без учёта тега, тот же файл, тот же набор ID), не переписывается.
Новая колонка шаблона добавляется утилитой при первой пересборке: если шапка
таблицы выводимого раздела — колонки шаблона в его порядке без части колонок,
`--check` печатает ⚠ «нет колонки … — --write добавит», а `--write` вставляет
колонку на её место и заполняет из тел (или «—»), прочие ячейки переносит по
имени колонки. Это единственное автоматическое изменение структуры: расширение
шаблона колонкой не останавливает пересборку у команд (решение владельца
2026-10-19); прочие отклонения структуры — отказ. Исключение — порядок шести
разделов при верном составе (решение владельца 2026-11-19): `--check` печатает
⚠ «порядок разделов не по шаблону» и сверяет разделы, `--write` пересобирает
таблицы на их местах и порядок разделов сохраняет как есть.

Раздел «Источники миграции» обязателен только у комплекта рабочего репозитория, в карточках
которого есть номера страниц Confluence (`confluence_page_ids`); чей комплект — решает место
каталога (`kit_role`, тот же признак, что у гейта переноса). Нужен и отсутствует — `--check`
печатает ⚠, остальные разделы сверяет, `--write` вставляет его после «Покрытие: API ↔ SRS». Не
нужен и отсутствует — строка i с причиной. Раздел есть — сверяется и пересобирается в любом
репозитории. `--drop-sources` убирает раздел целиком, прочие байты файла не меняются: в
репозитории документации и у комплекта без номеров страниц; отчёт называет снятые строки с
заполненным «Основанием» и текст вне таблицы. В рабочем репозитории с номерами страниц и при
ссылках комплекта на якорь раздела — отказ (решение владельца 2026-12-16).

Запись следует форме таблицы (12.12.2026): «не изменён» решается по ячейкам — пробелы
выравнивания и ширина разделителя фактом не являются; таблица с теми же ячейками не трогается.
Изменённая выровненная таблица (позиции «|» совпадают во всех строках, как проверяет скрипт
платформы `align_tables.py`) пишется выровненной целиком по правилу ширины скрипта (функция
`kitcheck.md.aligned_block`), компактная — компактной: строки с теми же ячейками переносятся байт
в байт. Пустая таблица пишется выровненной — это целевая форма. Выравнивание компактной матрицы —
отдельным коммитом, с правкой содержания не смешивается. Повторный `--write` файл не меняет.
Ручные разделы не выравниваются.

Отказ (код 2, файл не тронут) — всякий раз, когда пересборка потеряла бы
факт: структура не по шаблону; ID в ячейке, на который нет ссылки в
документах, которого нет в комплекте или у префикса которого нет колонки;
свободный текст без ID в ячейке выводимой колонки покрытия или «Целевые
артефакты» источников (пометка «— (долг …)», «см. OQ-…», «заглушка»; колонки
«Название» и «Основание» не проверяются); строка реестра без документа (документ удалён или сменил ID — снятие
оформляется вручную, conventions §5); снятый ID снова в документах.

Правила вывода:
- реестр ID: ID из шапок документов, ID в начале заголовков тел и ID в
  первой ячейке строки таблицы, записанный без ссылки (справочники EXT,
  группы CTL-GRP); таблица решений бизнес-правил ТР-NN — наравне с BR (17.12.2026): определяют её
  жирная строка шаблона «**ТР-01 — <название>** · Hit policy: …», заголовок или первая ячейка
  строки таблицы, упоминание в тексте — нет; строка таблицы с пометкой «снят/снята/снято/сняты
  <ГГГГ-ММ-ДД>» правее первой ячейки хранит занятый номер и ID не определяет (19.12.2026:
  README-реестр после снятия карточки; документ, заголовок или строка без пометки с тем же ID —
  переиспользование, как прежде); локальные ID экранных форм и нотификаций (FLD, B, EV, FF,
  M, MSG, US) в реестр не входят; название документа — title (conventions §5:
  собственное наименование), без title — H1 без ID; у части документа (суб-ID)
  с title главной карточки — title и через тире хвост H1 части («… — вкладка
  «Анкеты»»); старое название без тега остаётся, пока оно уникально; строки с
  файлом «—» ручные — снятые (пометка «снят …») и плановые (conventions §5,
  §5.3 п.4–5); служебные файлы миграции (журнал `open-questions.md`,
  `feedback.md`, журналы координации — перечень `kitcheck/md.py`, тот же, что
  гейт переноса не переносит) документами комплекта не являются: их ID в
  реестр не выводятся, строка реестра с таким файлом — ⚠ «--write снимет», не
  отказ (решение владельца канона 19.11.2026); ID документа иной формы
  (страницы НФТ: `nfr`, `nfr-avl` — id равен имени файла) в первой ячейке
  реестра узнаётся, когда ячейка целиком и точно, с учётом регистра, равна id
  из шапки документа комплекта (решение владельца канона 19.11.2026);
- покрытие: связь — markdown-ссылка в любую сторону; ID связи — ID из текста
  ссылки, если он определён в целевом файле, иначе ID заголовка по якорю,
  иначе ID файла; голая ссылка на документ-контейнер (справочник, документ
  контролей) учитывается, только если конкретных ссылок в него нет; ссылки
  на README-реестры связей не дают; колонка — по префиксу ID; «Вызывает» —
  только по ссылке из тела процесса; в «Вызовы» функции не входит контракт её
  пары «функция метода ↔ внутренний контракт» (пара — определение сторожа
  контура функции метода, `method_function_contour.find_pairs`: строка
  «по контракту …», иначе общая страница): функция этот метод реализует, а не
  вызывает; нет пары — связь с INTC остаётся вызовом (решение владельца
  канона 16.11.2026); такой контракт, вписанный в ячейку вручную, — строка ⚠
  «--write снимет», не отказ;
- источники: page_id из `confluence_page_ids` → ID документа; ID,
  определённые в файле, — когда файл — часть документа или у него одна
  страница; ID в матрице, определённый внутри документа этой страницы, —
  законное уточнение и сохраняется.

Строка выводимой таблицы, которую пересборка не узнала, не пропадает (17.12.2026): ID не распознан
(«ПР-9», произвольный текст), в первой ячейке рядом с узнанным стоит ID или страница, которых нет в
документах, страница источника без артефакта и без «Основания», повтор ручной строки или страницы с
другим содержанием. Такая строка переносится как есть, после той же соседней строки, а `--check` и
`--write` называют её ⚠. Ячейки сверх колонок шапки (чаще всего «|» без экранирования) у выводимой
строки не переносятся — их содержимое тоже называет ⚠. Строки, которые пересборка снимает, `--write` называет поимённо.

Срез матрицы (12.12.2026): матрица большого комплекта — сотни строк, агент режима изменения
читает только строки своих карточек. `--rows <ID>[,<ID>…]` печатает для каждого раздела, где
нашлась строка: заголовок раздела (и подраздела `###`, если таблица под ним), шапку таблицы и
строки, в любой ячейке которых стоит названный ID целиком (`FUN-CL-01` не находит `FUN-CL-010`,
`FUN-CL-01.1`, `EXT-FUN-CL-01`; регистр учитывается — путь ссылки в нижнем регистре не
совпадает); ID без строк — «нет строк: <ID>». `--sections` — перечень разделов с числом строк
таблиц. Оба ключа таблицы читают как есть (матрица не по шаблону — не помеха), файл не меняют,
код 0; с `--check` и `--write` не сочетаются.

Запуск: python matrix_sync.py --docs <корень комплекта>
        python matrix_sync.py --docs <корень> --rows FUN-CL-01,ENT-003
        python matrix_sync.py --docs <корень> --sections
        python matrix_sync.py --docs <корень> --drop-sources
"""
import argparse
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import selfcheck as scx  # noqa: E402
try:
    from kitcheck.md import (  # noqa: E402
        aligned_block, code_line_flags, is_aligned_block, is_migration_service_file,
        is_signed_fields_card, table_cells)
    from kitcheck.checks.method_function_contour import find_pairs  # noqa: E402
    from kitcheck.checks.source_profile import KitRole, kit_role  # noqa: E402
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .kitcheck.md import (  # type: ignore  # noqa: E402
        aligned_block, code_line_flags, is_aligned_block, is_migration_service_file,
        is_signed_fields_card, table_cells)
    from .kitcheck.checks.method_function_contour import find_pairs  # type: ignore  # noqa: E402
    from .kitcheck.checks.source_profile import KitRole, kit_role  # type: ignore  # noqa: E402

MATRIX = "traceability-matrix.md"

# Шаблон канона: порядок разделов, имена, колонки выводимых разделов
TEMPLATE: List[Tuple[str, str, Optional[List[str]]]] = [
    ("registry", "Реестр ID", ["ID", "Название", "Файл"]),
    ("fun", "Покрытие: функции → артефакты",
     ["Функция", "Название", "Вызовы", "Экраны", "Данные", "Контроли", "Уведомления",
      "Печатные формы"]),
    ("proc", "Покрытие: процессы → артефакты",
     ["Процесс", "Название", "Вызывает", "Функции", "Вызовы", "Уведомления", "Экраны",
      "Контроли", "Данные", "Печатные формы"]),
    ("api", "Покрытие: API ↔ SRS", None),
    ("sources", "Источники миграции", ["Page ID", "Целевые артефакты", "Основание"]),
    ("debts", "Долги по ссылкам", None),
]
SECTION_TITLE = {k: t for k, t, _ in TEMPLATE}
SECTION_COLS = {k: c for k, _, c in TEMPLATE}
# Четвёртая колонка «Реестра ID» (К-03, 12.12; инструкция платформы о Feature-flag): у комплекта с
# флагами реестр может нести «Ссылка на внешний репозиторий» — у строки EXT-FLAG ссылка на карточку
# владельца, у остальных «—». Матрица без неё верна (шаблон канона — три колонки); --write колонку
# и её значения сохраняет, в новые строки пишет «—», сам колонку не добавляет и не удаляет.
REGISTRY_EXT_COL = "Ссылка на внешний репозиторий"
# название строки реестра файла srs/feature-flags.md (FLAG-000): у файла нет title и H1
FLAG_FILE_NAME = "Файл Feature-flag"

# Колонки покрытия: ключ колонки → префиксы ID
COL_PREFIXES = {
    "scr": {"SCR"}, "data": {"ENT", "EXT", "DM"}, "ctl": {"CTL"},
    "prn": {"PRN"}, "fun": {"FUN"}, "ext": {"CALL", "PLT", "EXTINT", "INTC"},
    "ntf": {"NTF"},
    "callproc": {"PROC", "PRC", "SM"},
}
COL_TITLE = {"scr": "Экраны", "data": "Данные", "ctl": "Контроли",
             "prn": "Печатные формы", "fun": "Функции", "ext": "Вызовы",
             "callproc": "Вызывает", "ntf": "Уведомления"}
FUN_COLS = ["ext", "scr", "data", "ctl", "ntf", "prn"]  # «Вызовы» — 16.11.2026
PROC_COLS = ["callproc", "fun", "ext", "ntf", "scr", "ctl", "data", "prn"]

LOCAL_PREFIXES = {"FLD", "B", "EV", "FF", "M", "MSG", "US", "E"}
_TAIL = r"(?!\.?[A-Za-z0-9])(?![\w-])"
# ТР — таблица решений (шаблон business-rules.md), единственный префикс стандарта кириллицей
_TR_ID = r"ТР-\d+"
_ID = r"(?:[A-Z]{2,}(?:-[A-Z0-9]+)*-\d+(?:\.\d+)*|" + _TR_ID + ")"
_ANY_ID = r"(?:[A-Z]+(?:-[A-Z0-9]+)*-\d+(?:\.\d+)*|" + _TR_ID + ")"
ID_RE = re.compile(r"(?<![\w-])(" + _ID + r")" + _TAIL)
ANY_ID_RE = re.compile(r"(?<![\w-])(" + _ANY_ID + r")" + _TAIL)
RANGE_RE = re.compile(r"(?<![\w-])(" + _ID + r")\s*(?:…|\.\.\.|–|—)\s*(" + _ID + r")(?![\w-])")
HEAD_ID_RE = re.compile(
    r"^#{2,6}\s+(?:\d+(?:\.\d+)*\.?\s+)?[\[`*]*(" + _ANY_ID + r")" + _TAIL
    + r"[\]`*]*\.?\s*(.*)$")
# приложение документа с буквенным хвостом после номера: EXTINT-005-A
SUFFIX_ID_RE = re.compile(r"(?<![\w-])(" + _ID + r"-[A-Z]{1,3})(?![\w-])")
# ID документа любой формы — только для ячейки, которая целиком и есть ID
FULL_CELL_ID_RE = re.compile(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+(?:\.\d+)*")
# определение таблицы решений: «**ТР-01 — <название>** · Hit policy: …»
TR_BOLD_RE = re.compile(r"^\*\*(" + _TR_ID + r")\s*[—–.:-]\s*(\S.*?)\*\*")
TABLE_DEF_RE = re.compile(r"^\|\s*\**(" + _ANY_ID + r")" + _TAIL + r"\**\s*\|")
# пометка снятия в строке таблицы документа — форма шаблонов: «снята <ГГГГ-ММ-ДД>: …» (19.12.2026);
# стоит в начале ячейки либо отделена от её текста знаком («Приём — снята …», «Приём (снята …)»):
# «подконтроль снят 2026-12-01» внутри фразы говорит не об ID строки
WITHDRAWN_RE = re.compile(r"(?:^|[—–;:.(]|~~|<br\s*/?>)[\s*_`]*снят[аоы]?[\s*_`]+\d{4}-\d{2}-\d{2}(?!\d)",
                          re.I)


def yaml_scalar(v: str) -> str:
    """Значение поля шапки без одной парной внешней кавычки YAML: внутренние
    кавычки названия («ЭФ "Журнал"») сохраняются, '' в одинарных — апостроф."""
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        v = v[1:-1]
        v = v.replace("''", "'") if v and "'" in v else v
    return v


def part_name(title: str, h1: str, base_title: str, base_h1: str) -> str:
    """Название части документа (суб-ID «.N»). Свой title (своя страница
    источника) — как есть; title главной карточки — с хвостом H1 части через
    тире («… — вкладка «Анкеты»»), если title им ещё не кончается; без title —
    H1. Title уникален (название страницы), хвост различает части — названия
    вкладок разных форм не совпадают."""
    if not title:
        return h1
    if title != base_title:
        return title
    if base_h1 and h1.startswith(base_h1):
        suf = h1[len(base_h1):]
    else:
        m = re.search(r"\s[—–]\s(.+)$", h1)
        suf = m.group(1) if m else ""
    suf = re.sub(r"^\s*[—–-]\s*", "", suf).strip()
    if suf and not title.endswith(suf):
        return f"{title} — {suf}"
    return title


def id_prefix(i: str) -> str:
    # EXT-FLAG — ссылка на Feature-flag другого сервиса (К-03), не запись EXT справочника:
    # распознаётся раньше EXT
    if i.startswith("EXT-FLAG-"):
        return "EXT-FLAG"
    return i.split("-", 1)[0]


def registry_ext(sec: "Section") -> bool:
    """«Реестр ID» несёт четвёртую колонку платформы «Ссылка на внешний репозиторий»."""
    return sec.key == "registry" and sec.header == SECTION_COLS["registry"] + [REGISTRY_EXT_COL]


def scr_base(i: str) -> str:
    return re.sub(r"(?:\.\d+)+$", "", i) if i.startswith("SCR-") else i


def _norm_name(h: str) -> str:
    h = re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", h.strip())
    return h.lower().replace("ё", "е").strip()


def section_key(title: str) -> str:
    n = _norm_name(title)
    if n.startswith("реестр id") and "бизнес" not in n:
        return "registry"
    if re.match(r"покрытие\W+функци", n):
        return "fun"
    if re.match(r"покрытие\W+процесс", n):
        return "proc"
    if re.match(r"покрытие\W+api", n):
        return "api"
    if n.startswith("источники миграции") or n.startswith("покрытие страниц"):
        return "sources"
    if n.startswith("долги по ссылкам"):
        return "debts"
    if n.startswith("brd-"):
        return "brd"
    if re.match(r"приложение\b", n):
        return "appendix"
    return "unknown"


def column_key(header: str) -> str:
    h = header.lower().replace("ё", "е")
    if re.search(r"вызыва|\bprc\b|^proc$", h):
        return "callproc"
    if re.search(r"уведомл|нотифик|ntf", h):
        return "ntf"
    if re.search(r"вызов|интеграц|call|extint", h):
        return "ext"
    if re.search(r"экран|scr", h):
        return "scr"
    if re.search(r"данн|ent", h):
        return "data"
    if re.search(r"контрол|ctl", h):
        return "ctl"
    if re.search(r"печат|prn|пф", h):
        return "prn"
    if re.search(r"функци|fun", h):
        return "fun"
    return "other"


def cell_ids(cell: str) -> Set[str]:
    """ID ячейки; диапазон «A … B» одного префикса раскрывается."""
    out = set(ID_RE.findall(cell)) | set(SUFFIX_ID_RE.findall(cell))
    for a, b in RANGE_RE.findall(cell):
        ma, mb = re.match(r"(.*-)(\d+)$", a), re.match(r"(.*-)(\d+)$", b)
        if ma and mb and ma.group(1) == mb.group(1) \
                and int(ma.group(2)) < int(mb.group(2)) <= int(ma.group(2)) + 200:
            w = len(ma.group(2))
            out |= {f"{ma.group(1)}{n:0{w}d}"
                    for n in range(int(ma.group(2)), int(mb.group(2)) + 1)}
    return out


# Остаток выводимой ячейки после снятия ID: ссылки markdown сводятся к тексту,
# ID-подобные токены (в том числе с буквенным хвостом — EXTINT-005-A — и
# суб-ID SCR-CL-03.1), разделители «, ;», «—», многоточие и тире диапазона
# снимаются; непустой остаток — свободный текст, который пересборка заменила бы
# на «—» молча (задача 13, решение владельца пилота 2026-10-18)
_MD_LINK_TEXT_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_ID_TOKEN_RE = re.compile(r"(?<![\w-])(?:[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+(?:\.\d+)*|" + _TR_ID
                          + r")(?![\w-])")
_CELL_NOISE_RE = re.compile(r"[\s,;—–…*`]+|\.\.\.|-")


def cell_text_residue(cell: str) -> str:
    """Свободный текст выводимой ячейки (пусто — ячейка из ID, диапазонов и «—»)."""
    s = _MD_LINK_TEXT_RE.sub(r"\1", cell)
    s = _ID_TOKEN_RE.sub(" ", s)
    return _CELL_NOISE_RE.sub(" ", s).strip()


def _cell_quote(cell: str, limit: int = 60) -> str:
    c = cell.strip()
    return c if len(c) <= limit else c[:limit - 1] + "…"


def _is_registry_file(p: Path) -> bool:
    # README папки СПП с id — карточка состава (К-03 п. 7), не реестр
    return p.name.lower() == "readme.md" and not is_signed_fields_card(p)


# ---------------------------------------------------------------- матрица

class Section:
    def __init__(self, title: str, key: str, start: int, end: int):
        self.title, self.key, self.start, self.end = title, key, start, end
        self.header: List[str] = []
        self.rows: List[List[str]] = []
        self.tables: List[Tuple[int, int]] = []   # [начало, конец) строк таблицы в файле

    def col(self, pattern: str, default: int) -> int:
        for n, h in enumerate(self.header):
            if re.search(pattern, h, re.I):
                return n
        return default


def _split_row(ln: str) -> List[str]:
    return table_cells(ln)


def withdrawn_row(cells: List[str]) -> bool:
    """Строка снятого ID: правее первой ячейки — пометка «снят/снята/снято/сняты <дата>». Такая
    строка хранит занятый номер (conventions §5; internal-contracts.md, «Снятие карточки при переходе
    на API First») и ID не определяет: иначе ручная строка «снят …» матрицы читалась бы как
    переиспользование. Слово без даты — не пометка: ID остаётся определённым."""
    return any(WITHDRAWN_RE.search(c) for c in cells[1:])


# Название ID, заданного строкой таблицы (18.12.2026). Обычно это вторая ячейка. У таблицы групп
# контролей по шаблону controls.md колонки «ID | Контур | Точка применения/Привязка | Где
# используется»: названия нет, вторая ячейка — контур «BE»/«FE». Такая таблица узнаётся по именам
# колонок шаблона, название выводится из привязки.
GROUP_NAME = "Группа контролей"
GROUP_CONTOURS = ("FE", "BE")      # значения колонки «Контур» по шаблону
# ссылка со скобками в тексте («[FUN-CL-09 [КК_СК] Клиент: …](…)») — один уровень вложенности:
# _MD_LINK_TEXT_RE её не снимает, и путь «(../function/….md)» остался бы в названии — битая ссылка
# в матрице и ложный «файл» строки реестра для link_debts
_MD_LINK_NESTED_RE = re.compile(r"\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\([^)]*\)")


def _head_name(cell: str) -> str:
    return re.sub(r"\s+", " ", cell.replace("*", "")).strip().lower()


def _cell_text(cell: str) -> str:
    # ссылки — текстом; «\|» ячейки — символ «|»: при записи _esc экранирует его заново
    return _MD_LINK_NESTED_RE.sub(r"\1", cell).replace("\\|", "|").strip()


def row_name(cells: List[str], head: List[str]) -> Tuple[str, Optional[str]]:
    """(название, контур) ID строки таблицы. Контур — текст ячейки «Контур», только у таблицы групп
    контролей (может быть пустым); у прочих таблиц — None. Колонку «Название»/«Наименование»,
    добавленную командой в таблицу групп, прибор берёт как есть; пустая — вывод из привязки."""
    h = [_head_name(c) for c in head] if len(head) == len(cells) else []
    if "контур" in h:
        bind = [n for n, c in enumerate(h) if c.startswith("точка применения") or "привязка" in c]
        if bind:
            contour = cells[h.index("контур")].strip()
            own = [n for n, c in enumerate(h) if c in ("название", "наименование")]
            if own and _cell_text(cells[own[0]]).strip("—- "):
                return _cell_text(cells[own[0]]), contour
            b = _cell_text(cells[bind[0]])
            return (f"{GROUP_NAME}: {b}" if b.strip("—- ") else GROUP_NAME), contour
    return (cells[1] if len(cells) > 1 else ""), None


def parse_matrix(text: str) -> List[Section]:
    lines = text.split("\n")
    heads = [(i, ln[3:].strip()) for i, ln in enumerate(lines) if ln.startswith("## ")]
    out: List[Section] = []
    for n, (i, title) in enumerate(heads):
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        s = Section(title, section_key(title), i, end)
        # блоки кода — в пределах раздела (как прежде: разбор с каждого «## »)
        code = code_line_flags(lines[i + 1:end])
        tstart = None
        for j in range(i + 1, end + 1):
            ln = lines[j] if j < end else ""
            st = ln.strip()
            in_code = j < end and code[j - i - 1]
            is_row = j < end and not in_code and st.startswith("|")
            if is_row and tstart is None:
                tstart = j
            if not is_row and tstart is not None:
                s.tables.append((tstart, j))
                tstart = None
            if j >= end:
                break
            if in_code or not st.startswith("|"):
                continue
            cells = _split_row(st)
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            if not s.header:
                s.header = cells
            elif cells != s.header:
                s.rows.append(cells)
        out.append(s)
    return out


def missing_template_columns(sec: Section) -> List[str]:
    """Колонки шаблона, которых нет в шапке выводимой таблицы, когда остальные стоят
    в порядке шаблона (первые две — ID и название — на месте): их добавит --write.
    Иначе — пусто (отклонение колонок — обычное «не по шаблону»)."""
    cols = SECTION_COLS.get(sec.key)
    if not cols or not sec.header or sec.header == cols or sec.header[:2] != cols[:2]:
        return []
    it = iter(cols)
    if not all(h in it for h in sec.header):
        return []
    return [c for c in cols if c not in sec.header]


# класс отклонения структуры (решение владельца 2026-11-19, гейт переноса): «порядок» — только
# порядок шести разделов при верном составе — сверка и --write работают, порядок сохраняется;
# «блок» — всё остальное: --write отказывает, гейт переноса — ✗; «добавит» — нет нужного раздела
# «Источники миграции» (2026-12-16): --write вставит его, гейт переноса — ✗
ORDER, BLOCK, ADD = "порядок", "блок", "добавит"


def sources_needed(kit: "Kit", role: KitRole) -> Tuple[bool, str]:
    """(нужен ли раздел «Источники миграции», причина, по которой не нужен). Решают номера страниц в
    карточках, а не каталог sources/: у сервиса, созданного с нуля, в нём лежат постановки."""
    if not kit.pages:
        return False, "номеров страниц в карточках нет"
    return not role.docs_repo, f"репозиторий документации ({role.why})" if role.docs_repo else ""


def structure_findings(sections: List[Section], sources: bool = True) -> List[Tuple[str, str]]:
    """Отклонения от шаблона с классом: (ORDER | BLOCK | ADD, текст). sources — нужен ли раздел
    «Источники миграции» (sources_needed)."""
    issues: List[Tuple[str, str]] = []
    keys = [s.key for s in sections]
    for s in sections:
        if s.key == "unknown":
            issues.append((BLOCK, f"раздел вне шаблона: «{s.title}»"))
    for k, title, _ in TEMPLATE:
        if k not in keys:
            if k != "sources":
                issues.append((BLOCK, f"нет раздела «{title}»"))
            elif sources:
                issues.append((ADD, f"нет раздела «{title}»"))
        elif keys.count(k) > 1:
            issues.append((BLOCK, f"раздел «{title}» встречается {keys.count(k)} раза"))
    order = [k for k in keys if k in SECTION_TITLE]
    want = [k for k, _, _ in TEMPLATE if k in order]
    if order != want:
        issues.append((ORDER, "порядок разделов не по шаблону: "
                       + " → ".join(SECTION_TITLE[k] for k in order)))
    # приложения — ручные разделы после шести разделов шаблона
    tpl_pos = [n for n, k in enumerate(keys) if k in SECTION_TITLE]
    for n, s in enumerate(sections):
        if s.key == "appendix" and tpl_pos and n < tpl_pos[-1]:
            issues.append((BLOCK, f"приложение «{s.title}» стоит до раздела "
                                  f"«{sections[tpl_pos[-1]].title}» — приложения идут после "
                                  "разделов шаблона"))
    for s in sections:
        if s.key in SECTION_TITLE and _norm_name(s.title) != _norm_name(SECTION_TITLE[s.key]):
            issues.append((BLOCK, f"имя раздела «{s.title}» — по шаблону "
                                  f"«{SECTION_TITLE[s.key]}»"))
        cols = SECTION_COLS.get(s.key)
        if (cols and s.header and s.header != cols and not missing_template_columns(s)
                and not registry_ext(s)):
            issues.append((BLOCK, f"колонки «{s.title}»: {' | '.join(s.header)} — по шаблону "
                                  f"{' | '.join(cols)}"))
        if cols and len(s.tables) != 1:
            issues.append((BLOCK, f"в разделе «{s.title}» таблиц {len(s.tables)} — по шаблону "
                                  "одна"))
    return issues


def structure_issues(sections: List[Section]) -> List[str]:
    """Отклонения от шаблона: состав, порядок, имена, колонки (тексты structure_findings) — без
    отсутствия раздела «Источники миграции»: сверке остальных разделов оно не мешает."""
    return [t for c, t in structure_findings(sections) if c != ADD]


def blocking_structure(sections: List[Section]) -> List[str]:
    """Отклонения, при которых --write отказывает: всё, кроме порядка разделов и отсутствия
    раздела «Источники миграции»."""
    return [t for c, t in structure_findings(sections) if c == BLOCK]


# ---------------------------------------------------------------- комплект

class Kit:
    """Индекс комплекта: определения ID и связи между ними."""

    def __init__(self, docs: Path, matrix: Path):
        self.docs = docs
        self.fm: Dict[str, Tuple[str, str, str]] = {}      # id → (rel, название, type)
        self.defs: Dict[str, Tuple[str, str]] = {}         # ID заголовка/таблицы → (rel, имя)
        self.defs_in: Dict[Path, Set[str]] = {}            # файл → определённые в нём ID
        self.table_defs: Set[str] = set()                  # ID, заданные строкой таблицы
        self.contour: Dict[str, str] = {}                  # ID группы контролей → ячейка «Контур»
        self.h1: Dict[str, str] = {}                       # id документа → H1 без ID
        self.title_of: Dict[str, str] = {}                 # id документа → title
        self.id_of_file: Dict[Path, str] = {}
        self.registry_ids: Set[str] = set()                # ID README-реестров
        self.readme_rows: Set[str] = set()                 # ID документов-README
        self.anchor_id: Dict[Path, Dict[str, str]] = {}
        self.out: Dict[str, Set[str]] = {}                 # id → ID по ссылкам из тела
        self.inc: Dict[str, Set[str]] = {}                 # id → ID, ссылающиеся на него
        self.pages: Dict[str, Set[str]] = {}               # page_id → ID
        # функция метода → контракты её пары (реализует, а не вызывает): не в «Вызовы»
        self.own_contracts: Dict[str, Set[str]] = {}
        for _f, fid, _c, cid, _how in find_pairs(docs):
            self.own_contracts.setdefault(fid, set()).add(cid)
        # служебные файлы миграции (журнал вопросов и др.) — не документы комплекта
        files = [p for p in scx._kit_md(docs) if p.resolve() != matrix.resolve()
                 and not is_migration_service_file(p.name)]
        texts: Dict[Path, str] = {}
        fms: Dict[Path, Dict[str, str]] = {}
        for p in files:
            try:
                texts[p] = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            fms[p] = scx.read_frontmatter(p) or {}
            fid = str(fms[p].get("id", "")).strip("'\"")
            if fid:
                # название — title («собственное наименование документа»,
                # conventions §5); без title (forward) — H1 без ID
                title = yaml_scalar(str(fms[p].get("title", "")))
                h1 = next((ln[2:].strip() for ln in texts[p].splitlines()
                           if ln.startswith("# ")), "")
                h1 = re.sub(r"^" + re.escape(fid) + r"\.?\s*", "", h1)
                self.h1[fid] = h1
                self.title_of[fid] = title
                typ = str(fms[p].get("type", "")).strip("'\"")
                # файл Feature-flag (К-03 п. 8): ни title, ни H1 — название строки реестра по
                # шаблону канона и инструкции платформы
                if typ == "feature-flag" and not (title or h1):
                    h1 = FLAG_FILE_NAME
                self.fm[fid] = (p.relative_to(docs).as_posix(), title or h1, typ)
                # README-реестр — навигация; README контролей (CTL-000) — документ
                if _is_registry_file(p) and self.fm[fid][2] != "control":
                    self.registry_ids.add(fid)
        # названия частей документа (суб-ID «.N») — когда известны главные карточки
        for fid in list(self.fm):
            base = re.sub(r"(?:\.\d+)+$", "", fid)
            if base != fid:
                rel, _n, typ = self.fm[fid]
                self.fm[fid] = (rel, part_name(self.title_of.get(fid, ""), self.h1.get(fid, ""),
                                               self.title_of.get(base, ""), self.h1.get(base, "")),
                                typ)
        for p, t in texts.items():
            fm = fms[p]
            rel = p.relative_to(docs).as_posix()
            fid = str(fm.get("id", "")).strip("'\"")
            own = fid or str(fm.get("partOf", "")).strip("'\"")
            if own:
                self.id_of_file[p.resolve()] = own
            amap: Dict[str, str] = {}
            here: Set[str] = set()
            local_doc = str(fm.get("type", "")).strip("'\"") == "screen-form"
            t_lines = t.splitlines()
            head: List[str] = []      # шапка текущей таблицы — первая строка подряд идущих «|»
            in_table = False
            for ln, in_code in zip(t_lines, code_line_flags(t_lines)):
                if in_code:
                    in_table = False
                    continue
                is_row = ln.lstrip().startswith("|")
                if is_row and not in_table:
                    head = _split_row(ln)
                in_table = is_row
                hid, name = "", ""
                if ln.startswith("#"):
                    m = HEAD_ID_RE.match(ln)
                    if m:
                        hid, name = m.group(1), m.group(2)
                        if id_prefix(hid) == "ТР":
                            name = re.split(r"\s*·\s*", name)[0].lstrip("—–- ")
                        amap[scx.gitlab_slug(ln.lstrip("#").strip())] = hid
                elif TR_BOLD_RE.match(ln):
                    m = TR_BOLD_RE.match(ln)
                    hid, name = m.group(1), m.group(2)
                    # заголовок «### ТР-01» без названия и строка таблицы, где ТР лишь назван
                    # первым, названия не дают — его дом здесь
                    if hid in self.table_defs or not self.defs.get(hid, ("", "—"))[1]:
                        self.defs.pop(hid, None)
                        self.table_defs.discard(hid)
                else:
                    m = TABLE_DEF_RE.match(ln)
                    cells = _split_row(ln) if m else []
                    if m and m.group(1) not in self.fm and not withdrawn_row(cells):
                        hid = m.group(1)
                        name, contour = row_name(cells, head)
                        if contour is not None and not local_doc:
                            self.contour.setdefault(hid, contour)
                        if not local_doc and id_prefix(hid) not in LOCAL_PREFIXES:
                            self.table_defs.add(hid)
                if not hid or id_prefix(hid) in LOCAL_PREFIXES or hid == fid or local_doc:
                    continue
                here.add(hid)
                self.defs.setdefault(hid, (rel, name.strip(" .")))
            # ссылка с прежней формой якоря (повторные дефисы схлопнуты) связи не теряет: о самом
            # якоре предупреждает selfcheck
            for a in list(amap):
                amap.setdefault(scx.collapsed_anchor(a), amap[a])
            self.anchor_id[p.resolve()] = amap
            self.defs_in[p.resolve()] = here
            # страница → документ; ID, определённые в файле, — только когда файл —
            # часть документа (partOf) или у него одна страница: у многостраничного
            # файла (справочники) принадлежность ID странице из шапки не видна
            pids = scx.page_ids(fm)
            inner = here if (not fid or len(pids) == 1) else set()
            for pid in pids:
                if own or inner:
                    self.pages.setdefault(pid, set()).update(({own} if own else set()) | inner)
        self.text = "\n".join(texts.values())
        # ID определения → ID документа-контейнера, где он определён
        self.def_home: Dict[str, str] = {}
        for f, here in self.defs_in.items():
            cid = self.id_of_file.get(f, "")
            for i in here:
                if cid:
                    self.def_home[i] = cid
        for p, t in texts.items():
            src_file_id = self.id_of_file.get(p.resolve(), "")
            cur = src_file_id
            pend: List[Tuple[str, str, str]] = []
            spec: Set[Tuple[str, str]] = set()
            t_lines = t.splitlines()
            for ln, in_code in zip(t_lines, code_line_flags(t_lines)):
                if in_code:
                    continue
                if ln.startswith("#"):
                    m = HEAD_ID_RE.match(ln)
                    if m and id_prefix(m.group(1)) not in LOCAL_PREFIXES:
                        cur = m.group(1)
                    continue
                # строка таблицы, начинающаяся с определения ID, — источник своих ссылок
                td = TABLE_DEF_RE.match(ln)
                row_src = td.group(1) if td and td.group(1) in self.defs_in.get(p.resolve(), set()) \
                    else cur
                for m in scx._MD_LINK_RE.finditer(ln):
                    tid, bare = self._resolve(p, m.group(1), m.group(2).strip())
                    if not tid or tid in self.registry_ids:
                        continue
                    if bare:
                        pend.append((src_file_id, row_src, tid))
                        continue
                    self._link(src_file_id, row_src, tid)
                    if tid in self.def_home:
                        spec.add((src_file_id, self.def_home[tid]))
                        spec.add((row_src, self.def_home[tid]))
            # голая ссылка на документ-контейнер (справочник, документ контролей)
            # учитывается, только если конкретных ссылок в этот контейнер нет
            for src, row, tid in pend:
                if (src, tid) not in spec:
                    self._link(src, "", tid)
                if (row, tid) not in spec:
                    self._link("", row, tid)

    def _link(self, src_file_id: str, row_src: str, tid: str) -> None:
        if src_file_id and tid != src_file_id:
            self.out.setdefault(src_file_id, set()).add(tid)
        if row_src and tid != row_src and row_src not in self.registry_ids:
            self.inc.setdefault(tid, set()).add(row_src)

    def _resolve(self, md: Path, label: str, raw: str) -> Tuple[str, bool]:
        """(ID связи, голая ссылка на документ-контейнер)."""
        if "://" in raw or raw.startswith(("mailto:", "<")):
            return "", False
        path_part, _, anchor = unquote(raw).partition("#")
        path_part = path_part.replace("\\", "/")
        try:
            tgt = (md.parent / path_part).resolve() if path_part else md.resolve()
        except OSError:
            return "", False
        m = ID_RE.match(label.strip().strip("`*[]"))
        if m and m.group(1) in self.defs_in.get(tgt, set()):
            return m.group(1), False
        if anchor:
            hid = self.anchor_id.get(tgt, {}).get(anchor.lower())
            if hid:
                return hid, False
        fid = self.id_of_file.get(tgt, "")
        return fid, bool(fid and self.defs_in.get(tgt))

    def refines_page(self, i: str, pid: str) -> bool:
        """ID определён внутри документа, принадлежащего странице по шапке, —
        уточнение страницы в матрице (группа в README контролей и т. п.)."""
        return self.def_home.get(i, "") in self.pages.get(pid, set())

    def known(self, i: str) -> bool:
        return i in self.fm or i in self.defs

    def derived_registry(self) -> Dict[str, Tuple[str, str]]:
        """ID → (файл, название) — выводимые строки реестра."""
        out = {i: (rel, t) for i, (rel, t, _ty) in self.fm.items()}
        for i, (rel, name) in self.defs.items():
            out.setdefault(i, (rel, name))
        return out

    def related(self, rid: str, with_incoming: bool = True) -> Set[str]:
        rel = set(self.out.get(rid, set()))
        if with_incoming:
            rel |= self.inc.get(rid, set())
        return {scr_base(i) for i in rel if scr_base(i) != rid}

    def rows_of_type(self, types: Set[str]) -> Set[str]:
        return {i for i, (rel, _t, typ) in self.fm.items()
                if typ in types and not rel.lower().endswith("readme.md")}


# ---------------------------------------------------------------- проверка

def _first_id(cell: str, doc_ids: Optional[Set[str]] = None) -> str:
    c = re.sub(r"\]\([^)]*\)", "]", cell)
    m = ANY_ID_RE.search(c)
    if m:
        return m.group(1)
    # ID документа нестандартной формы (`API-ASYNC-SEQ`, `EXTINT-005-A`) — только
    # когда ячейка целиком и есть ID: пересборка пишет такие строки из шапок, и
    # сверка должна их узнавать, иначе --check после --write не сходится
    bare = c.strip().strip("[]`* ")
    m = FULL_CELL_ID_RE.fullmatch(bare)
    if m:
        return m.group(0)
    # id из шапки документа комплекта в иной форме (страницы НФТ: `nfr`, `nfr-avl` —
    # шаблон nfr.md: id равен имени файла) — ячейка целиком и точно, без приведения
    # регистра (решение владельца канона 19.11.2026)
    return bare if doc_ids and bare in doc_ids else ""


def _page_ids(cell: str) -> List[str]:
    return list(dict.fromkeys(re.findall(r"\b(\d{6,})\b", cell)))


def row_key(cell: str, own: Set[str]) -> str:
    """ID строки таблицы по первой ячейке; "" — не распознан. own — ID выводимых строк. ID не в
    начале ячейки («ТР-07, заменяет BR-03») строку не определяет; узнанный ID, рядом с которым стоит
    ID без документа («BR-01, BR-99»), — тоже: пересборка потеряла бы второй."""
    c = re.sub(r"\]\([^)]*\)", "]", cell)
    bare = c.strip().strip("[]`* ")
    if bare in own:
        return bare
    i = _first_id(cell)
    if not i or re.search(r"\w", c[:c.index(i)]):
        return ""
    return "" if i in own and cell_ids(c) - own - {i} else i


def section_own(sec: Section, kit: Kit) -> Set[str]:
    """ID (страницы), строки которых пересборка раздела выводит из документов."""
    return (set(kit.derived_registry()) if sec.key == "registry" else set(kit.pages)
            if sec.key == "sources" else kit.rows_of_type({"function" if sec.key == "fun" else
                                                           "process"}))


def read_rows(sec: Section, kit: Kit, rows: List[List[str]]) -> List[Tuple[str, str]]:
    """Как пересборка читает строки таблицы: [(ключ, судьба)] по порядку rows. Судьба: "" — узнана;
    «как есть» — не узнана, переносится без изменений; «повтор» — второй раз та же строка,
    снимается; «пусто» — одни прочерки, заглушка пустой таблицы: переносить нечего. Одна функция на сверку и запись: сверка называет ровно то, что перенесёт запись."""
    own = section_own(sec, kit)
    first: Dict[str, List[str]] = {}
    out: List[Tuple[str, str]] = []
    for r in rows:
        if sec.key != "sources":
            k = row_key(r[0], own) if r else ""
            # повтор ручной строки (снятые и плановые ID) выводить не из чего
            extra = k not in own and sec.key == "registry"
        else:
            pids = _page_ids(r[0]) if r else []
            reason = " ".join(r[2:]).strip() not in ("", "—", "-")
            k = pids[0] if pids else ""
            if len(pids) > 1 and (reason or set(pids) - own) or k and k not in own and not (
                    reason or len(r) > 1 and cell_ids(r[1])):
                k = ""
            extra = reason
        if all(c.strip() in ("", "—", "-") for c in r):
            out.append(("", EMPTY))
        elif not k:
            out.append(("", AS_IS))
        elif k not in first:
            first[k] = r
            out.append((k, ""))
        else:
            out.append((k, AS_IS if extra and r != first[k] else REPEAT))
    return out


AS_IS, REPEAT, EMPTY = "как есть", "повтор", "пусто"
# начало строки ⚠ о неузнанных строках: самопроверка и гейт отличают её от расхождения
UNREAD = "строки, которые пересборка не распознала"


def unread_rows(sec: Section, kit: Kit) -> List[str]:
    """Первые ячейки строк раздела, которые --write переносит как есть."""
    return [_cell_quote(r[0]) or "пустая первая ячейка"
            for r, (_k, fate) in zip(sec.rows, read_rows(sec, kit, sec.rows)) if fate == AS_IS]


# то же — о ячейках, для которых в шапке нет колонки
EXTRA = "ячеек больше, чем колонок"
ROW_NOTES = (UNREAD, EXTRA)


def extra_cells(sec: Section, kit: Kit) -> List[str]:
    """Содержимое ячеек сверх шапки у строк, которые пересборка пишет заново: «<ID>: «…»». Строка
    источников переносит «Основание» целиком, ручная строка реестра — как есть: там потери нет."""
    if sec.key == "sources":
        return []
    own = section_own(sec, kit)
    return [f"{k}: «{_cell_quote(' | '.join(r[len(sec.header):]))}»"
            for r, (k, fate) in zip(sec.rows, read_rows(sec, kit, sec.rows))
            if fate == "" and k in own and any(c.strip() for c in r[len(sec.header):])]


def row_notes(sec: Section, kit: Kit) -> List[str]:
    """Строки ⚠ раздела о строках, которые пересборка не узнала или перенесёт не целиком."""
    lines: List[str] = []
    _emit(lines, f"«{sec.title}»: {UNREAD}, --write переносит как есть", unread_rows(sec, kit), 12)
    _emit(lines, f"«{sec.title}»: {EXTRA} — лишнее --write не переносит («|» внутри ячейки "
                 "экранируется)", extra_cells(sec, kit), 8)
    return ["⚠ " + ln.strip() for ln in lines]


def known_rows(sec: Section, kit: Kit) -> List[List[str]]:
    """Строки раздела, которые пересборка узнала."""
    return [r for r, (k, fate) in zip(sec.rows, read_rows(sec, kit, sec.rows)) if k and fate != AS_IS]


def _file_cell(cell: str) -> str:
    m = re.search(r"\]\(([^)]+)\)", cell) or re.search(r"`([^`]+)`", cell)
    v = (m.group(1) if m else cell).strip()
    return re.sub(r"^\./", "", v.split("#", 1)[0]).rstrip("/")


# перечень без усечения (гейт переноса при сравнении с базой, 12.12.2026: новый элемент за
# усечением «…» иначе не виден); выставляет и снимает transfer_gate._full_lists
_EMIT_FULL = False


def _emit(lines: List[str], title: str, items: List[str], limit: int = 12) -> None:
    if _EMIT_FULL:
        limit = len(items)
    if items:
        lines.append(f"   {title} ×{len(items)}: " + "; ".join(items[:limit])
                     + (" …" if len(items) > limit else ""))


# виды расхождения реестра (заголовки строк check_registry; гейт переноса: «только
# упоминается» и «строка служебного файла миграции» — ⚠, остальные — ✗; решения владельца
# 2026-11-19)
REG_MISSING = "нет строки для ID из документов"
REG_REUSED = "снятый ID снова в документах (ID переиспользован)"
REG_STALE = "строка без документа (документ удалён или сменил ID — оформить снятие)"
REG_MENTION = ("ID только упоминается в тексте — нет ни в шапке, ни в заголовке, ни в "
               "первой ячейке таблицы")
REG_WRONG_FILE = "файл расходится"
REG_SERVICE = "строка служебного файла миграции — --write снимет"


def registry_findings(sec: Section, kit: Kit) -> List[Tuple[str, List[str]]]:
    """Расхождения «Реестра ID» с документами: [(вид, перечень)] — непустые, в порядке отчёта."""
    fcol = sec.col(r"файл", len(sec.header) - 1 if sec.header else 2)
    have: Dict[str, List[str]] = {}
    for r, (i, fate) in zip(sec.rows, read_rows(sec, kit, sec.rows)):
        if fate == "":
            have[i] = r
    derived = kit.derived_registry()
    missing = sorted(i for i in derived if i not in have)
    reused, stale, mention, wrong_file, service = [], [], [], [], []
    for i, r in have.items():
        fcell = _file_cell(r[fcol] if len(r) == len(sec.header) else r[-1]) if r else ""
        if fcell in ("—", "-", ""):
            if re.search(r"\bснят", " ".join(r), re.I) and i in derived:
                reused.append(i)
            continue
        if i not in derived and is_migration_service_file(fcell.rsplit("/", 1)[-1]):
            # журнал вопросов и др. — не документ комплекта: пересборка строку снимает
            service.append(i)
        elif i not in derived:
            gone = not (kit.docs / fcell).is_file()
            (mention if not gone and re.search(r"(?<![\w-])" + re.escape(i) + r"(?![\w.-])",
                                               kit.text) else stale).append(i)
        elif fcell != derived[i][0] and not derived[i][0].endswith("/" + fcell):
            wrong_file.append(f"{i}: {fcell} → {derived[i][0]}")
    return [(k, v) for k, v in ((REG_MISSING, missing), (REG_REUSED, reused), (REG_STALE, stale),
                                (REG_MENTION, mention), (REG_WRONG_FILE, wrong_file),
                                (REG_SERVICE, service)) if v]


def check_registry(sec: Section, kit: Kit) -> List[str]:
    lines: List[str] = []
    for kind, items in registry_findings(sec, kit):
        _emit(lines, kind, items, 6 if kind == REG_WRONG_FILE else 12)
    return lines


def check_coverage(sec: Section, kit: Kit, row_types: Set[str], cols: List[str],
                   ) -> Tuple[List[str], List[str]]:
    """(строки отчёта, блокеры записи). Блокер — ID ячейки, который пересборка
    потеряла бы: связи нет в документах, ID нет в комплекте, у префикса нет колонки."""
    lines: List[str] = []
    want_rows = kit.rows_of_type(row_types)
    colmap = [column_key(h) for h in sec.header]
    seen: Set[str] = set()
    missing_cells, only_matrix, misplaced, foreign_rows = [], [], [], []
    unknown, nocol, own_listed = [], [], []
    all_prefixes = set().union(*(COL_PREFIXES[c] for c in cols))
    for r, (rid, fate) in zip(sec.rows, read_rows(sec, kit, sec.rows)):
        if not rid or fate == AS_IS:
            continue
        seen.add(rid)
        if rid not in want_rows:
            foreign_rows.append(rid)
            continue
        rel_all = kit.related(rid)
        own = kit.own_contracts.get(rid, set()) if "function" in row_types else set()
        for n, cell in enumerate(r[1:], 1):
            ck = colmap[n] if n < len(colmap) else "other"
            if ck not in cols:
                continue
            raw_ids = cell_ids(cell) - {rid}
            # неизвестный ID ловится до сведения суб-ID экрана к базовому:
            # снятый SCR-CL-01.0 иначе растворился бы в SCR-CL-01
            for i in sorted(raw_ids):
                if not kit.known(i):
                    unknown.append(f"{rid} «{COL_TITLE[ck]}»: {i}")
            m_ids = {scr_base(i) for i in raw_ids if kit.known(i)}
            if ck == "callproc":
                d_ids = {i for i in kit.related(rid, with_incoming=False)
                         if id_prefix(i) in COL_PREFIXES[ck]}
            else:
                d_ids = {i for i in rel_all if id_prefix(i) in COL_PREFIXES[ck]}
            if ck == "ext":
                d_ids -= own
            for i in sorted(d_ids - m_ids):
                missing_cells.append(f"{rid} «{COL_TITLE[ck]}»: нет {i}")
            for i in sorted(m_ids - d_ids):
                tag = f"{rid} «{COL_TITLE[ck]}»: {i}"
                if i in own:
                    own_listed.append(tag)
                elif not kit.known(i):
                    unknown.append(tag)
                elif id_prefix(i) not in all_prefixes:
                    nocol.append(tag)
                elif i in rel_all:
                    misplaced.append(tag)
                else:
                    only_matrix.append(tag)
    _emit(lines, "нет строки", sorted(want_rows - seen))
    _emit(lines, "строка не для документа этого типа", foreign_rows, 8)
    _emit(lines, "нет связи из документов", missing_cells, 8)
    _emit(lines, "связь есть, но ID не по префиксу колонки (--write перенесёт)", misplaced, 6)
    _emit(lines, "свой контракт функции метода в «Вызовах» — функция его реализует, а не "
                 "вызывает (--write снимет)", own_listed, 6)
    _emit(lines, "связь только в матрице — в документах ссылки нет "
                 "(--write не работает, пока перечень не пуст)", only_matrix, 8)
    _emit(lines, "ID не найден в комплекте (--write не работает, пока перечень не пуст)",
          unknown, 8)
    _emit(lines, "у префикса ID нет колонки в шаблоне (--write не работает, пока перечень "
                 "не пуст)", nocol, 8)
    _emit(lines, TEXT_CELLS_HINT + " (--write не работает, пока перечень не пуст)",
          coverage_text_cells(sec, cols, kit), 8)
    return lines, only_matrix + unknown + nocol


TEXT_CELLS_HINT = ("текст без ID в выводимой ячейке — перенесите в ручной раздел "
                   "(«Долги по ссылкам», приложение) или снимите")


def coverage_text_cells(sec: Section, cols: List[str], kit: Kit) -> List[str]:
    """Ячейки выводимых колонок покрытия со свободным текстом: «<строка> /
    <колонка>: «<текст>»». «Название» и прочие колонки не проверяются."""
    colmap = [column_key(h) for h in sec.header]
    out = []
    for r, (rid, fate) in zip(sec.rows, read_rows(sec, kit, sec.rows)):
        if not rid or fate == AS_IS:
            continue
        for n, cell in enumerate(r[1:], 1):
            ck = colmap[n] if n < len(colmap) else "other"
            if ck in cols and cell_text_residue(cell):
                out.append(f"{rid} / {sec.header[n]}: «{_cell_quote(cell)}»")
    return out


def sources_text_cells(sec: Section, kit: Kit) -> List[str]:
    """Ячейки «Целевые артефакты» источников со свободным текстом; «Основание» —
    ручная колонка, не проверяется."""
    if not any(re.search(r"целев|артефакт", h, re.I) for h in sec.header):
        return []
    tcol = sec.col(r"целев|артефакт", 1)
    out = []
    for r in known_rows(sec, kit):
        m = re.search(r"\b(\d{6,})\b", r[0]) if r else None
        if m and tcol < len(r) and cell_text_residue(r[tcol]):
            out.append(f"{m.group(1)} / {sec.header[tcol]}: «{_cell_quote(r[tcol])}»")
    return out


def sources_only_matrix(sec: Section, kit: Kit) -> List[str]:
    """ID в ячейке страницы, не выводимые из шапок: известные комплекту (связь
    только в матрице) и не найденные в нём (снятые, опечатки) — блокеры записи."""
    tcol = sec.col(r"целев|артефакт", 1)
    out = []
    for r in known_rows(sec, kit):
        m = re.search(r"\b(\d{6,})\b", r[0]) if r else None
        if m and tcol < len(r):
            extra = {i for i in cell_ids(r[tcol]) - kit.pages.get(m.group(1), set())
                     if not kit.refines_page(i, m.group(1))}
            out += [f"{m.group(1)}: {i}" for i in sorted(extra, key=id_sort_key)]
    return out


def check_sources(sec: Section, kit: Kit) -> List[str]:
    if not any(re.search(r"целев|артефакт", h, re.I) for h in sec.header):
        return ["   колонки не по шаблону — сверка содержимого пропущена"]
    tcol = sec.col(r"целев|артефакт", 1)
    have: Dict[str, Set[str]] = {}
    for r in known_rows(sec, kit):
        m = re.search(r"\b(\d{6,})\b", r[0]) if r else None
        if m and tcol < len(r):
            have.setdefault(m.group(1), set()).update(cell_ids(r[tcol]))
    missing = sorted(p for p in kit.pages if p not in have)
    diff = []
    for p, ids in sorted(kit.pages.items()):
        if p in have:
            lost = ids - have[p]
            if lost:
                diff.append(f"{p}: " + ", ".join(f"нет {x}" for x in sorted(lost)[:3]))
    lines: List[str] = []
    _emit(lines, "нет строки страницы", missing, 10)
    _emit(lines, "целевые артефакты расходятся", diff, 6)
    _emit(lines, "ID в ячейке не выводится из confluence_page_ids — связь только в матрице "
                 "или ID нет в комплекте (--write не работает, пока перечень не пуст)",
          sources_only_matrix(sec, kit), 8)
    _emit(lines, TEXT_CELLS_HINT + " (--write не работает, пока перечень не пуст)",
          sources_text_cells(sec, kit), 8)
    return lines


def check(docs: Path, matrix: Optional[Path] = None,
          role: Optional[KitRole] = None) -> Tuple[List[str], bool]:
    """(отчёт, есть ⚠). role — чей комплект: гейт передаёт явно, он сверяет временную копию; None —
    по месту каталога."""
    matrix = matrix or docs / MATRIX
    if not matrix.is_file():
        return [f"i матрицы нет: {matrix.name}"], False
    text = matrix.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    sections = parse_matrix(text)
    kit = Kit(docs, matrix)
    report: List[str] = []
    st = structure_issues(sections)
    if blocking_structure(sections):
        report.append(f"⚠ структура матрицы не по шаблону ×{len(st)} (--write не работает):")
        report.extend(f"   {x}" for x in st)
    elif st:
        # только порядок шести разделов (решение владельца 2026-11-19): сверка и --write
        # работают, порядок разделов --write сохраняет как есть
        report.append(f"⚠ {st[0]} — --write работает и порядок сохраняет; перестановка "
                      "разделов — вручную")
    by_key: Dict[str, Section] = {}
    for s in sections:
        by_key.setdefault(s.key, s)
    if "sources" not in by_key:
        need, why = sources_needed(kit, role or kit_role(docs))
        after = " после исправления структуры" if blocking_structure(sections) else ""
        report.append(f"⚠ нет раздела «{SECTION_TITLE['sources']}» — --write добавит{after} (страниц "
                      f"в карточках {len(kit.pages)})" if need else
                      f"i раздела «{SECTION_TITLE['sources']}» нет, он не нужен: {why}")
    for s in sections:
        miss = missing_template_columns(s)
        if miss:
            report.append(f"⚠ «{s.title}»: нет колонки " + ", ".join(f"«{c}»" for c in miss)
                          + " — --write добавит (новая колонка шаблона)")
    checks = [
        ("registry", lambda s: check_registry(s, kit)),
        ("fun", lambda s: check_coverage(s, kit, {"function"}, FUN_COLS)[0]),
        ("proc", lambda s: check_coverage(s, kit, {"process"}, PROC_COLS)[0]),
        ("sources", lambda s: check_sources(s, kit)),
    ]
    for key, fn in checks:
        s = by_key.get(key)
        if s is None:
            continue
        lines = fn(s)
        if lines:
            mark = "⚠" if any("×" in ln for ln in lines) else "i"
            report.append(f"{mark} «{s.title}» расходится с документами:" if mark == "⚠"
                          else f"i «{s.title}»:")
            report.extend(lines)
        if not blocking_structure(sections):      # иначе --write отказывает — терять нечего
            report.extend(row_notes(s, kit))
    warn = any(ln.startswith("⚠") for ln in report)
    if not warn:
        report.append("✓ выводимые разделы матрицы совпадают с документами")
    return report, warn


# ---------------------------------------------------------------- запись

def id_sort_key(i: str):
    return [(0, int(t)) if t.isdigit() else (1, t) for t in re.split(r"(\d+)", i) if t]


def _esc(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("|", "\\|")).strip() or "—"


def _row(cells: List[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _table(cols: List[str], rows: List[str]) -> List[str]:
    return [_row(cols), _row(["---"] * len(cols))] + rows


def _keep_old_lines(old: List[str], new: List[str]) -> List[str]:
    """Компактная запись: строка новой таблицы, ячейки которой совпали со строкой файла, берётся
    из файла как есть (байт в байт); шапка и разделитель — из файла, если шапка та же."""
    pool: Dict[Tuple[str, ...], List[str]] = {}
    for ln in old[2:]:
        pool.setdefault(tuple(_split_row(ln)), []).append(ln)
    out = list(old[:2]) if old[:1] and _split_row(old[0]) == _split_row(new[0]) else new[:2]
    for ln in new[2:]:
        got = pool.get(tuple(_split_row(ln)))
        out.append(got.pop(0) if got else ln)
    return out


def _table_cells(block: List[str]) -> List[Tuple[str, ...]]:
    """Ячейки строк таблицы без разделителя (сравнение «таблица не изменилась» по ячейкам: пробелы
    выравнивания и ширина разделителя фактом не являются)."""
    out = [tuple(_split_row(ln)) for ln in block]
    if len(out) > 1 and all(re.fullmatch(r":?-+:?", c) for c in out[1] if c):
        del out[1]
    return out


def _same_name(a: str, b: str) -> bool:
    """Названия совпадают без учёта тега источника «[XX_YY]», пробелов и ё/е."""
    def n(x: str) -> str:
        x = re.sub(r"^(?:\[[^\]]*\]\s*)+", "", x.replace("\\|", "|").strip())
        return re.sub(r"\s+", " ", x).lower().replace("ё", "е").strip(" .")
    return n(a) == n(b)


def _norm_title(x: str) -> str:
    return re.sub(r"\s+", " ", x.replace("\\|", "|")).strip().lower().replace("ё", "е")


class OldRows:
    """Строки нынешней таблицы раздела глазами пересборки (read_rows): cells — узнанные строки по
    ключу, raw — они же текстом."""

    def __init__(self, sec: Section, lines: List[str], kit: Kit):
        t0, t1 = sec.tables[0]
        self.text: List[str] = []
        rows: List[List[str]] = []
        for ln in lines[t0 + 1:t1]:
            r = _split_row(ln)
            # шапка, повторённая внутри таблицы, разделитель и пустая строка — не данные
            if r != sec.header and not all(re.fullmatch(r":?-{2,}:?", c) for c in r if c):
                rows.append(r)
                self.text.append(ln.rstrip())
        self.read = read_rows(sec, kit, rows)
        self.cells = {k: r for r, (k, fate) in zip(rows, self.read) if fate == ""}
        self.raw = {k: t for t, (k, fate) in zip(self.text, self.read) if fate == ""}

    def merge(self, new: List[Tuple[str, str]]) -> Tuple[List[str], List[str]]:
        """(строки новой таблицы, снятые строки поимённо). new — [(ключ, строка)] по порядку;
        неузнанная строка встаёт после той, за которой стояла."""
        order: List[object] = [k for k, _t in new]
        text: Dict[object, str] = dict(new)
        gone: List[str] = []
        prev: object = None
        for n, (k, fate) in enumerate(self.read):
            if fate == AS_IS:
                order.insert(order.index(prev) + 1 if prev is not None else 0, n)
                text[n] = self.text[n]
                prev = n
            elif fate == EMPTY:
                continue
            elif fate == REPEAT or k not in text:
                gone.append(k + (" (повтор)" if fate == REPEAT else ""))
            else:
                prev = k
        return [text[k] for k in order], gone


def _contour_name(name: str, i: str, kit: "Kit") -> bool:
    """Название группы контролей в реестре — контур, а не название: равно непустой ячейке «Контур»
    её строки или значению шаблона FE/BE (контур сменили после записи реестра). Человек такого
    названия не пишет; оставленное, оно не ушло бы и после исправления контура."""
    if i not in kit.contour:
        return False
    n = name.strip()
    return bool(n) and (n == kit.contour[i] or n in GROUP_CONTOURS)


def build_registry(sec: Section, lines: List[str], kit: Kit) -> Tuple[List[str], List[str]]:
    """(таблица, снятые строки)."""
    derived = kit.derived_registry()
    ext = registry_ext(sec)
    ncols = len(SECTION_COLS["registry"]) + (1 if ext else 0)
    was = OldRows(sec, lines, kit)
    old = was.cells
    manual: Dict[str, str] = {}
    old_name: Dict[str, str] = {}
    for i, r in old.items():
        if len(r) > 1:
            old_name[i] = r[1]
        if i not in derived and _file_cell(r[min(2, len(r) - 1)] if ext else r[-1]) in ("—", "-", ""):
            manual[i] = was.raw[i]
    # Неизменённое не перезаписывается: ячейка остаётся, если факт тот же —
    # название совпадает без учёта тега, файл тот же (якорь допустим).
    # Название ID из строки таблицы выводится ненадёжно (вторая ячейка бывает
    # контуром «BE» или текстом со ссылками) — сохраняется название из реестра.
    cells: Dict[str, List[str]] = {}
    kept_by_tag: Set[str] = set()
    for i, (rel, name) in derived.items():
        o = old.get(i)
        # ссылка в выводимом названии — текстом: относительная ссылка и якорь
        # из чужого файла в матрице битые (ячейка «[ТР-05](#тр-05)» строки
        # таблицы бизнес-правил); существующее название не трогается
        nm = _esc(_MD_LINK_TEXT_RE.sub(r"\1", name))
        fl = f"`{rel}`"
        if o and len(o) == ncols:
            # существующее название остаётся, если это title или H1 документа;
            # у внутреннего ID (заголовок, строка таблицы) — всегда, кроме названия группы контролей,
            # которое записала прежняя версия прибора из второй ячейки (_contour_name)
            if not _contour_name(o[1], i, kit) and (i in kit.defs or _same_name(o[1], name)
                                     or _same_name(o[1], kit.h1.get(i, ""))):
                if o[1] != nm and i not in kit.defs:
                    kept_by_tag.add(i)
                nm = o[1]
            if _file_cell(o[2]) == rel:
                fl = o[2]
        elif i in kit.table_defs and i in old_name and not _contour_name(old_name[i], i, kit):
            nm = old_name[i]
        cells[i] = [i, nm, fl] + ([o[3] if o and len(o) == ncols else "—"] if ext else [])
    # допуск без тега — пока название уникально: «[КК_ВК] Текст Согласия №1» и
    # «[КК_БК] Текст Согласия №1» различает только тег — тогда ставится title
    seen: Dict[str, int] = {}
    for i, c in cells.items():
        seen[_norm_title(c[1])] = seen.get(_norm_title(c[1]), 0) + 1
    for i in kept_by_tag:
        if seen[_norm_title(cells[i][1])] > 1:
            cells[i][1] = _esc(derived[i][1])
    rows = {i: _row(c) for i, c in cells.items()}
    rows.update(manual)
    body, gone = was.merge([(i, rows[i]) for i in sorted(rows, key=id_sort_key)])
    return _table(sec.header if ext else SECTION_COLS["registry"], body), gone


def build_coverage(sec: Section, lines: List[str], kit: Kit,
                   key: str) -> Tuple[List[str], List[str]]:
    """(таблица, снятые строки)."""
    types, cols = ({"function"}, FUN_COLS) if key == "fun" else ({"process"}, PROC_COLS)
    was = OldRows(sec, lines, kit)
    old = was.cells
    names = SECTION_COLS[key]
    out = []
    for rid in sorted(kit.rows_of_type(types), key=id_sort_key):
        rel_all = kit.related(rid)
        own = kit.own_contracts.get(rid, set()) if key == "fun" else set()
        # старая строка — по имени колонки: недостающая колонка шаблона вставляется
        o = (dict(zip(sec.header, old[rid]))
             if rid in old and len(old[rid]) == len(sec.header) else None)
        title = kit.fm[rid][1]
        cells = [rid, o[names[1]] if o and _same_name(o[names[1]], title) else _esc(title)]
        for n, ck in enumerate(cols, 2):
            src = kit.related(rid, with_incoming=False) if ck == "callproc" else rel_all
            ids = {i for i in src if id_prefix(i) in COL_PREFIXES[ck]}
            if ck == "ext":
                ids -= own
            oc = o.get(names[n]) if o else None
            if oc is not None and {scr_base(i) for i in cell_ids(oc)} == ids:
                cells.append(oc)
            else:
                cells.append(", ".join(sorted(ids, key=id_sort_key)) or "—")
        out.append((rid, _row(cells)))
    body, gone = was.merge(out)
    return _table(SECTION_COLS[key], body), gone


def build_sources(sec: Optional[Section], lines: List[str],
                  kit: Kit) -> Tuple[List[str], List[str]]:
    """(таблица раздела по шапкам карточек, снятые строки); sec — нынешний раздел, None — раздела
    нет."""
    was = OldRows(sec, lines, kit) if sec is not None else None
    old = was.cells if was is not None else {}
    rows: Dict[str, str] = {}
    for pid, ids in kit.pages.items():
        # «|» без экранирования в «Основании» делит его на ячейки — переносятся все
        reason = " \\| ".join(old[pid][2:]) if pid in old and len(old[pid]) > 2 else "—"
        if pid in old and len(old[pid]) > 1:
            ids = ids | {i for i in cell_ids(old[pid][1]) if kit.refines_page(i, pid)}
        same = pid in old and len(old[pid]) > 1 and cell_ids(old[pid][1]) == ids
        rows[pid] = _row([pid, old[pid][1] if same else ", ".join(sorted(ids, key=id_sort_key)),
                          reason or "—"])
    for pid, cells in old.items():
        # страница без артефакта с основанием — ручная строка, переносится как есть
        if pid not in rows and len(cells) > 2 and cells[2] not in ("—", "-", ""):
            rows[pid] = _row(cells)
    new = [(k, rows[k]) for k in sorted(rows, key=int)]
    body, gone = was.merge(new) if was is not None else ([t for _k, t in new], [])
    return _table(SECTION_COLS["sources"], body), gone


def _atomic_write(matrix: Path, data: bytes) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".matrix-", suffix=".tmp", dir=str(matrix.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, matrix)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def write(docs: Path, matrix: Optional[Path] = None,
          role: Optional[KitRole] = None) -> Tuple[List[str], int]:
    """(отчёт, код): 0 — записано или без изменений, 2 — отказ (файл не тронут)."""
    matrix = matrix or docs / MATRIX
    if not matrix.is_file():
        return [f"✗ матрицы нет: {matrix}"], 2
    raw = matrix.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    src = (raw[3:] if bom else raw).decode("utf-8")
    crlf = "\r\n" in src
    text = src.replace("\r\n", "\n")
    sections = parse_matrix(text)
    kit = Kit(docs, matrix)
    refuse: List[str] = []
    # отклонение только порядка разделов — не отказ: таблицы пересобираются на своих местах,
    # порядок разделов сохраняется (решение владельца 2026-11-19)
    st = blocking_structure(sections)
    if st:
        refuse.append(f"структура не по шаблону ×{len(st)}: " + "; ".join(st[:4])
                      + (" …" if len(st) > 4 else ""))
    by_key = {s.key: s for s in sections}
    if not st:
        for key, types, cols in (("fun", {"function"}, FUN_COLS),
                                 ("proc", {"process"}, PROC_COLS)):
            _l, only = check_coverage(by_key[key], kit, types, cols)
            if only:
                refuse.append(f"«{by_key[key].title}»: ID ячеек, которые пересборка потеряет, "
                              f"×{len(only)}: "
                              + "; ".join(only[:6]) + (" …" if len(only) > 6 else ""))
        for key, cols in (("fun", FUN_COLS), ("proc", PROC_COLS), ("sources", None)):
            if key not in by_key:
                continue
            sec = by_key[key]
            texts = coverage_text_cells(sec, cols, kit) if cols else sources_text_cells(sec, kit)
            if texts:
                refuse.append(f"«{sec.title}»: текст без ID в выводимой ячейке ×{len(texts)}: "
                              + "; ".join(texts[:6]) + (" …" if len(texts) > 6 else "")
                              + " — перенесите в ручной раздел («Долги по ссылкам», "
                                "приложение) или снимите")
        only_src = sources_only_matrix(by_key["sources"], kit) if "sources" in by_key else []
        if only_src:
            refuse.append(f"«{by_key['sources'].title}»: ID ячеек, которые пересборка потеряет, "
                          f"×{len(only_src)}: "
                          + "; ".join(only_src[:6]) + (" …" if len(only_src) > 6 else ""))
        reg: List[str] = []
        for kind, items in registry_findings(by_key["registry"], kit):
            if kind in (REG_STALE, REG_MENTION, REG_REUSED):
                _emit(reg, kind, items)
        refuse += ["«Реестр ID»: " + ln.strip() for ln in reg]
    if refuse:
        return (["✗ --write отказывает, файл не тронут:"] + [f"   {x}" for x in refuse]
                + ["   сначала «--check», правка документов или ручных строк, затем повтор"]), 2
    lines = text.split("\n")
    built = {
        "registry": build_registry(by_key["registry"], lines, kit),
        "fun": build_coverage(by_key["fun"], lines, kit, "fun"),
        "proc": build_coverage(by_key["proc"], lines, kit, "proc"),
    }
    if "sources" in by_key:
        built["sources"] = build_sources(by_key["sources"], lines, kit)
    new_tables = {k: t for k, (t, _gone) in built.items()}
    notes = [x for k in built for x in row_notes(by_key[k], kit)]
    added_section = "sources" not in by_key and sources_needed(kit, role or kit_role(docs))[0]
    # запись следует форме таблицы (12.12.2026): «не изменён» — по ячейкам, таблица с теми же
    # ячейками не трогается, выровненная она или компактная; изменённая выровненная таблица
    # (позиции «|» во всех строках совпадают — проверка скрипта платформы align_tables.py)
    # пишется выровненной целиком, компактная — компактной, строки с теми же ячейками — байт в
    # байт; пустая таблица (раздел создаётся) — выровненной, это целевая форма. Выравнивание
    # компактной матрицы — отдельным коммитом (утилита разового выравнивания), с правкой
    # содержания не смешивается
    summary: List[str] = []
    for key in sorted(new_tables, key=lambda k: -by_key[k].tables[0][0]):
        t0, t1 = by_key[key].tables[0]
        old_block = lines[t0:t1]
        old_rows = _table_cells(old_block)[1:]
        new_rows = _table_cells(new_tables[key])[1:]
        if _table_cells(old_block) == _table_cells(new_tables[key]):
            continue
        _emit(summary, "   снятые строки", built[key][1])
        added = len(set(new_rows) - set(old_rows))
        removed = len(set(old_rows) - set(new_rows))
        summary.append(f"   «{by_key[key].title}»: строк новых или изменённых {added}, "
                       f"ушедших или изменённых {removed}")
        if not old_rows or is_aligned_block(old_block):
            lines[t0:t1] = aligned_block(new_tables[key])
        else:
            lines[t0:t1] = _keep_old_lines(old_block, new_tables[key])
    if added_section:
        # место шаблона — сразу после «Покрытие: API ↔ SRS»; разбор заново: таблицы выше пересобраны
        api = next(s for s in parse_matrix("\n".join(lines)) if s.key == "api")
        at = api.end
        while not lines[at - 1].strip():
            at -= 1
        table = build_sources(None, lines, kit)[0]
        lines[at:at] = (["", f"## {SECTION_TITLE['sources']}", ""] + aligned_block(table)
                        + ([""] if at < len(lines) and lines[at].strip() else []))
        summary.append(f"   раздел «{SECTION_TITLE['sources']}» добавлен, строк {len(table) - 2}; "
                       "чего нет в шапках карточек («Основания», группы контролей в ячейках, строки "
                       "страниц без артефакта), если раздел был, — в истории git")
    out = "\n".join(lines)
    if out == text:
        return ["✓ выводимые разделы совпадают с документами — файл не перезаписан"] + notes, 0
    data = (b"\xef\xbb\xbf" if bom else b"") + (out.replace("\n", "\r\n") if crlf else out
                                                  ).encode("utf-8")
    _atomic_write(matrix, data)
    return ["✓ выводимые разделы пересобраны (ручные разделы и строки не тронуты):"] \
        + summary[::-1] + notes, 0


# ---------------------------------------------------------------- снятие раздела (--drop-sources)

def section_links(docs: Path, matrix: Path, sec: Section, text: str) -> List[str]:
    """Ссылки комплекта на якоря раздела матрицы — «файл:строка»: после снятия они битые."""
    body = text.split("\n")[sec.start:sec.end]
    slugs = {scx.gitlab_slug(ln.lstrip("#").strip()) for ln, code in zip(body, code_line_flags(body))
             if ln.startswith("#") and not code}
    slugs |= {scx.collapsed_anchor(a) for a in slugs}     # ссылка в прежней форме якоря — тоже сюда
    target = matrix.resolve()
    out: List[str] = []
    for p in sorted(scx._kit_md(docs)):
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for n, (ln, in_code) in enumerate(zip(lines, code_line_flags(lines)), 1):
            if in_code or "#" not in ln:
                continue
            for m in scx._MD_LINK_RE.finditer(ln):
                path, _, anchor = unquote(m.group(2).strip().strip("<>")).partition("#")
                if anchor not in slugs or "://" in path:
                    continue
                try:
                    hit = (p.parent / path).resolve() if path else p.resolve()
                except OSError:
                    continue
                # ссылка самого раздела уйдёт вместе с ним
                if hit == target and not (p.resolve() == target and sec.start < n <= sec.end):
                    out.append(f"{p.relative_to(docs).as_posix()}:{n}")
    return out


def based_rows(sec: Section) -> List[List[str]]:
    """Строки раздела с заполненным «Основанием» — ручные данные, из карточек их не вывести."""
    col = sec.col(r"основани", len(sec.header) - 1)
    return [r for r in sec.rows if len(r) > col > 0 and r[col].strip() not in ("", "—", "-")]


def cut_sources(raw: bytes) -> Tuple[bytes, List[str]]:
    """(матрица без раздела «Источники миграции», строки отчёта о снятом); раздела нет — байты
    те же и пустой отчёт. Прочие байты файла не меняются."""
    text = raw.decode("utf-8")
    lines = text.split("\n")
    plain = text.lstrip("\ufeff").replace("\r\n", "\n")
    sec = next((s for s in parse_matrix(plain) if s.key == "sources"), None)
    if sec is None:
        return raw, []
    based = based_rows(sec)
    in_table = {j for a, b in sec.tables for j in range(a, b)}
    free = [ln.strip() for j, ln in enumerate(plain.split("\n")[sec.start + 1:sec.end], sec.start + 1)
            if j not in in_table and ln.strip()]
    start, end = sec.start, sec.end
    if end == len(lines):
        # раздел последний: пустые строки перед ним — его отбивка, файл кончается одним переводом
        while start > 0 and not lines[start - 1].strip():
            start -= 1
        lines[start:end] = [""] if lines[-1] == "" else []
    else:
        del lines[start:end]
    report = [f"раздел «{sec.title}» снят, строк {len(sec.rows)}, из них с заполненным "
              f"«Основанием» {len(based)}"]
    report += ["   " + " | ".join(r) for r in based]
    if free:
        report += ["   текст раздела вне таблицы:"] + [f"      {t}" for t in free]
    return "\n".join(lines).encode("utf-8"), report


def drop_sources(docs: Path, matrix: Optional[Path] = None,
                 role: Optional[KitRole] = None) -> Tuple[List[str], int]:
    """--drop-sources: (отчёт, код): 0 — снято или снимать нечего, 2 — отказ (файл не тронут)."""
    matrix = matrix or docs / MATRIX
    if not matrix.is_file():
        return [f"✗ матрицы нет: {matrix}"], 2
    raw = matrix.read_bytes()
    text = raw.decode("utf-8").lstrip("\ufeff").replace("\r\n", "\n")
    found = [s for s in parse_matrix(text) if s.key == "sources"]
    title = SECTION_TITLE["sources"]
    if not found:
        return [f"✓ раздела «{title}» нет — снимать нечего"], 0
    role = role or kit_role(docs)
    refuse: List[str] = []
    kit = Kit(docs, matrix)
    if sources_needed(kit, role)[0]:
        refuse.append(f"рабочий репозиторий ({role.why}), страниц в карточках {len(kit.pages)} — раздел "
                      "обязателен; в целевой репозиторий матрица уходит без него сама "
                      "(transfer_gate.py --out)")
    if len(found) > 1:
        refuse.append(f"раздел «{title}» встречается {len(found)} раза — лишний снимается вручную")
    links = [x for s in found for x in section_links(docs, matrix, s, text)]
    if links:
        refuse.append(f"ссылки на раздел ×{len(links)}: {'; '.join(links)} — сначала исправьте их")
    if refuse:
        return ["✗ --drop-sources отказывает, файл не тронут:"] + [f"   {x}" for x in refuse], 2
    data, report = cut_sources(raw)
    _atomic_write(matrix, data)
    return ["✓ " + report[0] + ":" * bool(report[1:])] + report[1:], 0


# ---------------------------------------------------------------- срез матрицы (--rows, --sections)

_SEP_ROW_RE = re.compile(r"^\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")
_SUBHEAD_RE = re.compile(r"^#{3,6}\s")


def _id_in_text_re(i: str) -> "re.Pattern[str]":
    """ID целиком: слева не буква, не цифра, не «-», «_», «.»; справа не буква, не цифра, не
    «-», «_» и не «.<цифра>» (суб-ID «FUN-CL-01.1» — другой ID)."""
    return re.compile(r"(?<![\w.-])" + re.escape(i) + r"(?![\w-]|\.\d)")


def _matrix_tables(lines: List[str]):
    """(раздел, подраздел или "", строки таблицы как в файле) — таблицы вне блоков кода."""
    for sec in parse_matrix("\n".join(lines)):
        for a, b in sec.tables:
            sub = ""
            for j in range(a - 1, sec.start, -1):
                if _SUBHEAD_RE.match(lines[j]):
                    sub = lines[j].rstrip()
                    break
            yield sec, sub, lines[a:b]


def _table_parts(rows: List[str]) -> Tuple[List[str], List[str]]:
    """(шапка с разделителем, строки данных) таблицы как в файле."""
    head = rows[:1]
    rest = rows[1:]
    while rest and _SEP_ROW_RE.match(rest[0].strip()):
        head.append(rest[0])
        rest = rest[1:]
    return head, rest


def _read_matrix_lines(matrix: Path) -> List[str]:
    text = matrix.read_bytes().decode("utf-8", errors="replace").lstrip("\ufeff")
    return [ln.rstrip("\r") for ln in text.split("\n")]


def matrix_rows(docs: Path, ids: List[str], matrix: Optional[Path] = None) -> List[str]:
    """--rows: строки матрицы с названными ID — по разделам, с шапкой таблицы."""
    matrix = matrix or docs / MATRIX
    if not matrix.is_file():
        return [f"i матрицы нет: {matrix.name}"]
    lines = _read_matrix_lines(matrix)
    pats = [(i, _id_in_text_re(i)) for i in ids]
    found: Set[str] = set()
    out: List[str] = []
    last_sec = None
    for sec, sub, rows in _matrix_tables(lines):
        head, data = _table_parts(rows)
        hit = []
        for ln in data:
            got = [i for i, rx in pats if rx.search(ln)]
            if got:
                hit.append(ln)
                found.update(got)
        if not hit:
            continue
        if sec is not last_sec:
            out += ([""] if out else []) + [f"## {sec.title}", ""]
            last_sec = sec
        elif out and out[-1] != "":
            out.append("")
        if sub:
            out += [sub, ""]
        out += head + hit
    out += [f"нет строк: {i}" for i in ids if i not in found]
    return out


def matrix_sections(docs: Path, matrix: Optional[Path] = None) -> List[str]:
    """--sections: разделы матрицы по порядку с числом строк таблиц (без шапок)."""
    matrix = matrix or docs / MATRIX
    if not matrix.is_file():
        return [f"i матрицы нет: {matrix.name}"]
    lines = _read_matrix_lines(matrix)
    counts: Dict[int, int] = {}
    secs = parse_matrix("\n".join(lines))
    for sec, _sub, rows in _matrix_tables(lines):
        counts[sec.start] = counts.get(sec.start, 0) + len(_table_parts(rows)[1])
    return [f"{sec.title}: строк {counts.get(sec.start, 0)}" for sec in secs]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Выводимые разделы матрицы трассировки: "
                                 "сверка с телами документов (--check) и пересборка "
                                 "(--write).")
    ap.add_argument("--docs", type=Path, required=True, help="корень комплекта")
    ap.add_argument("--matrix", type=Path, default=None,
                    help="файл матрицы (по умолчанию <docs>/traceability-matrix.md)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="сверка (режим по умолчанию)")
    mode.add_argument("--write", action="store_true",
                      help="пересобрать выводимые разделы (ручные не трогаются)")
    mode.add_argument("--drop-sources", action="store_true",
                      help="убрать раздел «Источники миграции»: репозиторий документации или "
                           "комплект без номеров страниц; прочие байты файла не меняются")
    mode.add_argument("--rows", metavar="ID[,ID…]", default=None,
                      help="напечатать только строки с этими ID (ID целиком) по разделам, "
                           "с шапкой таблицы; файл не меняется")
    mode.add_argument("--sections", action="store_true",
                      help="напечатать разделы матрицы с числом строк; файл не меняется")
    args = ap.parse_args(argv)
    if args.rows is not None:
        ids = [x.strip() for x in args.rows.split(",") if x.strip()]
        if not ids:
            ap.error("--rows: нужен хотя бы один ID")
        print("\n".join(matrix_rows(args.docs, ids, args.matrix)))
        return 0
    if args.sections:
        print("\n".join(matrix_sections(args.docs, args.matrix)))
        return 0
    if args.write or args.drop_sources:
        report, code = (write if args.write else drop_sources)(args.docs, args.matrix)
        print("\n".join(report))
        return code
    report, warn = check(args.docs, args.matrix)
    print("\n".join(report))
    return 1 if warn else 0


if __name__ == "__main__":
    sys.exit(main())
