# app/scripts/CI/kitcheck/checks/card_clean.py
"""Проверки карточки: чистовик — ссылки, упоминания, OQ и page_id в теле, формула ТУЗ.

Перенесено из `normalize_tables.py` дословно (Д-50, 2026-10-30); `normalize_tables`
сохраняет прежние имена (переходный реэкспорт на один релиз)."""
import functools
import html as _html
from pathlib import Path
import re
from typing import Dict, List, Optional, Tuple
from .. import fs as _fs
from ..html import _fm_body, _fm_head
from .card_common import _norm_ws, blank_table_breaks


_OQ_PAGE_WORD_RE = re.compile(r"page[_ ]?id|confluence", re.I)
_OQ_PAGE_NUM_RE = re.compile(r"(?<![-\w.])\d{9,10}(?![-\w.])")


def check_oq_page_refs(md_path: Path) -> Tuple[List[str], bool]:
    """К-17 (2026-08-17): page_id в ТЕКСТАХ open-questions — носители
    page_id только frontmatter карточек и матрица; страница источника в
    OQ именуется title дословно + файлом выгрузки. ПРЕДУПРЕЖДЕНИЕ, не
    брак: легаси-фон старых записей (locks 23, file-storage 18 строк)
    вычищается при будущих касаниях, жёсткий брак заставил бы
    переписывать историю реестров разом (ужесточение — после вычистки
    фона, по механике серой зоны волны D)."""
    if not md_path.is_file():
        return [], True
    warns: List[str] = []
    for i, ln in enumerate(
            _fs.read_text(md_path, encoding="utf-8",
                              errors="replace").splitlines(), 1):
        if _OQ_PAGE_WORD_RE.search(ln) or _OQ_PAGE_NUM_RE.search(ln):
            warns.append(
                f"предупреждение: строка {i}: page_id/отсылка к Confluence "
                "в тексте реестра — страница источника именуется title + "
                f"файлом выгрузки: {ln.strip()[:60]!r}")
    return warns[:20], True


# --- К-17 на все файлы комплекта (2026-11-09) ---------------------------
# Норма: идентификатор страницы Confluence живёт только во frontmatter карточки
# (`confluence_page_ids`) и в матрице трассировки (раздел «Источники миграции»); в
# теле любого документа комплекта (карточка, README-реестр, README комплекта, видение
# сервиса) его нет — комплект переносим без выгрузки. Признак — по форме, без слов
# источника: число из 9–10 цифр без буквенно-цифрового окружения (`_K17_NUM_RE`)
# ✗ — только когда это число есть в множестве страниц комплекта (шапки документов,
# матрица, при `--sources` — шапки страниц выгрузки), иначе суммы, ИНН и номера из
# примеров давали бы ложный брак; прочие такие числа видны i-строкой с перечнем. Адрес
# страницы (`pageId=`, `viewpage.action`, адрес с «confluence» в имени хоста) — ✗ по форме. Вне сверки:
# шапка любого файла, блоки кода (инлайн-код — нет: идентификаторы в README стоят в
# обратных кавычках), матрица целиком (законный дом, в «Долгах по ссылках» — FROM-
# page_id), `open-questions.md` (своё правило К-17 выше), штатные каталоги репозитория
# отдачи `sources/` и `sandbox/` (выгрузка и рабочий каталог исполнителя) и каталог
# `--sources`.
# число страницы: как `_OQ_PAGE_NUM_RE`, но точка после числа — конец предложения, не дробь
# («… страница 2166860243.»); дробь и версия («2166860243.5») по-прежнему не число страницы
_K17_NUM_RE = re.compile(r"(?<![-\w.])\d{9,10}(?![-\w]|\.\w)")
_K17_URL_RE = re.compile(r"pageId=\d*|viewpage\.action|https?://[^\s/)\]>`|]*confluence[^\s)\]>`|]*", re.I)
_K17_WORK_DIRS = ("sources", "sandbox")
_K17_SKIP_ROOT = ("traceability-matrix.md", "open-questions.md")
_K17_HOME = "дом — `confluence_page_ids` карточки и матрица «Источники миграции»"


def _k17_files(docs: Path, sources: Optional[Path] = None) -> List[Path]:
    from ..md import _kit_md
    src = sources.resolve() if sources is not None else None
    out: List[Path] = []
    for p in _kit_md(docs):
        rel = p.relative_to(docs)
        if rel.parts[0] in _K17_WORK_DIRS or (len(rel.parts) == 1 and rel.name in _K17_SKIP_ROOT):
            continue
        if src is not None:
            try:
                p.resolve().relative_to(src)
                continue
            except ValueError:
                pass
        out.append(p)
    return out


def kit_page_ids(docs: Path, sources: Optional[Path] = None) -> Dict[str, str]:
    """Множество страниц комплекта: page_id → откуда он известен (первое вхождение):
    «frontmatter <ID документа>», «матрица», «выгрузка»."""
    from ..md import page_ids, read_frontmatter
    known: Dict[str, str] = {}
    for p in _k17_files(docs, sources):
        fm = read_frontmatter(p) or {}
        for pid in page_ids(fm):
            if _K17_NUM_RE.fullmatch(pid):
                known.setdefault(pid, f"frontmatter {fm.get('id') or p.relative_to(docs).as_posix()}")
    matrix = docs / "traceability-matrix.md"
    if matrix.is_file():
        for pid in _K17_NUM_RE.findall(_fs.read_text(matrix, encoding="utf-8", errors="replace")):
            known.setdefault(pid, "матрица")
    if sources is not None and sources.is_dir():
        for p in sorted(sources.rglob("*.md")):
            for pid in page_ids(read_frontmatter(p) or {}):
                if _K17_NUM_RE.fullmatch(pid):
                    known.setdefault(pid, "выгрузка")
    return known


def check_page_ids_in_kit(docs: Path, sources: Optional[Path] = None) -> Tuple[List[str], bool]:
    """К-17 по всем файлам комплекта вне шапки (см. комментарий выше): ✗ — page_id страницы
    комплекта или адрес страницы Confluence в теле; i — прочие числа вида page_id."""
    from ..md import code_line_flags, frontmatter_end
    known = kit_page_ids(docs, sources)
    found: List[str] = []
    other: List[str] = []
    files = set()
    for p in _k17_files(docs, sources):
        try:
            lines = _fs.read_text(p, encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        rel = p.relative_to(docs).as_posix()
        body_from = frontmatter_end(lines)
        code = [False] * body_from + code_line_flags(lines[body_from:])
        for i, ln in enumerate(lines, 1):
            if i <= body_from or code[i - 1]:
                continue
            nums = _K17_NUM_RE.findall(ln)
            kn = [n for n in nums if n in known]
            url = _K17_URL_RE.search(ln)
            if kn:
                shown, where = kn[0], f"страница комплекта: {known[kn[0]]}"
                extra = f" и ещё {len(set(kn)) - 1}" if len(set(kn)) > 1 else ""
            elif url:
                shown, extra = url.group(0)[:90], ""
                pid = next((n for n in _K17_NUM_RE.findall(url.group(0))), None)
                where = (f"страница комплекта: {known[pid]}" if pid in known
                         else "адрес страницы Confluence")
            else:
                other.extend(f"{rel}:{i} `{n}`" for n in nums)
                continue
            files.add(rel)
            found.append(f"{rel}: строка {i} — идентификатор страницы Confluence вне "
                         f"frontmatter: `{shown}`{extra} ({where})")
    out: List[str] = []
    if found:
        out.append(f"✗ К-17: идентификатор страницы Confluence вне frontmatter — строк "
                   f"{len(found)} в файлах {len(files)}; {_K17_HOME}:")
        out.extend(f"   {x}" for x in found)
    if other:
        out.append(f"i К-17: числа вида page_id вне множества страниц комплекта: {len(other)}"
                   + (", перечень до 10" if len(other) > 10 else "") + ": " + "; ".join(other[:10]))
    return out, not found


def check_service_table_integrity(md_path: Path) -> Tuple[List[str], bool]:
    """Структурная целостность таблиц СЛУЖЕБНОГО реестра (матрица,
    open-questions): только К-16 (разрывы пустой строкой) — колонные
    роли и литералы к реестрам не применяются (К-4)."""
    lines = _fs.read_text(md_path, encoding="utf-8").splitlines()
    breaks = blank_table_breaks(lines)
    if not breaks:
        return [], True
    return [f"строка {k}: пустая строка разрывает таблицу реестра — "
            "хвост рендерится плоским текстом ✗ НИЖЕ ПОРОГА"
            for k in breaks], False


# --- Сторож чистовика (волна D, Э-6) ---------------------------------
# Карточка комплекта не должна нести: битые относительные ссылки, ссылки
# вне docs/ (в т.ч. на выгрузку sources/), изображения, critic-маркеры,
# ссылки-заглушки «](#)». Внешние http(s) вне белого списка — ПРЕДУПРЕЖДЕНИЕ
# (софт-сигнал; решение аналитика 2026-08-17: фон не промерен — жёсткий
# брак спровоцировал бы агента «чинить» легитимные ссылки; ужесточение —
# после описи кросс-стендового прогона D4).
# figma.com — решение владельца 2026-08-29: URL макетов Figma обязаны
# переноситься (единственная связь аналитики с макетами)
# группы GitLab контура — адресаты межсервисных ссылок (документ адресации:
# базовые контракты EAN/docs-external-contracts, комплекты сервисов EAS/EAN,
# контракты API в ECO_BE/ms-<service-id>); до 2026-10-12 в списке был
# только техбук, и законные ссылки через HEAD давали ⚠ «вне белого списка»
# (отчёт FIN-01 lk-mp: 8 строк на docs-external-contracts)
_HTTP_WHITELIST = ("https://gitlab.gboteam.ru/ED/",
                   "https://gitlab.gboteam.ru/EAN/",
                   "https://gitlab.gboteam.ru/EAS/",
                   "https://gitlab.gboteam.ru/ECO_BE/",
                   "https://www.figma.com/")


def _md_link_targets(text: str) -> List[Tuple[int, str]]:
    """Адреса markdown-ссылок [текст](адрес) с позициями; скобки текста и
    адреса — балансом (те же инциденты, что у _strip_markdown_links)."""
    out: List[Tuple[int, str]] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] != "[":
            i += 1
            continue
        depth, j = 0, i
        while j < n:
            if text[j] == "[":
                depth += 1
            elif text[j] == "]":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j + 1 < n and text[j + 1] == "(":
            pdepth, k = 0, j + 1
            while k < n:
                if text[k] == "(":
                    pdepth += 1
                elif text[k] == ")":
                    pdepth -= 1
                    if pdepth == 0:
                        break
                k += 1
            if k < n:
                out.append((i, text[j + 2:k].strip()))
                i = k + 1
                continue
        i = j + 1
    return out



def _allowed_kit_roots(docs_root: Path,
                       allow_sibling_docs: bool = False) -> List[Path]:
    """Корни, внутри которых разрешены относительные ссылки чистовика.

    По умолчанию — только переданный корень комплекта. С `allow_sibling_docs` —
    также соседние пакеты того же монорепо, у которых есть `srs/` или `brd/`
    (топология ЦР: `<repo>/<service-id>/`).
    """
    root = docs_root.resolve()
    roots: List[Path] = [root]
    if not allow_sibling_docs:
        return roots
    if (root / 'srs').is_dir() or (root / 'brd').is_dir():
        monorepo = root.parent
    elif root.name == 'docs':
        monorepo = root.parent.parent
    else:
        monorepo = root.parent
    if not monorepo.is_dir():
        return roots
    for sibling in sorted(monorepo.iterdir()):
        if not sibling.is_dir():
            continue
        try:
            if sibling.resolve() == root:
                continue
        except OSError:
            continue
        if (sibling / 'srs').is_dir() or (sibling / 'brd').is_dir():
            r = sibling.resolve()
            if r not in roots:
                roots.append(r)
    return roots


def _under_any_kit_root(resolved: Path, roots: List[Path]) -> bool:
    for r in roots:
        try:
            resolved.relative_to(r)
            return True
        except ValueError:
            continue
    return False


def check_clean_document(md_path: Path,
                         docs_root: Optional[Path] = None,
                         allow_sibling_docs: bool = False
                         ) -> Tuple[List[str], bool]:
    """Сторож чистовика: (а) битые относительные ссылки, (б) цели вне
    комплекта (при allow_sibling_docs — вне sibling-пакетов с srs|brd),
    (в) изображения, (г) critic-маркеры — брак; внешние http(s)
    вне белого списка — предупреждение (видимо и при ✓)."""
    from urllib.parse import unquote
    text = _fs.read_text(md_path, encoding="utf-8")
    report: List[str] = []
    ok = True
    # (г) critic-маркеры в чистовике — разметка правок источника
    for pat in ("{++", "{--", "{~~", 'class="critic-'):
        cnt = text.count(pat)
        if cnt:
            ok = False
            report.append(
                f"critic-маркер «{pat}» ×{cnt} в чистовике: разметка правок "
                "в карточку не переносится — переносится ЦЕЛЕВОЙ текст "
                "(правило create-artifact) ✗ НИЖЕ ПОРОГА")
    # (в) изображения: бинарники в комплект не переносятся
    cnt = len(re.findall(r"<img\b", text)) + len(re.findall(r"!\[", text))
    if cnt:
        ok = False
        report.append(
            f"изображение (<img>/![…]) ×{cnt} в чистовике: изображения в "
            "комплект не переносятся (факт макетов — строкой паспорта) "
            "✗ НИЖЕ ПОРОГА")
    # (а)/(б) ссылки
    warns: List[str] = []
    roots = (_allowed_kit_roots(docs_root, allow_sibling_docs)
             if docs_root is not None else [])
    scope_label = ("комплекта и sibling-пакетов (srs|brd)" if allow_sibling_docs
                   else "docs/")
    for pos, target in _md_link_targets(text):
        if not target or target == "#":
            ok = False
            report.append(
                f"ссылка-заглушка «](#)» (позиция {pos}): цель обязана "
                "существовать или ссылка снимается ✗ НИЖЕ ПОРОГА")
            continue
        if target.startswith("#"):
            continue  # внутрифайловый якорь: файловая часть отсутствует
        if target.startswith(("http://", "https://")):
            if not target.startswith(_HTTP_WHITELIST):
                warns.append(
                    f"предупреждение: внешняя ссылка вне белого списка — "
                    f"{target[:80]} (опись серой зоны; решение об "
                    "ужесточении — после кросс-стендового прогона)")
            continue
        if target.startswith("mailto:"):
            continue
        fpath = unquote(target.split("#", 1)[0])
        if not fpath:
            continue
        try:
            resolved = (md_path.parent / fpath).resolve()
        except OSError:
            resolved = None
        if resolved is None or not resolved.exists():
            ok = False
            report.append(
                f"битая относительная ссылка: {target[:80]} — цель не "
                "существует ✗ НИЖЕ ПОРОГА")
            continue
        if roots:
            if not _under_any_kit_root(resolved, roots):
                ok = False
                report.append(
                    f"ссылка ведёт ВНЕ {scope_label}: {target[:80]} — карточки "
                    "ссылаются только внутрь комплекта (выгрузка/sources — источник, "
                    "не цель) ✗ НИЖЕ ПОРОГА")
    return report + warns, ok


# --- сторож формулы ТУЗ (решение аналитика 2026-08-19) ---
#
# Правило и образец — шаблон function §2 «Доступность»; здесь третий
# элемент триады (правило+образец+сторож): без него правка шаблона не
# персистентна для дозаходов (прецедент rbac → К-27).

# Две формы (решение владельца канона 15.11.2026): вызов с ТУЗ — «Системная функция; вызов с ТУЗ;
# роли и привилегии не применяются»; функция без вызова бэка и библиотечная процедура — «Системная
# функция; роли и привилегии не применяются». Признак — жирный фрагмент с любой частью формулы; какая
# из форм должна стоять у функции, прибор не различает (приёмка).
# Жирные фрагменты разбираются парами «**…**» слева направо в пределах строки, фраза ищется только
# внутри фрагмента: иначе текст обычным шрифтом между двумя жирными ярлыками («**Доступность:** …
# **Примечание:**») читался бы жирным — ложная ✗ на корректной карточке.
_BOLD_FRAGMENT_RE = re.compile(r"\*\*([^\n]+?)\*\*")
_TUZ_PHRASE_RE = re.compile(r"вызов с ТУЗ|роли и привилегии не применяются|Системная функция\s*;", re.I)


def check_tuz_formula(card_text: str) -> Tuple[List[str], bool]:
    hits = [m for m in _BOLD_FRAGMENT_RE.finditer(card_text) if _TUZ_PHRASE_RE.search(m.group(1))]
    if not hits:
        return [], True
    return [f"формула ТУЗ или системной функции без ТУЗ обёрнута в жирный ×{len(hits)}: "
            "фиксированная формула доступности системной функции пишется ОБЫЧНЫМ шрифтом "
            "(шаблон function §2, решения 2026-08-19 и 2026-11-15) ✗ НИЖЕ ПОРОГА"], False


# --- сторож упоминаний целей (кандидат волны E, вытянут 2026-08-19) ---
#
# Инвариант контура: титул Confluence-страницы несёт квадратно-скобочный
# тег сервиса («[РРКО_ИПИ] …», «[ПЭД] …») — маркер упоминания цели сам
# ТЕГ, а не перечень известных имён (имена заранее не перечислимы).
# Требование: упоминание в теле карточки — ЛИБО markdown-ссылка на
# существующую карточку комплекта, ЛИБО долг в матрице трассировки.
# Слепые зоны (честно): упоминания без тега; коллективные долги матрицы
# со свободной формулировкой могут не совпасть с иглой — потому уровень
# ПРЕДУПРЕЖДЕНИЕ (⚠, вердикт не трогает): по асимметрии ошибок шум
# лучше молчаливой потери; ужесточение — после боевой статистики.

_MENTION_TAG_RE = re.compile(
    r"\[(?=[^\]\n]*[А-ЯЁA-Z])[А-ЯЁA-Z0-9_]{2,20}\]\s+(?=[«\"(А-ЯЁA-Z])")
# границы хвоста упоминания: конец строки/ячейки, жирный, кавычки,
# точка с пробелом, запятая, точка с запятой (внутренние скобки —
# часть титулов: «…(стейт-машина)» — НЕ граница)
_MENTION_END_RE = re.compile(
    r"\n|\||\*\*|[»\"”;,`]|\.\s|&[a-z]+;?|</?[A-Za-z][A-Za-z0-9]*\s*/?>|\.(?=<)")
# &[a-z]+;? — HTML-сущность выгрузки (&lt;атрибут&gt; после имени):
# без границы игла несла хвост «.&lt» и упоминание не находилось
# (отчёт КК 2026-10-05: «[КК] ТЕССА_Входящие параметры &lt» ×5)
# Тег HTML (`<br>` в ячейке карточки), путь атрибута «Имя.<Атрибут>» и обратный апостроф —
# тоже границы имени (постановка 2026-11-17, классы 3 и 4): прежде ядро несло хвост ячейки
# («[КК_ВК] Функции Банка.<br>»), путь атрибута («[ОТР] Метод отправки ОТР-кода.<Исходящие
# параметры>…») или хвост ремарки за апострофом, и след в матрице не находился. Текст в
# апострофах остаётся упоминанием: имена сущностей в коде — настоящие ссылки.


def _mention_core(tail: str) -> str:
    """Ядро имени цели после тега. Непарная закрывающая скобка режет
    хвост — упоминание жило в скобках источника («…(см. [ЦРМ] Ролевая
    модель клиента) и статусом…», ложняк STS-03 z03/z04); скобка ВНУТРИ
    имени («…(Блокировка/Закрытие…)») парна и не режет."""
    e = _MENTION_END_RE.search(tail)
    core = (tail[:e.start()] if e else tail).strip().rstrip(".,;:")
    p = core.find(")")
    if p != -1 and "(" not in core[:p]:
        core = core[:p].strip().rstrip(".,;:")
    return core

# Граница ссылки в выгрузке (постановка 2026-11-17, класс 3): при чтении страницы между
# подписью ссылки и следующим знаком ставится пробел («карта :», «подписей .», «карта >»), а
# в карточке знак идёт сразу за ссылкой. Разметка ячейки карточки (`<br>`, `&nbsp;`, маркер «•»)
# — пробел. Сравнение упоминания с карточкой идёт без этих различий.
_PUNCT_SPACE_RE = re.compile(r"\s+([:.,;>)»])")
_CELL_SPACE_RE = re.compile(r"<br\s*/?>|&nbsp;|•", re.I)


def _np(s: str) -> str:
    """Текст для сравнения упоминания: разметка ячейки — пробел, пробел перед знаком снят."""
    return _PUNCT_SPACE_RE.sub(r"\1", _CELL_SPACE_RE.sub(" ", s))


def _mention_needle(core: str) -> str:
    """Игла упоминания источника: первые три слова ядра без пробела перед знаком и без знака
    в конце («Адрес держателя карты >» → «адрес держателя карты»)."""
    return _norm_ws(" ".join(_np(core).split()[:3])).rstrip(":.,;>»")


# тег в любой позиции текста (без требования имени следом) — для тегов названия ссылки
_ANY_TAG_RE = re.compile(r"\[(?=[^\]\n]*[А-ЯЁA-Z])[А-ЯЁA-Z0-9_]{2,20}\]")


def _link_tails(text: str) -> List[Tuple[str, int, frozenset]]:
    """Для каждой ссылки [текст](адрес): (текст-название + остаток строки — для сравнения,
    длина названия, теги названия). Упоминание, начатое в названии ссылки, продолжается за её
    границей: «[ENT-010 [КК_ВК] Выпускаемая карта](…) выполняется» (класс 3)."""
    out: List[Tuple[str, int, frozenset]] = []
    for _start, end, disp in _link_spans(text):
        nl = text.find("\n", end)
        rest = text[end + 1: nl if nl != -1 else len(text)]
        rest = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", rest)
        disp = disp.replace("\\[", "[").replace("\\]", "]")
        tags = frozenset(_norm_ws(m.group(0)) for m in _ANY_TAG_RE.finditer(disp))
        out.append((_norm_ws(_np(disp + rest)), len(_norm_ws(_np(disp))), tags))
    return out


def _starts_in_link(s: str, tails: List[Tuple[str, int, frozenset]], tag: str = "",
                    longer_names: Tuple[str, ...] = ()) -> bool:
    """Вхождение s начинается в названии ссылки. tag задан — в названии нет другого тега: тег в
    ссылке легитимно заменяется на ID карточки, но чужой тег — другая страница."""
    t = _norm_ws(tag)
    for c, dl, tags in tails:
        if t and tags - {t}:
            continue
        i = c.find(s)
        while i != -1:
            if i < dl and not any(c.startswith(name, i) for name in longer_names):
                return True
            i = c.find(s, i + 1)
    return False


def _label_tag(tag: str, known_tags: frozenset, export) -> bool:
    """Тег-подпись (постановка 2026-11-17, класс 1): тег встречается в выгрузке, но не открывает
    ни титула (карточек комплекта и страниц выгрузки — known_tags), ни текста ссылки выгрузки —
    подпись колонки или строки, а не страница. Тега в выгрузке нет или выгрузки нет — решить
    нельзя, тег остаётся маркером цели."""
    return (export is not None and tag not in known_tags
            and tag in export.seen_tags and tag not in export.link_tags)


_CONFLUENCE_IDS_RE = re.compile(r"^confluence_page_ids:\s*\[([^\]]*)\]", re.M)


def _own_titles(card_text: str, export) -> List[str]:
    """Титулы собственных страниц карточки: номера из confluence_page_ids её шапки → титулы
    страниц выгрузки (класс 2). Без выгрузки — пусто."""
    if export is None:
        return []
    m = _CONFLUENCE_IDS_RE.search(_fm_head(card_text) or "")
    if not m:
        return []
    return [export.page_titles[i] for i in re.findall(r"\d{5,}", m.group(1))
            if i in export.page_titles]


def _own_page(tag: str, core: str, titles: List[str]) -> str:
    """Титул собственной страницы, который называет упоминание: совпадает, продолжается словами
    упоминания или (ядро не короче двух слов) обрывается границей внутри титула
    («[КК_СК] Первичное наполнение сущности» при титуле «… "Карты клиентов"»); иначе «»."""
    mn = _norm_ws(f"{tag} {core}")
    for t in titles:
        tn = _norm_ws(t)
        if (mn == tn or mn.startswith(tn + " ")
                or (len(core.split()) >= 2 and tn.startswith(mn + " "))):
            return t
    return ""


def _debt_prefix(tag: str, core: str, mtext: str) -> str:
    """Долг матрицы, названный «[тег] имя» в кавычках-ёлочках, где имя — префикс ядра упоминания
    не короче двух слов (класс 3): «[ДПП] Классификатор продуктов» при упоминании «[ДПП]
    Классификатор продуктов в столбце…». Сторож не отделяет имя от следующего текста, поэтому
    засчёт идёт в строку i. Возвращает засчитанное имя или «»."""
    words = core.split()
    for k in range(len(words), 1, -1):
        cand = f"{tag} {' '.join(words[:k])}"
        if re.search(r"«\s*" + re.escape(_norm_ws(cand)) + r"\s*»", mtext):
            return cand
    return ""


# подпись зоны — «Где используется» с заглавной (регистр первой буквы точный); зону открывает
# только подпись: начало ячейки HTML-таблицы (после <td>/<th> и оформления), начало ячейки
# pipe-таблицы или заголовок. Вхождение в прозе («в функциях, где используется параметр …»)
# зону не открывает (приёмка «Точек» 18.11)
_WHERE_USED_RE = re.compile(r"Где\s+используется")
_WU_HEAD_RE = re.compile(r"^\s*#{1,6}\s+(?:\d+(?:\.\d+)*\.?\s*)?(?:\*\*|__)?\s*$")
_WU_PIPE_RE = re.compile(r"\|\s*(?:\*\*|__)?\s*$")
_WU_HTML_RE = re.compile(r"<t[dh]\b[^>]*>\s*(?:<(?:strong|b|em|i|p|span)\b[^>]*>\s*)*$", re.I)


def _cut_where_used(src: str) -> str:
    """Текст выгрузки без зоны «Где используется» (класс 7): подпись в начале ячейки HTML-таблицы
    — от подписи до </tr>; в начале ячейки pipe-таблицы — строка; заголовок — раздел до
    следующего заголовка. Вхождение вне подписи зону не открывает."""
    out, pos = [], 0
    for m in _WHERE_USED_RE.finditer(src):
        if m.start() < pos:
            continue
        ls = src.rfind("\n", 0, m.start()) + 1
        le = src.find("\n", m.end())
        le = len(src) if le == -1 else le
        prefix = src[ls:m.start()]
        if _WU_HEAD_RE.match(prefix):
            nxt = re.search(r"^#", src[le:], re.M)
            end = le + nxt.start() if nxt else len(src)
            start = ls
        elif prefix.lstrip().startswith("|") and _WU_PIPE_RE.search(prefix):
            end, start = le, ls
        elif _WU_HTML_RE.search(prefix):
            tr = src.find("</tr>", m.end())
            end, start = (tr if tr != -1 else le), m.start()
        else:
            continue
        out.append(src[pos:start])
        pos = end
    out.append(src[pos:])
    return "".join(out)


_TARGET_INDEX_CACHE: Dict[str, List[Tuple[str, str]]] = {}


def _blank_md_links(text: str) -> str:
    """Заменить спаны [текст](адрес) ЦЕЛИКОМ пробелами: ссылочное
    упоминание уже оформлено и сторожу не видно (в отличие от
    _strip_markdown_links, сохраняющего текст-название). Скобки —
    балансом (инциденты intc-014 / К-11)."""
    out: List[str] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] != "[":
            out.append(text[i])
            i += 1
            continue
        depth, j = 0, i
        while j < n:
            if text[j] == "[":
                depth += 1
            elif text[j] == "]":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j + 1 < n and text[j + 1] == "(":
            pdepth, k = 0, j + 1
            while k < n:
                if text[k] == "(":
                    pdepth += 1
                elif text[k] == ")":
                    pdepth -= 1
                    if pdepth == 0:
                        break
                k += 1
            if k < n:
                out.append(" " * (k + 1 - i))
                i = k + 1
                continue
        out.append(text[i])
        i += 1
    return "".join(out)


def _docs_card_titles(docs_root: Path) -> List[Tuple[str, str]]:
    """[(title, отн. путь)] карточек комплекта с ТЕГОВЫМ титулом из
    frontmatter (без тега прозовые коллизии неизбежны — слепая зона).
    Кэш на процесс: селфчек зовёт по каждой карточке."""
    key = str(docs_root.resolve())
    if key in _TARGET_INDEX_CACHE:
        return _TARGET_INDEX_CACHE[key]
    out: List[Tuple[str, str]] = []
    for p in sorted(docs_root.rglob("*.md")):
        try:
            head = _fm_head(_fs.read_text(p, encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if not head:
            continue
        m = re.search(r"^title:\s*(.+)$", head, re.M)
        if not m:
            continue
        title = m.group(1).strip().strip("'\"").strip()
        if re.match(r"^\[[^\]]+\]\s+\S", title):
            out.append((title, str(p.relative_to(docs_root)).replace(
                "\\", "/")))
    _TARGET_INDEX_CACHE[key] = out
    return out


_TITLE_TAG_RE = re.compile(r"^\[[^\]]+\]")


def kit_title_tags(docs_root: Path) -> frozenset:
    """Теги, которые открывают титулы карточек комплекта (указатель _docs_card_titles)."""
    return frozenset(m.group(0) for title, _rel in _docs_card_titles(docs_root)
                     for m in [_TITLE_TAG_RE.match(title)] if m)


def _in_first_cell(text: str, pos: int) -> bool:
    """Позиция стоит в первой ячейке строки markdown-таблицы (строка начинается с «|», до второй
    вертикальной черты)."""
    ls = text.rfind("\n", 0, pos) + 1
    line = text[ls:pos]
    st = line.lstrip()
    return st.startswith("|") and "|" not in st[1:]


def _label_line(card_text: str, tag: str, core: str) -> int:
    """Номер строки файла карточки с ярлыком «тег имя»: сначала строка таблицы, затем любая;
    0 — не найдена."""
    words = core.split()[:3]
    lines = card_text.splitlines()
    for table_only in (True, False):
        for n, ln in enumerate(lines, 1):
            st = ln.lstrip()
            if (st.startswith("|") or not table_only) and tag in st and all(w in st for w in words):
                return n
    return 0


@functools.lru_cache(maxsize=None)
def _title_pattern(title: str) -> "re.Pattern":
    """Титул в тексте: слова через любые пробелы и переносы, регистр не различается."""
    return re.compile(r"\s+".join(re.escape(w) for w in title.split()), re.I)


def _existing_card_warn(title: str, cnt: int, rel: str) -> str:
    return (f"предупреждение: имя существующей карточки без ссылки — "
            f"«{title[:70]}» ×{cnt} → {rel} (упоминание оформляется "
            "markdown-ссылкой на карточку; ссылка НЕ конфликтует со "
            "сторожем теговых упоминаний — дефейс только у слов без "
            "тега ВНЕ ссылки)")


def _card_pids(card_text: str) -> List[str]:
    """Номера страниц confluence_page_ids шапки карточки (любая позиция)."""
    m = _CONFLUENCE_IDS_RE.search(_fm_head(card_text) or "")
    return re.findall(r"\d{5,}", m.group(1)) if m else []


_LONGER_CACHE: Dict[str, tuple] = {}


def _longer_page_names(docs_root: Path, titles: List[Tuple[str, str]], export,
                       inventory_rows) -> Dict[str, List[Tuple[str, Tuple[str, ...]]]]:
    """Нормализованный титул карточки → [(название страницы, номера страниц)]: названия страниц
    выгрузки (export.page_titles) и описи (колонка title), которые длиннее титула и начинаются
    с него (регистр и пробелы не различаются); длинное раньше короткого. Без выгрузки и описи —
    пусто. Кэш на прогон: указатели выгрузки и описи — те же объекты для всех карточек."""
    if export is None and not inventory_rows:
        return {}
    key = str(docs_root.resolve())
    hit = _LONGER_CACHE.get(key)
    # опись приходит копией кэша (_fs.memoize(copy=dict)) — сравнение по значению
    if hit is not None and hit[0] is export and hit[1] == inventory_rows and hit[2] == len(titles):
        return hit[3]
    names: Dict[str, Tuple[str, List[str]]] = {}
    pairs = list(export.page_titles.items()) if export is not None else []
    pairs += [(pid, row[0]) for pid, row in (inventory_rows or {}).items()]
    for pid, name in pairs:
        disp = re.sub(r"\s+", " ", name).strip()
        k = _norm_ws(disp)
        if not k:
            continue
        ent = names.setdefault(k, (disp, []))
        if pid not in ent[1]:
            ent[1].append(pid)
    card_keys = {_norm_ws(t) for t, _r in titles}
    out: Dict[str, List[Tuple[str, Tuple[str, ...]]]] = {}
    for k, (disp, pids) in names.items():
        for i in range(1, len(k)):
            if k[:i] in card_keys:
                out.setdefault(k[:i], []).append((disp, tuple(pids)))
    for v in out.values():
        v.sort(key=lambda x: -len(x[0]))
    _LONGER_CACHE[key] = (export, inventory_rows, len(titles), out)
    return out


def _docs_page_cards(docs_root: Path) -> Dict[str, List[str]]:
    """page_id → отн. пути карточек комплекта, у которых он стоит в confluence_page_ids в любой
    позиции. Запасной указатель, когда вызывающий не передал свой (card_run передаёт
    _page_artifact_index)."""
    out: Dict[str, List[str]] = {}
    for p in sorted(docs_root.rglob("*.md")):
        try:
            text = _fs.read_text(p, encoding="utf-8", errors="replace")
        except OSError:
            continue
        for pid in _card_pids(text):
            out.setdefault(pid, []).append(str(p.relative_to(docs_root)).replace("\\", "/"))
    return out


def _long_name_fate(lname: str, pids: Tuple[str, ...], self_pids: frozenset, rel: str,
                    page_cards, docs_root: Path, inventory_rows, mtext: str) -> Tuple[str, str]:
    """Судьба более длинного названия страницы — по номеру страницы, в этом порядке:
    own — страница проверяемой карточки (строка i прежнего вида);
    same — страница карточки короткого титула (как прежде: «имя существующей карточки» → она);
    other — страница другой карточки («имя существующей карточки» с полным названием → она);
    out-of-srs — карточки нет, страница снята с миграции по описи — класс «снято с миграции»
      source_coverage, и только он (строка i с основанием; раньше следа в матрице — решение о
      снятии видно в отчёте); прочие классы без карточки (заморожено, базовый контракт,
      контейнеры, справочные) судятся дальше: у них цель или долг есть;
    debt — карточки нет, в матрице полное название (с тегом или без) или номер страницы —
      засчитано молча, как в части (б); игла из трёх слов здесь не годится: она находит имя
      короткой карточки;
    warn — ничего из этого: предупреждение части (б) с полным названием."""
    if self_pids & set(pids):
        return "own", lname[:70]
    cards: List[str] = []
    for pid in pids:
        for c in (page_cards or {}).get(pid, ()):
            if isinstance(c, Path):
                try:
                    c = c.resolve().relative_to(docs_root.resolve()).as_posix()
                except (OSError, ValueError):
                    c = c.as_posix()
            if c not in cards:
                cards.append(c)
    if rel in cards:
        return "same", rel
    if cards:
        return "other", sorted(cards)[0]
    for pid in pids:
        row = (inventory_rows or {}).get(pid)
        if row and row[1]:
            return "out-of-srs", f"{lname[:70]}" + (f" ← {row[2][:100]}" if row[2] else "")
    core = re.sub(r"^\[[^\]]+\]\s*", "", lname)
    if (_norm_ws(core) in mtext or _norm_ws(lname) in mtext
            or any(re.search(r"(?<!\d)" + pid + r"(?!\d)", mtext) for pid in pids)):
        return "debt", ""
    return "warn", ""


def check_target_mentions(card_text: str, md_path: Path,
                          docs_root: Path, source_tags: frozenset = frozenset(),
                          labels: Optional[List[Tuple[str, int, str]]] = None,
                          export=None,
                          waived: Optional[List[Tuple[str, str]]] = None,
                          inventory_rows: Optional[Dict[str, Tuple[str, bool, str]]] = None,
                          page_cards: Optional[Dict[str, List[Path]]] = None
                          ) -> Tuple[List[str], bool]:
    """Софт-сторож: теговые упоминания целей вне markdown-ссылок.
    Существующая карточка → «оформить ссылкой»; неизвестная цель без
    следа в матрице → «ссылка или долг». Вердикт не меняет (⚠).

    Ярлык строки таблицы — не упоминание (постановка 15.11, решение постановщика): тег стоит в
    первой ячейке строки таблицы И не открывает ни одного титула — ни карточек комплекта, ни
    (source_tags, при выгрузке) страниц выгрузки. Инвариант сторожа — тег маркирует титул
    страницы; тег, которым не открывается ни один титул, цели не называет («[DEV] Метод API» в
    паспорте). Такие вхождения не судятся, а складываются в labels — (тег, строка, ярлык): по ним
    selfcheck печатает одну строку i на комплект, чтобы исключение не было молчаливым.

    Постановка 2026-11-17 (ответ «Точек» 18.11). export — указатель выгрузки
    (source_profile.source_mention_index), waived — сборщик (вид, текст) снятого для строк i:
    - тег-подпись (класс 1): тег выгрузки, который не открывает ни титула, ни текста ссылки, —
      ярлык в любой позиции, не только в первой ячейке (labels);
    - собственная страница (класс 2): упоминание называет титул страницы из confluence_page_ids
      шапки карточки — не цель (waived «own»);
    - долг по префиксу (класс 3): матрица несёт «[тег] имя» в «…», где имя — префикс ядра не
      короче двух слов, — след засчитан (waived «debt-prefix»).

    Постановка 2026-11-18 (приёмка «Точек» 18.11): титул карточки внутри более длинного названия
    страницы. inventory_rows — страницы описи page_id → (title, снята с миграции, основание):
    признак снятия — класс страницы по source_coverage.row_class (строит selfcheck),
    page_cards — page_id → карточки, у которых он стоит в confluence_page_ids в любой позиции.
    Если текст в месте вхождения титула продолжается до более длинного названия страницы
    выгрузки или описи, это упоминание той страницы, не карточки: название вычёркивается целиком,
    титул не засчитывается, судьба — по номеру страницы (_long_name_fate). Без выгрузки и описи
    длинных названий нет — поведение прежнее."""
    body = _fm_body(card_text)
    body = re.sub(r"<!--.*?-->", " ", body, flags=re.S)
    body = _blank_md_links(body)
    warns: List[str] = []
    # (а) дословные титулы существующих карточек вне ссылок
    try:
        self_rel = str(md_path.resolve().relative_to(
            docs_root.resolve())).replace("\\", "/")
    except (OSError, ValueError):
        self_rel = ""
    # регистр и переносы строк СОХРАНЯЮТСЯ: теговый регекс различает
    # регистр, а \n — граница упоминания (схлопывание пробелов до скана
    # протаскивало хвост упоминания через заголовки соседних разделов);
    # титулы поперёк переносов ловятся паттерном с \s+ между словами
    flat = body
    matrix = docs_root / "traceability-matrix.md"
    try:
        mtext = _norm_ws(_fs.read_text(matrix, encoding="utf-8",
                                          errors="replace"))
    except OSError:
        mtext = ""
    titles = sorted(_docs_card_titles(docs_root),
                    key=lambda t: -len(t[0]))  # длинный титул раньше:
    # вложенный короткий не двоит счёт (вычёркивание по месту)
    longer = _longer_page_names(docs_root, titles, export, inventory_rows)
    if longer and page_cards is None:
        page_cards = _docs_page_cards(docs_root)
    self_pids = frozenset(_card_pids(card_text))
    other_cnt: Dict[Tuple[str, str], int] = {}
    long_seen: Dict[str, int] = {}
    for title, rel in titles:
        if rel == self_rel:
            continue
        pat = _title_pattern(title)
        cands = longer.get(_norm_ws(title), ())
        cnt = 0
        m = pat.search(flat)
        while m:
            start, end = m.start(), m.end()
            hit = None
            for lname, pids in cands:
                lm = _title_pattern(lname).match(flat, start)
                if lm:
                    hit, end = (lname, pids), lm.end()
                    break
            if hit is None:
                cnt += 1
            else:
                fate, arg = _long_name_fate(hit[0], hit[1], self_pids, rel,
                                            page_cards, docs_root, inventory_rows, mtext)
                if fate == "same":
                    # как прежде целиком: засчёт титулу и вычёркивание только титула (хвост
                    # названия после титула судится частью (б), как до правки)
                    cnt += 1
                    end = m.end()
                elif fate == "other":
                    other_cnt[(hit[0], arg)] = other_cnt.get((hit[0], arg), 0) + 1
                elif fate in ("own", "out-of-srs"):
                    if waived is not None:
                        waived.append((fate, arg))
                elif fate == "warn":
                    long_seen[hit[0]] = long_seen.get(hit[0], 0) + 1
                # fate == "debt": след в матрице засчитан молча, как в части (б)
            flat = flat[:start] + " " * (end - start) + flat[end:]
            m = pat.search(flat)
        if cnt:
            warns.append(_existing_card_warn(title, cnt, rel))
    for (lname, rel), cnt in sorted(other_cnt.items()):
        warns.append(_existing_card_warn(lname, cnt, rel))
    # (б) остальные теговые упоминания: след в матрице обязателен
    seen: Dict[str, Tuple[str, int]] = {}
    for lname, cnt in sorted(long_seen.items()):
        seen["\x00" + lname] = (lname[:70], cnt)
    known_tags = kit_title_tags(docs_root) | frozenset(source_tags)
    own_titles = _own_titles(card_text, export)
    for m in _MENTION_TAG_RE.finditer(flat):
        tail = flat[m.end():m.end() + 120]
        core = _mention_core(tail)
        if not core:
            continue
        tag = flat[m.start():m.end()].strip()
        if tag not in known_tags and (_in_first_cell(flat, m.start())
                                      or _label_tag(tag, known_tags, export)):
            if labels is not None:
                labels.append((tag, _label_line(card_text, tag, core),
                               re.sub(r"\s+", " ", f"{tag} {core}")[:70]))
            continue
        # игла — БЕЗ тега, первые ≤3 слова: реестр ID и долги матрицы
        # пишут имена без тегов; свободные формулировки длиннее иглы
        words = core.split()
        needle = " ".join(words[:3]).casefold()
        mention = re.sub(r"\s+", " ",
                         flat[m.start():m.end()] + core)[:70]
        if needle in mtext:
            continue
        if own_titles and _own_page(tag, core, own_titles):
            if waived is not None:
                waived.append(("own", mention))
            continue
        pref = _debt_prefix(tag, core, mtext)
        if pref:
            if waived is not None:
                waived.append(("debt-prefix", f"{mention} ← долг «{pref[:70]}»"))
            continue
        key, (mm, cnt) = needle, seen.get(needle, (mention, 0))
        seen[key] = (mm, cnt + 1)
    for needle, (mention, cnt) in sorted(seen.items()):
        warns.append(
            f"предупреждение: упоминание цели «{mention}» ×{cnt} — "
            "карточки в комплекте нет и следа в матрице не найдено: "
            "либо markdown-ссылка на карточку, либо долг в матрице "
            "(правило долгов канона)")
    return warns, True


# --- К-33 (2026-08-19): вложенные/обёрнутые markdown-ссылки ---
#
# След генераторных правок дозахода 5.5: скрипт массовой простановки
# ссылок оборачивал уже олинкованные упоминания второй раз
# («[[[[…] …](fun-cl-08…)]](fun-cl-08…)» в fun-sys-02 прошло ВСЕ
# сторожа — цели валидны, К-32 доволен) и вкладывал ссылку внутрь
# title. Инвариант: внутри текста-названия ссылки не бывает другой
# ссылки; ссылка не оборачивается в дополнительные квадратные скобки.
# Легитимно: скобочный ТЕГ в дисплее («[[РРКО_ИПИ] Имя](file.md)») —
# внешняя скобка там принадлежит самой ссылке, сосед-скобок нет.


def _link_spans(text: str) -> List[Tuple[int, int, str]]:
    """(начало, конец, текст-название) каждой ссылки [текст](адрес);
    скобки балансом; шаг на 1 символ при не-ссылке — иначе внутренняя
    ссылка в «[[x](y)]» пропускается."""
    out: List[Tuple[int, int, str]] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] != "[":
            i += 1
            continue
        depth, j = 0, i
        while j < n:
            if text[j] == "[":
                depth += 1
            elif text[j] == "]":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j + 1 < n and text[j + 1] == "(":
            pdepth, k = 0, j + 1
            while k < n:
                if text[k] == "(":
                    pdepth += 1
                elif text[k] == ")":
                    pdepth -= 1
                    if pdepth == 0:
                        break
                k += 1
            if k < n:
                out.append((i, k, text[i + 1:j]))
                i = k + 1
                continue
        i += 1
    return out


def check_nested_links(card_text: str) -> Tuple[List[str], bool]:
    bad: List[str] = []
    for start, end, disp in _link_spans(card_text):
        nested = bool(_link_spans(disp))
        wrapped = ((start > 0 and card_text[start - 1] == "[")
                   or (end + 1 < len(card_text)
                       and card_text[end + 1] == "]"))
        if nested or wrapped:
            frag = re.sub(r"\s+", " ", card_text[
                max(0, start - 1):end + 2])[:60]
            bad.append(frag)
    if not bad:
        return [], True
    return [f"К-33 вложенная/обёрнутая markdown-ссылка ×{len(bad)} "
            f"(фрагмент: …{bad[0]!r}…) — след генераторной правки: "
            "ссылка не вкладывается в текст другой ссылки и не "
            "оборачивается в скобки; оставить ОДНУ ссылку с дословным "
            "текстом ✗ НИЖЕ ПОРОГА"], False


# --- К-32 (2026-08-19): анти-дефейс теговых упоминаний источника ---
#
# Пилот-2: агент «погасил» предупреждения сторожа упоминаний удалением
# тегов из дословного текста («см в [РРКО_ИПИ] Методы» → «см в Методы»)
# — упоминание ушло из зоны видимости, дословность и трассировка
# потеряны, долгов ноль. Закон обходов: инвариант — теговое упоминание
# ИСТОЧНИКА (целевой вид) сохраняется в карточке: тег на месте ЛИБО
# упоминание внутри markdown-ссылки (в ссылке тег легитимно заменяется
# на ID карточки: «[ENT-001 Инкассовое…](…)»). Слова без тега вне
# ссылки = дефейс, брак (доказуем текстом карточки). Полное отсутствие
# упоминания — предупреждение (зона могла легитимно не переноситься).


def _md_link_texts(text: str) -> str:
    """Конкатенация текстов-названий всех markdown-ссылок (балансом,
    как _strip_markdown_links)."""
    parts: List[str] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] != "[":
            i += 1
            continue
        depth, j = 0, i
        while j < n:
            if text[j] == "[":
                depth += 1
            elif text[j] == "]":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j + 1 < n and text[j + 1] == "(":
            pdepth, k = 0, j + 1
            while k < n:
                if text[k] == "(":
                    pdepth += 1
                elif text[k] == ")":
                    pdepth -= 1
                    if pdepth == 0:
                        break
                k += 1
            if k < n:
                parts.append(text[i + 1:j])
                i = k + 1
                continue
        # не ссылка — разбор со следующего символа (как _link_spans): непарная «[» дословного
        # текста («атрибуты сущности [, **кроме** …», КК FUN-CL-54) прежде переносила разбор в
        # конец файла и гасила все подписи после неё (постановка 2026-11-17, класс 5)
        i += 1
    return "\n".join(parts)


# YAML-блок в самом начале файла выгрузки: от первой строки «---» до
# ближайшей строки «---»; нет закрывающей строки — ничего не снимается
_SRC_FRONTMATTER_RE = re.compile(
    r"\A﻿?---[ \t]*\r?\n.*?^---[ \t]*\r?$\n?", re.S | re.M)

# границы ячеек и блоков HTML источника (замечание ОНБ-В 67, 2026-11-07): закрывающие
# </td> </th> </tr> </li> </p> и <br> в любой записи — перевод строки, прочие теги —
# пробел. Иначе тег в конце ячейки брал ядро имени из следующей ячейки и игла не
# находилась в карточке при дословном переносе (ложный ✗ дефейса). Признак — разметка.
_SRC_BLOCK_END_RE = re.compile(r"</(?:td|th|tr|li|p)\s*>|<br\s*/?>", re.I)
# тег упоминания в источнике: между тегом и именем — пробелы без перевода строки, чтобы
# граница ячейки/блока не склеивала тег с текстом следующей. Замер 2026-11-07 по шести
# выгрузкам: в markdown без HTML перевод строки между тегом и именем не встречается
# ни разу, кроме четырёх склеек через ячейки HTML-таблиц ЦР. Карточный сторож упоминаний
# (check_target_mentions) остаётся на _MENTION_TAG_RE.
_SRC_MENTION_TAG_RE = re.compile(
    r"\[(?=[^\]\n]*[А-ЯЁA-Z])[А-ЯЁA-Z0-9_]{2,20}\](?:[^\S\n]|[\x02\x03])+(?=[«\"(А-ЯЁA-Z])")
# Граница текста ссылки источника (замечание З-1, постановка «Точек» 2026-12-02): до замены
# HTML-тегов пробелами открытие ссылки (<a …>, «[» markdown-ссылки) и её закрытие (</a>, «]»
# с адресом) помечаются служебными знаками. Метки в разборе тега равны пробелу — прежде тег
# ссылки и был пробелом; адрес markdown-ссылки в плоский текст не идёт. Тег внутри текста
# ссылки — ядро кончается на её закрытии, а не по хвосту в 120 знаков: «<a>[КК_ЛК] Справочник
# иерархии типов лимитов</a> есть запись» и «… существует запись» — одно упоминание, а не два
# с хвостами (ложная группа с общим началом и ⚠ «не найдено» при ссылке в карточке). Пустое ядро
# по границе (текст ссылки — один тег) — ядро по-прежнему из хвоста за ссылкой: упоминание,
# которое находилось до правки, молча не исчезает. Признак — разметка ссылки, слов нет.
_SRC_LINK_OPEN, _SRC_LINK_CLOSE = "\x02", "\x03"
_SRC_A_OPEN_RE = re.compile(r"<a\b[^>]*>", re.I)
_SRC_A_CLOSE_RE = re.compile(r"</a\s*>", re.I)


def _mark_source_links(text: str) -> str:
    """Метки границ текста ссылок источника: markdown [название](адрес) → метка + название +
    метка (адрес снимается), <a …> и </a> → метки."""
    parts: List[str] = []
    last = 0
    for start, end, disp in _link_spans(text):
        parts += [text[last:start], _SRC_LINK_OPEN, disp, _SRC_LINK_CLOSE]
        last = end + 1
    parts.append(text[last:])
    return _SRC_A_CLOSE_RE.sub(_SRC_LINK_CLOSE, _SRC_A_OPEN_RE.sub(_SRC_LINK_OPEN, "".join(parts)))


def _unmark(s: str) -> str:
    return s.replace(_SRC_LINK_OPEN, " ").replace(_SRC_LINK_CLOSE, " ")


def source_tag_mentions(src_text: str) -> Dict[str, str]:
    """Теговые упоминания источника К-32: {полное имя (норм.): «[ТЕГ] ядро» для отчёта}. Общий
    разбор сторожа и подсчёта снятого заметкой об отклонении (card_deviation)."""
    plain = re.sub(r"<[^>]+>", " ", _mark_source_links(_SRC_BLOCK_END_RE.sub(
        "\n", _SRC_FRONTMATTER_RE.sub("", src_text, 1))))
    mentions: Dict[str, str] = {}
    for m in _SRC_MENTION_TAG_RE.finditer(plain):
        tail = plain[m.end():m.end() + 120]
        core = ""
        sep = plain[m.start():m.end()]
        if (plain.rfind(_SRC_LINK_OPEN, 0, m.start()) > plain.rfind(_SRC_LINK_CLOSE, 0, m.start())
                and _SRC_LINK_CLOSE not in sep):
            close = tail.find(_SRC_LINK_CLOSE)
            if close != -1:
                core = _mention_core(_unmark(tail[:close]))
        if not core:
            core = _mention_core(_unmark(tail))
        if not core:
            continue
        tag = _unmark(sep).strip()
        full = _norm_ws(_np(f"{tag} {core}"))
        shown = re.sub(r"\s+", " ", f"{tag} {core}")[:70]
        mentions.setdefault(full, shown)
    return mentions


# Экранированный тег карточки (замечание З-2): «\[КК_ВК\]» в markdown отображается как «[КК_ВК]»
# — при сравнении упоминаний это тот же тег. Снимается после разбора ссылок, чтобы раскрытые
# скобки не ломали баланс названия ссылки «[CTL-078 \[КК_ВК\] Контроли заявки (back)](…)».
_ESCAPED_TAG_RE = re.compile(r"\\\[((?=[^\]\n]*[А-ЯЁA-Z])[А-ЯЁA-Z0-9_]{2,20})\\\]")


def _unescape_tags(s: str) -> str:
    return _ESCAPED_TAG_RE.sub(r"[\1]", s)


_TAG_BEFORE_RE = re.compile(r"(\[[А-ЯЁA-Z0-9_]{2,20}\])\s*$", re.I)


def _src_title(src_text: str) -> Optional[str]:
    """title frontmatter страницы-источника (YAML-кавычки сняты)."""
    fm = _SRC_FRONTMATTER_RE.match(src_text or "")
    m = re.search(r"^title:[ \t]*(.+?)[ \t]*\r?$", fm.group(0), re.M) if fm else None
    if not m:
        return None
    v = m.group(1)
    if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"":
        v = v[1:-1].replace("''", "'") if v[0] == "'" else v[1:-1]
    return v or None


def _bare_mention(name: str, text: str, known: frozenset = frozenset()) -> bool:
    """Есть ли имя вне ссылки без тега источника непосредственно перед ним.

    Тег перед вхождением оправдывает его, только если источник сам знает имя «[этот тег] …», и
    текст карточки с этой позиции начинается с этого имени (known — нормальные формы теговых
    упоминаний тела источника и title его страниц): совпадение начала имени внутри теговых
    упоминаний соседей по группе с общим началом (FB-48) — не дефейс. Тег, которого у этих слов
    в источнике нет, — подмена тега: вхождение голое, ✗ как до правки FB-48 (замечание З-3,
    постановка «Точек» 2026-12-02). Отдельное голое вхождение того же имени остаётся видимым.
    """
    pos = text.find(name)
    while pos != -1:
        m = _TAG_BEFORE_RE.search(text[:pos])
        if not m:
            return True
        tag = _norm_ws(m.group(1)) + " "
        if not any(k.startswith(tag) and text.startswith(k[len(tag):], pos) for k in known):
            return True
        pos = text.find(name, pos + 1)
    return False


def _unshadowed_mention(name: str, text: str, longer_names: Tuple[str, ...]) -> bool:
    """Имя встречается самостоятельно, а не как начало другого полного имени."""
    pos = text.find(name)
    while pos != -1:
        if not any(text.startswith(other, pos) for other in longer_names):
            return True
        pos = text.find(name, pos + 1)
    return False


_SEP_ROW_RE = re.compile(r"^\|[\s:|-]+\|?$")


def _md_cells_norm(text: str) -> List[str]:
    """Ячейки pipe-таблиц текста, нормализованные как упоминания (без обрамляющих `)."""
    out: List[str] = []
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("|") and not _SEP_ROW_RE.match(s):
            out += [_norm_ws(_np(c.strip().strip("`").strip())) for c in s.strip("|").split("|")]
    return out


def _src_cells_norm(src_text: str) -> set:
    """Целые ячейки источника — HTML-таблиц (<td>/<th>) и pipe-таблиц — без разметки."""
    cells = {_norm_ws(_np(_html.unescape(re.sub(r"<[^>]+>", " ", m))))
             for m in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", src_text, re.S | re.I)}
    return cells | set(_md_cells_norm(src_text))


def _owner_name_cells(card_text: str, src_text: str, needle: str, tagged: str,
                      call_texts: List[Tuple[str, str]]) -> str:
    """Класс А (постановка «Точек» 18.11, шаг 2.57 КК): у базового контракта с --call слова
    тегового упоминания без тега — имя параметра владельца, а не дефейс, если одновременно:
    «[тег] игла» стоит в одной из карточек вызова; каждое голое вхождение иглы в контракте —
    целая ячейка таблицы (ячейка начинается иглой); в источнике есть такая же целая ячейка без
    тега. Возвращает имя карточки вызова или "" (дефейс судится как прежде). Граница: тег, снятый
    в целой ячейке при такой же голой ячейке источника, не виден."""
    hit = next((name for name, t in call_texts
                if tagged in _norm_ws(_np(_blank_md_links(t)))
                or tagged in _norm_ws(_np(_md_link_texts(t)))), "")
    if not hit:
        return ""
    blank = _blank_md_links(card_text)
    body = _norm_ws(_np(blank))
    bare = body.count(needle) - body.count(tagged)
    cells = [c for c in _md_cells_norm(blank) if needle in c]
    if bare <= 0 or sum(c.count(needle) for c in cells) != bare:
        return ""
    src_cells = _src_cells_norm(src_text)
    if not all(c.startswith(needle) and c in src_cells for c in cells):
        return ""
    return hit


def check_source_tag_mentions(card_text: str, src_text: str,
                              docs_root: Optional[Path] = None,
                              export=None,
                              waived: Optional[List[Tuple[str, str]]] = None,
                              call_texts: Optional[List[Tuple[str, str]]] = None,
                              known_titles: Optional[List[str]] = None
                              ) -> Tuple[List[str], bool]:
    """К-32: каждое теговое упоминание источника — в карточке с тегом
    или ссылкой; слова без тега вне ссылки = дефейс (✗), отсутствие —
    предупреждение (⚠, вердикт не трогает).

    Исключение (реестровая конвенция, прецедент README функций и
    матрицы): имя СУЩЕСТВУЮЩЕЙ карточки без тега легитимно, когда файл
    ссылается на файл этой карточки (реестры пишут имена без тегов со
    ссылкой рядом; ссылка с ID-переименованием «[FUN-CL-05 …]» дисплеем
    иглу не несёт). Цели БЕЗ карточки исключения не имеют.

    Frontmatter источника упоминаний не несёт (FB-10 «Корпоративных
    карт», 2026-10-05): это служебные поля выгрузки, а не текст
    страницы. Строка «doc_id: '{{код: [ТЕГ] Имя страницы}}'» давала
    упоминание с хвостом «}}'» — у имён до трёх слов игла несла мусор
    и предупреждение было неустранимым. Собственное имя страницы
    сторожит check_title (дословный title).

    Постановка 2026-11-17 (ответ «Точек» 18.11):
    - граница ссылки (класс 3): упоминание найдено, если «[тег] игла» или игла начинается в
      названии ссылки и продолжается за ней; в названии нет другого тега; пробел перед знаком и
      разметка ячейки не различаются;
    - тег-подпись (класс 1): упоминание с тегом, который не открывает ни титула, ни текста
      ссылки выгрузки (export), в карточке не требуется — waived «src-label»;
    - копия общей страницы метода (класс 7): у карточки вызова упоминание из зоны «Где
      используется» источника с тегом, который не открывает ни одного титула карточек
      комплекта (чужой сервис), не требуется — waived «foreign-place». Свои места зоны и чужие
      упоминания вне зоны требуются по-прежнему.
    Дефейс (✗) судится как прежде.

    Постановка 2026-11-18 (класс А, шаг 2.57 КК): у базового контракта с карточками вызова
    (call_texts, ключ --call) голые слова — имя параметра владельца целыми ячейками, упоминание
    с тегом — в карточке вызова (_owner_name_cells): строка i вместо дефейса.

    Постановка 2026-12-02 (замечания З-1…З-3 к правке FB-48): ядро упоминания внутри текста
    ссылки источника кончается на её границе (source_tag_mentions); экранированный тег карточки
    равен неэкранированному; чужой тег перед словами оправдывает вхождение, только если источник
    знает имя «[этот тег] …» — упоминание тела или title страницы-источника. known_titles — title
    всех страниц группы (главной и дополнительных из confluence_page_ids); не передан — title
    главной страницы из frontmatter src_text."""
    mentions = source_tag_mentions(src_text)
    if not mentions:
        return [], True
    card_nolinks = _norm_ws(_np(_unescape_tags(_blank_md_links(card_text))))
    card_links = _norm_ws(_np(_unescape_tags(_md_link_texts(card_text))))
    titles = known_titles if known_titles is not None else [_src_title(src_text) or ""]
    known = frozenset(mentions) | frozenset(_norm_ws(_np(t)) for t in titles if t)
    tails = _link_tails(card_text)
    kit_tags = kit_title_tags(docs_root) if docs_root is not None else frozenset()
    foreign_zone: set = set()
    if re.search(r"^type:\s*contract-call\s*$", _fm_head(card_text) or "", re.M):
        foreign_zone = set(mentions) - set(source_tag_mentions(_cut_where_used(src_text)))
    # реестровое исключение: базовые имена файлов, на которые ссылается
    # карточка, и титулы существующих карточек без тега
    linked_names = {t.split("#", 1)[0].replace("\\", "/").rsplit("/", 1)[-1]
                    for _, t in _md_link_targets(card_text)}
    titled_cards = ([(t, r) for t, r in _docs_card_titles(docs_root)]
                    if docs_root is not None else [])
    report: List[str] = []
    ok = True
    owner_names: List[Tuple[str, str]] = []
    by_needle: Dict[str, List[Tuple[str, str]]] = {}
    for full in mentions:
        name = full.split("]", 1)[-1].strip()
        by_needle.setdefault(_mention_needle(name), []).append((full, name))
    for full, shown in sorted(mentions.items()):
        name = full.split("]", 1)[-1].strip()
        needle = _mention_needle(name)
        peers = by_needle[needle]
        collision = len(peers) > 1
        longer_names = tuple(other_name for other, other_name in peers
                             if other != full and other_name.startswith(name)
                             and len(other_name) > len(name))
        longer_tagged = tuple(other for other, _other_name in peers
                              if other != full and other.startswith(full) and len(other) > len(full))
        if any(_norm_ws(t.split("]", 1)[-1]).startswith(needle)
               and r.rsplit("/", 1)[-1] in linked_names
               for t, r in titled_cards):
            continue  # имя существующей карточки, файл на неё ссылается
        # тег на месте: «[тег] игла» встречается вне ссылок или в ссылке
        tagged = full if collision else _norm_ws(shown.split("]")[0] + "] " + needle)
        tagged_present = (_unshadowed_mention(tagged, card_nolinks, longer_tagged)
                          or _unshadowed_mention(tagged, card_links, longer_tagged)) if collision else (
                          tagged in card_nolinks or tagged in card_links)
        if tagged_present:
            continue
        match_name = name if collision else needle
        if not collision and match_name in card_links:
            continue  # оформлено ссылкой (тег в ссылке легитимно → ID)
        stag = shown.split("]")[0] + "]"
        if _starts_in_link(tagged, tails, longer_names=longer_tagged) or _starts_in_link(
                match_name, tails, stag, longer_names):
            continue  # имя в ссылке, продолжение — за её границей
        if _bare_mention(match_name, card_nolinks, known):
            moved_to = (_owner_name_cells(card_text, src_text, needle, tagged, call_texts)
                        if call_texts else "")
            if moved_to:
                owner_names.append((shown.strip(), moved_to))
                continue
            ok = False
            report.append(
                f"К-32 дефейс тегового упоминания источника: «{shown}» — "
                "в карточке те же слова БЕЗ тега вне ссылки: тег — часть "
                "дословного текста и трассировка; возврат тега + ссылка "
                "на карточку или долг в матрице ✗ НИЖЕ ПОРОГА")
        elif full in foreign_zone and stag not in kit_tags:
            if waived is not None:
                waived.append(("foreign-place", shown))
        elif export is not None and _label_tag(stag, kit_tags | export.title_tags, export):
            if waived is not None:
                waived.append(("src-label", shown))
        else:
            report.append(
                f"предупреждение: теговое упоминание источника «{shown}» "
                "в карточке не найдено — если зона переносилась, "
                "упоминание обязано сохраниться (тег/ссылка)")
    if owner_names:
        report.append(
            f"i теговые упоминания потребителя — в карточке вызова, в контракте имя параметра "
            f"владельца целыми ячейками: {len(owner_names)} — "
            + "; ".join(f"«{s}» ({n})" for s, n in owner_names[:4]))
    return report, ok


def _fc_nested_links(fx: "_FileCtx") -> Tuple[List[str], bool]:
    text, = fx.text,
    report: List[str] = []
    ok = True
    # К-33 (2026-08-19): вложенные/обёрнутые ссылки — след генераторных
    # правок (двойная обёртка проходила все сторожа: цели валидны)
    nl_report, nl_ok = check_nested_links(text)
    report.extend(nl_report)
    ok = ok and nl_ok
    return report, ok


def _fc_oq_refs_in_body(fx: "_FileCtx") -> Tuple[List[str], bool]:
    text, = fx.text,
    report: List[str] = []
    ok = True
    # К-21 (2026-08-18): отсылка к OQ в ТЕЛЕ карточки — брак (правило
    # create-artifact «отсылок к OQ в документах не делай» было без
    # сторожа: дозаход 3.1 inkasso-run1 создал rbac-заглушку со
    # «см. OQ-014»; в экзамене такие снимали руками).
    oq_refs = re.findall(r"\bOQ-\d+\b", text)
    if oq_refs:
        ok = False
        report.append(
            f"отсылка к открытым вопросам в теле карточки ×{len(oq_refs)} "
            f"({', '.join(sorted(set(oq_refs))[:3])}) — судьба вопроса живёт "
            "в open-questions.md, документ на него не ссылается "
            "✗ НИЖЕ ПОРОГА")
    return report, ok
