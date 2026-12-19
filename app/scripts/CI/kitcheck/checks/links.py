# app/scripts/CI/kitcheck/checks/links.py
"""Проверки selfcheck: links — перенесены из selfcheck.py дословно (этап 3 рефакторинга);
selfcheck реэкспортирует имена."""
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[2]))  # каталог утилит прибора
from pathlib import Path
from typing import Dict
from typing import List
from typing import Tuple
from urllib.parse import unquote
import re
try:
    from kitcheck.md import _MD_LINK_RE
    from kitcheck.md import _anchors_of
    from kitcheck.md import collapsed_anchor
    from kitcheck import fs as _fs
    from kitcheck.md import _kit_md
    from kitcheck.md import blank_code
    from kitcheck.md import nav_list_blocks
    from kitcheck.md import code_line_flags
    from kitcheck.md import read_frontmatter
    from kitcheck.md import table_cells
    from kitcheck.checks.call_algorithms import pointer_item
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from ..md import _MD_LINK_RE  # type: ignore
    from ..md import _anchors_of  # type: ignore
    from ..md import collapsed_anchor  # type: ignore
    from .. import fs as _fs  # type: ignore
    from ..md import _kit_md  # type: ignore
    from ..md import blank_code  # type: ignore
    from ..md import nav_list_blocks  # type: ignore
    from ..md import code_line_flags  # type: ignore
    from ..md import read_frontmatter  # type: ignore
    from ..md import table_cells  # type: ignore
    from .call_algorithms import pointer_item  # type: ignore


# служебные реестры комплекта — сверке нормализатора не подлежат
# (их сторожа — link_debts, срез 2)
_SERVICE_FILES = {"traceability-matrix.md", "open-questions.md"}


# Шаг процесса ↔ карточка вызова (пакет 2, задача 8, ЗК-13; норма канона aebd488, 16.11.2026).
# Норма: шаг, который сам выполняет вызов чужого контракта, ссылается на карточку CALL-*
# (шаблон process, «Таблица шагов»), а карточка вызова в разделе «Процессы» называет этот
# процесс и шаг — точку вызова (шаблон contract-call, «Раздел „Процессы“ — точка вызова»).
# Номер шага — литерал; диапазон «1.4–1.5» / «3–7» с общим префиксом раскрывается в перечень.
_STEP_NUM_RE = re.compile(r"\d+(?:\.\d+)*")


_STEP_CELL_RE = re.compile(r"\**\d+(?:\.\d+)*\.?\**")


_STEP_HEAD_RE = re.compile(r"^#{3,4}\s+(?:Шаг\s+)?(\d+(?:\.\d+)*)\b")


_STEP_RANGE_RE = re.compile(r"(\d+(?:\.\d+)*)\s*[–—-]\s*(\d+(?:\.\d+)*)")


_CALL_USAGE_RE = re.compile(r"^##\s+(?:\d+\.\s*)?(?:Использование в сервисе|Где используется)",
                            re.I)


# разделы шагов шаблона process.md: «## Шаги процесса» (таблица «№ | Шаг | Содержание») и
# «## Детали шагов»; есть «Шаги процесса» — прямая пара считается только из них (ссылка на данные
# вызова в таблице заполнения атрибутов пары не образует); нет — весь документ (наследие с другой
# раскладкой шагов)
_PROC_STEPS_H2_RE = re.compile(r"^##\s+(?:\d+\.\s*)?Шаги процесса\b", re.I)
_PROC_STEP_SECS_RE = re.compile(r"^##\s+(?:\d+\.\s*)?(?:Шаги процесса|Детали шагов)\b", re.I)


def _step_literals(cell: str) -> set:
    """Номера шагов ячейки «Шаг / место»: литералы и раскрытые диапазоны."""
    out = set(_STEP_NUM_RE.findall(cell))
    for a, b in _STEP_RANGE_RE.findall(cell):
        pa, pb = a.rsplit(".", 1) if "." in a else ("", a), \
            b.rsplit(".", 1) if "." in b else ("", b)
        if pa[0] == pb[0] and int(pa[1]) < int(pb[1]) <= int(pa[1]) + 50:
            pre = pa[0] + "." if pa[0] else ""
            out |= {f"{pre}{n}" for n in range(int(pa[1]), int(pb[1]) + 1)}
    return out


def _link_targets(md: Path, text: str):
    for m in _MD_LINK_RE.finditer(text):
        raw_t = m.group(2).strip()
        if "://" in raw_t or raw_t.startswith(("mailto:", "<")):
            continue
        path_part = unquote(raw_t).partition("#")[0].replace("\\", "/")
        if not path_part:
            continue
        try:
            yield (md.parent / path_part).resolve()
        except OSError:
            continue


def check_process_call_consistency(docs: Path) -> List[str]:
    """⚠ при расхождении прямой и обратной ссылок «PROC шаг N → CALL» /
    «CALL → PROC, шаг N»: нет обратной, нет прямой, номер шага расходится.
    Прямая — ссылка на CALL из шага процесса: строка таблицы с номером в первой ячейке или
    текст под заголовком «### Шаг N»; если в процессе есть раздел «Шаги процесса» — только из
    разделов шагов («Шаги процесса», «Детали шагов»): процесс, который ссылается на данные
    вызова в таблице заполнения атрибутов, пары не образует. Обратная — строка таблицы или
    указатель вне таблицы (фраза или пункт списка со ссылкой — форма `call_algorithms.pointer_item`)
    со ссылкой на PROC в разделе использования карточки; номер шага — из места указателя.
    Строки карточки вызова, ведущие на FUN/SCR, не сверяются; ячейка места без номера
    («Отображение») номер не сверяет. Известный класс, остающийся предупреждением: шаг процесса
    ссылается на CALL, а точка вызова в карточке — другой документ (функция) — вопрос комплекта
    о точке вызова."""
    ids: Dict[Path, str] = {}
    meta: Dict[Path, Tuple[str, str, str]] = {}
    for md in _kit_md(docs):
        fm = read_frontmatter(md) or {}
        cid = str(fm.get("id", "")).strip("'\"")
        if cid:
            ids[md.resolve()] = cid
        meta[md] = (str(fm.get("type", "")).strip("'\""), cid,
                    md.relative_to(docs).as_posix())
    fwd: Dict[Tuple[str, str], set] = {}
    back: Dict[Tuple[str, str], Tuple[set, str]] = {}
    for md, (typ, cid, _rel) in meta.items():
        if typ == "process" and cid.startswith("PROC") \
                and md.name.lower() not in ("readme.md", "status-model.md"):
            try:
                lines = _fs.read_text(md, encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            head_step = ""
            flags = code_line_flags(lines)
            by_secs = any(_PROC_STEPS_H2_RE.match(ln.strip()) for ln, c in zip(lines, flags) if not c)
            in_steps = not by_secs
            for ln, in_code in zip(lines, flags):
                st = ln.strip()
                if in_code:
                    continue
                if st.startswith("#"):
                    if by_secs and re.match(r"^##\s", st):
                        in_steps = bool(_PROC_STEP_SECS_RE.match(st))
                    hm = _STEP_HEAD_RE.match(st)
                    head_step = hm.group(1) if hm else ""
                    continue
                step = ""
                if st.startswith("|"):
                    cells = table_cells(st)
                    if cells and _STEP_CELL_RE.fullmatch(cells[0]):
                        step = _STEP_NUM_RE.search(cells[0]).group(0)
                elif head_step:
                    step = head_step
                if not step or not in_steps:
                    continue
                for t in _link_targets(md, ln):
                    tid = ids.get(t, "")
                    if tid.startswith("CALL-"):
                        fwd.setdefault((cid, tid), set()).add(step)
        elif typ == "contract-call" and cid.startswith("CALL-"):
            try:
                text = _fs.read_text(md, encoding="utf-8", errors="replace")
            except OSError:
                continue
            sec, on, h3 = [], False, ""
            for ln in text.splitlines():
                if ln.startswith("## "):
                    on, h3 = bool(_CALL_USAGE_RE.match(ln)), ""
                    continue
                if on and ln.startswith("### "):
                    h3 = ln[4:].strip().lower()
                    continue
                if on:
                    sec.append((ln, h3))
            for ln, h3 in sec:
                if ln.strip().startswith("|"):
                    cells = table_cells(ln)
                    if len(cells) < 2:
                        continue
                    head, place = cells[0], cells[1]
                else:
                    # указатель вне таблицы — только в «Процессах» (или в разделе использования
                    # без подразделов): проза других подразделов называет процесс не как точку
                    ptr = pointer_item(ln) if h3 in ("", "процессы") else None
                    if ptr is None:
                        continue
                    head, place = " ".join(ptr[0]), ptr[1]
                    cells = [head, place]
                for t in _link_targets(md, head):
                    pid = ids.get(t, "")
                    if pid.startswith("PROC"):
                        steps, cell = back.get((pid, cid), (set(), ""))
                        back[(pid, cid)] = (steps | _step_literals(cells[1]),
                                            (cell + "; " if cell else "") + cells[1])
    rel_of = {cid: rel for _md, (_t, cid, rel) in meta.items() if cid}
    issues: List[str] = []
    for (pid, cid), steps in sorted(fwd.items()):
        st = ", ".join(sorted(steps))
        if (pid, cid) not in back:
            issues.append(f"нет обратной: {pid} шаг {st} → {cid}; в карточке {cid} "
                          f"({rel_of.get(cid, '?')}) нет строки процесса {pid}")
        else:
            bsteps, cell = back[(pid, cid)]
            if bsteps and not (steps & bsteps):
                issues.append(f"номер шага расходится: {pid} шаг {st} → {cid}; "
                              f"в карточке {cid} — «{cell[:40]}»")
    for (pid, cid), (_bs, cell) in sorted(back.items()):
        if (pid, cid) not in fwd:
            place = f" «{cell[:40]}»" if cell.strip() else " (место без номера шага)"
            issues.append(f"нет прямой: {cid} → {pid}{place}: строка «Процессов» карточки называет "
                          f"процесс, а шаги {pid} ({rel_of.get(pid, '?')}) на {cid} не ссылаются — "
                          "если строка не точка вызова, убрать её из «Процессов»; если шаг процесса "
                          "выполняет вызов, добавить в шаг ссылку на карточку")
    if not issues:
        return []
    out = [f"⚠ шаг процесса ↔ карточка вызова (шаблоны process и contract-call: шаг, который "
           f"выполняет вызов, ссылается на CALL, «Процессы» карточки — на этот процесс и шаг): "
           f"расхождений {len(issues)}"]
    out.extend(f"   {x}" for x in issues[:30])
    if len(issues) > 30:
        out.append(f"   … и ещё {len(issues) - 30}")
    return out


_CARD_ID_HEAD_RE = re.compile(
    r"^\s*\\?\[?(?:CTL-GRP-[\w-]*\d+|CTL-[\w-]*\d+|CALL-[\w-]*\d+|PLT-[\w-]*\d+"
    r"|SCR-[\w-]*\d+)\b")
# Подпись ссылки на ЭФ, начинающаяся с тега источника в квадратных скобках — `[ТЕГ] …`,
# `\[ТЕГ\] …` или в кавычках `«[ТЕГ] …»`, — дословное наименование источника: полноценное
# упоминание, ID не дописывается (техбук conventions §4 — дословность, оговорка §5 о
# наименовании источника с тегом сервиса). Признак по форме — скобки в начале подписи
_SRC_TAG_LABEL_RE = re.compile(r"^\s*«?\s*\\?\[[^\]\\\n]+\\?\]")


# Строка таблицы с ID в соседней ячейке (пакет П3 ОНБ-В, п. 5, 2026-11-09): в оглавлении
# `| SCR-CL-01 | [scr-cl-01-main.md](…) | название |` связка «ID + название» есть в строке —
# ID стоит в другой ячейке, подпись ссылки — имя файла. Признак по форме: строка таблицы и ID
# того же типа, что цель ссылки, вне подписи этой ссылки. Строка таблицы без такого ID —
# по-прежнему сигнал.
_ROW_ID_RES = {
    "call": re.compile(r"(?<![\w-])CALL-[\w-]*\d+"),
    "ctl": re.compile(r"(?<![\w-])CTL-[\w-]*\d+"),
    "plt": re.compile(r"(?<![\w-])PLT-[\w-]*\d+"),
    "scr": re.compile(r"(?<![\w-])SCR-[\w-]*\d+"),
}


def _row_has_same_type_id(text: str, start: int, end: int, kind: str) -> bool:
    """Ссылка `text[start:end]` стоит в ячейке строки таблицы, а в ДРУГОЙ ячейке той же строки
    есть ID типа `kind` («| SCR-CL-01 | [файл](…) | название |» — ID + название). ID в той же
    ячейке не в счёт: ячейка шага с текстом и ссылкой — не строка оглавления."""
    ls = text.rfind("\n", 0, start) + 1
    le = text.find("\n", end)
    line = text[ls:len(text) if le < 0 else le]
    if not line.lstrip().startswith("|"):
        return False
    bounds = [m.start() for m in re.finditer(r"(?<!\\)\|", line)]
    cell_lo = max((x for x in bounds if x < start - ls), default=0)
    cell_hi = min((x for x in bounds if x >= end - ls), default=len(line))
    rest = line[:cell_lo] + " " + line[cell_hi:]
    return bool(_ROW_ID_RES[kind].search(rest))


def check_link_anchors_and_ids(docs: Path) -> List[str]:
    """Предупреждения (ПР-06 разбора замечаний ОНБ-В): (1) якорь ссылки
    на md-файл комплекта не совпадает ни с одним заголовком цели по
    правилам GitLab; (2) упоминание конкретной карточки вызова, контроля
    или платформенной функции без ID в тексте ссылки (conventions §5:
    «всегда ID + название»). Навигационные ссылки на файл целиком
    (README, матрица, `platform-functions.md` без якоря) — не упоминание
    карточки.

    Экранная форма (остаток замечания ОНБ-В 22, 2026-11-07): ссылка на файл
    `screen-form/**/scr-*.md` без якоря, не на сам документ. Не упоминание
    формы: ссылка с якорем на элемент части (`[FLD-17](scr-cl-13-main.md#…)`),
    ссылка на README группы экрана, ссылка внутри навигационного списка
    (тот же признак, что у сверки с источником, — `nav_list_blocks`) и
    подпись с тегом источника в начале (`_SRC_TAG_LABEL_RE`)."""
    cache: Dict[Path, set] = {}
    bad_anchor: List[Tuple[str, str]] = []
    no_id: List[Tuple[str, str]] = []
    for md in _kit_md(docs):
        try:
            text = _fs.read_text(md, encoding="utf-8", errors="replace")
        except OSError:
            continue
        text = blank_code(text)
        src_nav = md.name.lower() in ("readme.md", "traceability-matrix.md")
        nav_lines = {k for s, e in nav_list_blocks(text) for k in range(s, e)}
        for m in _MD_LINK_RE.finditer(text):
            label, raw_t = m.group(1), m.group(2).strip()
            if "://" in raw_t or raw_t.startswith(("mailto:", "<")):
                continue
            path_part, _, anchor = unquote(raw_t).partition("#")
            path_part = path_part.replace("\\", "/")
            try:
                tgt = (md.parent / path_part).resolve() if path_part else md
            except OSError:
                continue
            if anchor and tgt.suffix.lower() == ".md" and tgt.is_file():
                known = _anchors_of(tgt, cache)
                if anchor.lower() not in known:
                    # прежняя форма якоря: заголовок известен — называется верный якорь
                    right = sorted(a for a in known if collapsed_anchor(a) == anchor.lower())
                    bad_anchor.append((md.relative_to(docs).as_posix(), raw_t + (
                        " — верный якорь: " + " или ".join("#" + a for a in right) if right else "")))
            if src_nav:
                continue
            low = path_part.lower()
            name = low.rsplit("/", 1)[-1]
            kind = ("call" if ("/contract-call/" in "/" + low and name.startswith("call-"))
                    else "ctl" if (anchor and "/control/" in "/" + low
                                   and anchor.lower().startswith("ctl-"))
                    else "plt" if (anchor and name == "platform-functions.md"
                                   and anchor.lower().startswith("plt-"))
                    else "")
            card_ref = bool(kind)
            if not card_ref and not anchor and name.startswith("scr-") \
                    and name.endswith(".md") and tgt != md.resolve() \
                    and not _SRC_TAG_LABEL_RE.match(label) \
                    and text.count("\n", 0, m.start()) not in nav_lines:
                try:
                    card_ref = "screen-form" in tgt.relative_to(docs.resolve()).parts
                except ValueError:
                    card_ref = False
                kind = "scr"
            if card_ref and not _CARD_ID_HEAD_RE.match(label) \
                    and not _row_has_same_type_id(text, m.start(), m.end(), kind):
                no_id.append((md.relative_to(docs).as_posix(), label[:50]))
    out: List[str] = []
    if bad_anchor:
        out.append(f"⚠ якоря ссылок: {len(bad_anchor)} не совпадают с заголовками цели "
                   "(якорь строится как в GitLab: нижний регистр, без знаков, пробел — дефис, "
                   "повторные дефисы остаются: «API ↔ SRS» → «#api--srs»; якорь со схлопнутыми "
                   "дефисами в GitLab не работает):")
        out.extend(f"   {rel} → {t}" for rel, t in bad_anchor[:15])
        if len(bad_anchor) > 15:
            out.append(f"   … ещё {len(bad_anchor) - 15}")
    if no_id:
        out.append(f"⚠ ссылки на карточку вызова, контроля, платформенной функции или "
                   f"экранной формы без ID в тексте: {len(no_id)} (conventions §5: всегда "
                   f"«ID + название»):")
        out.extend(f"   {rel}: [{lab}]" for rel, lab in no_id[:15])
        if len(no_id) > 15:
            out.append(f"   … ещё {len(no_id) - 15}")
    return out


def check_relative_links(docs: Path) -> Tuple[List[str], bool]:
    """Относительные ссылки документов комплекта ведут на существующие
    файлы или каталоги; якоря и внешние адреса не проверяются; блоки кода
    вырезаются (в них ссылки — иллюстрации)."""
    broken, total = relative_links_broken(docs)
    if not broken:
        return ([f"относительные ссылки: {total} ведут на существующие "
                 "файлы ✓"] if total else []), True
    rep = [f"✗ битые относительные ссылки: {len(broken)} из {total} "
           "(цели нет — читатель и агент теряют переход):"]
    rep.extend(f"   {rel} → {tgt}" for rel, tgt in broken[:20])
    if len(broken) > 20:
        rep.append(f"   … ещё {len(broken) - 20}")
    return rep, False


def relative_links_broken(docs: Path) -> Tuple[List[Tuple[str, str]], int]:
    """(битые ссылки (файл, цель) полным перечнем, всего ссылок) — данные сторожа
    check_relative_links; полный перечень читает и гейт переноса при сравнении с базой
    (отчёт сторожа усечён до 20 строк; 12.12.2026)."""
    broken: List[Tuple[str, str]] = []
    total = 0
    for md in _kit_md(docs):
        try:
            text = _fs.read_text(md, encoding="utf-8", errors="replace")
        except OSError:
            continue
        text = blank_code(text)
        for m in _MD_LINK_RE.finditer(text):
            raw_t = m.group(2).strip()
            if not raw_t or raw_t.startswith("#") or "://" in raw_t \
                    or raw_t.startswith(("mailto:", "<")):
                continue
            tgt = unquote(raw_t).split("#", 1)[0].replace("\\", "/")
            if not tgt:
                continue
            total += 1
            try:
                rp = (md.parent / Path(tgt)).resolve()
            except OSError:
                broken.append((md.relative_to(docs).as_posix(), raw_t))
                continue
            if not rp.exists():
                broken.append((md.relative_to(docs).as_posix(), raw_t))
    return broken, total


def check_bare_entity_mentions(docs: Path) -> List[str]:
    """Голые атрибутные обращения «Название.<Атрибут>» к сущностям
    реестра ID без ссылки на карточку (решение владельца 2026-08-29,
    README SCR-CL-01: «Клиент Банка.<Краткое наименование>» голым
    текстом при существующей EXT-002 в комплекте).

    Матчинг — по НАИМЕНОВАНИЯМ реестра ID матрицы, не по тегам [XX]:
    теги в титулах Confluence — частая рекомендация, не требование
    (платформенные страницы почти без них), теговый сторож упоминаний
    этот класс не видит. Флагается только обращение к атрибуту
    («Название.<…>») — место, где ссылка на модель данных обязательна;
    прочие голые упоминания имён не флагаются (шум: имена встречаются
    в каждом абзаце). ⚠-сигнал, вердикт не трогает — оформление ссылок
    закрывается дозаходом.

    Нормативная форма записи атрибута «Имя.«Атрибут»» (техбук §7) — тот же
    принцип: имя сущности реестра без ссылки, за ним обращение к атрибуту
    (постановка 2026-11-19: после замены скобок в карточке сторож молчал
    при голых обращениях). Для неё вне счёта код (блоки и inline) и
    дословные литералы в "…"; строковая константа формулы в одинарных
    кавычках без «» ('"') границей литерала не считается. Форма «Имя.<…>»
    считается прежним порядком."""
    matrix = docs / "traceability-matrix.md"
    if not matrix.exists():
        return []
    text = _fs.read_text(matrix, encoding="utf-8", errors="replace")
    m = re.search(r"^#{1,3}\s.*Реестр ID\s*$", text, re.M)
    names: dict = {}
    for ln in (text[m.end():] if m else "").splitlines():
        cells = table_cells(ln)
        if len(cells) < 3 or not re.fullmatch(r"[A-Z]+-[\w.]+", cells[0]):
            continue
        name = re.sub(r"^\[[^\]]+\]\s*", "", cells[1]).strip()
        # короткие/односложные имена — шум («Фильтр», «Заявка»)
        if len(name) >= 10 and " " in name:
            names[name.lower()] = cells[0]
    if not names:
        return []
    report: List[str] = []
    for p in _kit_md(docs):
        if p == matrix:
            continue
        body = _fs.read_text(p, encoding="utf-8", errors="replace")
        # ссылки вырезаются целиком: ярлык со ссылкой — оформлено верно
        bare = re.sub(r"\[[^\]]*\]\([^)]*\)", " ", body)
        hits: dict = {}
        for am in re.finditer(r"([^\n<>|]{3,80}?)\.<", bare):
            cand = am.group(1).strip().lower()
            for name, rid in names.items():
                if cand.endswith(name):
                    hits[name] = hits.get(name, 0) + 1
                    break
        # «Имя.«Атрибут»»: блоки кода — до ссылок, константы и литералы — после
        bare_q = re.sub(r"\[[^\]]*\]\([^)]*\)", " ", blank_code(body))
        bare_q = _BARE_LIT_RE.sub(" ", _BARE_SQ_CONST_RE.sub(" ", bare_q))
        hits_q: dict = {}
        for am in re.finditer(r"([^\n<>|«»]{3,80}?)\.«", bare_q):
            cand = am.group(1).strip().lower()
            for name, rid in names.items():
                if cand.endswith(name):
                    hits_q[name] = hits_q.get(name, 0) + 1
                    break
        for name, cnt in sorted(hits.items()):
            report.append(
                f"⚠ {p.relative_to(docs)}: голое обращение "
                f"«{name}.<…>» ×{cnt} — карточка {names[name]} есть в "
                "реестре, обращение к атрибуту оформляется ссылкой")
        for name, cnt in sorted(hits_q.items()):
            report.append(
                f"⚠ {p.relative_to(docs)}: голое обращение "
                f"{name}.«…» ×{cnt} — карточка {names[name]} есть в "
                "реестре, обращение к атрибуту оформляется ссылкой")
    return report


# дословный литерал "…", inline-код и строковая константа формулы в одинарных
# кавычках ('"', ', "'): кавычка внутри константы — данные, не граница литерала
_BARE_LIT_RE = re.compile(r'"[^"\n]*"|`[^`\n]*`')
_BARE_SQ_CONST_RE = re.compile(r"'[^'\n<>«»]*'")


_ENT_FILE_RE = re.compile(r"^(ent(?:-[a-z]{1,4})?-\d+(?:\.\d+)?)[-.]", re.I)


_NAMED_LINK_SKIP = {"readme.md", "dictionaries.md"} | _SERVICE_FILES


# тег сервиса в начале текста ссылки, экранированный или нет:
# `\[КК_ВК\] Название` / `[КК_ВК] Название`
_TAGGED_NAME_RE = re.compile(r"^\\?\[[^\[\]\\\n]{2,14}\\?\]\s*\S")


def named_entity_link_findings(text: str, fname: str) -> List[Tuple[str, str, int, bool]]:
    """(вид, ENT-ID, число мест, есть полная ссылка) находок ссылок на сущности в тексте
    карточки с именем файла `fname`. Вид `named` — ссылка названием без ID, которой не
    предшествует полная `[ENT-NNN <название>]` (или дословное наименование источника с
    тегом); вид `short` — короткая `[ENT-NNN]` раньше полной ссылки с ID. Число мест — сколько
    таких ссылок. Считается от текста как есть: тем же счётом пользуется сторож роста
    `delta_report --check` (карточка до захода против карточки после). Правила — в
    `check_named_entity_links`."""
    if fname.lower() in _NAMED_LINK_SKIP:
        return []
    body = blank_code(text)   # примеры кода
    first_full: Dict[str, int] = {}
    first_full_id: Dict[str, int] = {}
    named: Dict[str, List[int]] = {}
    short: Dict[str, List[int]] = {}
    for m in _MD_LINK_RE.finditer(body):
        label, target = m.group(1).strip(), m.group(2)
        if "://" in target:                    # карточка чужого репозитория
            continue
        target_name = unquote(target.split("#", 1)[0]).replace("\\", "/")
        target_name = target_name.rsplit("/", 1)[-1]
        fm = _ENT_FILE_RE.match(target_name)
        if not fm or target_name.lower() == fname.lower():
            continue
        ent_id = fm.group(1).upper()
        if label.lower().endswith(".md"):      # ссылка именем файла
            continue
        if re.search(rf"(?<![\w-]){re.escape(ent_id)}(?![\w-])", label):
            rest = re.sub(re.escape(ent_id), "", label)
            if len(re.sub(r"[\W_]+", "", rest)) >= 3:
                first_full.setdefault(ent_id, m.start())
                first_full_id.setdefault(ent_id, m.start())
            else:
                short.setdefault(ent_id, []).append(m.start())
        elif _TAGGED_NAME_RE.match(label):
            # дословное имя источника с тегом — полноценное упоминание
            first_full.setdefault(ent_id, m.start())
        else:
            named.setdefault(ent_id, []).append(m.start())
    out: List[Tuple[str, str, int, bool]] = []
    for ent_id, poss in sorted(named.items()):
        full_at = first_full.get(ent_id)
        early = [x for x in poss if full_at is None or x < full_at]
        if early:
            out.append(("named", ent_id, len(early), full_at is not None))
    for ent_id, poss in sorted(short.items()):
        full_at = first_full_id.get(ent_id)
        early = [x for x in poss if full_at is None or x < full_at]
        if early:
            out.append(("short", ent_id, len(early), full_at is not None))
    return out


def check_named_entity_links(docs: Path) -> List[str]:
    """Ссылки на сущности ENT названием без ID: в документе должна быть
    более ранняя полная ссылка `[ENT-NNN <название>]` на ту же цель либо
    ссылка с дословным наименованием источника с тегом сервиса.

    Абсолютный адрес (цель с «://») вне проверки: карточка другого
    сервиса, номер ENT — из чужого пространства ID (постановка 2026-11-10,
    п. 1; так же, как в `check_relative_links`).

    Короткая ссылка `[ENT-NNN]` (подпись — ID без названия, в том числе в
    записи атрибута `[ENT-NNN](…).«Атрибут»`) требует более ранней полной
    ссылки `[ENT-NNN <название>]` с ID; дословное имя с тегом её не
    заменяет (норма владельца 2026-11-10, п. 4). Для ссылки-названия без
    ID имя с тегом по-прежнему засчитывается."""
    report: List[str] = []
    for p in _kit_md(docs):
        if p.name.lower() in _NAMED_LINK_SKIP:
            continue
        body = _fs.read_text(p, encoding="utf-8", errors="replace")
        rel = p.relative_to(docs)
        for kind, ent_id, n, has_full in named_entity_link_findings(body, p.name):
            if kind == "named" and not has_full:
                report.append(
                    f"⚠ {rel}: ссылка на {ent_id} названием без ID "
                    f"×{n}, а полной ссылки `[{ent_id} <название>]` "
                    "(или дословного наименования источника с тегом) в "
                    "документе нет — первое упоминание сущности "
                    "оформляется полной ссылкой с ID")
            elif kind == "named":
                report.append(
                    f"⚠ {rel}: ссылка на {ent_id} названием без ID стоит "
                    f"раньше полной ссылки `[{ent_id} <название>]` — "
                    "полная ссылка с ID ставится при первом упоминании")
            else:
                report.append(
                    f"⚠ {rel}: короткая ссылка на {ent_id} раньше полной "
                    f"`[{ent_id} <название>]` ×{n}"
                    + ("" if not has_full else ", полная ссылка стоит ниже")
                    + " — дословное имя с тегом полную ссылку с ID не заменяет; "
                    "короткая `[ENT-NNN]` допустима после полной")
    return report
