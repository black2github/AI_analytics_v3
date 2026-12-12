# app/scripts/CI/structural_facts.py
#
# Сторож реестра структурных фактов канона (решение владельца 2026-10-06:
# один дом у факта, сигнатура, список потребителей под сторожем).
#
# Повод: при смене модели «контракты API живут в docs/api/» руководитель
# насчитал десять мест, поиск по тексту дал около тридцати. Факт живёт
# в каноне не одной нормой, а десятками формулировок; где ещё он записан,
# узнаётся только поиском — и поиск делают не всегда. Этот сторож делает
# поиск всегда: реестр `_meta/structural-facts.md` держит у каждого
# факта дом, текстовые сигнатуры и список файлов-потребителей, а
# проверка ищет сигнатуры по всему канону и сверяет с реестром.
#
# Реестр существует ТОЛЬКО со сторожем: список потребителей не ведётся
# руками, а проверяется полнотекстовым поиском при каждом прогоне,
# поэтому полон по построению. Частичность допустима: факт вне реестра
# — как раньше (поиск руками), факт в реестре защищён целиком.
#
# Формат записи реестра (markdown, разбирается этим модулем):
#
#   ## SF-01. <название факта>
#   - Факт: <формулировка в одну-две строки>
#   - Дом: <путь от корня репозитория> [; <путь>]
#   ```сигнатуры
#   api-specification
#   docs/api/
#   ```
#   ```потребители
#   _meta/ai-sdlc.md
#   _meta/skills/create-docs-readme.md
#   ```
#   ```вне-учёта
#   _meta/references/*
#   ```
#
# Запись цепочки файлов шагов (2026-12-12) несёт ещё блок
# ```цепочка (пути файлов от корня репозитория по одному в строке, в
# порядке шагов) и две строки рядом:
#
#   - Предел строк: 120
#   - Оглавление: _meta/ide-wrappers/skills/change/SKILL.md
#
# Сигнатура — буквальная подстрока (регистр важен), по одной в строке.
# Потребители и дом — пути от корня репозитория. «Вне учёта» — шаблоны
# fnmatch для файлов, где сигнатура законна, но файл не потребитель
# нормы (чужие материалы, снимки).
#
# Что проверяется, по каждому факту:
#   • файл в зоне сканирования с сигнатурой, не названный ни домом, ни
#     потребителем, ни «вне учёта» — ⚠ «вне реестра» (тот самый
#     тридцать первый файл);
#   • дом или потребитель, в котором ни одной сигнатуры нет, — ⚠
#     «сигнатур больше не содержит» (запись протухла);
#   • дом или потребитель, которого нет на диске, — ⚠ «файла нет».
# Сторож не отличает норму от упоминания — это ревью; он лишь не даёт
# местам размножаться незаметно.
#
# Цепочка файлов шагов (только для записи с блоком «цепочка»): слабая
# модель читает короткий файл шага целиком и идёт к следующему по
# разделу «## Дальше» в его конце. Цепочка держится на свойствах формы,
# они и сверяются (содержание шагов — нет):
#   • файл блока есть на диске;
#   • в папке файлов блока нет других `step-*.md` (шаг вне цепочки);
#   • файл не длиннее предела строк записи (предел — из реестра, не из
#     кода);
#   • раздел «## Дальше» есть и он последний раздел второго уровня;
#     в нём названо имя следующего файла блока, в последнем файле имени
#     файла шага нет;
#   • оглавление называет имя каждого файла блока и не называет других
#     `step-*.md`.
# Строки «Предел строк» и «Оглавление» без блока — ⚠ (имя блока
# опечатано — цепочка без сверки).
#
# Зона сканирования: `_meta/`, `AGENTS.md`, `README.md`, `.cursor/`,
# `.claude/`; текстовые файлы (.md .mdc .py .json .bat .yaml .yml .txt).
# Комплекты (`output/`, `sources/`) — не нормы, не сканируются.
#
# Использование:
#   python -m app.scripts.CI.structural_facts --repo <корень канона> [--strict]
# Код возврата: 0 — ⚠ нет (или не --strict); 1 — есть ⚠ при --strict;
# 2 — реестр не найден или не разобран.
import argparse
import fnmatch
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REGISTRY_REL = Path("_meta") / "structural-facts.md"
SCAN_ROOTS = ("_meta", ".cursor", ".claude")
SCAN_FILES = ("AGENTS.md", "README.md")
TEXT_SUFFIXES = {".md", ".mdc", ".py", ".json", ".bat", ".yaml", ".yml", ".txt"}

_FACT_HEAD_RE = re.compile(r"^##\s+(SF-\d+)\.\s*(.+?)\s*$", re.M)
_HOME_RE = re.compile(r"^-\s*Дом:\s*(.+?)\s*$", re.M)
_BLOCK_RE = re.compile(r"^```(сигнатуры|потребители|вне-учёта|цепочка)[ \t]*\n(.*?)^```[ \t]*$",
                       re.M | re.S)
_LIMIT_RE = re.compile(r"^-\s*Предел строк:\s*(.*?)\s*$", re.M)
_TOC_RE = re.compile(r"^-\s*Оглавление:\s*(.*?)\s*$", re.M)
# Имя файла шага в тексте: `step-…md` целиком, не часть другого имени.
_STEP_NAME_RE = re.compile(r"(?<![\w.-])step-[\w.-]*?\.md(?![\w-])")
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_H2_RE = re.compile(r"^##\s+(.+?)\s*#*\s*$")
NEXT_HEAD = "Дальше"


@dataclass
class Fact:
    sid: str
    title: str
    homes: List[str] = field(default_factory=list)
    signatures: List[str] = field(default_factory=list)
    consumers: List[str] = field(default_factory=list)
    excluded: List[str] = field(default_factory=list)
    chain: Optional[List[str]] = None     # None — блока «цепочка» нет
    chain_limit: Optional[str] = None     # строка «Предел строк» как есть
    chain_toc: Optional[str] = None       # строка «Оглавление»: путь


def parse_registry(text: str) -> List[Fact]:
    """Записи реестра по заголовкам `## SF-NN.`; блоки — до следующей записи."""
    heads = list(_FACT_HEAD_RE.finditer(text))
    facts: List[Fact] = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = text[m.end():end]
        f = Fact(sid=m.group(1), title=m.group(2))
        hm = _HOME_RE.search(body)
        if hm:
            f.homes = [_strip_path(p) for p in hm.group(1).split(";") if p.strip()]
        for bm in _BLOCK_RE.finditer(body):
            items = [ln.strip() for ln in bm.group(2).splitlines() if ln.strip()
                     and not ln.strip().startswith("#")]
            kind = bm.group(1)
            if kind == "сигнатуры":
                f.signatures = items
            elif kind == "потребители":
                f.consumers = [_strip_path(p) for p in items]
            elif kind == "цепочка":
                f.chain = [_strip_path(p) for p in items]
            else:
                f.excluded = [_strip_path(p) for p in items]
        lm = _LIMIT_RE.search(body)
        if lm:
            f.chain_limit = lm.group(1)
        tm = _TOC_RE.search(body)
        if tm:
            f.chain_toc = _strip_path(tm.group(1))
        facts.append(f)
    return facts


def _strip_path(p: str) -> str:
    """Путь из реестра: без обратных кавычек, в прямых слэшах; хвост
    в скобках («(§2, §5.2)») — пояснение, не часть пути."""
    p = p.strip().split(" (", 1)[0].split("(", 1)[0].strip().strip("`").strip()
    return p.replace("\\", "/")


def scan_files(repo: Path) -> List[Path]:
    out: List[Path] = []
    for name in SCAN_FILES:
        p = repo / name
        if p.is_file():
            out.append(p)
    for root in SCAN_ROOTS:
        d = repo / root
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES \
                    and "__pycache__" not in p.parts:
                out.append(p)
    return out


def _rel(p: Path, repo: Path) -> str:
    return p.relative_to(repo).as_posix()


def _excluded(rel: str, patterns: List[str]) -> bool:
    return any(fnmatch.fnmatch(rel, pat) or rel.startswith(pat.rstrip("*"))
               for pat in patterns)


def _h2_sections(text: str) -> List[Tuple[str, int, int]]:
    """Разделы второго уровня вне блоков кода: (заголовок, начало, конец)
    в номерах строк; конец — начало следующего раздела `##` или конец файла."""
    lines = text.splitlines()
    heads: List[Tuple[str, int]] = []
    fence: Optional[str] = None
    for i, ln in enumerate(lines):
        fm = _FENCE_RE.match(ln)
        if fm:
            mark = fm.group(1)
            if fence is None:
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence) \
                    and not ln.strip()[len(mark):].strip():
                fence = None
            continue
        if fence is None:
            hm = _H2_RE.match(ln)
            if hm:
                heads.append((hm.group(1), i))
    out = []
    for k, (title, start) in enumerate(heads):
        end = heads[k + 1][1] if k + 1 < len(heads) else len(lines)
        out.append((title, start, end))
    return out


def _names_step(text: str) -> List[str]:
    return _STEP_NAME_RE.findall(text)


def _check_chain(f: "Fact", repo: Path) -> Tuple[List[str], str]:
    """(предупреждения, слова о цепочке для строки ✓) по записи с блоком
    «цепочка»; для записи без блока — строки «Предел строк» и «Оглавление»
    без блока дают ⚠, иначе пусто."""
    w: List[str] = []
    if f.chain is None:
        if f.chain_limit is not None or f.chain_toc is not None:
            w.append(f"⚠ {f.sid}: строки «Предел строк» или «Оглавление» есть, блока "
                     "```цепочка нет — цепочка не сверяется: добавить блок либо снять строки")
        return w, ""
    if not f.chain:
        return [f"⚠ {f.sid}: блок ```цепочка пуст — назвать файлы шагов по порядку"], ""
    limit: Optional[int] = None
    if f.chain_limit is None:
        w.append(f"⚠ {f.sid}: у цепочки нет строки «- Предел строк: <число>» — длина "
                 "файлов шагов не сверяется")
    elif not f.chain_limit.isdigit() or int(f.chain_limit) <= 0:
        w.append(f"⚠ {f.sid}: предел строк цепочки «{f.chain_limit}» — не число; длина "
                 "файлов шагов не сверяется")
    else:
        limit = int(f.chain_limit)
    names = [Path(rel).name for rel in f.chain]
    texts: Dict[str, str] = {}
    for rel in f.chain:
        p = repo / rel
        if not p.is_file():
            w.append(f"⚠ {f.sid}: файла цепочки {rel} нет")
            continue
        texts[rel] = p.read_text(encoding="utf-8-sig", errors="replace")
    # шаг вне цепочки: другой step-*.md в папке файлов блока
    chain_set = set(f.chain)
    for d in sorted({(repo / rel).parent for rel in f.chain}):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("step-*.md")):
            rel = _rel(p, repo)
            if rel not in chain_set:
                w.append(f"⚠ {f.sid}: файл шага {rel} вне цепочки — внести в блок "
                         "```цепочка по порядку либо убрать файл")
    longest = 0
    for k, rel in enumerate(f.chain):
        if rel not in texts:
            continue
        text = texts[rel]
        n = len(text.splitlines())
        longest = max(longest, n)
        if limit is not None and n > limit:
            w.append(f"⚠ {f.sid}: файл шага {rel} — {n} строк, предел {limit}: "
                     "сократить или разделить шаг")
        sections = _h2_sections(text)
        nxt = [s for s in sections if s[0] == NEXT_HEAD]
        if not nxt:
            w.append(f"⚠ {f.sid}: в файле шага {rel} нет раздела «## {NEXT_HEAD}» — "
                     "переход к следующему шагу не задан")
            continue
        if sections[-1][0] != NEXT_HEAD:
            w.append(f"⚠ {f.sid}: в файле шага {rel} раздел «## {NEXT_HEAD}» не последний "
                     f"(после него «## {sections[-1][0]}») — перенести в конец файла")
        lines = text.splitlines()
        body = "\n".join("\n".join(lines[s:e]) for _, s, e in nxt)
        named = _names_step(body)
        if k + 1 < len(f.chain):
            if names[k + 1] not in named:
                w.append(f"⚠ {f.sid}: в разделе «## {NEXT_HEAD}» файла {rel} не названо имя "
                         f"следующего файла {names[k + 1]}")
        elif named:
            w.append(f"⚠ {f.sid}: в разделе «## {NEXT_HEAD}» последнего файла {rel} названо "
                     f"имя файла шага {named[0]} — последний шаг никуда не ведёт")
    if f.chain_toc is None:
        w.append(f"⚠ {f.sid}: у цепочки нет строки «- Оглавление: <путь>» — оглавление "
                 "не сверяется")
    else:
        tp = repo / f.chain_toc
        if not tp.is_file():
            w.append(f"⚠ {f.sid}: файла оглавления {f.chain_toc} нет")
        else:
            toc_named = set(_names_step(tp.read_text(encoding="utf-8-sig", errors="replace")))
            for nm in names:
                if nm not in toc_named:
                    w.append(f"⚠ {f.sid}: оглавление {f.chain_toc} не называет файл шага {nm}")
            for nm in sorted(toc_named - set(names)):
                w.append(f"⚠ {f.sid}: оглавление {f.chain_toc} называет файл {nm} вне цепочки")
    lim = f" из {limit}" if limit is not None else ""
    return w, f"; цепочка: файлов {len(f.chain)}, наибольшая длина — {longest}{lim} строк"


def check(repo: Path, registry: Optional[Path] = None
          ) -> Tuple[List[str], bool]:
    """(строки отчёта, ok). ok=False — есть хотя бы одно ⚠."""
    reg = registry or repo / REGISTRY_REL
    if not reg.is_file():
        return [f"⚠ реестр структурных фактов: {reg.as_posix()} не найден"], False
    facts = parse_registry(reg.read_text(encoding="utf-8-sig"))
    if not facts:
        return [f"⚠ реестр структурных фактов: записей `## SF-NN.` не найдено"], False
    files = [p for p in scan_files(repo) if p.resolve() != reg.resolve()]
    texts: Dict[str, str] = {}
    for p in files:
        try:
            texts[_rel(p, repo)] = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    lines: List[str] = []
    ok = True
    for f in facts:
        chain_warn, chain_note = _check_chain(f, repo)
        if not f.signatures:
            lines.append(f"⚠ {f.sid} «{f.title}»: сигнатуры не заданы — проверять нечего")
            lines.extend(chain_warn)
            ok = False
            continue
        listed = set(f.homes) | set(f.consumers)
        hits = {rel for rel, t in texts.items() if any(s in t for s in f.signatures)}
        unlisted = sorted(rel for rel in hits
                          if rel not in listed and not _excluded(rel, f.excluded))
        stale = sorted(rel for rel in listed if rel in texts and rel not in hits)
        missing = sorted(rel for rel in listed if rel not in texts
                         and not (repo / rel).is_file())
        if not (unlisted or stale or missing or chain_warn):
            counted = [rel for rel in hits if not _excluded(rel, f.excluded)]
            lines.append(f"✓ {f.sid} «{f.title}»: сигнатуры в {len(counted)} "
                         f"файлах, все в реестре (дом {len(f.homes)}, "
                         f"потребителей {len(f.consumers)}){chain_note}")
            continue
        ok = False
        for rel in unlisted:
            sig = next(s for s in f.signatures if s in texts[rel])
            lines.append(f"⚠ {f.sid}: сигнатура `{sig}` в файле {rel} — файла нет в "
                         "списке потребителей: внести в реестр либо убрать "
                         "упоминание (норма живёт в доме)")
        for rel in stale:
            lines.append(f"⚠ {f.sid}: потребитель {rel} сигнатур больше не содержит — "
                         "снять из реестра")
        for rel in missing:
            lines.append(f"⚠ {f.sid}: в реестре назван файл {rel}, которого нет")
        lines.extend(chain_warn)
    return lines, ok


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Сторож реестра структурных фактов канона "
                    "(_meta/structural-facts.md): сигнатуры фактов ищутся по "
                    "канону и сверяются со списком потребителей.")
    ap.add_argument("--repo", required=True, help="корень репозитория канона")
    ap.add_argument("--strict", action="store_true",
                    help="код возврата 1 при любом ⚠")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    if not (repo / REGISTRY_REL).is_file():
        print(f"отказ: {REGISTRY_REL.as_posix()} не найден в {repo}")
        return 2
    lines, ok = check(repo)
    for ln in lines:
        print(ln)
    return 0 if ok or not args.strict else 1


if __name__ == "__main__":
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
