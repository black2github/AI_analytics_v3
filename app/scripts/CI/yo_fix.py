# app/scripts/CI/yo_fix.py
#
# Исправление буквы «ё» в комплекте ядром платформы (К-02, решения владельца 12.12.2026). Гейт
# переноса проверку «ё» только читает (ключ --yo); правит эта утилита.
#
# НАХОДКИ — от ядра копии скрипта платформы (platform_yo.yo_findings: validate() скрипта копии,
# словарь копии). Набор файлов равен набору гейта с --yo: комплект собирается во временный
# каталог тем же stage_kit гейта (без sources/, sandbox/, prompts/, точечных каталогов и
# служебных файлов миграции; рядом лежащий nfr/ — как у гейта), каталоги людей по раскладке
# (--layout) и корневой tasks/ исключает обвязка. Вход — рабочее дерево комплекта: утилита
# правит файлы на диске.
#
# ПОЗИЦИЯ ЗАМЕНЫ. Ядро отдаёт строку и слово, но не позицию. Своих правил маскирования нет:
# место-кандидат принимается, только если после замены scan_line ядра по этой строке даёт на
# одну находку меньше (блоки кода, код в строке, адреса ссылок, технические строки и пометки
# yo-exact ядро пропускает само). Не подтвердилось — «позиция не определена»: не правится,
# идёт перечнем. E_RUSSIAN_YO_EXCEPTION (неверная пометка yo-exact) и неразобранные файлы не
# правятся никогда. В OpenAPI/AsyncAPI правятся только человекочитаемые поля, которые назвало
# ядро (structured_findings).
#
# ТЕКСТ В КАВЫЧКАХ (порядок владельца 12.12): --fix правит вне кавычек; находки внутри кавычек
# выводятся перечнем по файлам с фрагментом в кавычках целиком — человек помечает
# `<!-- yo-exact: {"text":…,"reason":…} -->` те, что обязаны остаться; --fix --quoted правит
# остальное (помеченные ядро не называет). Кавычки — норма platform_yo.quote_spans.
#
# НАЗВАНИЕ КАРТОЧКИ. Поле title верхнего уровня шапки .md — дословное наименование главной
# страницы-источника (create-artifact.md, «Порядок», шаг 1): буквой «ё» не правится никогда
# (решение владельца 12.12), ключа для его правки нет. Находки в нём — отдельный счёт и перечень,
# на код возврата не влияют. summary, description шапки и title в OpenAPI/AsyncAPI — обычный
# текст, правятся.
#
# ЯКОРЯ. Исправленное слово в заголовке меняет его якорь (правило GitLab, kitcheck.md.gitlab_slug):
# все ссылки комплекта на этот якорь, в том числе из файлов без находок, исправляются тем же
# запуском. Ссылки на якорь извне комплекта не лечатся — число таких заголовков печатается.
#
# НЕ ТРОГАЕТ имена файлов, содержимое блоков кода, корневой tasks/, sources/, sandbox/. Сохраняет
# байты: кодировку, переводы строк, BOM; файл без правок не перезаписывается. Без --fix ничего
# не пишет.
#
# Запуск:
#   python yo_fix.py --docs <корень комплекта> [--layout <yaml>] [--fix [--quoted]]
#                    [--report <файл.md>]
# Код возврата (находки в title шапки не в счёт): без --fix — 0, если находок нет, иначе 1. С --fix — по повторному счёту: 0, если
# не осталось находок вне кавычек (с --quoted — ни одной находки), иначе 1. 2 — ошибка.

import argparse
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))  # каталог утилит прибора
import platform_yo as pyo  # noqa: E402
import transfer_gate as tg  # noqa: E402
from kitcheck.md import _MD_LINK_RE, code_line_flags, collapsed_anchor, gitlab_slug  # noqa: E402

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


# --- сборка набора файлов, как у гейта ------------------------------------------------

class Kit:
    """Комплект, собранный во временный каталог тем же правилом, что у гейта, и отображение
    путей сборки на файлы рабочего дерева."""

    def __init__(self, docs: Path, tmp: Path):
        self.docs = docs.resolve()
        self.staged = tmp / "kit"
        self.staged.mkdir(parents=True)
        tg.stage_kit(self.docs, self.staged)
        nfr = tg.stage_nfr(self.docs, self.staged)
        self.nfr_sibling = bool(nfr and nfr[0] == "перенесён")
        r = subprocess.run(["git", "-C", str(self.staged), "init", "-q"], capture_output=True)
        if r.returncode != 0:
            raise RuntimeError("git init временной сборки: "
                               + r.stderr.decode("utf-8", "replace").strip()[:200])

    def orig(self, rel: str) -> Path:
        if self.nfr_sibling and rel.split("/", 1)[0] == "nfr":
            return self.docs.parent / rel
        return self.docs / rel

    def md_files(self) -> List[str]:
        return sorted(p.relative_to(self.staged).as_posix() for p in self.staged.rglob("*.md")
                      if ".git" not in p.relative_to(self.staged).parts)


def collect(docs: Path, layout: Optional[Path], platform_dir: Path = pyo.PLATFORM_DIR
            ) -> Tuple[List[pyo.YoFinding], List[str]]:
    """Находки «ё» рабочего дерева комплекта и перечень его .md (пути от корня сборки)."""
    with tempfile.TemporaryDirectory(prefix="yo-fix-") as tmp:
        kit = Kit(docs, Path(tmp))
        found = pyo.yo_findings(kit.staged, layout, platform_dir, ref=None)
        return found, kit.md_files()


# --- исправление ---------------------------------------------------------------------

def _decode(raw: bytes) -> str:
    return raw.decode("utf-8")


def apply_line_fixes(text: str, fixes: Dict[int, List[Tuple[int, int, str]]]) -> str:
    """Замены по строкам (номер с 1; позиции — в строке без перевода строки). Переводы строк
    и прочие байты сохраняются: строки делятся так же, как у ядра (splitlines)."""
    parts = text.splitlines(keepends=True)
    for ln, edits in fixes.items():
        s = parts[ln - 1]
        for start, end, rep in sorted(edits, reverse=True):
            s = s[:start] + rep + s[end:]
        parts[ln - 1] = s
    return "".join(parts)


def heading_anchors(text: str) -> List[Tuple[int, str]]:
    """(номер строки с 1, якорь GitLab) заголовков вне блоков кода, с суффиксами повторов."""
    lines = text.splitlines()
    seen: Dict[str, int] = {}
    out = []
    for i, (ln, in_code) in enumerate(zip(lines, code_line_flags(lines)), 1):
        if in_code:
            continue
        m = _HEADING_RE.match(ln)
        if m:
            sl = gitlab_slug(m.group(2))
            n = seen.get(sl, 0)
            seen[sl] = n + 1
            out.append((i, sl if n == 0 else f"{sl}-{n}"))
    return out


def anchor_changes(before: str, after: str) -> Dict[str, str]:
    """Старый якорь → новый для заголовков, чей якорь изменился правкой (по порядку)."""
    a, b = heading_anchors(before), heading_anchors(after)
    out = {x[1]: y[1] for x, y in zip(a, b) if x[1] != y[1]}
    # ссылка в прежней форме якоря (повторные дефисы схлопнуты) получает верный якорь, если такой
    # формы нет среди якорей файла
    known = {x[1] for x in a}
    for old, new in list(out.items()):
        if collapsed_anchor(old) not in known:
            out.setdefault(collapsed_anchor(old), new)
    return out


def rewrite_anchor_links(text: str, here: str, changes: Dict[str, Dict[str, str]]) -> Tuple[str, int]:
    """Ссылки файла `here` (путь от корня сборки) на изменённые якоря → новые якоря."""
    lines = text.splitlines(keepends=True)
    flags = code_line_flags([l.rstrip("\r\n") for l in lines])
    n = 0
    base = here.rsplit("/", 1)[0] if "/" in here else ""
    for i, (ln, in_code) in enumerate(zip(lines, flags)):
        if in_code or "#" not in ln:
            continue

        def sub(m: "re.Match[str]") -> str:
            nonlocal n
            raw = m.group(2)
            if "://" in raw or raw.startswith(("mailto:", "<")) or "#" not in raw:
                return m.group(0)
            path_raw, _, frag_raw = raw.partition("#")
            path_part = unquote(path_raw).replace("\\", "/")
            target = _norm_rel(f"{base}/{path_part}" if base and path_part else path_part or here)
            new = changes.get(target, {}).get(unquote(frag_raw).lower())
            if new is None:
                return m.group(0)
            n += 1
            frag = quote(new, safe="-_") if "%" in frag_raw else new
            return m.group(0).replace(raw, f"{path_raw}#{frag}", 1)
        lines[i] = _MD_LINK_RE.sub(sub, ln)
    return "".join(lines), n


def _norm_rel(path: str) -> str:
    out: List[str] = []
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if out:
                out.pop()
            continue
        out.append(part)
    return "/".join(out)


def fix_kit(docs: Path, layout: Optional[Path], quoted: bool,
            platform_dir: Path = pyo.PLATFORM_DIR) -> dict:
    """Исправить находки (вне кавычек; с quoted — и внутри) и ссылки на изменённые якоря."""
    with tempfile.TemporaryDirectory(prefix="yo-fix-") as tmp:
        kit = Kit(docs, Path(tmp))
        found = pyo.yo_findings(kit.staged, layout, platform_dir, ref=None)
        md_files = kit.md_files()
        places = {pyo.OUTSIDE, pyo.INSIDE} if quoted else {pyo.OUTSIDE}
        by_file: Dict[str, Dict[int, List[Tuple[int, int, str]]]] = defaultdict(lambda: defaultdict(list))
        for f in found:
            if f.code == pyo.MISSING and f.place in places and f.fix and not _title(f):
                by_file[f.path][f.line].append(f.fix)
        new_text: Dict[str, str] = {}
        changes: Dict[str, Dict[str, str]] = {}
        fixed = 0
        for rel, fixes in by_file.items():
            old = _decode(kit.orig(rel).read_bytes())
            new = apply_line_fixes(old, fixes)
            fixed += sum(len(v) for v in fixes.values())
            new_text[rel] = new
            if rel.lower().endswith(".md"):
                ch = anchor_changes(old, new)
                if ch:
                    changes[rel] = ch
        links = 0
        if changes:
            for rel in md_files:
                text = new_text.get(rel)
                if text is None:
                    text = _decode(kit.orig(rel).read_bytes())
                out, n = rewrite_anchor_links(text, rel, changes)
                if n:
                    new_text[rel] = out
                    links += n
        written = []
        for rel, text in sorted(new_text.items()):
            p = kit.orig(rel)
            data = text.encode("utf-8")
            if p.read_bytes() != data:
                p.write_bytes(data)
                written.append(rel)
        return {"fixed": fixed, "files": written, "anchors": sum(len(v) for v in changes.values()),
                "anchor_files": len(changes), "links": links}


# --- отчёт ---------------------------------------------------------------------------

def report_lines(found: List[pyo.YoFinding], title: str) -> List[str]:
    s = pyo.summary(found)
    a = s["all"]
    out = [f"## {title}", "",
           f"Находок ядра {a['total']}: пропусков «ё» {a[pyo.MISSING]} — вне кавычек "
           f"{a[pyo.OUTSIDE]}, внутри кавычек {a[pyo.INSIDE]}, позиция не определена "
           f"{a[pyo.UNKNOWN]}; неверных пометок yo-exact {a[pyo.EXCEPTION]}; файлов не разобрано "
           f"{a[pyo.UNCHECKED]}; файлов с находками {len(s['files'])}. Из всех пропусков "
           f"{pyo.TITLE} — {a[pyo.TITLE]} в {s['title_files']} файлах: не правится — дословное "
           "наименование страницы-источника. Каталог tasks/ не проверяется.", ""]
    if not found:
        return out
    per: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for f in found:
        per[f.path][f.place if f.code == pyo.MISSING else f.code] += 1
    out += ["### По файлам", "", "| Файл | Вне кавычек | Внутри кавычек | Позиция не определена "
            "| Прочее |", "|---|---|---|---|---|"]
    for path in sorted(per):
        c = per[path]
        other = c.get(pyo.EXCEPTION, 0) + c.get(pyo.UNCHECKED, 0)
        out.append(f"| `{path}` | {c.get(pyo.OUTSIDE, 0)} | {c.get(pyo.INSIDE, 0)} | "
                   f"{c.get(pyo.UNKNOWN, 0)} | {other} |")
    out.append("")
    titles = [f for f in found if _title(f)]
    if titles:
        out += [f"### {pyo.TITLE[0].upper() + pyo.TITLE[1:]} — не правится: дословное "
                "наименование страницы-источника", ""]
        out += _grouped(titles, lambda f: f"строка {f.line}: {f.detail.rsplit(' (', 1)[0]} "
                                          f"[{f.place}]")
    inside = [f for f in found if f.code == pyo.MISSING and f.place == pyo.INSIDE
              and not _title(f)]
    if inside:
        out += ["### Внутри кавычек — пометить yo-exact то, что обязано остаться", "",
                "Имя метода другой системы, название страницы источника, официальное название — "
                "пометка `<!-- yo-exact: {\"text\":\"…\",\"reason\":\"…\"} -->` в той же строке; "
                "остальное исправит `yo_fix.py --fix --quoted`.", ""]
        out += _grouped(inside, lambda f: f"строка {f.line}: {f.quoted} — "
                                          f"{f.detail.rsplit(' (', 1)[0]}")
    rest = [f for f in found if f.code != pyo.MISSING or (f.place == pyo.UNKNOWN and not _title(f))]
    if rest:
        out += ["### Не правится утилитой — разобрать вручную", ""]
        out += _grouped(rest, lambda f: f"строка {f.line}: {f.code} — {f.detail}")
    return out


_title = pyo.is_title


def _grouped(items: List[pyo.YoFinding], fmt) -> List[str]:
    out: List[str] = []
    by: Dict[str, List[pyo.YoFinding]] = defaultdict(list)
    for f in items:
        by[f.path].append(f)
    for path in sorted(by):
        out.append(f"- `{path}`")
        out += [f"  - {fmt(f)}" for f in sorted(by[path], key=lambda f: f.line)]
    out.append("")
    return out


def anchors_at_risk(found: List[pyo.YoFinding], docs: Path, quoted: bool) -> int:
    """Заголовки, якорь которых изменит исправление (внешние ссылки на них не лечатся)."""
    places = {pyo.OUTSIDE, pyo.INSIDE} if quoted else {pyo.OUTSIDE}
    n = 0
    lines_cache: Dict[str, List[str]] = {}
    seen = set()
    for f in found:
        if (f.code != pyo.MISSING or f.place not in places or _title(f)
                or not f.path.lower().endswith(".md")):
            continue
        if (f.path, f.line) in seen:
            continue
        if f.path not in lines_cache:
            try:
                lines_cache[f.path] = (docs / f.path).read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                lines_cache[f.path] = []
        lines = lines_cache[f.path]
        if 1 <= f.line <= len(lines) and _HEADING_RE.match(lines[f.line - 1]):
            seen.add((f.path, f.line))
            n += 1
    return n


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Исправление буквы «ё» ядром платформы AI Factory")
    ap.add_argument("--docs", required=True, type=Path, help="корень комплекта (как --src/--docs гейта)")
    ap.add_argument("--layout", type=Path, default=None,
                    help="docs-structure.yaml проекта (каталоги людей; прежнее имя — "
                         "docs-kit-layout.yaml) — как у гейта")
    ap.add_argument("--fix", action="store_true", help="исправить находки вне кавычек")
    ap.add_argument("--quoted", action="store_true", help="с --fix — исправить и внутри кавычек")
    ap.add_argument("--report", type=Path, default=None, help="записать перечень в markdown-файл")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.quoted and not a.fix:
        print("✗ --quoted действует только вместе с --fix")
        return 2
    docs = a.docs.resolve()
    if not docs.is_dir():
        print(f"✗ не каталог: {docs}")
        return 2
    try:
        found, _md = collect(docs, a.layout)
        lines = [f"# Буква «ё»: {docs.name}", ""]
        lines += report_lines(found, "До исправления" if a.fix else "Находки")
        risk = anchors_at_risk(found, docs, a.quoted)
        lines += [f"Заголовков, якорь которых {'изменился' if a.fix else 'изменит исправление'}: "
                  f"{risk} — ссылки на них из комплекта исправляются, внешние ссылки вне комплекта "
                  "не лечатся.", ""]
        rc = 0 if not [f for f in found if not _title(f)] else 1
        if a.fix:
            res = fix_kit(docs, a.layout, a.quoted)
            lines += ["## Исправление", "",
                      f"Исправлено находок {res['fixed']} ({'вне и внутри кавычек' if a.quoted else 'вне кавычек'}); "
                      f"файлов записано {len(res['files'])}; изменённых якорей {res['anchors']} в "
                      f"{res['anchor_files']} файлах; ссылок на них исправлено {res['links']}.", ""]
            after, _md = collect(docs, a.layout)
            lines += report_lines(after, "После исправления")
            left = [f for f in after if quoted_left(f, a.quoted)]
            rc = 0 if not left else 1
    except Exception as e:  # noqa: BLE001
        print(f"✗ yo_fix не отработал: {e!r}")
        return 2
    for ln in lines:
        print(ln)
    if a.report is not None:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        a.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"i перечень записан: {a.report}")
    return rc


def quoted_left(f: pyo.YoFinding, quoted: bool) -> bool:
    """Находка, которая после --fix (с quoted — после --fix --quoted) должна была уйти; title
    шапки не правится и в счёт не входит."""
    if _title(f):
        return False
    if quoted:
        return True
    return not (f.code == pyo.MISSING and f.place == pyo.INSIDE)


if __name__ == "__main__":
    sys.exit(main())
