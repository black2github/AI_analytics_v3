# app/scripts/CI/platform_sync.py
#
# Утилита ВЛАДЕЛЬЦА: обновление копии скрипта платформы AI Factory в platform/ из клона базы
# знаний платформы (design-knowledge-base, навык artifact-consistency). Решения владельца
# 12.12.2026: копия в каноне побайтная (на уровне блобов git), правок в копии нет; обновляет
# копию утилита, а не человек.
#
# ЧТО КОПИРУЕТ. Из каталога навыка (по умолчанию skills/system-analyst/artifact-consistency/)
# в указанном коммите — через `git show`, рабочее дерево клона не читается и не меняется:
#   scripts/validate_analytics_docs.py, scripts/russian_yo.py, rules/*.yaml,
#   rules/russian-yo.json.
# Кладёт в platform/ побайтно (байты блоба). Происхождение — platform/origin.json: коммит базы
# знаний, дата коммита, версия навыка из SKILL.md, блобы файлов. Файл rules/*.yaml, которого
# в коммите нет, из копии убирается (копия = указанный коммит).
#
# СРАВНЕНИЕ «на уровне блобов»: файл копии равен блобу, если байты совпадают или отличаются
# только переводами строк CRLF при блобе без CRLF (рабочее дерево с core.autocrlf=true — тот же
# блоб). Равный файл не перезаписывается: повторный запуск без изменений ничего не пишет.
#
# Запуск:
#   python platform_sync.py --kb <клон design-knowledge-base> [--ref origin/trunk] [--check]
#                           [--dest <каталог копии, по умолчанию platform/ рядом с утилитой>]
#                           [--skill-dir <каталог навыка> — только этот навык, см. ПРОФИЛИ]
# --check — ничего не пишет; код 1 и перечень файлов, если копия отличается от коммита.
# Коды: 0 — копия равна коммиту (или обновлена), 1 — --check нашёл расхождения,
# 2 — ошибка (нет коммита, нет файла в коммите — без частичной записи).
# Сетевых команд не выполняет: fetch клона базы знаний — отдельное действие.
#
# ПРОФИЛИ НАВЫКОВ (12.12.2026, разовое выравнивание таблиц комплекта). Копия собирается из двух
# навыков базы знаний — оба из одного коммита:
#   artifact-consistency — файлы выше, каталог копии platform/, platform/origin.json (его читает
#                          гейт переноса; формат и место не меняются);
#   manual-writing       — scripts/align_tables.py (выравнивание таблиц, утилита
#                          platform_align.py), каталог копии platform/manual-writing/ со своим
#                          origin.json того же формата.
# Без --skill-dir утилита обновляет и сверяет оба профиля. Сначала читаются файлы всех профилей;
# нет обязательного файла хотя бы в одном — отказ, копия не меняется ни в одном профиле.
# --skill-dir <каталог> — прежний режим: один каталог с составом файлов artifact-consistency.
#
# СТОРОЖ РЕДАКЦИИ КРИТЕРИЕВ (постановка К-06, 12.12.2026). --check читает шапку
# dor/readiness-criteria.md того же коммита базы знаний и сравнивает поля version и date с
# константами гейта переноса (transfer_gate.CRITERIA_VERSION, CRITERIA_DATE): гейт отчитывается
# кодами этого списка, таблица кодов гейта сверяется по каждой новой редакции. Расхождение или
# отсутствие файла — строка ⚠, код выхода --check от неё не меняется. Файл критериев в копию
# platform/ не копируется.

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

SKILL_DIR = "skills/system-analyst/artifact-consistency"
DEFAULT_DEST = Path(__file__).resolve().parent / "platform"
ORIGIN_FILE = "origin.json"
# обязательные файлы копии (пути от каталога навыка); rules/*.yaml — все, сколько есть
FIXED_FILES = ("scripts/validate_analytics_docs.py", "scripts/russian_yo.py",
               "rules/russian-yo.json")


class Profile(NamedTuple):
    name: str
    skill_dir: str          # каталог навыка в базе знаний
    fixed: Tuple[str, ...]  # обязательные файлы (пути от каталога навыка)
    rules_yaml: bool        # плюс все rules/*.yaml коммита (лишние в копии убираются)
    subdir: str             # каталог копии от --dest ('' — сам --dest)


PROFILES = (
    Profile("artifact-consistency", SKILL_DIR, FIXED_FILES, True, ""),
    Profile("manual-writing", "skills/manual-writing", ("scripts/align_tables.py",), False,
            "manual-writing"),
)
_VERSION_RE = re.compile(r"^version:\s*['\"]?([^'\"\s]+)", re.M)
CRITERIA_PATH = "dor/readiness-criteria.md"
_DATE_RE = re.compile(r"^date:\s*['\"]?([^'\"\s]+)", re.M)


class SyncError(RuntimeError):
    pass


def _git(kb: Path, *args: str, binary: bool = False):
    r = subprocess.run(["git", "-C", str(kb), *args], capture_output=True, timeout=120)
    if r.returncode != 0:
        raise SyncError(f"git {' '.join(args)}: "
                        + r.stderr.decode("utf-8", "replace").strip()[:300])
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def same_blob(have: bytes, blob: bytes) -> bool:
    """Файл копии равен блобу: побайтно или разница только в CRLF при блобе без CRLF."""
    if have == blob:
        return True
    return b"\r\n" not in blob and have.replace(b"\r\n", b"\n") == blob


def read_commit(kb: Path, ref: str, skill_dir: str = SKILL_DIR,
                profile: Optional[Profile] = None) -> Tuple[Dict[str, bytes], dict]:
    """Файлы копии и происхождение из коммита; нет обязательного файла — SyncError.
    Без profile — состав artifact-consistency из каталога skill_dir."""
    if profile is None:
        profile = PROFILES[0]._replace(skill_dir=skill_dir)
    skill_dir = profile.skill_dir
    sha = _git(kb, "rev-parse", "--verify", f"{ref}^{{commit}}").strip()
    date = _git(kb, "show", "-s", "--format=%cI", sha).strip()
    listing = _git(kb, "ls-tree", "-r", "--name-only", sha, "--", f"{skill_dir}/").splitlines()
    rels = [p[len(skill_dir) + 1:] for p in listing if p.startswith(skill_dir + "/")]
    yamls = (sorted(r for r in rels if re.fullmatch(r"rules/[^/]+\.yaml", r))
             if profile.rules_yaml else [])
    missing = [f for f in profile.fixed if f not in rels]
    if profile.rules_yaml and not yamls:
        missing.append("rules/*.yaml")
    if "SKILL.md" not in rels:
        missing.append("SKILL.md")
    if missing:
        raise SyncError(f"в коммите {sha[:7]} нет файлов навыка {skill_dir}: "
                        + ", ".join(missing) + " — копия не изменена")
    files = {rel: _git(kb, "show", f"{sha}:{skill_dir}/{rel}", binary=True)
             for rel in (*profile.fixed, *yamls)}
    skill = _git(kb, "show", f"{sha}:{skill_dir}/SKILL.md")
    m = _VERSION_RE.search(skill.split("\n---", 1)[0] if skill.startswith("---") else skill)
    blobs = {rel: _git(kb, "rev-parse", f"{sha}:{skill_dir}/{rel}").strip() for rel in files}
    origin = {"source": "design-knowledge-base", "skill_dir": skill_dir, "commit": sha,
              "commit_date": date, "skill_version": m.group(1) if m else None,
              "files": dict(sorted(blobs.items()))}
    return files, origin


def criteria_edition(kb: Path, commit: str) -> Optional[Tuple[str, str]]:
    """(version, date) шапки файла критериев платформы в коммите; файла нет — None."""
    try:
        text = _git(kb, "show", f"{commit}:{CRITERIA_PATH}")
    except SyncError:
        return None
    text = text.replace("\r\n", "\n")
    head = text.split("\n---", 1)[0] if text.startswith("---") else ""
    v, d = _VERSION_RE.search(head), _DATE_RE.search(head)
    return (v.group(1) if v else "?", d.group(1) if d else "?")


def criteria_check_line(kb: Path, commit: str) -> str:
    """Строка сторожа редакции критериев: ✓ — совпадает с гейтом, ⚠ — изменилась или файла нет."""
    import transfer_gate as tg  # константы гейта — их дом; гейт сам импортирует эту утилиту
    was = f"{tg.CRITERIA_VERSION} от {tg.CRITERIA_DATE}"
    got = criteria_edition(kb, commit)
    if got is None:
        return (f"⚠ редакция критериев платформы изменилась: была {was}, стала — файла "
                f"{CRITERIA_PATH} в коммите {commit[:7]} нет; сверить таблицу кодов гейта")
    if got != (tg.CRITERIA_VERSION, tg.CRITERIA_DATE):
        return (f"⚠ редакция критериев платформы изменилась: была {was}, стала {got[0]} от "
                f"{got[1]}; сверить таблицу кодов гейта")
    return f"✓ редакция критериев платформы {was} ({CRITERIA_PATH}) совпадает с гейтом"


def origin_bytes(origin: dict) -> bytes:
    return (json.dumps(origin, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def plan(dest: Path, files: Dict[str, bytes], origin: dict, rules_yaml: bool = True
         ) -> Tuple[List[str], List[str], List[str]]:
    """(к записи, без изменений, к удалению) — пути от dest."""
    want = dict(files)
    want[ORIGIN_FILE] = origin_bytes(origin)
    write, same = [], []
    for rel, data in sorted(want.items()):
        p = dest / rel
        if p.is_file() and same_blob(p.read_bytes(), data):
            same.append(rel)
        else:
            write.append(rel)
    stale = sorted(p.relative_to(dest).as_posix() for p in (dest / "rules").glob("*.yaml")
                   if p.relative_to(dest).as_posix() not in want) \
        if rules_yaml and (dest / "rules").is_dir() else []
    return write, same, stale


def _head(origin: dict, name: str) -> str:
    return (f"база знаний `{origin['commit'][:7]}` от {origin['commit_date'][:10]}, "
            f"{name} v{origin['skill_version'] or '?'}")


def sync_profiles(kb: Path, ref: str = "origin/trunk", dest: Path = DEFAULT_DEST,
                  check: bool = False, profiles: Tuple[Profile, ...] = PROFILES, out=print) -> int:
    """Копия навыков profiles из одного коммита. Файлы всех профилей читаются до записи: нет
    обязательного файла хотя бы в одном — код 2, копия не меняется ни в одном профиле."""
    try:
        sha = _git(kb, "rev-parse", "--verify", f"{ref}^{{commit}}").strip()
        got = [(pr, *read_commit(kb, sha, profile=pr)) for pr in profiles]
    except SyncError as e:
        out(f"✗ {e}")
        return 2
    plans = [(pr, files, origin, plan(dest / pr.subdir, files, origin, pr.rules_yaml))
             for pr, files, origin in got]
    if check:
        out(criteria_check_line(kb, sha))
        rc = 0
        for pr, _files, origin, (write, _same, stale) in plans:
            d = dest / pr.subdir
            if not write and not stale:
                out(f"✓ копия {d} равна коммиту: {_head(origin, pr.name)}")
                continue
            rc = 1
            out(f"✗ копия {d} отличается от коммита ({_head(origin, pr.name)}):")
            for rel in write:
                out(f"  отличается: {rel}" if (d / rel).is_file() else f"  нет в копии: {rel}")
            for rel in stale:
                out(f"  лишний в копии: {rel}")
        return rc
    for pr, files, origin, (write, same, stale) in plans:
        d = dest / pr.subdir
        for rel in write:
            data = origin_bytes(origin) if rel == ORIGIN_FILE else files[rel]
            p = d / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            out(f"записан: {(Path(pr.subdir) / rel).as_posix()}")
        for rel in stale:
            (d / rel).unlink()
            out(f"удалён (нет в коммите): {(Path(pr.subdir) / rel).as_posix()}")
        if not write and not stale:
            out(f"✓ копия уже равна коммиту: {_head(origin, pr.name)} — ничего не записано")
        else:
            out(f"✓ копия обновлена: {_head(origin, pr.name)}; записано {len(write)}, "
                f"удалено {len(stale)}, без изменений {len(same)}")
    return 0


def sync(kb: Path, ref: str = "origin/trunk", dest: Path = DEFAULT_DEST, check: bool = False,
         skill_dir: str = SKILL_DIR, out=print) -> int:
    """Один навык: каталог skill_dir с составом файлов artifact-consistency (прежний режим)."""
    return sync_profiles(kb, ref, dest, check, (PROFILES[0]._replace(skill_dir=skill_dir),), out)


def read_origin(dest: Path = DEFAULT_DEST) -> Optional[dict]:
    """Происхождение копии (для шапки отчёта гейта); нет файла или он битый — None."""
    try:
        return json.loads((dest / ORIGIN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Обновление копии скрипта платформы AI Factory "
                                             "из клона design-knowledge-base")
    ap.add_argument("--kb", required=True, type=Path, help="клон design-knowledge-base")
    ap.add_argument("--ref", default="origin/trunk",
                    help="коммит или ветка базы знаний (по умолчанию origin/trunk)")
    ap.add_argument("--dest", type=Path, default=DEFAULT_DEST,
                    help="каталог копии (по умолчанию platform/ рядом с утилитой)")
    ap.add_argument("--skill-dir", default=None,
                    help="только этот каталог навыка (состав файлов artifact-consistency); "
                         "без ключа — все профили: artifact-consistency и manual-writing")
    ap.add_argument("--check", action="store_true",
                    help="ничего не писать; код 1, если копия отличается от коммита")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.skill_dir:
        return sync(a.kb, a.ref, a.dest, a.check, a.skill_dir)
    return sync_profiles(a.kb, a.ref, a.dest, a.check)


if __name__ == "__main__":
    sys.exit(main())
