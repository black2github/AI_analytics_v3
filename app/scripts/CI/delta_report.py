# app/scripts/CI/delta_report.py
#
# ОТЧЁТ ДЕЛЬТЫ для режима «изменение по постановке» (решение владельца
# 2026-10-15, Д-43; трек «Forward без платформы», срез С2). После миграции
# комплект в репозитории документации `docs-<service-id>` развивается
# задачами аналитика без платформы: постановка хранится в
# `tasks/<JIRA-ID>.md` (frontmatter `type: task`, `task: <JIRA-ID>`;
# строки `T-<JIRA-ID>-NN`), агент правит карточки по правилам, объект
# акцепта — отчёт дельты в описании MR (шаблон канона
# `_meta/templates/delta-report.md`).
#
# ЗАЧЕМ ПРИБОР. Детерминированную часть отчёта (файлы, идентификаторы,
# матрица, затронутые карточки, заготовка фактов, открытые вопросы) должен
# собирать прибор, а не агент по памяти: что изменено — читается из git,
# что в реестре — из матрицы. Агент дописывает только происхождение
# фактов (колонка «Происхождение») и результаты прогона проверок.
#
# ЧТО ДЕЛАЕТ. По изменениям рабочего дерева репозитория документации
# относительно базы (`--base`, по умолчанию `master` → `main` → только
# рабочее дерево против `HEAD`) собирает markdown-отчёт по шаблону:
#   1. Изменённые файлы: `git diff --name-status <base>` плюс незакоммиченные
#      и неотслеживаемые файлы (`git status --porcelain`); для карточек —
#      `id`/`partOf` и `type` из frontmatter; постановки `tasks/*.md` —
#      отдельной строкой, в таблицу карточек не входят.
#   2. Идентификаторы: новые — `id` созданных карточек плюс новые строки
#      реестра матрицы; снятые — ID удалённых карточек и снятых строк
#      реестра. Сверка: новая карточка есть в реестре, дублей ID нет, у ID
#      реестра есть файл на диске. Внутренние идентификаторы (FLD-N, EV-N,
#      B-N, MSG-N, CTL-NNN) — добавленные заголовки `### <ID>.` в диффе.
#   3. Матрица трассировки: добавленные и снятые строки реестра, связей и
#      долгов (обе формы строки долга — через `link_debts.parse_matrix`).
#   4. Затронуто: карточки, ссылающиеся относительной ссылкой на изменённые
#      (`transfer_gate.card_referrers`), с пометкой «изменена в этой дельте».
#   5. Факты и происхождение: заготовка из добавленных строк диффа карточек
#      (строки таблиц, пункты списков `- **…**`, заголовки `### `); колонка
#      «Происхождение» пустая — её дописывает агент. Не больше 200 строк.
#   6. Открытые вопросы: строки «Вопросы и ответы» постановки с ответом «—»
#      и добавленные долги вида «открытый вопрос». Форма вопросов (все
#      строки таблицы, решение владельца 2026-10-26) — сторож
#      `check_questions` по правилам опроса канона `_meta/rules/questions.md`:
#      голый идентификатор без наименования, префикс типа вместо названия
#      типа требований словами, вопрос реализации (физическое имя, тип и
#      ограничения БД), нет рекомендации агента, несколько «?» в строке,
#      решение с основанием рекомендации `DFR-NNN` (раз умолчание есть — это
#      граница захода; прогон TEAMTB-202612031, 03.12: восемь решений).
#      Пункты «Границ захода» («… — по умолчанию DFR-NNN», решение
#      владельца 2026-10-27) рекомендации не требуют, `DFR-NNN` — не ID
#      артефакта. Замечания — в блок «Замечания прибора», заход не блокируют.
#   7. Проверки: блок-заглушка (selfcheck / link_debts / гейт) — результаты
#      вписывает агент после прогона; прибор лишь проверяет, что постановка
#      существует и её frontmatter несёт `type: task` и `task: <JIRA-ID>`.
#      Первая строка раздела — итог смысловой самопроверки автора (шаблон
#      delta-report.md, скилл review-requirements-consistency, раздел
#      «Самопроверка автора в режиме изменения»; 12.12.2026): «…»
#      заполняет агент, сторож --check без неё отчёт не принимает.
#   8. Сторож отчёта перед сдачей (`--check <файл.md>`, решение владельца
#      2026-10-27 после прогона TEAMTB-202610272 на слабой модели: отчёт
#      сдан с пустым «Происхождением», заглушками «почему: …» и шаблонным
#      разделом «Проверки», собран до правки матрицы): факты без
#      происхождения, оставшиеся «почему: …» в «Затронуто», незаполненный
#      раздел «Проверки», неразобранный блок «Замечания прибора», отчёт
#      старее дельты рабочего дерева (файлы дельты, которых нет в
#      «Изменённых файлах»); с 2026-10-28 (прогон TEAMTB-202610274: матрица
#      и формы просмотра обещаны постановкой, не тронуты, `--check` печатал
#      OK) — план против дельты (строки «Действий по карточкам» с правкой и
#      пункты «Границ захода» с правкой против файлов и ID дельты) и новые
#      ID вида, который ведёт реестр матрицы, без строки в матрице; с
#      прогона TEAMTB-202610281 (28.10, 9 новых блокеров гейта из одного
#      файла) — markdown-ссылки постановки `tasks/<JIRA-ID>.md`, битые (путь
#      от корня, а файл в tasks/) или ведущие вне репозитория (канон); с
#      прогона TEAMTB-202612021 (03.12, новая карточка вызова списана с
#      соседней: поле `version`, прежнее название раздела) — форма карточек,
#      СОЗДАННЫХ в заходе: устаревшее `version` и поля шапки вне схемы типа,
#      у карточки вызова — признаки ⚠ состава (`call_algorithms`); изменённые
#      карточки к шаблону попутно не приводятся, их прежняя форма замечанием
#      не считается; с прогона TEAMTB-202612031 (03.12: правка дописала ссылку
#      в ту же строку атрибута — новая причина ✗ в карточке, которая была в
#      браке и до захода; счёт файлов с браком этого не показал) — РОСТ находок
#      формы в ИЗМЕНЁННОЙ карточке против её текста в базе: сплющенные
#      атрибуты, форма ветвлений, ссылки на сущности раньше полной ссылки.
#      Замечания, код 0; гейт — скилл («пока есть замечания — не сдавать»).
#   9. Сторож ответа аналитика и сторож решения о Feature-flag (прогон change на
#      слабой модели 12.12: семь границ захода закрыты строкой постановки «Постановка
#      верна.», решение о флаге не спрошено) — по файлу постановки, в `--questions` и
#      `--check`: ответ пункта ссылается на строку «Постановки (дословно)», которая есть;
#      ячейка «Ответ» после ссылки называет значение из закрытого списка — граница
#      «принято» или «иначе» (прежняя запись «границы приняты» = «принято»), решение
#      «вариант (буква)» или «свой ответ». Текст строки аналитика сторож ответа не
#      разбирает (13.12: форма речи человека не закрыта — толкование пишет агент в
#      ячейке). Решение о флаге: в «Решениях» есть пункт «Feature-flag …» или в «Фактах
#      по домам» — строка, факт которой начинается словом «Feature-flag», с основанием —
#      ссылкой на строку «Постановки (дословно)», которая есть (13.12: слово «флаг» в
#      строке аналитика сторож не ищет); в `--check` — только при карточках в дельте.
#      Замечания, код 0.
#  10. Порог гейта в `--check` (прогон change на слабой модели 13.12: гейт ответил
#      «новых блокеров 1», агент назвал блокер в отчёте и сдал заход, `--check`
#      ответил OK): для захода по постановке читается протокол гейта
#      `gate-<JIRA-ID>.md` из папки отчёта дельты (файл `--report` гейта). Замечания:
#      протокола нет; в нём нет строки «относительно базы …» (гейт без `--base`);
#      новых блокеров больше нуля — со строками «новый: …» протокола; протокол
#      старше файла дельты рабочего дерева (кроме `tasks/`). Гейт из `--check` не
#      запускается; заход по выгрузке (без постановки) пунктом не проверяется.
#      Замечания, код 0.
#  11. Журнал раундов постановки (`check_rounds`, режимы `--questions` и `--check`):
#      подраздел «### Раунды» раздела «Вопросы и ответы» — строка «- Раунд N — пункты
#      A–B, показан после T-<JIRA-ID>-NN» на каждый показ аналитику и строка «- После
#      T-…-KK (п. N — иначе): новых пунктов нет — <основание>». Сверки: журнала нет при
#      пунктах в таблицах; пункт вне раундов или в двух; номер раунда без пункта в
#      таблицах; строки показа нет в «Постановке (дословно)»; ответ пункта не позже
#      показа его раунда; факт «Фактов по домам» с основанием «аналог…» или `DFR-NNN` не
#      называет пункт таблиц (для `DFR-NNN` достаточно умолчания в тексте границы); у
#      границы с ответом «иначе» нет следующего раунда и строки «После …». Строку раунда
#      сторож из ответов не выводит. `--questions` печатает состояние раундов и
#      последней строкой — переход (исправить замечания / показать раунд / к правкам).
#      Замечания, код 0.
#
# ОГРАНИЧИТЕЛИ. Утилита read-only: в репозитории ничего не меняет, пишет в
# stdout и/или в файл `--out`. Это вход для человека, не гейт: замечания
# (дубль ID, карточка вне реестра, нечитаемый файл) не роняют сборку — они
# собираются в блок «Замечания прибора» в конце, код выхода остаётся 0.
# Асимметрия ошибок: лучше лишняя строка в отчёте, чем молчаливый пропуск.
# Зависимости — только стандартная библиотека и `git` в PATH.
#
# Ключи:
#   --repo <путь>    корень клона репозитория документации (комплект в корне;
#                    если есть docs/, а матрицы в корне нет — комплект в docs/)
#   --base <ref>     база дельты (по умолчанию master, иначе main, иначе trunk, иначе HEAD)
#   --task <JIRA-ID> задача; без ключа — из единственной постановки в дельте
#   --out <файл.md>  записать отчёт в файл (UTF-8, переводы строк \n)
#   --json           дополнительно напечатать данные отчёта в JSON
#   --affected <ID[,ID…]>  ДО правок: соседи карточек по относительным ссылкам
#                    (кто ссылается на карточку и на кого ссылается она) —
#                    детерминированный перечень для шага «Разбор постановки» входа change; дельта не
#                    строится, git не нужен; код 2, если ни один ID не найден
#   --questions <JIRA-ID>  ДО показа вопросов аналитику: проверка формы таблицы
#                    «Вопросы и ответы» постановки `tasks/<JIRA-ID>.md` (сторож
#                    `check_questions`); дельта не строится, git не нужен; код 0
#                    и при замечаниях (замечание, не гейт), код 2 — постановки нет
#   --check <файл.md>  ПЕРЕД СДАЧЕЙ: проверка заполненного отчёта дельты (сторож
#                    `check_report`) и его свежести против дельты рабочего дерева
#                    `--repo` (`--base`, `--task` — как у сборки); рядом с отчётом
#                    читается протокол гейта `gate-<JIRA-ID>.md` (п. 10); код 0 и при
#                    замечаниях, код 2 — файла нет
#
# Код выхода: 0 — отчёт собран; 2 — собрать нельзя (не git-репозиторий,
# матрицы нет, постановка в дельте неоднозначна).

import argparse
import json
import re
from collections import Counter
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import link_debts as ld  # noqa: E402
import matrix_sync as ms  # noqa: E402
import selfcheck as sc  # noqa: E402
import transfer_gate as tg  # noqa: E402
try:  # форма созданной карточки (--check, п. 9): те же проверки, что гоняет selfcheck по комплекту
    from kitcheck.checks import call_algorithms as _call_form  # noqa: E402
    from kitcheck.checks.content import frontmatter_schema_issues as _fm_schema_issues  # noqa: E402
    # рост находок формы в изменённой карточке (--check, п. 10): счётчики от текста
    from kitcheck.checks.card_branch_form import branch_form_offenders as _branch_offenders  # noqa: E402
    from kitcheck.checks.card_form import flattened_attribute_hits as _flat_hits  # noqa: E402
    from kitcheck.checks.links import named_entity_link_findings as _ent_link_findings  # noqa: E402
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .kitcheck.checks import call_algorithms as _call_form  # type: ignore  # noqa: E402
    from .kitcheck.checks.content import frontmatter_schema_issues as _fm_schema_issues  # type: ignore  # noqa: E402
    from .kitcheck.checks.card_branch_form import branch_form_offenders as _branch_offenders  # type: ignore  # noqa: E402
    from .kitcheck.checks.card_form import flattened_attribute_hits as _flat_hits  # type: ignore  # noqa: E402
    from .kitcheck.checks.links import named_entity_link_findings as _ent_link_findings  # type: ignore  # noqa: E402

FACTS_LIMIT = 200

# действие по статусу git (diff --name-status / status --porcelain)
_ACTION_BY_STATUS = {"A": "создан", "M": "изменён", "D": "снят", "R": "переименован",
                     "C": "создан", "T": "изменён", "?": "создан"}
# внутренний идентификатор карточки в заголовке: `### FLD-3. …`, `### EV-2.1 …`,
# `### CTL-012.` — латинский префикс (с дефисами), номер, суб-номера через точку
_INNER_ID_RE = re.compile(r"^#{3,}\s+([A-Z]{1,6}(?:-[A-Z]{1,6})*-\d+(?:\.\d+)*)\b")
_TABLE_ROW_RE = re.compile(r"^\|.*\|\s*$")
_TABLE_SEP_RE = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_LIST_FACT_RE = re.compile(r"^\s*[-*]\s+\*\*")
_HEADING_FACT_RE = re.compile(r"^###\s+\S")
_TASK_TITLE_RE = re.compile(r"^#\s+([A-Za-z][\w-]*-\d+)\s*[.:—-]\s*(.+?)\s*$", re.M)
_QA_HEAD_RE = re.compile(r"^##\s+Вопросы\s+и\s+ответы", re.I | re.M)
# сторож формы вопросов (check_questions, правила опроса канона
# `_meta/rules/questions.md`): markdown-ссылка «[label](target)» → label
_Q_MD_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
# идентификатор артефакта (`EXT-007`, `SCR-CL-03.1`, `CTL-GRP-1`); слева не буква,
# не цифра и не дефис — поэтому строки постановки `T-<КЛЮЧ>-NN` не считаются
_Q_ID_RE = re.compile(r"(?<![\w-])(?:[A-Z]{2,6}-GRP-\d+|[A-Z]{2,6}(?:-[A-Z]{1,6})*-\d+(?:\.\d+)*)(?!\w)")
# строка НФТ `nfr-<код>-NNN` (нижний регистр, код — по каталогу `_meta/templates/nfr/`);
# страница типа `nfr-<код>` без номера — имя файла, не ID. Внутри пути и якоря
# (`nfr/nfr-prf.md`, `#nfr-prf-003`, `nfr-prf-003.md`) не ловится
_Q_NFR_ID_RE = re.compile(r"(?<![\w/#.-])nfr(?:-[a-z][a-z0-9]*)+-\d{3}(?![\w-]|[./]\w)")
# ID назван, если прямо перед ним — закрывающая кавычка наименования, «(» и не
# больше 30 символов без скобок: «Пользователь» (`EXT-007`), «Счёт» (вкладка `SCR-CL-03.1`).
# Окно «»» где-то рядом» ловило чужое наименование («…на «Продолжить» или во всей
# CTL-GRP-1») — живой прогон 26.10
_Q_NAMED_BEFORE_RE = re.compile(r"»\s*\([^()]{0,30}$")
_Q_CYR_RE = re.compile(r"[А-Яа-яЁё]")
# префикс типа отдельным словом (за ним не дефис — иначе это часть ID)
_Q_PREFIXES = ("NTF", "PRN", "CTL", "SM", "CALL", "ENT", "EXT", "FUN", "PROC", "SCR", "RBAC",
               "INTC", "LIBC", "EXTINT", "PLT", "FLD", "MSG", "EV", "CHD", "NFR")
_Q_PREFIX_RE = re.compile(r"\b(" + "|".join(sorted(_Q_PREFIXES, key=len, reverse=True)) + r")\b(?!-)")
# фразы вопроса реализации — в forward не задаются никем
# f. основание рекомендации — умолчание: «Рекомендую (а) — DFR-008», «… — по умолчанию
# `DFR-001`». Основание стоит сразу после тире; «— вопреки умолчанию DFR-003 …» —
# решение против умолчания, не граница
_Q_REC_DFR_RE = re.compile(r"рекоменду\w*[^—]*—\s*(?:по\s+умолчанию\s+)?`?(DFR-\d{3})", re.I)
_Q_IMPL_PHRASES = ("физ. имя", "физическое имя", "varchar", "NOT NULL", "ограничения БД",
                   "ограничений БД", "имя колонки", "тип БД")


# --- git ---------------------------------------------------------------------

def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    """git без пейджера и без экранирования кириллицы в путях."""
    return subprocess.run(["git", "-c", "core.quotepath=false", "--no-pager", *args],
                          cwd=str(cwd), capture_output=True, encoding="utf-8",
                          errors="replace")


def git_toplevel(repo: Path) -> Optional[Path]:
    """Корень рабочего дерева git; None — не git-репозиторий (или git нет)."""
    try:
        r = _git(repo, "rev-parse", "--show-toplevel")
    except OSError:
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    return Path(r.stdout.strip()).resolve()


def _ref_exists(top: Path, ref: str) -> bool:
    return _git(top, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode == 0


def resolve_base(top: Path, base: Optional[str]) -> Tuple[Optional[str], List[str]]:
    """(ref базы или None — только рабочее дерево против HEAD, замечания).
    Явно заданная, но отсутствующая база — замечание, затем та же цепочка
    умолчаний master → main → trunk → HEAD (целевые docs-репозитории
    GitLab живут на `trunk` — полигон docs-account-opening-request, 15.10)."""
    notes: List[str] = []
    chain: List[str] = []
    if base:
        chain.append(base)
    chain.extend(r for r in ("master", "main", "trunk") if r not in chain)
    for ref in chain:
        if _ref_exists(top, ref):
            if base and ref != base:
                notes.append(f"база `{base}` в репозитории не найдена — дельта считается от `{ref}`")
            return ref, notes
    if _ref_exists(top, "HEAD"):
        notes.append("веток master/main нет — дельта считается от HEAD (только рабочее дерево)")
        return "HEAD", notes
    notes.append("в репозитории нет коммитов — дельта: только рабочее дерево")
    return None, notes


def changed_files(top: Path, base: Optional[str]) -> Tuple[List[dict], List[str]]:
    """Изменённые файлы рабочего дерева против базы: [{path, status, action,
    old}] (path — относительно корня git, POSIX; status — буква git; old —
    прежний путь при переименовании). Источники: `git diff --name-status -M
    <base>` (закоммиченное и незакоммиченное против базы) плюс
    неотслеживаемые файлы из `git status --porcelain`."""
    notes: List[str] = []
    found: Dict[str, dict] = {}
    if base is not None:
        r = _git(top, "diff", "--name-status", "-M", "-z", base, "--")
        if r.returncode != 0:
            notes.append(f"git diff против `{base}` не отработал: {r.stderr.strip()[:200]}")
        else:
            parts = r.stdout.split("\0")
            i = 0
            while i < len(parts):
                st = parts[i]
                if not st:
                    i += 1
                    continue
                letter = st[0]
                if letter in ("R", "C") and i + 2 < len(parts):
                    old, new = parts[i + 1], parts[i + 2]
                    i += 3
                    found[new] = {"path": new, "status": letter, "old": old,
                                  "action": _ACTION_BY_STATUS.get(letter, "изменён")}
                elif i + 1 < len(parts):
                    p = parts[i + 1]
                    i += 2
                    found[p] = {"path": p, "status": letter, "old": None,
                                "action": _ACTION_BY_STATUS.get(letter, "изменён")}
                else:
                    break
    r = _git(top, "status", "--porcelain", "-uall", "-z", "--")
    if r.returncode != 0:
        notes.append(f"git status не отработал: {r.stderr.strip()[:200]}")
    else:
        parts = r.stdout.split("\0")
        i = 0
        while i < len(parts):
            ent = parts[i]
            if not ent or len(ent) < 4:
                i += 1
                continue
            xy, p = ent[:2], ent[3:]
            i += 1
            if xy[0] in ("R", "C"):
                i += 1  # прежний путь — отдельной записью
            if xy == "??" and p not in found:
                found[p] = {"path": p, "status": "?", "old": None, "action": "создан"}
            elif base is None and xy != "!!" and p not in found:
                # нет коммитов: вся картина — из status
                letter = (xy.strip() or "M")[0]
                found[p] = {"path": p, "status": letter, "old": None,
                            "action": _ACTION_BY_STATUS.get(letter, "изменён")}
    return [found[k] for k in sorted(found)], notes


def _show_base(top: Path, base: Optional[str], rel: str) -> Optional[str]:
    """Текст файла в базе; None — в базе файла нет."""
    if base is None:
        return None
    r = _git(top, "show", f"{base}:{rel}")
    return r.stdout if r.returncode == 0 else None


def added_removed_lines(top: Path, base: Optional[str], rec: dict) -> Tuple[List[str], List[str]]:
    """Добавленные и снятые строки файла против базы. Неотслеживаемый или
    отсутствующий в базе файл — все его строки добавлены; снятый — все
    строки базы сняты. Строки с «@@» (границы ханков) сохраняются в
    добавленных как маркер «@@», чтобы потребитель мог сбросить контекст."""
    path = top / rec["path"]
    if rec["status"] == "D":
        old = _show_base(top, base, rec["old"] or rec["path"]) or ""
        return [], old.splitlines()
    if rec["status"] == "?" or base is None:
        try:
            return path.read_text(encoding="utf-8", errors="replace").splitlines(), []
        except OSError:
            return [], []
    paths = [rec["path"]] + ([rec["old"]] if rec.get("old") else [])
    r = _git(top, "diff", "-M", "--no-color", "-U0", base, "--", *paths)
    if r.returncode != 0 or not r.stdout.strip():
        # отслеживаемый файл, которого в базе не было: diff пуст лишь если
        # файл тождествен базе — тогда и строк нет; иначе считаем все строки
        if _show_base(top, base, rec["old"] or rec["path"]) is None and path.is_file():
            return path.read_text(encoding="utf-8", errors="replace").splitlines(), []
        return [], []
    added: List[str] = []
    removed: List[str] = []
    # заголовок диффа (diff --git, index, ---/+++) — до первого «@@» файла;
    # внутри ханка строка на «---»/«+++» — снятая «-- …» или добавленная
    # «++ …» строка текста (прежде по префиксу она молча выпадала)
    in_hunk = False
    for ln in r.stdout.splitlines():
        if ln.startswith("diff --git "):
            in_hunk = False
            continue
        if ln.startswith("@@"):
            in_hunk = True
            added.append("@@")
        elif not in_hunk:
            continue
        elif ln.startswith("+"):
            added.append(ln[1:])
        elif ln.startswith("-"):
            removed.append(ln[1:])
    return added, removed


# --- комплект --------------------------------------------------------------------

def kit_root(repo: Path) -> Tuple[Optional[Path], Optional[str]]:
    """(корень комплекта, причина отказа). Как transfer_gate.detect_layout:
    комплект в корне (матрица там) либо в docs/ рабочего репозитория."""
    docs, _docs_repo = tg.detect_layout(repo, "docs")
    if docs is None:
        return None, f"матрица трассировки не найдена ни в {repo}, ни в {repo / 'docs'}"
    if not (docs / "traceability-matrix.md").is_file():
        return None, f"матрица трассировки не найдена: {docs / 'traceability-matrix.md'}"
    return docs, None


def _rel_kit(top: Path, kit: Path, git_rel: str) -> Optional[str]:
    """Путь git (от корня git) → путь относительно корня комплекта (POSIX);
    None — файл вне комплекта."""
    try:
        return (top / git_rel).resolve().relative_to(kit.resolve()).as_posix()
    except ValueError:
        return None


def _registry_rows(text: str) -> List[str]:
    """ID строк реестра в порядке появления, с дублями (parse_matrix дубли
    схлопывает — для сверки «дублей нет» нужны все вхождения)."""
    ids: List[str] = []
    for ln in text.splitlines():
        reg, debts = ld.parse_matrix(ln)
        if reg and not debts:
            ids.extend(reg.keys())
    return ids


def _card_type_file(path: Path) -> Tuple[Optional[Dict[str, str]], str, str]:
    """(frontmatter | None, ID карточки, тип). ID — `id` или `partOf`."""
    fm = sc.read_frontmatter(path)
    if not fm:
        return fm, "", ""
    cid = str(fm.get("id") or fm.get("partOf") or "").strip()
    return fm, cid, str(fm.get("type", "")).strip()


_ID_LINE_RE = re.compile(r"^(?:id|partOf):\s*(.+?)\s*$", re.M)


def _id_from_text(text: str) -> str:
    """ID из frontmatter текста (для файлов, которых на диске уже нет)."""
    head = sc.frontmatter_split(text)[0]
    if head is None:
        return ""
    m = _ID_LINE_RE.search(head)
    return m.group(1).strip() if m else ""


# --- разделы отчёта --------------------------------------------------------------

def collect_files(top: Path, kit: Path, base: Optional[str], changed: List[dict],
                  base_registry: Dict[str, Tuple[str, str]], notes: List[str]) -> dict:
    """Раздел «Изменённые файлы»: карточки (с ID и типом), постановки, прочие
    файлы. Каждому изменённому файлу — своя запись: files[*] = {path, action,
    id, type, kind ∈ card|task|matrix|other, old}."""
    out: List[dict] = []
    for rec in changed:
        rel = _rel_kit(top, kit, rec["path"])
        entry = {"path": rel if rel is not None else rec["path"], "git_path": rec["path"],
                 "action": rec["action"], "status": rec["status"], "old": rec["old"],
                 "id": "", "type": "", "kind": "other", "in_kit": rel is not None}
        abs_path = top / rec["path"]
        if rel is not None and rel == "traceability-matrix.md":
            entry["kind"] = "matrix"
        elif rel is not None and sc.is_task_file(abs_path, kit):
            entry["kind"] = "task"
            fm = sc.read_frontmatter(abs_path) if abs_path.is_file() else {}
            entry["id"] = str((fm or {}).get("task", "")).strip()
            entry["type"] = str((fm or {}).get("type", "")).strip()
        elif abs_path.suffix.lower() == ".md":
            if rec["status"] == "D":
                text = _show_base(top, base, rec["path"]) or ""
                cid = _id_from_text(text)
                if not cid:
                    cid = next((i for i, (_t, f) in base_registry.items()
                                if rel is not None and f.replace("\\", "/").lstrip("./") == rel), "")
                entry["id"], entry["kind"] = cid, "card" if cid else "other"
            elif abs_path.is_file():
                fm, cid, typ = _card_type_file(abs_path)
                if fm is None:
                    notes.append(f"frontmatter не разбирается (блок не закрыт): `{entry['path']}`")
                entry["id"], entry["type"] = cid, typ
                entry["kind"] = "card" if cid else "other"
            else:
                notes.append(f"файл из дельты не найден на диске: `{entry['path']}`")
        out.append(entry)
    return {"files": out}


def collect_ids(kit: Path, files: List[dict], matrix_now: str, matrix_base: Optional[str],
                inner: Dict[str, List[str]], notes: List[str]) -> dict:
    """Раздел «Идентификаторы» и сверка с реестром матрицы."""
    reg_now, _ = ld.parse_matrix(matrix_now)
    reg_base, _ = ld.parse_matrix(matrix_base or "")
    created = [f["id"] for f in files if f["kind"] == "card" and f["action"] == "создан" and f["id"]]
    deleted = [f["id"] for f in files if f["kind"] == "card" and f["action"] == "снят" and f["id"]]
    new_rows = [i for i in reg_now if i not in reg_base]
    gone_rows = [i for i in reg_base if i not in reg_now]
    new_ids = sorted(set(created) | set(new_rows))
    removed_ids = sorted(set(deleted) | set(gone_rows))
    outside: List[str] = []
    for f in files:
        if f["kind"] != "card" or f["action"] == "снят" or not f["id"] or f["id"] in reg_now:
            continue
        outside.append(f["id"])
        notes.append(f"карточка вне реестра: `{f['id']}` (`{f['path']}`, {f['action']}) — "
                     "строки в «Реестре ID» матрицы нет")
    seen: Dict[str, int] = {}
    for rid in _registry_rows(matrix_now):
        seen[rid] = seen.get(rid, 0) + 1
    dups = sorted(i for i, n in seen.items() if n > 1)
    for rid in dups:
        notes.append(f"дубль ID в реестре матрицы: `{rid}` ({seen[rid]} строки)")
    missing_files = []
    for rid, (_typ, fpath) in reg_now.items():
        # колонка «Файл» бывает markdown-ссылкой «[label](path)»: parse_matrix
        # берёт первый путь (ярлык), а на диске лежит цель ссылки — проверяем
        # все пути строки реестра (полигон docs-account-opening-request, 15.10)
        cands = [fpath] + _row_paths(matrix_now, rid)
        if not any((kit / c.replace("\\", "/").lstrip("./")).is_file() for c in cands):
            missing_files.append(rid)
            notes.append(f"ID реестра без файла на диске: `{rid}` → `{fpath}`")
    return {"new": new_ids, "removed": removed_ids, "created_cards": created,
            "deleted_cards": deleted, "new_registry": new_rows, "removed_registry": gone_rows,
            "outside_registry": outside, "duplicates": dups, "missing_files": missing_files,
            "inner": inner}


def _split_matrix_rows(lines: List[str]) -> List[str]:
    """Строки таблиц из набора строк диффа: шапки (строка перед разделителем)
    и разделители отбрасываются, маркеры ханков — тоже."""
    rows: List[str] = []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not _TABLE_ROW_RE.match(s) or _TABLE_SEP_RE.match(s):
            continue
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if _TABLE_SEP_RE.match(nxt):
            continue  # шапка таблицы
        rows.append(s)
    return rows


def _classify_rows(rows: List[str]) -> dict:
    """Строки матрицы → реестр / связи / долги (через link_debts.parse_matrix)."""
    out = {"registry": [], "links": [], "debts": []}
    for row in rows:
        reg, debts = ld.parse_matrix(row)
        if debts:
            from_ids, typ, name, owner, raw = debts[0]
            d = {"from": from_ids, "type": typ, "name": name, "owner": owner, "row": raw,
                 "kind": None, "responsible": None, "source": None}
            if typ.startswith("долг:"):
                fields = ld.issue_fields(raw) or {}
                d["kind"] = fields.get("kind")
                d["responsible"] = fields.get("responsible")
                d["source"] = fields.get("source")
            else:
                d["kind"] = "нет цели"
            out["debts"].append(d)
        elif reg:
            rid, (typ, fpath) = next(iter(reg.items()))
            out["registry"].append({"id": rid, "type": typ, "file": fpath, "row": row})
        else:
            out["links"].append(row)
    return out


def collect_matrix(top: Path, base: Optional[str], matrix_rec: Optional[dict]) -> dict:
    """Раздел «Матрица трассировки»: добавленные и снятые строки по группам."""
    if matrix_rec is None:
        return {"changed": False, "added": _classify_rows([]), "removed": _classify_rows([])}
    added, removed = added_removed_lines(top, base, matrix_rec)
    added_rows, removed_rows = _cells_changed(_split_matrix_rows(added),
                                              _split_matrix_rows(removed))
    return {"changed": True,
            "added": _classify_rows(added_rows),
            "removed": _classify_rows(removed_rows)}


def fold_removed_sources(matrix: dict, base_text: Optional[str], now_text: str) -> None:
    """Снятие раздела «Источники миграции» целиком (норма для репозитория документации) — счётом,
    а не сотнями «снятых связей»: строки раздела уходят из перечня, остаётся итог."""
    was = next((s for s in ms.parse_matrix((base_text or "").replace("\r\n", "\n"))
                if s.key == "sources"), None)
    if was is None or any(s.key == "sources" for s in ms.parse_matrix(now_text)):
        return
    matrix["sources_removed"] = {"title": was.title, "rows": len(was.rows),
                                 "based": len(ms.based_rows(was))}
    own = {tuple(r) for r in was.rows}
    matrix["removed"]["links"] = [r for r in matrix["removed"]["links"]
                                  if tuple(sc.table_cells(r)) not in own]


def _cells_changed(added: List[str], removed: List[str]) -> Tuple[List[str], List[str]]:
    """Строки матрицы сравниваются по ячейкам (12.12.2026): пара «снята — добавлена» с теми же
    ячейками — это только пробелы выравнивания (matrix_sync.py --write пишет таблицы
    выровненными; ширина колонки меняется от одной длинной ячейки), в раздел отчёта она не
    попадает. Порядок оставшихся строк — как в диффе."""
    left: Dict[Tuple[str, ...], int] = {}
    for r in removed:
        k = tuple(sc.table_cells(r))
        left[k] = left.get(k, 0) + 1
    gone = dict(left)
    out_added: List[str] = []
    for r in added:
        k = tuple(sc.table_cells(r))
        if left.get(k):
            left[k] -= 1
        else:
            out_added.append(r)
    out_removed: List[str] = []
    for r in removed:
        k = tuple(sc.table_cells(r))
        if gone[k] > left[k]:
            gone[k] -= 1   # снята в паре с добавленной теми же ячейками
        else:
            out_removed.append(r)
    return out_added, out_removed


def _row_paths(matrix_text: str, rid: str) -> List[str]:
    """Все пути `.md` во всех строках матрицы с данным ID в первой колонке (реестр и
    покрытие; ярлык и цель ссылки) — ID встречается и в разделах покрытия без путей."""
    out: List[str] = []
    for ln in matrix_text.splitlines():
        if re.match(r"^\|\s*" + re.escape(rid) + r"\s*\|", ln):
            out.extend(re.findall(r"[\w./-]+\.md\b", ln))
    return out


def collect_affected(kit: Path, files: List[dict]) -> List[dict]:
    """Раздел «Затронуто»: для каждой изменённой/созданной карточки — кто на
    неё ссылается относительной ссылкой и изменён ли ссылающийся в этой же
    дельте. Матрица и README не считаются (card_referrers)."""
    referrers = tg.card_referrers(kit)
    changed_ids = {f["id"] for f in files if f["kind"] == "card" and f["id"]}
    out: List[dict] = []
    done: set = set()
    for f in files:
        if f["kind"] != "card" or not f["id"] or f["action"] == "снят":
            continue
        if f["id"] in done:
            # несколько файлов одной карточки (README с id + части с partOf) —
            # одна запись «Затронуто» на ID, не на файл
            continue
        done.add(f["id"])
        refs = referrers.get(f["id"], [])
        out.append({"id": f["id"], "action": f["action"],
                    "referrers": [{"id": r, "changed": r in changed_ids} for r in refs]})
    return out


def _fact_text(line: str) -> str:
    """Текст факта для ячейки таблицы: без крайних «|», с экранированием."""
    s = line.strip()
    if s.startswith("|"):
        s = s.strip("|").strip()
        # пробелы выравнивания перед «|» (12.12.2026) — не текст факта; «\|» в ячейке не трогается
        s = re.sub(r" {2,}\|", " |", s)
    s = re.sub(r"^(?:#{1,6}\s+|[-*]\s+)", "", s)
    s = s.replace("|", "\\|")
    return s if len(s) <= 200 else s[:197] + "…"


def collect_facts(top: Path, base: Optional[str], files: List[dict],
                  notes: List[str]) -> Tuple[List[dict], Dict[str, List[str]], int]:
    """Заготовка «Факты и происхождение» и новые внутренние идентификаторы:
    по добавленным строкам диффа карточек — строки таблиц, пункты `- **…**`,
    заголовки `### `; frontmatter, разделители и шапки таблиц не входят.
    Возвращает (факты, {ID карточки: [внутренние ID]}, сколько строк сверх
    лимита не вошло)."""
    facts: List[dict] = []
    inner: Dict[str, List[str]] = {}
    overflow = 0
    for f in files:
        if f["kind"] != "card" or f["action"] == "снят" or not f["id"]:
            continue
        added, removed = added_removed_lines(top, base, {"path": f["git_path"],
                                                        "status": f["status"], "old": f["old"]})
        # строки таблиц сравниваются по ячейкам (12.12.2026): строка, снятая и добавленная с
        # теми же ячейками, — только пробелы выравнивания (колонку расширила соседняя ячейка),
        # фактом она не является; реально добавленная строка — факт, как прежде
        same_rows: Dict[Tuple[str, ...], int] = {}
        for r in removed:
            rs = r.strip()
            if _TABLE_ROW_RE.match(rs) and not _TABLE_SEP_RE.match(rs):
                k = tuple(sc.table_cells(rs))
                same_rows[k] = same_rows.get(k, 0) + 1
        # шапка созданной карточки — не факты (общая граница шапки); у
        # изменённой карточки первая добавленная «---» — черта текста, не
        # шапка: прежде она срезала факты до следующей «---»
        if f["action"] == "создан":
            lead = 1 if added[:1] == ["@@"] else 0
            end = sc.frontmatter_end(added[lead:])
            if end:
                added = added[:lead] + added[lead + end:]
        current_inner: Optional[str] = None
        for i, ln in enumerate(added):
            if ln == "@@":
                current_inner = None
                continue
            s = ln.rstrip()
            if not s.strip():
                continue
            m = _INNER_ID_RE.match(s.strip())
            if m:
                current_inner = m.group(1)
                inner.setdefault(f["id"], []).append(m.group(1))
            is_row = bool(_TABLE_ROW_RE.match(s.strip())) and not _TABLE_SEP_RE.match(s.strip())
            if is_row:
                nxt = added[i + 1].strip() if i + 1 < len(added) else ""
                if _TABLE_SEP_RE.match(nxt):
                    continue  # шапка таблицы
                k = tuple(sc.table_cells(s.strip()))
                if same_rows.get(k):
                    same_rows[k] -= 1
                    continue  # те же ячейки — только выравнивание
            if not (is_row or _LIST_FACT_RE.match(s) or _HEADING_FACT_RE.match(s.strip())):
                continue
            where = f"`{f['id']}`" + (f", {current_inner}" if current_inner and not m else "")
            if len(facts) >= FACTS_LIMIT:
                overflow += 1
                continue
            facts.append({"fact": _fact_text(s), "where": where, "card": f["id"],
                          "inner": None if m else current_inner, "file": f["path"],
                          "origin": ""})
    return facts, inner, overflow


_QA_BOUNDARY_HEAD_RE = re.compile(r"^###\s+Границы\s+захода", re.I)


def _qa_rows(task_text: str) -> List[Tuple[bool, List[str]]]:
    """Строки таблиц раздела «Вопросы и ответы» постановки (без шапки и
    разделителя) с признаком «строка подраздела «### Границы захода»»
    (шаблон `task.md`: два списка — «Решения» и «Границы захода»); раздела
    нет — пусто."""
    m = _QA_HEAD_RE.search(task_text)
    if not m:
        return []
    sect = task_text[m.end():]
    nxt = re.search(r"^#{1,2}\s", sect, re.M)
    if nxt:
        sect = sect[:nxt.start()]
    out: List[Tuple[bool, List[str]]] = []
    boundary = False
    block: List[str] = []

    def flush() -> None:
        out.extend((boundary, sc.table_cells(row)) for row in _split_matrix_rows(block))
        block.clear()

    for line in sect.splitlines():
        if line.startswith("###"):
            flush()
            boundary = bool(_QA_BOUNDARY_HEAD_RE.match(line))
            continue
        block.append(line)
    flush()
    return out


def _qa_cells(task_text: str) -> List[List[str]]:
    """Ячейки всех строк таблиц раздела «Вопросы и ответы» (оба подраздела)."""
    return [cells for _, cells in _qa_rows(task_text)]


def task_questions(task_text: str) -> List[dict]:
    """Строки таблицы «Вопросы и ответы» постановки с ответом «—»."""
    out: List[dict] = []
    for cells in _qa_cells(task_text):
        if len(cells) < 3:
            continue
        answer = cells[2]
        if answer == "—" or answer.startswith("— ") or answer.startswith("—("):
            out.append({"n": cells[0], "question": cells[1], "answer": answer})
    return out


def all_task_questions(task_text: str) -> List[dict]:
    """Все строки таблицы «Вопросы и ответы» (для --questions --json)."""
    return [{"n": c[0], "question": c[1], "answer": c[2] if len(c) > 2 else ""}
            for c in _qa_cells(task_text) if len(c) >= 2]


def _q_ids(text: str) -> List["re.Match"]:
    """ID артефактов в тексте по порядку: верхний регистр (`_Q_ID_RE`) и строки
    НФТ (`_Q_NFR_ID_RE`)."""
    found = list(_Q_ID_RE.finditer(text)) + list(_Q_NFR_ID_RE.finditer(text))
    return sorted(found, key=lambda m: m.start())


def _question_notes(cell: str, boundary: bool = False) -> List[str]:
    """Замечания к одной ячейке «Вопрос агента» в порядке a → b → c → d → e → f;
    `boundary` — строка подраздела «Границы захода»."""
    # a. ID назван в двух случаях: (1) он в ярлыке markdown-ссылки, где есть
    # кириллица (форма реестра «ID Наименование» / «Наименование (ID)»; ярлык из
    # одного ID — не наименование); (2) прямо перед ним «Наименование» ( и не
    # больше 30 символов без скобок. Всё прочее — голый ID, в том числе точечная
    # нотация `ENT-001`.«Поле». Одно замечание на ID, даже если он встречается
    # и названным по случаю (2); ярлык ссылки (1) называет ID для всей ячейки
    named: set = set()
    for lm in _Q_MD_LINK_RE.finditer(cell):
        if _Q_CYR_RE.search(lm.group(1)):
            named.update(m.group(0) for m in _q_ids(lm.group(1)))
    text = _Q_MD_LINK_RE.sub(r"\1", cell)
    out: List[str] = []
    bare: List[str] = []
    for m in _q_ids(text):
        ident = m.group(0)
        # умолчание постановки `DFR-NNN` (_meta/rules/defaults.md) — основание
        # границы захода, не артефакт комплекта: наименования у него нет
        if ident.startswith("DFR-"):
            continue
        if ident in named or _Q_NAMED_BEFORE_RE.search(text[:m.start()]):
            continue
        if ident not in bare:
            bare.append(ident)
    out += [f"голый идентификатор «{i}» — рядом нет наименования" for i in bare]
    # b. префикс типа вместо наименования типа требований
    prefixes: List[str] = []
    for m in _Q_PREFIX_RE.finditer(text):
        if m.group(1) not in prefixes:
            prefixes.append(m.group(1))
    out += [f"префикс типа «{p}» вместо наименования типа требований "
            "(словами: уведомления, печатные формы…)" for p in prefixes]
    # c. вопрос реализации — одно замечание на строку, фразы как в тексте
    found: List[str] = []
    for ph in _Q_IMPL_PHRASES:
        m = re.search(re.escape(ph), text, re.I)
        if m and m.group(0) not in found:
            found.append(m.group(0))
    if found:
        out.append("вопрос реализации (" + ", ".join(f"«{f}»" for f in found)
                   + ") — физическое имя, тип и ограничения БД в forward не задаются")
    # d. нет рекомендации агента
    # пункт «Границ захода» — утверждение «что делаю / чего не делаю» с
    # основанием, рекомендации ему не нужно (правила опроса п. 6): любая строка
    # подраздела «### Границы захода», а вне подраздела — строка в форме
    # «… — по умолчанию DFR-NNN» (постановка без подразделов). Границу,
    # переписанную после ответа аналитика без DFR («добавляю — решение
    # аналитика»), старая форма считала вопросом без рекомендации — живой
    # прогон 27.10 (TEAMTB-202610272); голые ID в границах проверяются как везде
    in_boundary_section = boundary
    boundary = boundary or ("по умолчанию" in text.lower() and "DFR-" in text)
    # пункт о Feature-flag (шаблон task.md, первая строка «Решений») рекомендации не несёт:
    # имя флага называет аналитик, «Рекомендации нет: решает аналитик» — форма шаблона
    if "рекоменду" not in text.lower() and not boundary and not is_flag_item(text):
        out.append("нет рекомендации агента («Рекомендую …»)")
    # e. несколько вопросов в одной строке
    n_q = text.count("?")
    if n_q > 1:
        out.append(f"в одной строке несколько вопросов ({n_q} знаков «?») — один вопрос — один факт")
    # f. решение с основанием-умолчанием: пункт, закрытый `DFR-NNN`, — граница захода,
    # не решение (правила опроса п. 6); строки подраздела «Границы захода» не смотрятся;
    # строка вне подраздела в форме границы («… — по умолчанию DFR-NNN» без «Рекомендую»)
    # под признак не подпадает сама
    if not in_boundary_section:
        m = _Q_REC_DFR_RE.search(text)
        if m:
            out.append(f"решение с основанием {m.group(1)} — раз умолчание есть, это граница захода: "
                       "перенеси пункт в «Границы захода» («… — по умолчанию DFR-NNN»)")
    return out


def check_questions(task_text: str) -> List[str]:
    """Сторож формы таблицы «Вопросы и ответы» постановки (решение владельца
    2026-10-26): по ВСЕМ строкам, не только с ответом «—», проверяет ячейку
    «Вопрос агента» по правилам опроса канона `_meta/rules/questions.md` —
    механическая защита, не зависящая от того, прочитал ли агент правило.
    Замечания вида `вопрос N: <что не так>` — по порядку строк, внутри строки
    a → b → c → d → e → f. Раздела или таблицы нет — пусто (шаблон допускает
    заход без вопросов). Карточки не проверяются — шума по комплекту нет."""
    if not task_text:
        return []
    out: List[str] = []
    for k, (boundary, cells) in enumerate(_qa_rows(task_text), 1):
        if len(cells) < 2:
            continue
        n = cells[0] or str(k)
        out += [f"вопрос {n}: {x}" for x in _question_notes(cells[1], boundary)]
    return out


# --- сторож ответа аналитика и сторож решения о Feature-flag (2026-12-12) ------------
# Прогон change на слабой модели 12.12: семь границ захода записаны в конце захода с ответом
# «T-…-04 (границы приняты)», а строка T-04 постановки — «Постановка верна.»; решение о
# Feature-flag не спрошено. Оба сторожа судят только по файлу постановки tasks/<JIRA-ID>.md.
#
# Сторож ответа (13.12): строку постановки пишет человек, форма её речи не закрыта — текст
# строки не разбирается, по ней проверяется только то, что строка, на которую ссылается
# ответ, есть в «Постановке (дословно)». Толкование ответа пишет агент в ячейке «Ответ»
# после ссылки — значение из закрытого списка шаблона постановки (task.md): граница —
# «принято» или «иначе», прежняя запись «границы приняты» читается как «принято»; решение —
# «вариант (буква)» или «свой ответ»; после значения допустимо уточнение. Ошибку толкования
# сторож не ловит: дословная строка стоит рядом с толкованием в файле постановки.
# Сторож флага (13.12: строку аналитика по словам не читает): о флаге говорит запись агента
# в закрытой форме — пункт «Решений» по образцу шаблона постановки (task.md, первая строка
# «Решений») либо строка «Фактов по домам», факт которой начинается словом «Feature-flag»,
# с основанием — строкой постановки. «Feature-flag» — термин канона в форме шаблона.

_TASK_VERBATIM_HEAD_RE = re.compile(r"^##\s+Постановка\s+\(дословно\)", re.I | re.M)
# строка постановки: «- **T-<КЛЮЧ>-NN** (дата, автор): текст»
_TASK_LINE_RE = re.compile(r"^\s*[-*]\s+\*\*(T-[A-Za-z][\w-]*-\d+)\*\*\s*(?:\([^)]*\))?\s*:?\s*(.*)$")
_TASK_REF_RE = re.compile(r"(?<![\w-])T-[A-Za-z][\w-]*-\d+(?![\w-])")
# значение ячейки «Ответ» — ищется в тексте после первой ссылки на строку постановки
_ANS_BOUNDARY_RE = re.compile(r"(?<!\w)(?:принято|иначе|границы\s+приняты)(?!\w)", re.I)
_ANS_DECISION_RE = re.compile(r"(?<!\w)(?:вариант\s*\(\s*[^\W\d_]\s*\)|свой\s+ответ(?!\w))", re.I)
_FLAG_ITEM_RE = re.compile(r"^\W*feature-flag(?![\w-])", re.I)


def is_flag_item(question: str) -> bool:
    """Пункт «Решений» или факт «Фактов по домам» о Feature-flag: текст (без разметки)
    начинается словом «Feature-flag» (шаблон task.md: «**Feature-flag — <изменение>.** …»,
    «Feature-flag: …»)."""
    return bool(_FLAG_ITEM_RE.match(_Q_MD_LINK_RE.sub(r"\1", question)))


def task_lines(task_text: str) -> Dict[str, str]:
    """Строки раздела «Постановка (дословно)»: `T-<КЛЮЧ>-NN` → текст после шапки
    «(дата, автор):»; строки-продолжения пункта списка подклеиваются."""
    m = _TASK_VERBATIM_HEAD_RE.search(task_text or "")
    if not m:
        return {}
    sect = task_text[m.end():]
    nxt = re.search(r"^#{1,2}\s", sect, re.M)
    if nxt:
        sect = sect[:nxt.start()]
    out: Dict[str, str] = {}
    cur: Optional[str] = None
    for ln in sect.splitlines():
        lm = _TASK_LINE_RE.match(ln)
        if lm:
            cur = lm.group(1)
            out[cur] = lm.group(2).strip()
        elif cur and ln.strip() and ln[:1].isspace():
            out[cur] += " " + ln.strip()
        elif not ln.strip():
            cur = None
    return out


def _item_no(cell: str) -> Optional[int]:
    mm = re.match(r"^\s*(\d+)", cell or "")
    return int(mm.group(1)) if mm else None


def check_answers(task_text: str) -> List[str]:
    """Сторож ответа аналитика: пункты «Решений» и «Границ захода» с ответом-ссылкой на строку
    постановки. Строки нет в «Постановке (дословно)» — замечание. В тексте ячейки после первой
    ссылки нет значения из закрытого списка — замечание: граница — «принято» или «иначе»
    (прежняя запись «границы приняты» — «принято»), решение — «вариант (буква)» или «свой
    ответ». Текст строки аналитика не разбирается. Пустой ответ, «—» (долг «открытый вопрос»)
    и ответ без ссылки не проверяются."""
    if not task_text:
        return []
    lines = task_lines(task_text)
    out: List[str] = []
    for k, (boundary, cells) in enumerate(_qa_rows(task_text), 1):
        if len(cells) < 3:
            continue
        ans = cells[2].strip()
        if not ans or ans.startswith("—"):
            continue
        first = _TASK_REF_RE.search(ans)
        if not first:
            continue
        label = cells[0].strip() or str(k)
        for ref in dict.fromkeys(_TASK_REF_RE.findall(ans)):
            if ref not in lines:
                out.append(f"п. {label}: ответ ссылается на строку {ref}, её нет в «Постановке "
                           "(дословно)» — запиши ответ аналитика строкой постановки дословно")
        value_re = _ANS_BOUNDARY_RE if boundary else _ANS_DECISION_RE
        if not value_re.search(ans[first.end():]):
            out.append(f"п. {label}: в ячейке «Ответ» нет значения — для границы «принято» или "
                       "«иначе», для решения «вариант (буква)» или «свой ответ»; запиши, как понят "
                       "ответ аналитика")
    return out


def check_feature_flag(task_text: str) -> List[str]:
    """Сторож решения о Feature-flag (норма канона: по каждому самостоятельному изменению
    аналитик называет флаг или говорит «флаг не требуется»; умолчания нет). Тихо, если в
    «Решениях» есть пункт, который начинается словом «Feature-flag», либо каждая строка
    «Фактов по домам», факт которой начинается словом «Feature-flag», ссылается в основании
    на строку, которая есть в «Постановке (дословно)». Ни пункта, ни строки факта — замечание
    «нет решения»; строка факта без такой ссылки — замечание о факте. Строки аналитика по
    словам не читаются."""
    if not task_text:
        return []
    if any(not b and len(c) >= 2 and is_flag_item(c[1]) for b, c in _qa_rows(task_text)):
        return []
    facts = [basis for fact, basis in _fact_rows(task_text) if is_flag_item(fact)]
    if not facts:
        return ["нет решения о Feature-flag: аналитик сказал о флаге в постановке — добавь в "
                "«Факты по домам» строку «Feature-flag: …» с основанием — строкой постановки; "
                "не сказал — добавь в «Решения» пункт по образцу шаблона постановки; имя флага "
                "не предлагай"]
    lines = task_lines(task_text)
    return ["факт «Feature-flag»: в основании нет строки постановки T-…, которая есть в "
            "«Постановке (дословно)»"
            for basis in facts if not any(r in lines for r in _TASK_REF_RE.findall(basis))]


# --- журнал раундов постановки (check_rounds) ---------------------------------------------------
_QA_ROUNDS_HEAD_RE = re.compile(r"^###\s+Раунды\s*$", re.I)
_ROUND_LINE_RE = re.compile(r"^-\s*Раунд\s+(\d+)\s*[—–-]\s*пункт\w*\s+(.+?)\s*,\s*показан\s+после\s+"
                            r"(T-[A-Za-z][\w-]*-\d+)\s*\.?\s*$", re.I)
_ROUND_AFTER_RE = re.compile(r"^-\s*После\s+(T-[A-Za-z][\w-]*-\d+)\s*\(\s*п\.\s*(\d+)\s*[—–-]\s*иначе\s*\)"
                             r"\s*:\s*новых\s+пунктов\s+нет\s*(?:[—–-]\s*(.*?))?\s*\.?\s*$", re.I)
_ROUND_PART_RE = re.compile(r"^\s*(\d{1,3})\s*(?:(?:[–—]|-)\s*(\d{1,3}))?\s*$")
_OTHERWISE_RE = re.compile(r"(?<!\w)иначе(?!\w)", re.I)
_ANALOG_RE = re.compile(r"(?<!\w)аналог\w*", re.I)
_DFR_RE = re.compile(r"(?<![\w-])DFR-\d{3}(?!\d)")
# пункт таблиц, названный в основании факта: «граница 4», «вопрос 1», «решение 2», «пункт 3»,
# «п. 5»; «п. N» сразу за строкой постановки («T-…-01, п. 1», «T-…-01 (п. 1)») — пункт
# постановки, не таблиц, и вырезается до поиска
_ITEM_NAMED_RE = re.compile(r"(?<!\w)(?:границ\w*|вопрос\w*|решени\w*|пункт\w*|пп?\.|№)\s*(\d{1,3})(?!\d)",
                            re.I)
_TASK_REF_ITEM_RE = re.compile(r"(?<![\w-])T-[A-Za-z][\w-]*-\d+(?:\s*,\s*|\s*\(\s*)пп?\.\s*"
                               r"\d{1,3}(?:\s*(?:[,–—]|-|и)\s*\d{1,3})*\s*\)?", re.I)
_FACTS_HEAD_RE = re.compile(r"^##\s+Факты\s+по\s+домам", re.I | re.M)
_ROUND_FORM = "«- Раунд N — пункты A–B, показан после T-<JIRA-ID>-NN»"
_FACT_HEAD_LEN = 60


def _ref_parts(ref: str) -> Tuple[str, int]:
    head, _, num = ref.rpartition("-")
    return head, int(num)


def task_rounds(task_text: str) -> dict:
    """Журнал раундов: {section: есть подраздел, rounds: [{k, items, after, line}],
    afters: [{ref, n, reason, line}], bad: [строка]} по подразделу «### Раунды» раздела
    «Вопросы и ответы» (до следующего заголовка)."""
    out = {"section": False, "rounds": [], "afters": [], "bad": []}
    m = _QA_HEAD_RE.search(task_text or "")
    if not m:
        return out
    sect = task_text[m.end():]
    nxt = re.search(r"^#{1,2}\s", sect, re.M)
    if nxt:
        sect = sect[:nxt.start()]
    inside = False
    for ln in sect.splitlines():
        if ln.startswith("#"):
            inside = bool(_QA_ROUNDS_HEAD_RE.match(ln))
            out["section"] = out["section"] or inside
            continue
        s = ln.strip()
        if not inside or not s.startswith("-"):
            continue
        rm = _ROUND_LINE_RE.match(s)
        am = _ROUND_AFTER_RE.match(s)
        items: set = set()
        ok = bool(rm)
        if rm:
            for part in rm.group(2).split(","):
                pm = _ROUND_PART_RE.match(part)
                if not pm:
                    ok = False
                    break
                lo = int(pm.group(1))
                hi = int(pm.group(2)) if pm.group(2) else lo
                if not lo <= hi <= lo + 200:
                    ok = False
                    break
                items.update(range(lo, hi + 1))
        if ok:
            out["rounds"].append({"k": int(rm.group(1)), "items": items, "after": rm.group(3),
                                  "line": s})
        elif am:
            out["afters"].append({"ref": am.group(1), "n": int(am.group(2)),
                                  "reason": (am.group(3) or "").strip(), "line": s})
        else:
            out["bad"].append(s)
    return out


def _qa_items(task_text: str) -> List[dict]:
    """Пункты таблиц «Решения» и «Границы захода» с номером: {n, boundary, question, answer,
    answered}."""
    out = []
    for boundary, cells in _qa_rows(task_text):
        if len(cells) < 3:
            continue
        num = _item_no(cells[0])
        if num is None:
            continue
        ans = cells[2].strip()
        out.append({"n": num, "boundary": boundary, "question": cells[1], "answer": ans,
                    "answered": bool(ans) and not ans.startswith("—")})
    return out


def _fmt_items(nums) -> str:
    """1, 2, 3, 5 → «1–3, 5»."""
    ns = sorted(set(nums))
    parts, i = [], 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        parts.append(str(ns[i]) if i == j else f"{ns[i]}–{ns[j]}")
        i = j + 1
    return ", ".join(parts)


def _fact_rows(task_text: str) -> List[Tuple[str, str]]:
    """(факт, основание) строк таблицы раздела «Факты по домам»; колонка «Основание» — по
    шапке таблицы, без шапки — последняя."""
    m = _FACTS_HEAD_RE.search(task_text or "")
    if not m:
        return []
    sect = task_text[m.end():]
    nxt = re.search(r"^#{1,2}\s", sect, re.M)
    if nxt:
        sect = sect[:nxt.start()]
    lines = sect.splitlines()
    col = -1
    for i, ln in enumerate(lines):
        if _TABLE_SEP_RE.match(ln.strip()) and i > 0:
            head = [c.strip().lower() for c in sc.table_cells(lines[i - 1])]
            if "основание" in head:
                col = head.index("основание")
            break
    out = []
    for row in _split_matrix_rows(lines):
        cells = sc.table_cells(row)
        if len(cells) < 2:
            continue
        basis = cells[col] if -len(cells) <= col < len(cells) else ""
        out.append((cells[0].strip(), basis))
    return out


def _fact_notes(task_text: str, items: List[dict]) -> List[str]:
    """Сверка 5: факт с основанием «аналог…» или `DFR-NNN` называет пункт таблиц; для
    `DFR-NNN` достаточно умолчания, названного в тексте одной из границ."""
    nums = {it["n"] for it in items}
    boundary_text = " ".join(it["question"] for it in items if it["boundary"])
    out = []
    for fact, basis in _fact_rows(task_text):
        analog = bool(_ANALOG_RE.search(basis))
        dfrs = list(dict.fromkeys(_DFR_RE.findall(basis)))
        if not analog and not dfrs:
            continue
        stripped = _TASK_REF_ITEM_RE.sub(" ", basis)
        named = any(int(n) in nums for n in _ITEM_NAMED_RE.findall(stripped))
        if named:
            continue
        dfr_open = [d for d in dfrs if d not in boundary_text]
        if not analog and not dfr_open:
            continue
        how = []
        if analog:
            how.append("аналогом в комплекте")
        if dfr_open:
            how.append("умолчанием " + ", ".join(dfr_open))
        head = re.sub(r"\s+", " ", fact)
        head = head if len(head) <= _FACT_HEAD_LEN else head[:_FACT_HEAD_LEN].rstrip() + "…"
        out.append(f"факт «{head}»: закрыт {' и '.join(how)}, но пунктом «Границ захода» не "
                   "назван — добавь границу и впиши в основание «граница N»")
    return out


def check_rounds(task_text: str) -> List[str]:
    """Сторож журнала раундов: всё, что закрыто не словами аналитика и не правилом канона, стоит
    пунктом с номером, и пункт показан аналитику раньше, чем на него получен ответ. Сверки 1–6
    (см. шапку, п. 11); строку раунда из ответов не выводит."""
    if not task_text:
        return []
    items = _qa_items(task_text)
    lines = task_lines(task_text)
    j = task_rounds(task_text)
    out: List[str] = []
    for s in j["bad"]:
        out.append(f"строка журнала раундов не разобрана: «{s}» — форма: {_ROUND_FORM} либо "
                   "«- После T-<JIRA-ID>-KK (п. N — иначе): новых пунктов нет — <основание>»")
    if items and not j["rounds"]:
        out.append("журнала раундов нет: в «Вопросах и ответах» перед «Решениями» впиши подраздел "
                   f"«### Раунды» — строка на каждый показ аналитику: {_ROUND_FORM}")
    if j["rounds"]:
        nums = {it["n"] for it in items}
        member: Dict[int, List[int]] = {}
        for r in j["rounds"]:
            for n in sorted(r["items"]):
                member.setdefault(n, []).append(r["k"])
                if n not in nums:
                    out.append(f"раунд {r['k']}: пункта {n} нет в таблицах «Решения» и «Границы "
                               "захода»")
            if r["after"] not in lines:
                out.append(f"раунд {r['k']}: показан после {r['after']} — такой строки нет в "
                           "«Постановке (дословно)»")
        by_k = {r["k"]: r for r in j["rounds"]}
        for it in items:
            ks = member.get(it["n"], [])
            if not ks:
                out.append(f"пункт {it['n']} вне раундов: пункт, появившийся после ответа "
                           "аналитика, — следующий раунд: впиши строку раунда, покажи пункт и "
                           "дождись ответа; прямые слова аналитика пунктом не делай — это факт "
                           "с основанием T-…")
                continue
            if len(ks) > 1:
                out.append(f"пункт {it['n']} входит в раунды {', '.join(map(str, ks))} — пункт "
                           "показывается одним раундом")
                continue
            r = by_k[ks[0]]
            if not it["answered"] or r["after"] not in lines:
                continue
            head, shown = _ref_parts(r["after"])
            refs = [x for x in _TASK_REF_RE.findall(it["answer"]) if _ref_parts(x)[0] == head]
            if not refs:
                continue
            last = max(refs, key=lambda x: _ref_parts(x)[1])
            if _ref_parts(last)[1] <= shown:
                out.append(f"пункт {it['n']}: ответ {last} не позже показа раунда {r['k']} "
                           f"(показан после {r['after']}) — аналитик пункт не видел: покажи "
                           "раунд и дождись ответа")
        for a in j["afters"]:
            if not a["reason"]:
                out.append(f"строка «{a['line']}»: основание пусто — назови, почему новых "
                           "пунктов нет")
    # 6. след после «иначе» у границы
    for it in items:
        if not it["boundary"] or not _OTHERWISE_RE.search(it["answer"]):
            continue
        refs = _TASK_REF_RE.findall(it["answer"])
        if not refs:
            continue
        last = max(refs, key=lambda x: _ref_parts(x)[1])
        head, kk = _ref_parts(last)
        later = any(_ref_parts(r["after"])[0] == head and _ref_parts(r["after"])[1] >= kk
                    for r in j["rounds"])
        closed = any(a["ref"] == last and a["n"] == it["n"] and a["reason"] for a in j["afters"])
        if not (later or closed):
            out.append(f"граница {it['n']} решена иначе ({last}): повтори для неё разбор по "
                       "домам; факты, закрытые аналогом или умолчанием, — пункты следующего "
                       "раунда; новых пунктов нет — впиши в «Раунды» строку «- После "
                       f"{last} (п. {it['n']} — иначе): новых пунктов нет — <основание>»")
    out.extend(_fact_notes(task_text, items))
    return out


def rounds_state(task_text: str, notes: List[str]) -> List[str]:
    """Строки состояния раундов для --questions и последняя строка — переход."""
    items = {it["n"]: it for it in _qa_items(task_text or "")}
    rounds = sorted(task_rounds(task_text or "")["rounds"], key=lambda r: r["k"])
    out: List[str] = []
    first_open = None
    for r in rounds:
        open_ = sorted(n for n in r["items"] if n in items and not items[n]["answered"])
        out.append(f"раунд {r['k']}: пунктов {len(r['items'])}, "
                   + (f"без ответа: {', '.join(map(str, open_))}" if open_ else "без ответа нет"))
        if open_ and first_open is None:
            first_open = r
    if notes:
        out.append("дальше: исправь замечания и запусти снова")
    elif first_open is not None:
        out.append(f"дальше: покажи аналитику раунд {first_open['k']} (пункты "
                   f"{_fmt_items(first_open['items'])}) и жди ответа; комплект не правь")
    elif any(not it["answered"] for it in items.values()):
        out.append("дальше: исправь замечания и запусти снова")
    else:
        out.append("дальше: к правкам")
    return out


def collect_questions(task_text: Optional[str], matrix: dict) -> dict:
    """Раздел «Открытые вопросы»: вопросы постановки без ответа и
    добавленные долги вида «открытый вопрос»."""
    qs = task_questions(task_text) if task_text else []
    debts = [d for d in matrix["added"]["debts"] if d["kind"] == "открытый вопрос"]
    return {"questions": qs, "debts": debts}


def pick_task(files: List[dict], task_arg: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """(JIRA-ID, ошибка). Без --task — из единственной изменённой или новой
    постановки в дельте; несколько — ошибка (код 2); ни одной — None."""
    if task_arg:
        return task_arg.strip(), None
    tasks = [f for f in files if f["kind"] == "task" and f["action"] != "снят"]
    if len(tasks) > 1:
        names = ", ".join(f"`{t['path']}`" for t in tasks)
        return None, (f"в дельте несколько постановок ({names}) — задайте --task <JIRA-ID>")
    if tasks:
        return Path(tasks[0]["path"]).stem, None
    return None, None


def check_task_file(kit: Path, task_id: Optional[str], notes: List[str]) -> Tuple[Optional[str], str]:
    """(текст постановки | None, имя задачи). Сторожит существование файла
    и frontmatter `type: task`, `task: <JIRA-ID>`."""
    if not task_id:
        notes.append("постановка в дельте не найдена и --task не задан — разделы по постановке пусты")
        return None, ""
    path = kit / "tasks" / f"{task_id}.md"
    if not path.is_file():
        notes.append(f"файл постановки не найден: `tasks/{task_id}.md`")
        return None, ""
    fm = sc.read_frontmatter(path)
    if fm is None:
        notes.append(f"frontmatter постановки `tasks/{task_id}.md` не разбирается (блок не закрыт)")
        fm = {}
    if fm.get("type") != "task":
        notes.append(f"постановка `tasks/{task_id}.md`: в frontmatter нет `type: task`")
    if fm.get("task") != task_id:
        notes.append(f"постановка `tasks/{task_id}.md`: frontmatter `task:` = "
                     f"«{fm.get('task', '')}», ожидается `{task_id}`")
    text = path.read_text(encoding="utf-8", errors="replace")
    m = _TASK_TITLE_RE.search(text)
    name = m.group(2).strip() if m else ""
    if not name:
        notes.append(f"постановка `tasks/{task_id}.md`: заголовок `# {task_id}. <имя>` не найден")
    return text, name


def find_service(kit: Path, task_text: Optional[str], files: List[dict]) -> str:
    """service — из frontmatter постановки, иначе изменённой карточки, иначе
    любой карточки комплекта."""
    if task_text:
        m = re.search(r"^service:\s*(.+?)\s*$", task_text.split("\n---", 1)[0], re.M)
        if m:
            return m.group(1).strip().strip("'\"")
    candidates = [kit / f["path"] for f in files if f["kind"] == "card" and f["action"] != "снят"]
    for p in candidates:
        fm = sc.read_frontmatter(p) if p.is_file() else {}
        if fm and fm.get("service"):
            return str(fm["service"]).strip().strip("'\"")
    for p in sorted(kit.rglob("*.md")):
        if sc.is_task_file(p, kit):
            continue
        fm = sc.read_frontmatter(p)
        if fm and fm.get("service"):
            return str(fm["service"]).strip().strip("'\"")
    return ""


# --- сборка ----------------------------------------------------------------------

def build(repo: Path, base_arg: Optional[str] = None,
          task_arg: Optional[str] = None) -> Tuple[Optional[dict], Optional[str]]:
    """(данные отчёта, ошибка). Ошибка — отчёт собрать нельзя (код 2)."""
    repo = repo.resolve()
    top = git_toplevel(repo)
    if top is None:
        return None, f"не git-репозиторий: {repo}"
    kit, why = kit_root(repo)
    if kit is None:
        return None, why
    notes: List[str] = []
    base, base_notes = resolve_base(top, base_arg)
    notes.extend(base_notes)
    changed, git_notes = changed_files(top, base)
    notes.extend(git_notes)
    matrix_path = kit / "traceability-matrix.md"
    matrix_now = matrix_path.read_text(encoding="utf-8", errors="replace")
    matrix_git_rel = matrix_path.resolve().relative_to(top).as_posix()
    matrix_base = _show_base(top, base, matrix_git_rel)
    base_registry, _ = ld.parse_matrix(matrix_base or "")

    files = collect_files(top, kit, base, changed, base_registry, notes)["files"]
    task_id, err = pick_task(files, task_arg)
    if err:
        return None, err
    task_text, task_name = check_task_file(kit, task_id, notes)
    if task_text:
        notes.extend(check_questions(task_text))
    matrix_rec = next((f for f in files if f["kind"] == "matrix"), None)
    matrix = collect_matrix(top, base, {"path": matrix_rec["git_path"], "status": matrix_rec["status"],
                                        "old": matrix_rec["old"]} if matrix_rec else None)
    fold_removed_sources(matrix, matrix_base, matrix_now)
    facts, inner, overflow = collect_facts(top, base, files, notes)
    ids = collect_ids(kit, files, matrix_now, matrix_base, inner, notes)
    affected = collect_affected(kit, files)
    questions = collect_questions(task_text, matrix)
    branch = _git(top, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() or "—"
    base_sha = (_git(top, "rev-parse", "--short", base).stdout.strip() if base else "") or "—"
    data = {"task": task_id or "", "task_name": task_name,
            "service": find_service(kit, task_text, files),
            "branch": branch, "base": base or "", "base_sha": base_sha,
            "repo": str(repo), "kit": str(kit),
            "files": files, "ids": ids, "matrix": matrix, "affected": affected,
            "facts": facts, "facts_overflow": overflow, "questions": questions,
            "notes": notes}
    return data, None


# --- рендер ----------------------------------------------------------------------

def _debt_line(d: dict) -> str:
    frm = ", ".join(d["from"]) or "—"
    if d["kind"] == "нет цели":
        name = f" «{d['name']}»" if d["name"] else ""
        owner = f" у владельца {d['owner']}" if d["owner"] else ""
        return f"нет целевого артефакта {d['type']}{name}{owner} (от {frm})"
    resp = f"; ответственный: {d['responsible']}" if d["responsible"] else ""
    src = f"; источник: {d['source']}" if d["source"] else ""
    return f"долг «{d['kind']}»: «{d['name']}» (от {frm}{resp}{src})"


def render(data: dict) -> str:
    """Markdown-отчёт по шаблону канона `_meta/templates/delta-report.md`."""
    tid = data["task"] or "задача не определена"
    name = data["task_name"] or "—"
    L: List[str] = [f"# Отчёт дельты: {tid} — {name}", ""]
    task_ref = f"`tasks/{data['task']}.md`, строки `T-{data['task']}-NN`" if data["task"] else "не задана"
    L.append(f"Постановка: {task_ref}. Комплект `{data['service'] or '—'}`, ветка "
             f"`{data['branch']}`, база `{data['base'] or 'рабочее дерево'}` ({data['base_sha']}).")
    L += ["", "## Изменённые файлы", ""]
    cards = [f for f in data["files"] if f["kind"] != "task"]
    if cards:
        L += ["| Файл | Действие | Карточка |", "|---|---|---|"]
        for f in cards:
            action = f["action"] + (f" (из `{f['old']}`)" if f["old"] else "")
            card = f"`{f['id']}`" if f["id"] else "—"
            if f["type"]:
                card += f" ({f['type']})"
            if f["kind"] == "matrix":
                card = "матрица"
            if not f["in_kit"]:
                action += ", вне комплекта"
            L.append(f"| `{f['path']}` | {action} | {card} |")
    else:
        L.append("Изменённых файлов, кроме постановки, нет.")
    tasks = [f for f in data["files"] if f["kind"] == "task"]
    for t in tasks:
        L += ["", f"Постановка: `{t['path']}` — {t['action']}" + (f", `{t['id']}`" if t["id"] else "") + "."]
    ids = data["ids"]
    L += ["", "## Идентификаторы", ""]
    new = ", ".join(f"`{i}`" for i in ids["new"]) or "`—`"
    removed = ", ".join(f"`{i}`" for i in ids["removed"]) or "`—`"
    ok = ("дублей и пропусков нет"
          if not (ids["duplicates"] or ids["outside_registry"] or ids["missing_files"])
          else "есть замечания — см. «Замечания прибора»")
    L.append(f"Новые: {new} (по реестру матрицы, {ok}). Снятые: {removed}.")
    if ids["inner"]:
        L += ["", "Новые внутренние идентификаторы: "
              + "; ".join(f"`{cid}`: {', '.join(v)}" for cid, v in ids["inner"].items()) + "."]
    m = data["matrix"]
    L += ["", "## Матрица трассировки", ""]
    gone = m.get("sources_removed")
    if gone:
        L += [f"Снят раздел «{gone['title']}»: строк {gone['rows']}, из них с заполненным «Основанием» "
              f"{gone['based']}.", ""]
    if not m["changed"]:
        L.append("Матрица не изменена.")
    else:
        a, r = m["added"], m["removed"]
        L.append("Новые строки реестра: "
                 + (", ".join(f"`{x['id']}` ({x['type'] or 'тип не указан'}, `{x['file']}`)"
                              for x in a["registry"]) or "нет") + ".")
        if r["registry"]:
            L.append("Снятые строки реестра: " + ", ".join(f"`{x['id']}`" for x in r["registry"]) + ".")
        L += ["", "Связи (добавлено):"] + ([f"- `{x}`" for x in a["links"]] or ["- нет"])
        if r["links"]:
            L += ["", "Связи (снято):"] + [f"- `{x}`" for x in r["links"]]
        L += ["", "Долги (добавлено):"] + ([f"- {_debt_line(d)}" for d in a["debts"]] or ["- нет"])
        if r["debts"]:
            L += ["", "Долги (снято):"] + [f"- {_debt_line(d)}" for d in r["debts"]]
    L += ["", "## Затронуто", ""]
    if not data["affected"]:
        L.append("Изменённых карточек нет.")
    for a in data["affected"]:
        if a["referrers"]:
            refs = ", ".join(f"`{x['id']}`" + (" (изменена в этой дельте)" if x["changed"]
                                                else " (не изменена — почему: …)")
                             for x in a["referrers"])
            L.append(f"- `{a['id']}` ({a['action']}): ссылаются {refs}.")
        else:
            L.append(f"- `{a['id']}` ({a['action']}): ссылающихся карточек нет.")
    L += ["", "## Факты и происхождение", "",
          "| Факт (что записано) | Где | Происхождение |", "|---|---|---|"]
    for f in data["facts"]:
        L.append(f"| {f['fact']} | {f['where']} | {f['origin']} |")
    if not data["facts"]:
        L.append("| — | — | — |")
    if data["facts_overflow"]:
        L.append(f"| …ещё {data['facts_overflow']} | | |")
    L += ["", "Происхождение — одно из четырёх: `T-NN` (постановка), ID карточки (комплект), "
          "адрес внешнего доказательства, номер вопроса. Колонку заполняет агент; строк без "
          "происхождения в таблице быть не должно."]
    q = data["questions"]
    L += ["", "## Открытые вопросы", ""]
    if not q["questions"] and not q["debts"]:
        L.append("нет")
    for x in q["questions"]:
        L.append(f"- вопрос {x['n']}: {x['question']} — ответ: {x['answer']}")
    for d in q["debts"]:
        L.append(f"- долг: {_debt_line(d)}")
    L += ["", "## Проверки", "", _REPORT_SEMANTIC_STUB, "",
          "`selfcheck`: …; `link_debts`: …; гейт переноса (режим репозитория документации): "
          "`READY` / `NOT READY` — отчёт приложен."]
    if data["notes"]:
        L += ["", "## Замечания прибора", ""] + [f"- {n}" for n in data["notes"]]
    return "\n".join(L) + "\n"


def card_index(kit: Path) -> Dict[str, Path]:
    """ID карточки → файл (frontmatter `id`; README-реестры не считаются,
    как в transfer_gate.card_referrers)."""
    out: Dict[str, Path] = {}
    for f in kit.rglob("*.md"):
        if f.name.lower() == "readme.md" or sc.is_task_file(f, kit) or sc.in_dot_dir(f, kit):
            continue
        fid = (sc.read_frontmatter(f) or {}).get("id")
        if fid:
            out[str(fid)] = f
    return out


def affected_before(kit: Path, ids: List[str]) -> Tuple[List[dict], List[str]]:
    """Режим --affected (решение владельца 2026-10-21): до правок, по ID
    карточек, которые собираются менять, — кто на них ссылается относительной
    ссылкой (входящие, transfer_gate.card_referrers) и на кого ссылаются они
    (исходящие). Детерминированный перечень соседей для шага
    «Разбор постановки и затронутые карточки» входа change — агент любой силы получает его
    из прибора, а не из памяти. Матрица и README-реестры не считаются.
    Возвращает (записи по ID, замечания)."""
    index = card_index(kit)
    by_path = {p.resolve(): i for i, p in index.items()}
    referrers = tg.card_referrers(kit)
    rows: List[dict] = []
    notes: List[str] = []
    for cid in ids:
        f = index.get(cid)
        if f is None:
            notes.append(f"карточка `{cid}` не найдена (frontmatter `id` ни у одного файла комплекта)")
            continue
        outgoing: List[str] = []
        text = f.read_text(encoding="utf-8", errors="replace")
        for rel in tg._MD_LINK_RE.findall(text):
            try:
                tid = by_path.get((f.parent / rel).resolve())
            except OSError:
                tid = None
            if tid and tid != cid and tid not in outgoing:
                outgoing.append(tid)
        # входящие — только карточки комплекта: постановки tasks/ (id T-…) и файлы
        # вне индекса соседями не считаются
        incoming = [i for i in referrers.get(cid, []) if i in index]
        rows.append({"id": cid, "file": f.relative_to(kit).as_posix(),
                     "incoming": incoming, "outgoing": sorted(outgoing)})
    return rows, notes


def render_affected(rows: List[dict], notes: List[str]) -> str:
    L = ["# Затронуто до правок", "",
         "Соседи карточек по относительным ссылкам (матрица и README-реестры не считаются). "
         "Каждая входящая карточка — кандидат в «Затронуто» постановки: меняется или остаётся "
         "со ссылкой — решает разбор по домам.", ""]
    for r in rows:
        L.append(f"## {r['id']} (`{r['file']}`)")
        L.append("")
        L.append("- ссылаются на неё: " + (", ".join(f"`{i}`" for i in r["incoming"]) if r["incoming"] else "нет"))
        L.append("- она ссылается на: " + (", ".join(f"`{i}`" for i in r["outgoing"]) if r["outgoing"] else "нет"))
        L.append("")
    if notes:
        L += ["## Замечания прибора", ""] + [f"- {n}" for n in notes] + [""]
    return "\n".join(L)


# --- сторож отчёта дельты перед сдачей (--check) -----------------------------

_REPORT_TITLE_RE = re.compile(r"^#\s+Отчёт дельты:\s*(\S+)", re.M)
_REPORT_SECTION_RE = re.compile(r"^##\s+(.+?)\s*$", re.M)
_REPORT_FILE_ROW_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|", re.M)
_REPORT_TASK_LINE_RE = re.compile(r"^Постановка:\s*`([^`]+)`", re.M)
# заглушки, которые печатает render(): агент обязан их заменить
_REPORT_WHY_STUB = "почему: …"
_REPORT_CHECKS_STUBS = ("`selfcheck`: …", "`READY` / `NOT READY`")
# строка итога смысловой самопроверки — текст шаблона канона delta-report.md, раздел «Проверки»
# (12.12.2026); абзац может быть перенесён на несколько строк — читается до пустой строки
_REPORT_SEMANTIC_PREFIX = "Смысловая самопроверка:"
_REPORT_SEMANTIC_STUB = ("Смысловая самопроверка: проверено карточек …, находок …, исправлено …, "
                         "вопросов ….")


def _report_sections(text: str) -> Dict[str, str]:
    """Разделы отчёта `## Имя` → текст раздела (до следующего `## `)."""
    parts = _REPORT_SECTION_RE.split(text)
    return {parts[i].strip(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def check_report(report_text: str, repo: Optional[Path] = None, base: Optional[str] = None,
                 task: Optional[str] = None, report_path: Optional[Path] = None) -> List[str]:
    """Сторож заполненного отчёта дельты перед сдачей в описание MR. Проверяет
    то, что агент обязан дописать после сборки прибором (шаблон канона
    `_meta/templates/delta-report.md`), и свежесть отчёта: `repo` задан —
    дельта рабочего дерева собирается заново и файлы, которых нет в разделе
    «Изменённые файлы», — замечание (отчёт собран до части правок, живой прогон
    27.10: «матрица не изменена» при изменённой матрице). Замечания — строки;
    код выхода не меняют. `report_path` — путь отчёта: рядом с ним ищется протокол гейта
    (п. 12); без него пункт не проверяется."""
    notes: List[str] = []
    secs = _report_sections(report_text)
    if not _REPORT_TITLE_RE.search(report_text) or "Факты и происхождение" not in secs:
        notes.append("это не отчёт дельты по шаблону канона: нет заголовка «# Отчёт дельты: …» "
                     "или раздела «Факты и происхождение» — собери `--task <JIRA-ID> --out <файл>`")
        return notes
    # 1. факты без происхождения (служебные строки прибора «…ещё N» и «—» не считаются)
    rows = [sc.table_cells(r) for r in _split_matrix_rows(secs["Факты и происхождение"].splitlines())]
    rows = [r for r in rows if len(r) >= 3 and not r[0].startswith("…ещё") and r[0].strip() != "—"]
    empty = [r for r in rows if not r[2].strip()]
    if empty:
        notes.append(f"фактов без происхождения: {len(empty)} из {len(rows)} — колонку "
                     "«Происхождение» заполняет агент (строка постановки T-NN, ID карточки "
                     "комплекта или номер вопроса), строк без происхождения быть не должно")
    # 2. затронутые карточки с заглушкой «почему: …»
    n_why = secs.get("Затронуто", "").count(_REPORT_WHY_STUB)
    if n_why:
        notes.append(f"затронутые карточки без ответа «почему не изменена»: {n_why} — заглушка "
                     "«почему: …» заменяется причиной (или карточка правится)")
    # 3. раздел «Проверки» — шаблонный текст или пусто
    chk = secs.get("Проверки", "")
    if not chk.strip() or any(s in chk for s in _REPORT_CHECKS_STUBS):
        notes.append("раздел «Проверки» не заполнен — результаты selfcheck, link_debts и гейта "
                     "переноса вписываются после прогона (новых ✗ нет / NOT READY с чем)")
    # 3а. итог смысловой самопроверки: строки нет или в её абзаце осталось «…»
    sem = ""
    for para in re.split(r"\n\s*\n", chk):
        if para.strip().startswith(_REPORT_SEMANTIC_PREFIX):
            sem = para
            break
    if not sem or "…" in sem:
        notes.append("итог смысловой самопроверки не заполнен — первая строка раздела «Проверки»: "
                     "«Смысловая самопроверка: проверено карточек N, находок N, исправлено N, "
                     "вопросов N.» (скилл review-requirements-consistency, раздел «Самопроверка "
                     "автора в режиме изменения»)")
    # 4. блок «Замечания прибора» оставлен как есть
    rem = [ln for ln in secs.get("Замечания прибора", "").splitlines() if ln.startswith("- ")]
    if rem:
        notes.append(f"блок «Замечания прибора» не разобран: {len(rem)} — каждое либо исправлено "
                     "в комплекте, либо объяснено в отчёте как предсуществующее")
    # 5. свежесть: дельта рабочего дерева против раздела «Изменённые файлы»
    if repo is not None:
        if task is None:
            m = _REPORT_TITLE_RE.search(report_text)
            task = m.group(1) if m else None
        try:
            data, err = build(repo, base, task)
        except Exception as e:  # noqa: BLE001
            data, err = None, repr(e)
        if err or data is None:
            notes.append(f"сверка с дельтой рабочего дерева не выполнена: {err}")
        else:
            files_sec = secs.get("Изменённые файлы", "")
            listed = set(_REPORT_FILE_ROW_RE.findall(files_sec)) | set(_REPORT_TASK_LINE_RE.findall(files_sec))
            missing = sorted({f["path"] for f in data["files"]} - listed)
            if missing:
                notes.append("отчёт собран до части правок — в дельте есть файлы, которых нет в "
                             "«Изменённых файлах»: " + ", ".join(f"`{p}`" for p in missing)
                             + " — пересобери отчёт после всех правок (включая матрицу) и "
                             "заполни заново")
            # 6. план против дельты: карточки, которые постановка обещает править,
            #    а в дельте их нет (прогон 27.10, TEAMTB-202610274: матрица и формы
            #    просмотра обещаны, не тронуты — отчёт честно писал «матрица не
            #    изменена», и сторож молчал)
            notes.extend(_plan_vs_delta_notes(Path(data["kit"]), data))
            # 7. новые ID вида, который ведёт реестр матрицы, — без строки в матрице
            notes.extend(_new_ids_outside_matrix_notes(Path(data["kit"]), data))
            # 8. markdown-ссылки постановки: битые (пути от корня, а файл в tasks/)
            #    и ведущие вне репозитория (на канон ../docs-o2new) — прогон 28.10,
            #    TEAMTB-202610281: 9 новых блокеров CORE-06 (ныне TECH-006) гейта из одного файла
            notes.extend(_task_links_notes(Path(data["kit"]), data))
            # 9. форма карточек, созданных в заходе: selfcheck по комплекту показывает
            #    прежнюю форму общим счётчиком («13 карточек» вместо «12»), и новая
            #    карточка, списанная с соседней, читается как прежний срез (прогон
            #    03.12, TEAMTB-202612021: CALL-EXT-014 с полем version и прежним
            #    названием раздела)
            notes.extend(_created_form_notes(Path(data["kit"]), data))
            # 10. рост находок формы в изменённой карточке: правка захода дописывает
            #     в прежнюю строку — и карточка, которая была в браке, получает новую
            #     причину; selfcheck по комплекту считает файлы, а не причины (прогон
            #     03.12, TEAMTB-202612031: «✗ 58 до и после» при новой причине ✗)
            notes.extend(_changed_form_growth_notes(Path(data["kit"]), data))
            # 11. ответ аналитика и решение о Feature-flag по файлу постановки (прогон 12.12 на
            #     слабой модели: границы закрыты строкой «Постановка верна.», флаг не спрошен);
            #     флаг — только при непустой дельте карточек
            notes.extend(_task_answer_notes(Path(data["kit"]), data))
            # 12. порог гейта: протокол gate-<JIRA-ID>.md рядом с отчётом — есть, прогнан с
            #     --base, новых блокеров нет, не старше правок комплекта (прогон 13.12 на слабой
            #     модели: «новых блокеров 1» названо в отчёте, заход сдан, --check ответил OK)
            if report_path is not None:
                notes.extend(gate_protocol_notes(Path(report_path).resolve().parent, data))
    return notes


# --- протокол гейта (--check, п. 12) --------------------------------------------------------
# Строки под итогом протокола `--report` гейта (transfer_gate.base_lines): «относительно базы
# <SHA>: новых блокеров M, прежних K, ушло L», под ней «   новый: …» (первые 20) и «   … ещё N»;
# остановка до проверок — «относительно базы <ref>: база не прогонялась — …; новых блокеров M, …»;
# сбой прогона базы — «✗ --base <ref>: … — сравнение с базой не выполнено».
_GATE_BASE_RE = re.compile(r"^относительно базы\s+\S+?:.*?новых блокеров\s+(\d+)")
_GATE_NEW_RE = re.compile(r"^\s+((?:новый:|… ещё \d+)\s.*?)\s*$")
_GATE_BASE_ERR_RE = re.compile(r"^✗ --base .*сравнение с базой не выполнено.*$", re.M)
GATE_LATER_SHOWN = 5


def gate_protocol_name(task: str) -> str:
    return f"gate-{task}.md"


def gate_protocol_notes(report_dir: Path, data: dict) -> List[str]:
    """--check, п. 12: протокол гейта захода `gate-<JIRA-ID>.md` в папке отчёта дельты.
    Заход без постановки — пусто. Гейт не запускается: читается только файл."""
    task = data.get("task") or ""
    if not task:
        return []
    name = gate_protocol_name(task)
    path = report_dir / name
    if not path.is_file():
        return [f"гейт не прогнан: нет протокола {name} рядом с отчётом — запусти "
                "transfer_gate.py --src . --base <база> --report <путь>"]
    out: List[str] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    idx = next((i for i, ln in enumerate(lines) if _GATE_BASE_RE.match(ln)), None)
    if idx is None:
        err = _GATE_BASE_ERR_RE.search(text)
        out.append("гейт прогнан без --base: новые блокеры не отделены от прежних"
                   + (f" (в протоколе: «{err.group(0)[:300]}»)" if err else ""))
    else:
        n_new = int(_GATE_BASE_RE.match(lines[idx]).group(1))
        if n_new > 0:
            listed: List[str] = []
            for ln in lines[idx + 1:]:
                m = _GATE_NEW_RE.match(ln)
                if not m:
                    break
                listed.append(m.group(1))
            out.append(f"новых блокеров гейта {n_new} — заход не сдаётся: исправь их и прогони "
                       "гейт снова" + "".join(f"\n  {x}" for x in listed))
    # протокол старше правок: файл дельты рабочего дерева (кроме tasks/) изменён позже
    gate_mtime = path.stat().st_mtime
    top = git_toplevel(Path(data["repo"])) or Path(data["repo"])
    later: List[str] = []
    for f in data.get("files", []):
        if f["kind"] == "task" or f["action"] == "снят" or f["path"].startswith("tasks/"):
            continue
        fp = top / f["git_path"]
        if fp.is_file() and fp.stat().st_mtime > gate_mtime:
            later.append(f["path"])
    if later:
        shown = ", ".join(f"`{p}`" for p in later[:GATE_LATER_SHOWN])
        more = f" и ещё {len(later) - GATE_LATER_SHOWN}" if len(later) > GATE_LATER_SHOWN else ""
        out.append(f"гейт прогнан до последних правок — прогони снова (после протокола {name} "
                   f"изменены: {shown}{more})")
    return out


def _task_answer_notes(kit: Path, data: dict) -> List[str]:
    """--check, п. 11: сторож ответа (`check_answers`) и сторож решения о Feature-flag
    (`check_feature_flag`) — по постановке задачи отчёта; флаг — если в дельте есть карточки."""
    task = data.get("task") or ""
    path = kit / "tasks" / f"{task}.md"
    if not task or not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    out = check_answers(text)
    if any(f["kind"] == "card" for f in data["files"]):
        out += check_feature_flag(text)
    return out + check_rounds(text)


def _created_form_notes(kit: Path, data: dict) -> List[str]:
    """--check, п. 9: карточка, созданная в заходе, пишется по шаблону типа — находки формы
    у неё не «прежний срез комплекта», а дефект захода. Смотрятся только файлы дельты со
    статусом «создан»: изменённые карточки заход к шаблону попутно не приводит, их прежняя
    форма замечанием не считается (рост находок в них — п. 10). Признаки — те же, что у selfcheck: состав шапки
    (`frontmatter_schema_issues`: устаревшее `version`, поля вне схемы типа) и, у карточки
    вызова, признаки ⚠ состава (`call_algorithms.analyse`)."""
    bad: List[str] = []
    for f in data["files"]:
        if f["action"] != "создан" or not f["in_kit"] or f["kind"] != "card":
            continue
        p = kit / f["path"]
        if not p.is_file():
            continue
        what: List[str] = []
        fm = sc.read_frontmatter(p) or {}
        extra, has_version = _fm_schema_issues(fm)
        if has_version:
            what.append("поле шапки `version` (в новых карточках не используется)")
        if extra:
            what.append("поля шапки вне схемы типа: " + ", ".join(f"`{k}`" for k in extra))
        if str(fm.get("type", "")).strip().strip("'\"") == "contract-call":
            try:
                res = _call_form.analyse(p.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                res = {}
            for key, mark, label, _hint in _call_form._SIGNS:
                hits = res.get(key) or []
                if mark == "⚠" and hits:
                    rows = ", ".join(str(n) for n, _w in hits[:5] if n) + (", …" if len(hits) > 5 else "")
                    what.append(label + (f" (строки {rows})" if rows else ""))
        if what:
            bad.append(f"`{f['path']}`" + (f" ({f['id']})" if f["id"] else "") + ": " + "; ".join(what))
    if not bad:
        return []
    return ["созданные в заходе карточки с находками формы: " + " | ".join(bad)
            + " — новая карточка пишется по шаблону типа (`_meta/templates/<тип>.md`): состав "
            "разделов, их названия и поля шапки — из шаблона, прежняя форма соседних карточек "
            "комплекта в неё не переносится; исправь карточку и пересобери отчёт"]


# рост находок формы в изменённой карточке (--check, п. 10) ---------------------------------

_HEADING_LINE_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.M)
_FLAT_KIND_TEXT = {"conds": "{n} условия «если» одной строкой",
                   "steps": "{n} шага склеены одной строкой",
                   "len": "значение видимой длиной {n} символов одной строкой"}
_ENT_KIND_TEXT = {"named": "ссылки на сущность названием без ID раньше полной ссылки",
                  "short": "короткие ссылки `[ENT-NNN]` раньше полной ссылки"}


def _zone_of(text: str, pos: int) -> str:
    """Раздел карточки, в котором стоит позиция: ID из ближайшего заголовка выше
    (`### FLD-5. …` → `FLD-5`), иначе начало текста заголовка; заголовка нет — пусто."""
    zone = ""
    for m in _HEADING_LINE_RE.finditer(text):
        if m.start() > pos:
            break
        zone = m.group(1)
    m = re.match(r"([A-Z]{1,6}(?:-[A-Z]{1,6})*-\d+(?:\.\d+)*)\b", zone)
    return m.group(1) if m else zone[:40]


def form_growth(old: str, new: str, old_name: str, new_name: str) -> List[str]:
    """Что выросло в тексте карточки `new` против её текста в базе `old` — три счётчика
    формы, которые считаются от текста как есть:
      • сплющенные атрибуты (`card_form.flattened_attribute_hits`) — новое место: тройка
        (раздел, атрибут, вид), которой в базе не было; изменение длины уже сплющенного
        значения ростом не считается;
      • форма ветвлений (`card_branch_form.branch_form_offenders`) — мест стало больше;
      • ссылки на сущности раньше полной ссылки (`links.named_entity_link_findings`) —
        по сущности и виду мест стало больше.
    Счётчик не вырос или уменьшился — пусто: прежняя форма карточки замечанием не
    считается."""
    what: List[str] = []
    before = Counter((_zone_of(old, pos), attr, kind) for attr, kind, _n, _m, pos in _flat_hits(old))
    seen: Counter = Counter()
    for attr, kind, n, _msg, pos in _flat_hits(new):
        key = (_zone_of(new, pos), attr, kind)
        seen[key] += 1
        if seen[key] > before[key]:
            what.append("сплющенный атрибут «" + attr + "»" + (f" ({key[0]})" if key[0] else "") + ": "
                        + _FLAT_KIND_TEXT[kind].format(n=n) + " — в selfcheck это ✗")
    b_old = _branch_offenders(old.splitlines())
    b_new = _branch_offenders(new.splitlines())
    if len(b_new) > len(b_old):
        fresh = list((Counter(b_new) - Counter(b_old)).elements())[:2]
        what.append(f"форма ветвлений: мест было {len(b_old)} → стало {len(b_new)}"
                    + (" (" + "; ".join(f"«{frag}»" for frag in fresh) + ")" if fresh else ""))
    e_old = {(kind, ent): n for kind, ent, n, _full in _ent_link_findings(old, old_name)}
    e_new = {(kind, ent): n for kind, ent, n, _full in _ent_link_findings(new, new_name)}
    for kind in ("named", "short"):
        grown = [(ent, n - e_old.get((k, ent), 0)) for (k, ent), n in sorted(e_new.items())
                 if k == kind and n > e_old.get((k, ent), 0)]
        if grown:
            was = sum(n for (k, _e), n in e_old.items() if k == kind)
            now = sum(n for (k, _e), n in e_new.items() if k == kind)
            what.append(f"{_ENT_KIND_TEXT[kind]}: было {was} → стало {now} ("
                        + ", ".join(f"{ent} +{d}" for ent, d in grown) + ")")
    return what


def _changed_form_growth_notes(kit: Path, data: dict) -> List[str]:
    """--check, п. 10: карточка, ИЗМЕНЁННАЯ в заходе, сравнивается со своим текстом в базе
    дельты (`git show <база>:<путь>`; у переименованной — по прежнему пути). Замечание —
    только на рост (`form_growth`): прежние находки карточки заход не лечит и за них не
    отвечает, а дописанное оформляет по шаблону типа. Созданные карточки — п. 9; базы нет
    (нет коммитов) или текста в базе нет — карточка не смотрится."""
    base = data.get("base") or None
    top = git_toplevel(Path(data["repo"])) if base else None
    if top is None:
        return []
    bad: List[str] = []
    for f in data["files"]:
        if f["action"] in ("создан", "снят") or not f["in_kit"] or f["kind"] != "card":
            continue
        p = kit / f["path"]
        old_git = f.get("old") or f["git_path"]
        old = _show_base(top, base, old_git)
        if old is None or not p.is_file():
            continue
        try:
            new = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        what = form_growth(old, new, Path(old_git).name, p.name)
        if what:
            bad.append(f"`{f['path']}`" + (f" ({f['id']})" if f["id"] else "") + ": " + "; ".join(what))
    if not bad:
        return []
    return ["изменённые в заходе карточки, где правка добавила находки формы: " + " | ".join(bad)
            + " — прежняя форма карточки замечанием не считается, но дописанное заходом "
            "оформляется по шаблону типа: значение атрибута — списком, а не одной строкой; "
            "**иначе** — с начала строки; первое упоминание сущности — полной ссылкой "
            "`[ENT-NNN <название>]`; исправь дописанное и пересобери отчёт"]


# план против дельты (--check, п. 6): обещания постановки — строки «Действий по
# карточкам» с действием правки и пункты «Границ захода» с правкой — против
# файлов и ID дельты
_PLAN_HEAD_RE = re.compile(r"^##\s+Действия\s+по\s+карточкам", re.I | re.M)
# «чего не делаю» — только в начале действия/глагола: «изменить: … без изменения
# логики …» — правка, а не отказ (прогон 28.10, TEAMTB-202610281)
_PLAN_NO_EDIT_RE = re.compile(r"^\W*(?:без\s+правк|не\s+меня|не\s+трога|не\s+описыва|не\s+добавля|"
                              r"не\s+созда|без\s+изменен|оставля)", re.I)
_PLAN_BOLD_RE = re.compile(r"\*\*")
_PLAN_FILE_RE = re.compile(r"[\w./-]+\.md\b")
_PLAN_SKIP_PREFIXES = ("DFR", "T", "OQ", "FB")


def _plan_targets(cell: str) -> Tuple[List[str], List[str]]:
    """(ID карточек, имена файлов) из ячейки «Карточка» или заголовка границы."""
    text = _Q_MD_LINK_RE.sub(r"\1", cell).replace("`", " ")
    files = sorted(set(_PLAN_FILE_RE.findall(text)))
    ids = []
    for i in _Q_ID_RE.findall(text):
        if i.split("-")[0] in _PLAN_SKIP_PREFIXES or i in ids:
            continue
        ids.append(i)
    return ids, files


def _plan_promises(task_text: str) -> List[Tuple[str, List[str], List[str]]]:
    """Обещания правки: [(источник, ID, файлы)] — строки «Действий по карточкам»
    без «без правки / не меняю» и пункты «Границ захода» с правкой. Пункт
    границы — «<карточки>: <что делаю / чего не делаю>»: карточки — до первого
    двоеточия (жирное начертание любое: «**X:** …» и «**X: добавляю** …» —
    прогон 28.10, TEAMTB-202610281), после него — глагол. Карточка, которую
    «Действия» явно оставили без правки («без правки: <причина>»), обещанием
    границы не считается — причина записана, аналитик её видит."""
    out: List[Tuple[str, List[str], List[str]]] = []
    kept_ids: set = set()
    kept_files: set = set()
    m = _PLAN_HEAD_RE.search(task_text)
    if m:
        sect = task_text[m.end():]
        nxt = re.search(r"^#{1,2}\s", sect, re.M)
        if nxt:
            sect = sect[:nxt.start()]
        for row in _split_matrix_rows(sect.splitlines()):
            cells = sc.table_cells(row)
            if len(cells) < 2:
                continue
            ids, files = _plan_targets(cells[0])
            if _PLAN_NO_EDIT_RE.search(cells[1]):
                kept_ids.update(ids)
                kept_files.update(files)
                continue
            if ids or files:
                out.append(("действие", ids, files))
    for k, (boundary, cells) in enumerate(_qa_rows(task_text), 1):
        if not boundary or len(cells) < 2:
            continue
        text = _PLAN_BOLD_RE.sub("", cells[1]).strip()
        head, sep, rest = text.partition(":")
        if not sep or _PLAN_NO_EDIT_RE.search(rest):
            continue
        ids, files = _plan_targets(head)
        ids = [i for i in ids if i not in kept_ids]
        files = [f for f in files if f not in kept_files]
        if ids or files:
            out.append((f"граница {cells[0] or k}", ids, files))
    return out


def _plan_vs_delta_notes(kit: Path, data: dict) -> List[str]:
    """Замечание сторожа: обещанные постановкой карточки и файлы, которых нет в
    дельте рабочего дерева."""
    task_id = data.get("task") or ""
    path = kit / "tasks" / f"{task_id}.md"
    if not task_id or not path.is_file():
        return []
    task_text = path.read_text(encoding="utf-8", errors="replace")
    paths = {f["path"].replace("\\", "/") for f in data["files"]}
    known = {f["id"] for f in data["files"] if f.get("id")}
    known |= set(data["ids"].get("new", []))
    for lst in data["ids"].get("inner", {}).values():
        known |= set(lst)
    index = card_index(kit)
    missing: List[str] = []
    for src, ids, files in _plan_promises(task_text):
        for i in ids:
            f = index.get(i)
            rel = f.resolve().relative_to(kit.resolve()).as_posix() if f else None
            if i in known or (rel and rel in paths):
                continue
            item = f"`{i}` ({src})"
            if item not in missing:
                missing.append(item)
        for name in files:
            if any(p == name or p.endswith("/" + name) for p in paths):
                continue
            item = f"`{name}` ({src})"
            if item not in missing:
                missing.append(item)
    if not missing:
        return []
    return ["план против дельты — карточки из «Действий по карточкам» и «Границ захода» без правок "
            "в дельте: " + ", ".join(missing) + " — каждая либо правится, либо строка «Действий» "
            "получает «без правки: <причина>»; сужение принятой границы — новым вопросом аналитику, "
            "не решением агента"]


_TASK_LINK_RE = re.compile(r"\]\(([^)\s]+)\)")


def _task_links_notes(kit: Path, data: dict) -> List[str]:
    """Замечание сторожа: markdown-ссылки в `tasks/<JIRA-ID>.md`, которые не
    ведут на файл (путь от корня комплекта, а файл лежит в `tasks/`) или ведут
    вне репозитория (канон `../docs-o2new` в репозитории команды не лежит).
    Норма шаблона `task.md`: карточки в постановке называются наименованием и
    ID, без markdown-ссылок."""
    task_id = data.get("task") or ""
    path = kit / "tasks" / f"{task_id}.md"
    if not task_id or not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    bad: List[str] = []
    outside: List[str] = []
    kit_res = kit.resolve()
    for raw in _TASK_LINK_RE.findall(text):
        if raw.startswith("#") or re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.I):
            continue  # якорь внутри файла, http/mailto
        rel = raw.split("#", 1)[0]
        if not rel:
            continue
        try:
            target = (path.parent / rel).resolve()
        except OSError:
            target = None
        if target is None or not target.exists():
            if rel not in bad:
                bad.append(rel)
            continue
        try:
            target.relative_to(kit_res)
        except ValueError:
            if rel not in outside:
                outside.append(rel)
    if not bad and not outside:
        return []
    parts = []
    if bad:
        parts.append(f"битых {len(bad)}: " + ", ".join(f"`{r}`" for r in bad[:6])
                     + (" …" if len(bad) > 6 else ""))
    if outside:
        parts.append(f"вне репозитория {len(outside)}: " + ", ".join(f"`{r}`" for r in outside[:6])
                     + (" …" if len(outside) > 6 else ""))
    return [f"ссылки в постановке `tasks/{task_id}.md` — " + "; ".join(parts)
            + " — карточки в постановке называются наименованием и ID без markdown-ссылок "
            "(шаблон `task.md`); если ссылка нужна — путь от `tasks/` (`../srs/…`), на канон "
            "`../docs-o2new` не ссылаться: его нет в репозитории команды"]


def _id_family(rid: str) -> str:
    return re.sub(r"-\d+(?:\.\d+)*$", "", rid)


def _new_ids_outside_matrix_notes(kit: Path, data: dict) -> List[str]:
    """Замечание сторожа: новые внутренние ID (заголовки `### ID` в дельте) того
    вида, который ведёт реестр матрицы (есть строки `<вид>-NNN`), но в матрице
    такого ID нет (прогон 27.10: `CTL-058` создан, матрица не тронута)."""
    matrix_path = kit / "traceability-matrix.md"
    if not matrix_path.is_file():
        return []
    matrix = matrix_path.read_text(encoding="utf-8", errors="replace")
    families = {_id_family(r) for r in _registry_rows(matrix)}
    missing: List[str] = []
    for lst in data["ids"].get("inner", {}).values():
        for i in lst:
            if _id_family(i) in families and i not in missing \
                    and not re.search(r"(?<![\w-])" + re.escape(i) + r"(?![\w.])", matrix):
                missing.append(i)
    if not missing:
        return []
    return ["новые ID вне матрицы трассировки: " + ", ".join(f"`{i}`" for i in missing)
            + " — реестр матрицы ведёт карточки этого вида, строка реестра и связи "
            "(и долги, если есть) вписываются до сдачи"]


def render_check(path: Path, notes: List[str]) -> str:
    """Текст режима --check: замечания сторожа отчёта или «OK»."""
    L = [f"# Отчёт дельты `{path.name}` — проверка перед сдачей", ""]
    if notes:
        L += [f"- {n}" for n in notes] + ["",
              f"i замечаний: {len(notes)} — отчёт к сдаче не готов "
              "(шаг сдачи: доведи и проверь снова)"]
    else:
        L.append("OK: отчёт дельты готов к сдаче")
    return "\n".join(L) + "\n"


def render_questions(task_id: str, notes: List[str], state: Optional[List[str]] = None) -> str:
    """Текст режима --questions: замечания сторожа формы вопросов или «OK»; затем состояние
    раундов и последней строкой переход (`rounds_state`)."""
    L = [f"# Вопросы постановки {task_id} — проверка формы", ""]
    if notes:
        L += [f"- {n}" for n in notes] + ["",
              f"i замечаний: {len(notes)} — исправь по правилам опроса и журналу раундов "
              "(_meta/rules/questions.md), затем запусти снова"]
    else:
        L.append("OK: замечаний по вопросам нет")
    if state:
        L += [""] + state
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Отчёт дельты комплекта документации по изменениям рабочего дерева "
                    "относительно базы (режим «изменение по постановке»)")
    ap.add_argument("--repo", required=True, type=Path,
                    help="корень клона репозитория документации (комплект в корне или в docs/)")
    ap.add_argument("--base", default=None,
                    help="ref базы дельты (по умолчанию master, иначе main, иначе HEAD)")
    ap.add_argument("--task", default=None,
                    help="JIRA-ID задачи; без ключа — из единственной постановки tasks/ в дельте")
    ap.add_argument("--out", type=Path, default=None, help="записать отчёт в файл (UTF-8, \\n)")
    ap.add_argument("--json", action="store_true", help="дополнительно вывести данные в JSON")
    ap.add_argument("--affected", default=None,
                    help="ДО правок: ID карточек через запятую — кто на них ссылается и на кого "
                         "ссылаются они (соседи для шага «Разбор постановки» входа change); отчёт дельты не строится")
    ap.add_argument("--questions", default=None, metavar="JIRA-ID",
                    help="ДО показа аналитику: проверка формы таблицы «Вопросы и ответы» "
                         "постановки tasks/<JIRA-ID>.md по правилам опроса; код 0 и при "
                         "замечаниях, код 2 — постановки нет; отчёт дельты не строится")
    ap.add_argument("--check", type=Path, default=None, metavar="ФАЙЛ.md",
                    help="ПЕРЕД СДАЧЕЙ: проверка заполненного отчёта дельты (происхождение "
                         "фактов, «почему: …», «Проверки», замечания прибора, протокол гейта "
                         "gate-<JIRA-ID>.md рядом с отчётом) и его свежести против дельты --repo; "
                         "код 0 и при замечаниях, код 2 — файла нет")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.check is not None:
        if not a.check.is_file():
            print(f"✗ отчёт дельты не найден: {a.check}")
            return 2
        report_text = a.check.read_text(encoding="utf-8", errors="replace")
        notes = check_report(report_text, a.repo, a.base, a.task, report_path=a.check)
        text = render_check(a.check, notes)
        if a.out is not None:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            print(f"i проверка отчёта записана: {a.out}")
        else:
            print(text, end="")
        if a.json:
            print(json.dumps({"report": str(a.check), "notes": notes}, ensure_ascii=False, indent=1))
        return 0
    if a.affected:
        kit, err = kit_root(a.repo.resolve())
        if err:
            print(f"✗ соседи не найдены: {err}")
            return 2
        ids = [i.strip() for i in a.affected.split(",") if i.strip()]
        rows, notes = affected_before(kit, ids)
        text = render_affected(rows, notes)
        if a.out is not None:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            print(f"i соседи записаны: {a.out}")
        else:
            print(text, end="")
        if a.json:
            print(json.dumps({"affected": rows, "notes": notes}, ensure_ascii=False, indent=1))
        return 0 if rows else 2
    if a.questions:
        task_id = a.questions.strip()
        kit, err = kit_root(a.repo.resolve())
        path = kit / "tasks" / f"{task_id}.md" if kit is not None else None
        if path is None or not path.is_file():
            print(f"✗ постановка не найдена: tasks/{task_id}.md" + (f" ({err})" if err else ""))
            return 2
        task_text = path.read_text(encoding="utf-8", errors="replace")
        notes = (check_questions(task_text) + check_answers(task_text)
                 + check_feature_flag(task_text) + check_rounds(task_text))
        text = render_questions(task_id, notes, rounds_state(task_text, notes))
        if a.out is not None:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            print(f"i проверка вопросов записана: {a.out}")
        else:
            print(text, end="")
        if a.json:
            print(json.dumps({"questions": all_task_questions(task_text), "notes": notes},
                             ensure_ascii=False, indent=1))
        return 0
    try:
        data, err = build(a.repo, a.base, a.task)
    except Exception as e:  # noqa: BLE001
        print(f"✗ отчёт дельты не собран: {e!r}")
        return 2
    if err:
        print(f"✗ отчёт дельты не собран: {err}")
        return 2
    text = render(data)
    if a.out is not None:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print(f"i отчёт дельты записан: {a.out}")
    else:
        print(text, end="")
    if a.json:
        print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
