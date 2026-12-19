# app/scripts/CI/selfcheck.py
#
# Единый диспетчер механических гейтов самопроверки (срез 1: сверка
# карточек комплекта с источниками). Знание «что проверять» живёт
# здесь, а не в промпте и не у оператора: диспетчер сам находит
# карточки в docs/, сам сопоставляет каждой страницу-источник по
# confluence_page_id (frontmatter выгрузки) и прогоняет связку
# проверок карточки (kitcheck.checks.card_run.run_check — единая точка
# монтажа; двойного монтажа проверок нет).
#
# Правила устойчивости (решения 2026-08-16):
#   1) краш проверки одной карточки = брак ЭТОЙ карточки, прогон
#      продолжается (трейсбек одной строкой в отчёт);
#   2) молчаливых пропусков нет: КАЖДЫЙ md-файл комплекта попадает
#      ровно в одну категорию отчёта (✓ / ✗ / ⚠ с причиной), итог со
#      счётчиками; reverse-карточка (page_ids есть) без найденного
#      источника — брак, а не пропуск;
#   3) новой логики сверки здесь НЕТ — только обход, мэппинг, вызовы.
# Read-only: пишет только отчёт в stdout; код 2 при любом браке.
#
# Межтиповые страницы: карточки с одним главным page_id проверяются
# ОДНИМ вызовом (объединение значений; основная — первая по сортировке
# пути), внутренние сторожа прочих карточек группы — отдельными
# вызовами без источника. Дополнительные page_ids карточки (дочерние
# страницы) в срезе 1 не сверяются — честная пометка в отчёте.

import argparse
from dataclasses import dataclass, field
import json
import re
import subprocess
import sys
from urllib.parse import unquote
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import link_debts as ld  # noqa: E402
try:  # проверки карточки — kitcheck/checks/card_*.py (Д-50; прежде normalize_tables)
    from kitcheck.checks.card_run import run_check  # noqa: E402
    from kitcheck.checks.card_source import quoted_literals  # noqa: E402
    from kitcheck.checks.card_clean import check_oq_page_refs, check_page_ids_in_kit, check_service_table_integrity  # noqa: E402
    from kitcheck.checks.card_branch_form import branch_form_counts, branch_no_outcome  # noqa: E402
    from kitcheck.checks.card_controls import is_control_cards_file, message_rows  # noqa: E402
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .kitcheck.checks.card_run import run_check  # type: ignore  # noqa: E402
    from .kitcheck.checks.card_source import quoted_literals  # type: ignore  # noqa: E402
    from .kitcheck.checks.card_clean import (  # type: ignore  # noqa: E402
        check_oq_page_refs, check_page_ids_in_kit, check_service_table_integrity)
    from .kitcheck.checks.card_branch_form import branch_form_counts, branch_no_outcome  # type: ignore  # noqa: E402
    from .kitcheck.checks.card_controls import (  # type: ignore  # noqa: E402
        is_control_cards_file, message_rows)
import source_coverage as sc  # noqa: E402
try:
    from kitcheck import fs as _fs  # noqa: E402
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .kitcheck import fs as _fs  # type: ignore  # noqa: E402
try:
    from kitcheck.md import (  # noqa: E402,F401 — примитивы markdown (этап 1б); имена
        _MD_LINK_RE, _PID_RE, _anchors_of, _kit_md, LINK_TEXT_RE,  # сохраняются в selfcheck для
        collapsed_anchor, gitlab_slug, in_dot_dir, in_sources_dir, is_task_file, set_source_dirs,  # утилит и тестов, которые зовут их
        in_human_dir, HUMAN_DIRS, BUILD_STUBS,
        page_ids, read_frontmatter, table_cells, is_fence, FENCE_BOTH,  # как selfcheck.*
        FENCE_BACKTICK, frontmatter_end, frontmatter_split)
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .kitcheck.md import (  # type: ignore  # noqa: E402,F401
        _MD_LINK_RE, _PID_RE, _anchors_of, _kit_md, LINK_TEXT_RE,
        collapsed_anchor, gitlab_slug, in_dot_dir, in_sources_dir, is_task_file, set_source_dirs,
        in_human_dir, HUMAN_DIRS, BUILD_STUBS,
        page_ids, read_frontmatter, table_cells, is_fence, FENCE_BOTH,
        FENCE_BACKTICK, frontmatter_end, frontmatter_split)
try:
    from kitcheck.core import Check, is_examples_signal, is_soft_signal, run_checks  # noqa: E402
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .kitcheck.core import Check, is_examples_signal, is_soft_signal, run_checks  # type: ignore  # noqa: E402
try:
    from kitcheck.checks._common import (  # noqa: E402,F401 — этап 3
        _KNOWN_TYPES, _PART_CODE_RE, _cell_plain, _load_service_table, domain_context,
        in_outside_eco_part, passport_slugs)
    from kitcheck.checks.artifacts import (  # noqa: E402,F401 — этап 3
        _ART_LINK_RE, _BOM, _PRE_RE, _STRUCT_EXT, _TOKEN_RE, _parse_structured, _source_candidates, _struct_tokens, check_file_artifacts, check_structured_examples)
    from kitcheck.checks.catalog_api import (  # noqa: E402,F401 — этап 3
        _API_SECTION_RE, _API_SPEC_RULE, _DEFAULT_BRANCHES, _LINK_REF_RE, _REPO_HOST, _REPO_TREE_RE, _repo_format_issue, _service_codes, check_api_matrix_refs, check_no_api_in_bundle, check_service_catalog)
    from kitcheck.checks.content import (  # noqa: E402,F401 — этап 3
        _FM_BY_TYPE, _FM_COMMON, _GAP_MARK_RE, _GAP_QUOTED_RE, _H1_QUOTED_RE, _KNOWN_SECTIONS, _REQ_SECTIONS, _SECTION_ID_RE, _SILENT_FORMULA, _STUB_MARK, _h2_keys, _has_section, _norm_title, _section_key, _service_names, check_h1_service, check_outside_refs, check_required_sections, check_source_silent, check_title_uniqueness, format_frontmatter_schema, frontmatter_schema_issues)
    from kitcheck.checks.controls import (  # noqa: E402,F401 — этап 3
        _GRP_ROW_C_RE, _GRP_ROW_RE, _OP_MARK_RE, _QUOTE_TOKEN_RE, _ST_MARK_RE, _UI_MARK_RE, check_group_contours, check_similar_group_points)
    from kitcheck.checks.ids_domain import (  # noqa: E402,F401 — этап 3
        _FM_DESCRIBED, _LEGACY_TYPE_DIRS, _LEGEND_HEAD_RE, _LEGEND_TOKEN_RE, _NOT_SLOT, _PART_TABLE_HEAD_RE, _PREFIX_RE, _declared_prefixes, _legend_section, _load_part_codes, check_id_slots, check_readme_legend)
    from kitcheck.checks.links import (  # noqa: E402,F401 — этап 3
        _CALL_USAGE_RE, _CARD_ID_HEAD_RE, _ENT_FILE_RE, _NAMED_LINK_SKIP, _SERVICE_FILES, _STEP_CELL_RE, _STEP_HEAD_RE, _STEP_NUM_RE, _STEP_RANGE_RE, _TAGGED_NAME_RE, _link_targets, _step_literals, check_bare_entity_mentions, check_link_anchors_and_ids, check_named_entity_links, check_process_call_consistency, check_relative_links)
    from kitcheck.checks.matrix import (  # noqa: E402,F401 — этап 3
        _REGISTRY_HDR_RE, check_registry_duplicates, check_registry_name_duplicates,
        api_coverage, api_coverage_lines)
    from kitcheck.checks.brd import (  # noqa: E402,F401 — гейт переноса П6–П8
        brd_gates_lines, brd_layer, brd_layer_lines, layer_links, layer_links_lines)
    from kitcheck.checks.ids_domain import doc_types, doc_types_lines  # noqa: E402,F401 — П9
    from kitcheck.checks.call_ext_base import (  # noqa: E402,F401 — гейт переноса П11
        call_ext_lines, call_ext_without_contract)
    from kitcheck.checks.nfr import (  # noqa: E402,F401 — этап 3
        _NFR_CODES, _NFR_INGRESS, _NFR_ROW_RE, _NFR_TYPE_BY_CODE, _nfr_repo_root, check_nfr_catalog)
    from kitcheck.checks.source_profile import (  # noqa: E402,F401 — этап 3
        _CANON_CUT_RE, _PLAN_LINE_RE, _RETRY_RE, _SCRIPT_EXT, _SERVICE_ZONE_RE, _STAGE_ROW_RE, _ZONE_RE, _load_subservice_map, _profile_path, _stand_root, check_canon_cut, check_protocol_discipline, check_stage_prompts, check_subservice_mapping,
        outside_eco_slugs, check_kit_mapping, declared_kits, kit_of_root, kit_of_run, source_mention_index, source_title_tags)
    from kitcheck.checks.review_guards import (  # noqa: E402 — П1 разбора КК
        check_button_fields, check_caller_links, check_cell_glue, check_control_display_mode,
        check_copy_titles, check_function_kind_suspect, check_passport_after_table,
        check_thick_calls, check_unnormalized_sources, check_oq_close_form, oq_class_counter)
    from kitcheck.checks.call_algorithms import check_call_algorithms  # noqa: E402 — 11.11
    from kitcheck.checks.call_contract_props import check_call_contract_props  # noqa: E402 — 13.11
    from kitcheck.checks.call_one_caller import check_call_one_caller  # noqa: E402 — 16.11
    from kitcheck.checks.intc_algorithms import check_intc_algorithms  # noqa: E402 — 13.11
    from kitcheck.checks.attachments_trace import check_attachments_trace  # noqa: E402 — 12.12
    from kitcheck.checks.method_function_contour import check_method_function_contour  # noqa: E402 — 14.11
    from kitcheck.checks.function_placement import check_function_placement  # noqa: E402 — 15.11
    from kitcheck.checks.charset_names import check_charset_names  # noqa: E402 — 02.12
    from kitcheck.checks.card_deviation import DEVIATION_PREFIX  # noqa: E402 — 11.11
    from kitcheck.checks.task_tags import check_task_tags  # noqa: E402 — введена = тег
    from kitcheck.checks.task_tags import task_tags  # noqa: E402 — raw-оракул: введена = тег
except ImportError:  # импорт пакетом app.scripts.CI (тесты)
    from .kitcheck.checks._common import (  # type: ignore  # noqa: E402,F401
        _KNOWN_TYPES, _PART_CODE_RE, _cell_plain, _load_service_table, domain_context,
        in_outside_eco_part, passport_slugs)
    from .kitcheck.checks.artifacts import (  # type: ignore  # noqa: E402,F401
        _ART_LINK_RE, _BOM, _PRE_RE, _STRUCT_EXT, _TOKEN_RE, _parse_structured, _source_candidates, _struct_tokens, check_file_artifacts, check_structured_examples)
    from .kitcheck.checks.catalog_api import (  # type: ignore  # noqa: E402,F401
        _API_SECTION_RE, _API_SPEC_RULE, _DEFAULT_BRANCHES, _LINK_REF_RE, _REPO_HOST, _REPO_TREE_RE, _repo_format_issue, _service_codes, check_api_matrix_refs, check_no_api_in_bundle, check_service_catalog)
    from .kitcheck.checks.content import (  # type: ignore  # noqa: E402,F401
        _FM_BY_TYPE, _FM_COMMON, _GAP_MARK_RE, _GAP_QUOTED_RE, _H1_QUOTED_RE, _KNOWN_SECTIONS, _REQ_SECTIONS, _SECTION_ID_RE, _SILENT_FORMULA, _STUB_MARK, _h2_keys, _has_section, _norm_title, _section_key, _service_names, check_h1_service, check_outside_refs, check_required_sections, check_source_silent, check_title_uniqueness, format_frontmatter_schema, frontmatter_schema_issues)
    from .kitcheck.checks.controls import (  # type: ignore  # noqa: E402,F401
        _GRP_ROW_C_RE, _GRP_ROW_RE, _OP_MARK_RE, _QUOTE_TOKEN_RE, _ST_MARK_RE, _UI_MARK_RE, check_group_contours, check_similar_group_points)
    from .kitcheck.checks.ids_domain import (  # type: ignore  # noqa: E402,F401
        _FM_DESCRIBED, _LEGACY_TYPE_DIRS, _LEGEND_HEAD_RE, _LEGEND_TOKEN_RE, _NOT_SLOT, _PART_TABLE_HEAD_RE, _PREFIX_RE, _declared_prefixes, _legend_section, _load_part_codes, check_id_slots, check_readme_legend)
    from .kitcheck.checks.links import (  # type: ignore  # noqa: E402,F401
        _CALL_USAGE_RE, _CARD_ID_HEAD_RE, _ENT_FILE_RE, _NAMED_LINK_SKIP, _SERVICE_FILES, _STEP_CELL_RE, _STEP_HEAD_RE, _STEP_NUM_RE, _STEP_RANGE_RE, _TAGGED_NAME_RE, _link_targets, _step_literals, check_bare_entity_mentions, check_link_anchors_and_ids, check_named_entity_links, check_process_call_consistency, check_relative_links)
    from .kitcheck.checks.matrix import (  # type: ignore  # noqa: E402,F401
        _REGISTRY_HDR_RE, check_registry_duplicates, check_registry_name_duplicates,
        api_coverage, api_coverage_lines)
    from .kitcheck.checks.brd import (  # type: ignore  # noqa: E402,F401
        brd_gates_lines, brd_layer, brd_layer_lines, layer_links, layer_links_lines)
    from .kitcheck.checks.ids_domain import (  # type: ignore  # noqa: E402,F401
        doc_types, doc_types_lines)
    from .kitcheck.checks.call_ext_base import (  # type: ignore  # noqa: E402,F401
        call_ext_lines, call_ext_without_contract)
    from .kitcheck.checks.nfr import (  # type: ignore  # noqa: E402,F401
        _NFR_CODES, _NFR_INGRESS, _NFR_ROW_RE, _NFR_TYPE_BY_CODE, _nfr_repo_root, check_nfr_catalog)
    from .kitcheck.checks.source_profile import (  # type: ignore  # noqa: E402,F401
        _CANON_CUT_RE, _PLAN_LINE_RE, _RETRY_RE, _SCRIPT_EXT, _SERVICE_ZONE_RE, _STAGE_ROW_RE, _ZONE_RE, _load_subservice_map, _profile_path, _stand_root, check_canon_cut, check_protocol_discipline, check_stage_prompts, check_subservice_mapping,
        outside_eco_slugs, check_kit_mapping, declared_kits, kit_of_root, kit_of_run, source_mention_index, source_title_tags)
    from .kitcheck.checks.review_guards import (  # type: ignore  # noqa: E402
        check_button_fields, check_caller_links, check_cell_glue, check_control_display_mode,
        check_copy_titles, check_function_kind_suspect, check_passport_after_table,
        check_thick_calls, check_unnormalized_sources, check_oq_close_form, oq_class_counter)
    from .kitcheck.checks.call_algorithms import check_call_algorithms  # type: ignore  # noqa: E402
    from .kitcheck.checks.call_contract_props import check_call_contract_props  # type: ignore  # noqa: E402
    from .kitcheck.checks.call_one_caller import check_call_one_caller  # type: ignore  # noqa: E402
    from .kitcheck.checks.intc_algorithms import check_intc_algorithms  # type: ignore  # noqa: E402
    from .kitcheck.checks.attachments_trace import check_attachments_trace  # type: ignore  # noqa: E402
    from .kitcheck.checks.method_function_contour import check_method_function_contour  # type: ignore  # noqa: E402
    from .kitcheck.checks.function_placement import check_function_placement  # type: ignore  # noqa: E402
    from .kitcheck.checks.charset_names import check_charset_names  # type: ignore  # noqa: E402
    from .kitcheck.checks.card_deviation import DEVIATION_PREFIX  # type: ignore  # noqa: E402
    from .kitcheck.checks.task_tags import check_task_tags  # type: ignore  # noqa: E402
    from .kitcheck.checks.task_tags import task_tags  # type: ignore  # noqa: E402


def index_sources(root: Path):
    """page_id -> файл выгрузки; дубли — списком (используется первый
    по сортировке, в отчёт — предупреждение)."""
    idx: Dict[str, Path] = {}
    dups: Dict[str, List[Path]] = {}
    for p in sorted(root.rglob("*.md")):
        # FB-21 КК (2026-10-14): --sources на родительский каталог
        # индексировал и sources/raw/ (нетронутый архив выгрузки) —
        # 615 дублей page_id; архив — не область сверки
        if "raw" in p.relative_to(root).parts[:-1]:
            continue
        fm = read_frontmatter(p) or {}
        ids = _PID_RE.findall(fm.get("confluence_page_id", ""))
        if not ids:
            continue
        pid = ids[0]
        if pid in idx:
            dups.setdefault(pid, [idx[pid]]).append(p)
        else:
            idx[pid] = p
    return idx, dups


def _empty_source_note(src: Path) -> Tuple[Optional[str], bool]:
    """(пояснение, заморожена) — если тело страницы-источника пусто;
    иначе (None, False).

    Пустой источник (2026-10-05, миграция «Корпоративных карт»): страница
    с флагом заморозки `unapproved_jira` после reject-all несёт один
    frontmatter. Карточка, ссылающаяся на неё, получала ✓: сверять не с
    чем, все сторожа полноты проходят вхолостую. Шесть карточек лимитов
    так прошли гейт, а после перевыгрузки страниц в них не хватило 23
    значений таблицы и 6 фрагментов. Пустота определяется строго — в
    теле нет ни одного непробельного символа; страница с заголовком или
    одной строкой пустой не считается.

    Ужесточение (решение владельца 2026-10-05, FB-08 «Корпоративных
    карт»): страница с флагом заморозки — ✗, а не ⚠. Разбор показал, что
    карточки по замороженным страницам были собраны из архива raw по
    записанному в промпте решению акцептующего, и предупреждение их не
    остановило бы. Теперь принять архив источником можно только осознанно
    приняв БРАК. Пустая страница БЕЗ флага остаётся ⚠: причина
    неизвестна, решение человеческое."""
    try:
        text = _fs.read_text(src, encoding="utf-8", errors="replace")
    except OSError:
        return None, False
    fm_head, body = frontmatter_split(text)
    fm_text = fm_head or ""
    if body.strip():
        return None, False
    m = re.search(r"^unapproved_jira:\s*(.+)$", fm_text, re.M)
    if m:
        task = m.group(1).strip().strip("'\"[]")
        return ("источник пуст: страница заморожена флагом unapproved_jira "
                f"({task}) — сверка с источником не выполнялась, перенос "
                "не подтверждён; по замороженной странице карточка не "
                "создаётся, содержимое из архива raw основанием не служит "
                "✗"), True
    return ("источник пуст: в теле страницы-источника нет текста — сверка "
            "с источником не выполнялась, перенос не подтверждён; "
            "открытый вопрос акцептующему"), False


# держатели страницы-источника: в группе карточек одной страницы главной идёт держатель,
# а не карточка вызова (замечание ОНБ-В 66, 2026-11-07)
_PAGE_HOLDER_TYPES = frozenset({"process", "function", "screen-form", "notification",
                                "print-form", "control"})


def _safe(fn, *args) -> Tuple[List[str], bool]:
    """Изоляция краша (правило 1): исключение = брак проверяемой
    единицы, прогон продолжается."""
    try:
        return fn(*args)
    except Exception as e:
        return [f"КРАШ проверки: {e!r} — брак, прогон продолжен"], False


def _run(files: List[Path], src: Optional[Path],
         docs_root: Optional[Path] = None,
         soft_markers: bool = True,
         pardon_src: Optional[Path] = None,
         amnesty: Optional[List[Path]] = None,
         allow_sibling_docs: bool = False,
         without_sources: bool = False,
         inventory: Optional[Path] = None,
         group_extra: Optional[List[Tuple[Path, Path]]] = None,
         outside_eco: frozenset = frozenset(),
         mention_tags: frozenset = frozenset(),
         mention_labels: Optional[list] = None,
         mention_export=None,
         mention_waived: Optional[list] = None,
         mention_inventory: Optional[dict] = None) -> Tuple[List[str], bool]:
    """outside_eco — слаги частей вне контура Экосистемы по разметке профиля и паспортам
    границы (outside_eco_slugs | passport_slugs): главная карточка в docs/srs/<слаг>/ получает
    признак части."""
    eco = docs_root is not None and in_outside_eco_part(files[0], docs_root, outside_eco)
    return _safe(lambda: run_check(files, src, docs_root=docs_root,
                                      soft_markers=soft_markers,
                                      pardon_source=pardon_src,
                                      amnesty_sources=amnesty,
                                      kit_summary=True,
                                      allow_sibling_docs=allow_sibling_docs,
                                      without_sources=without_sources,
                                      inventory=inventory,
                                      group_extra_sources=group_extra,
                                      outside_eco=eco,
                                      mention_tags=mention_tags,
                                      mention_labels=mention_labels,
                                      mention_export=mention_export,
                                      mention_waived=mention_waived,
                                      mention_inventory=mention_inventory))


def run(docs: Path, sources: Optional[Path],
        strict: bool = False,
        catalog: Optional[Path] = None,
        raw: Optional[Path] = None,
        introduced: Optional[Path] = None,
        include_nested: bool = False,
        bundle: Optional[Path] = None,
        allow_sibling_docs: bool = False,
        inventory: Optional[Path] = None,
        kit: Optional[str] = None, role=None) -> Tuple[List[str], bool]:
    """Прогон самопроверки комплекта: (строки отчёта, вердикт OK).

    Файлы комплекта и выгрузки читаются с диска один раз за прогон — через
    кэш `kitcheck.fs` (сессия на время прогона). raw — архив sources/raw
    для raw-оракула снятий (FB-32, по умолчанию выключен). inventory — опись
    выгрузки явно (гейт переноса гоняет прибор на временной копии docs/, описи
    рядом нет); без него опись ищется в docs, затем рядом с docs. kit — комплект прогона
    в исходном репозитории с несколькими комплектами (путь строки «комплект <путь>» профиля
    источников; "" — основной docs/): гейт передаёт его явно — он гоняет прибор на временной
    копии; None — определить по месту --docs и объявлениям (kit_of_run: в исходном репозитории —
    строка профиля предка, в целевом репозитории домена — name манифеста + каталог таблицы
    «Комплекты команд»). role — чей комплект, рабочего репозитория или репозитория документации
    (source_profile.KitRole): гейт передаёт явно по той же причине; None — по месту --docs."""
    with _fs.session():
        kit_note = None
        if kit is None:
            kit, kit_note = kit_of_run(docs, sources)
        return _run_impl(docs, sources, strict, catalog, raw, introduced, include_nested, bundle,
                         allow_sibling_docs=allow_sibling_docs, inventory=inventory, kit=kit,
                         kit_note=kit_note, role=role)


def _mention_inventory(inv: Optional[Path]) -> Optional[Dict[str, Tuple[str, bool, str]]]:
    """Страницы описи для сторожа упоминаний целей (постановка 2026-11-18): page_id → (title,
    снята с миграции, основание). Колонки — по заголовку (sc.read_inventory); «снята» — класс
    строки описи «снято с миграции» по классификатору покрытия (sc.row_class), и только он.
    Описи нет — None: длинные названия только из выгрузки, снятия по описи нет."""
    if inv is None or not inv.is_file():
        return None
    rows = sc.read_inventory(inv)
    return {pid: (row.get("title", ""), sc.row_class(row) == sc.WITHDRAWN, row.get("basis", ""))
            for pid, row in rows.items()}


def _load_raw_oracle(bundle: Optional[Path]):
    """Модуль raw-оракула: из бандла экспортёра по ключу --bundle (дом разбора маркеров —
    critic.py бандла) либо рядом с прибором (dev-копия analyzer). Путь не угадывается: без
    --bundle и без модуля рядом — None (строка ⚠ у вызывающего)."""
    import importlib
    if bundle is not None:
        cands = [bundle, bundle / "app" / "scripts" / "CI"]
        home = next((c for c in cands if (c / "raw_oracle.py").is_file()), None)
        if home is None:
            return None
        if str(home) not in sys.path:
            sys.path.insert(0, str(home))
        return importlib.import_module("raw_oracle")
    try:
        if __package__:
            return importlib.import_module(f"{__package__}.raw_oracle")
        return importlib.import_module("raw_oracle")
    except ImportError:
        return None


def raw_oracle_lines(docs: Path, sources: Optional[Path], raw: Path,
                     introduced: Optional[Path] = None,
                     include_nested: bool = False,
                     bundle: Optional[Path] = None) -> List[str]:
    """Raw-оракул снятий (FB-32 КК): del-фрагмент введённой задачи из архива raw не должен
    дословно присутствовать в применённой копии той же страницы — ⚠ на каждую находку,
    счётчики пропусков — i. Введённые задачи — теги src/<ID> с HEAD (одно правило с
    kitcheck/checks/task_tags), для прогона без git — файл --introduced (ID по строке)."""
    if introduced is not None:
        ids = {ln.strip() for ln in _fs.read_text(introduced, encoding="utf-8").splitlines()
               if ln.strip() and not ln.strip().startswith("#")}
    else:
        root = next((d for d in [raw.resolve(), *raw.resolve().parents] if (d / ".git").exists()),
                    None)
        tags = task_tags(root) if root is not None else None
        ids = {t for t in (tags or set()) if t != "PROM"}
    if not ids:
        return ["i сверка по архиву raw: введённых задач не найдено (теги src/*), проверка пропущена"]
    ro = _load_raw_oracle(bundle)
    if ro is None:
        where = f" в {bundle}" if bundle is not None else ""
        return [f"⚠ сверка по архиву raw не выполнена: бандл не найден{where} (--bundle <каталог бандла "
                "экспортёра: raw_oracle.py рядом с critic.py>)"]
    applied = sources if sources is not None else raw.parent / "confluence"
    lines, st = ro.check_tree(raw, applied, ids, include_nested)
    lines.append(f"i сверка по архиву raw: введённые задачи {', '.join(sorted(ids))}; страниц с маркерами удаления "
                 f"{st['pages']}, удалённых фрагментов проверено {st['checked']}, находок {st['findings']}; "
                 f"законно встречаются на странице вне удалений {st['kept']}")
    lines.append(f"i сверка по архиву raw: пропущено удалённых фрагментов в ячейках вложенных таблиц: {st['nested']}"
                 + ("" if include_nested else " (--include-nested-cells — проверить)")
                 + f"; короткие (меньше {ro.MIN_WORDS} слов или {ro.MIN_CHARS} символов): "
                 f"{st['short']}; вставлены введённой задачей: {st['reinserted']}; страниц без "
                 f"применённой копии: {st['no_copy']}")
    return lines


def _run_impl(docs: Path, sources: Optional[Path],
              strict: bool = False,
              catalog: Optional[Path] = None,
              raw: Optional[Path] = None,
              introduced: Optional[Path] = None,
              include_nested: bool = False,
              bundle: Optional[Path] = None,
              allow_sibling_docs: bool = False,
              inventory: Optional[Path] = None,
              kit: str = "", kit_note: Optional[str] = None, role=None) -> Tuple[List[str], bool]:
    # Два профиля (Р-8, 2026-08-22): командный (по умолчанию) — маркеры
    # сокращения предупреждением (3/3 ложняков на эталоне); полный
    # (--strict, прогоны держателей канона) — маркеры браком, как раньше.
    report: List[str] = []
    # «i» — файлы переписи, где отсутствие сверки — норма (навигационный README без
    # frontmatter); в ИТОГО отдельным числом, только когда такие есть
    counts = {"✓": 0, "✗": 0, "⚠": 0, "i": 0}
    # класс «примеры» (решение 2026-11-01): файлы с предупреждением о содержимом примера —
    # отдельный счётчик ИТОГО, вердикт не меняет
    ex_files: set = set()
    all_ok = True

    idx: Dict[str, Path] = {}
    # части вне контура Экосистемы — по разметке профиля источников и по паспорту границы
    # srs/<слаг>/boundary-passport.md в комплекте (объединение), не по пути
    eco_out = outside_eco_slugs(sources) | passport_slugs(docs)
    # сторож упоминаний целей: теги титулов выгрузки (тег страницы источника — маркер цели) и
    # сборщик ярлыков строк таблиц, которые сторож не судит, — строка i на комплект
    m_tags = source_title_tags(sources) if sources is not None else frozenset()
    m_labels: List[Tuple[str, int, str, str]] = []
    # указатель выгрузки и сборщик снятого сторожами упоминаний (постановка 2026-11-17): теги-
    # подписи, собственные страницы, долги по префиксу, чужие места «Где используется» — строки i
    m_export = source_mention_index(sources) if sources is not None else None
    m_waived: List[Tuple[str, str, str]] = []
    m_inv = _mention_inventory(inventory if inventory is not None
                               else _fs.find_kit_file(docs, "inventory.md"))
    if sources is not None:
        idx, dups = index_sources(sources)
        if any(d.is_dir() for d in sources.rglob("raw")):
            report.append("i выгрузка: каталоги raw/ (архив) при индексации "
                          "источников пропущены — область сверки sources/confluence")
        for pid, paths in sorted(dups.items()):
            report.append(f"i выгрузка: page_id {pid} у нескольких файлов "
                          f"({', '.join(p.name for p in paths[:3])}) — "
                          "используется первый по сортировке")
    if raw is not None:
        # raw-оракул снятий (FB-32): только по ключу --raw, legacy-прогоны не меняются
        ro_rep, _ = _safe(lambda: (raw_oracle_lines(docs, sources, raw, introduced,
                                                    include_nested, bundle), True))
        report.extend(ro_rep)
    # опись выгрузки явно (гейт переноса, ключ --inventory): путь, которого нет, — брак с
    # причиной, а не тихий откат к поиску рядом с docs (доводы по описи молча не сработали бы)
    if inventory is not None:
        if inventory.is_file():
            report.append(f"i опись выгрузки (--inventory): {inventory}")
        else:
            all_ok = False
            report.append(f"✗ опись выгрузки (--inventory) не найдена: {inventory} — доводы по "
                          "описи (копия страницы метода, страница вне подсервиса) не применены")

    # перепись файлов комплекта (правило 2: каждый — ровно одна категория)
    groups: Dict[str, List[Path]] = {}
    # (файл, пометка); без --sources пометки нет — слой миграции выключен,
    # об отсутствующей выгрузке строка карточки не говорит (трек rules, срез 3)
    solo: List[Tuple[Path, Optional[str]]] = []
    unsourced: List[Tuple[Path, str]] = []  # без --sources: карточка -> page_id
    extra_pids: Dict[Path, int] = {}   # карточка -> число доп. page_ids
    extra_page_ids: Dict[Path, List[str]] = {}  # карточка -> доп. page_ids
    card_types: Dict[Path, str] = {}  # карточка группы -> type шапки
    card_ids: Dict[Path, str] = {}     # карточка -> id из frontmatter
    card_titles: Dict[Path, Tuple[str, str, str]] = {}  # карточка -> (type, title, id)
    fm_schema_issues: List[Tuple[str, List[str], bool]] = []  # (файл, поля вне схемы, version)
    # каталоги выгрузки внутри комплекта в корне репозитория (П3 ОНБ-В п. 1): вне обхода по пути,
    # число снятых файлов — строкой i (молчаливых пропусков нет)
    set_source_dirs([sources] if sources is not None else [])
    src_skipped: Dict[str, int] = {}
    for p in sorted(docs.rglob("*.md")):
        if in_sources_dir(p, docs) and not in_dot_dir(p, docs):
            top = p.relative_to(docs).parts[0]
            src_skipped[top] = src_skipped.get(top, 0) + 1
    if src_skipped:
        report.append("i каталоги выгрузки внутри комплекта — вне сверки (страницы выгрузки и "
                      "профиль источников не документы комплекта): "
                      + ", ".join(f"{k}/ ({v})" for k, v in sorted(src_skipped.items())))
    # каталоги людей (К-03, норма платформы human_dirs): вне обхода, число файлов — строкой i
    human_skipped: Dict[str, int] = {}
    for top in HUMAN_DIRS:
        n = sum(1 for p in (docs / top).rglob("*") if p.is_file()) if (docs / top).is_dir() else 0
        if n:
            human_skipped[top] = n
    if human_skipped:
        report.append("i каталоги людей — вне сверки (файлы правят люди, норма платформы "
                      "human_dirs): " + ", ".join(f"{k}/ (файлов {v})"
                                                for k, v in sorted(human_skipped.items())))
    for p in sorted(docs.rglob("*.md")):
        rel = p.relative_to(docs)
        if in_dot_dir(p, docs):
            continue
        if in_sources_dir(p, docs) or in_human_dir(p, docs):
            continue
        if is_task_file(p, docs):
            # строка-сигнал без счётчика: постановка — источник правок,
            # а не документ комплекта (молчаливых пропусков нет)
            report.append(f"i {rel}: постановка задачи (type: task) — "
                          "источник правок forward, вне сверки")
            continue
        if p.name in _SERVICE_FILES:
            # содержательно реестр сторожит link_debts (срез 2), но
            # структурную целостность таблиц проверяем и здесь: разрыв
            # матрицы жил с захода 4 незамеченным (К-16, 2026-08-17)
            rep, ok = _safe(check_service_table_integrity, p)
            if p.name == "traceability-matrix.md":
                rd_rep, rd_ok = _safe(check_registry_duplicates, p)
                if not rd_ok:
                    all_ok = False
                    report.extend(rd_rep)
            if ok:
                counts["⚠"] += 1
                report.append(f"⚠ {rel}: служебный реестр — сторож среза 2 "
                              "(link_debts), сверке нормализатора не "
                              "подлежит")
            else:
                counts["✗"] += 1
                all_ok = False
                report.append(f"✗ {rel}: служебный реестр — таблицы битые")
                report.extend(f"   {ln}" for ln in rep)
            continue
        fm = read_frontmatter(p)
        if fm is None:
            counts["✗"] += 1
            all_ok = False
            report.append(f"✗ {rel}: frontmatter не распознан (блок не "
                          "закрыт или файл нечитаем) — брак")
            continue
        if not fm:
            # README группы экрана и навигационные README без frontmatter —
            # норма (conventions §5: ID у главной карточки). Уровень i, не ⚠:
            # норма не должна шуметь (замечание ОНБ-В 71,
            # 2026-11-07). Файл остаётся в переписи и в «файлов» ИТОГО
            # отдельным счётчиком i (правило 2: молчаливых пропусков нет).
            if p.name.lower() == "readme.md":
                counts["i"] += 1
                report.append(f"i {rel}: навигационный README без "
                              "frontmatter — норма (conventions §5), вне сверки")
            else:
                counts["⚠"] += 1
                report.append(f"⚠ {rel}: без frontmatter — вне сверки "
                              "(для документов комплекта frontmatter "
                              "обязателен)")
            continue
        bad_fields, has_version = frontmatter_schema_issues(fm)
        if bad_fields or has_version:
            fm_schema_issues.append((rel.as_posix() if hasattr(rel, "as_posix") else str(rel),
                                     bad_fields, has_version))
        if fm.get("id"):
            card_ids[p] = fm["id"]
            if fm.get("title") and fm.get("type"):
                card_titles[p] = (fm["type"], fm["title"], fm["id"])
        pids = page_ids(fm)
        pid_key_present = ("confluence_page_ids" in fm
                           or "confluence_page_id" in fm)
        if fm.get("__multiline-confluence_page_ids") \
                or fm.get("__multiline-confluence_page_id"):
            # строка-сигнал без счётчика: файл получит свой ✓/✗ ниже,
            # инвариант «один файл — одна отметка» не ломаем
            report.append(f"i {rel}: confluence_page_ids многострочным "
                          "YAML — шаблон предписывает inline-список; "
                          "сверка выполняется, формат привести")
        if not pids:
            if pid_key_present:
                # П-8 (COM-01 Корпкарт, 2026-08-27): ключ есть, а id не
                # распознаны — раньше карточка МОЛЧА становилась
                # «forward» и теряла всю сверку с источником (девять
                # карточек первой сдачи COM-01, фиктивная зелень)
                counts["✗"] += 1
                all_ok = False
                # формулировка нейтральная к слою (срез 3 трека rules):
                # page id — ключ сопоставления и без выгрузки (дельты)
                report.append(f"✗ {rel}: confluence_page_ids задан, но "
                              "id не распознаны — ключ сопоставления по "
                              "странице не читается (сверка с источником "
                              "и дельты по page id карточку не найдут); "
                              "формат по шаблону: inline-список")
                continue
            solo.append((p, None if sources is None else
                         "без источника (page_ids нет — forward/реестр)"))
        elif sources is None:
            # Р-2 (б): строки на карточке нет — сводная строка комплекта
            # (_kc_unsourced_cards), перечень в --out
            solo.append((p, None))
            unsourced.append((p, pids[0]))
        elif pids[0] not in idx:
            counts["✗"] += 1
            all_ok = False
            # ЗК-12 ОНБ-В: у карточек вызова первым ставили page_id страницы
            # владельца метода (вне выгрузки) — 9 постоянных ✗ обесценили гейт
            hint = (" (карточка вызова: первым — page_id страницы ЭТОГО сервиса, "
                    "где описан вызов; страница метода владельца — не источник, "
                    "её page_id — в open-questions/долге; шаблон contract-call.md)"
                    if "contract-call" in p.parts else "")
            report.append(f"✗ {rel}: источник page_id {pids[0]} НЕ НАЙДЕН "
                          "в выгрузке — reverse-карточка без сверки, брак" + hint)
        else:
            groups.setdefault(pids[0], []).append(p)
            card_types[p] = str(fm.get("type") or "")
            extra_pids[p] = len(pids) - 1
            extra_page_ids[p] = list(pids[1:])
            if len(pids) > 1:
                # решение владельца канона 2026-11-01: кавычечные литералы доп. страниц
                # сверяются как у главной, с пакета итерации 2 КК — и таблицы источника;
                # прочие сторожа — по главной
                outside = [x for x in pids[1:] if x not in idx]
                report.append(f"i {rel}: доп. страницы-источники ({len(pids) - 1}): "
                              "таблицы и кавычечные литералы сверяются по каждой, прочие сторожа — "
                              "по главной (первой в списке)"
                              + (f"; вне выгрузки, без сверки: {', '.join(outside)}"
                                 if outside else ""))

    def _warns(rep: List[str]) -> List[str]:
        # предупреждения видимы и при ✓ (софт-сигналы, не влияют на
        # вердикт: сторож привилегий Э-12 и будущие); итог сторожа
        # полноты ячеек виден и при ✓ — иначе приёмщику не отличить
        # «сторож прошёл» от «сторож не запускался» (ложная тревога
        # приёмки COM-01-fix, 2026-08-27)
        # префикс «[файл] » у строк неглавных карточек группы не должен
        # прятать их ⚠ при зелёной группе (находка 2026-08-31: сторож
        # entity сработал на 37 файлах, в отчёте были видны 7)
        # помилованный маркер (FB-09: «и т.д.» дословно из источника)
        # тоже виден при ✓ — иначе исчезновение ⚠ неотличимо от
        # «сторож не запускался»
        # контракт начала строки — kitcheck.core.SOFT_SIGNAL_RE
        return [ln for ln in rep if is_soft_signal(ln)]

    for p, note in solo:
        rep, ok = _run([p], None, docs, soft_markers=not strict,
                       allow_sibling_docs=allow_sibling_docs,
                       without_sources=sources is None, inventory=inventory,
                       outside_eco=eco_out, mention_tags=m_tags, mention_labels=m_labels,
                       mention_export=m_export, mention_waived=m_waived,
                       mention_inventory=m_inv)
        mark = "✓" if ok else "✗"
        counts[mark] += 1
        if any(is_examples_signal(ln) for ln in rep):
            ex_files.add(p)
        all_ok = all_ok and ok
        if ok:
            report.append(f"✓ {p.relative_to(docs)}"
                          + (f": {note}" if note else ""))
            report.extend(f"   {ln}" for ln in _warns(rep))
        else:
            # Формулировка причины ✗ (2026-08-22): пометка режима сверки
            # («без источника…») читалась причиной брака — брак всегда
            # у внутренних сторожей, их строки ниже.
            report.append(f"✗ {p.relative_to(docs)}: брак внутренних "
                          "сторожей (причины ниже)"
                          + (f"; {note}" if note else ""))
            report.extend(f"   {ln}" for ln in rep)

    for pid, files in sorted(groups.items()):
        src = idx[pid]
        # К-20 (2026-08-18): паразитирование на «доп. страницы не
        # сверяются» — если группу по ОДНОМУ главному page_id делят
        # README-реестр и карточки, у которых есть СВОИ доп. страницы,
        # то карточкам главной поставлено оглавление каталога: их
        # собственные страницы выпадают из сверки целиком (прогон
        # inkasso-run1: 12 карточек «сверялись» против оглавления МД —
        # фиктивная зелень). Главная страница карточки — та, чьим
        # переносом она является; оглавление — главная только у README.
        has_readme = any(f.name.lower() == "readme.md" for f in files)
        misordered = [f for f in files
                      if f.name.lower() != "readme.md"
                      and extra_pids.get(f, 0) > 0] if has_readme else []
        if misordered:
            all_ok = False
            for f in misordered:
                counts["✗"] += 1
                report.append(
                    f"✗ {f.relative_to(docs)}: главной указана "
                    f"страница-оглавление ({src.name}) — карточка не "
                    "сверяется со СВОЕЙ страницей; порядок "
                    "confluence_page_ids: главная страница карточки "
                    "ПЕРВОЙ, оглавление — главная только у README")
            files = [f for f in files if f not in misordered]
            if not files:
                continue
        # главная карточка группы — держатель страницы, не карточка вызова (замечание ОНБ-В 66,
        # 2026-11-07): по алфавиту путей contract-call/… шла раньше process/…, function/…, и
        # сторожа держателя (маркеры и тела шагов) на группе молча не выполнялись. Порядок меняется
        # только когда первой стоит карточка вызова, а в группе есть держатель; среди держателей
        # и среди прочих — прежний порядок путей; README-реестр (К-20 выше) не затрагивается
        path_first = files[0]
        if card_types.get(files[0]) == "contract-call" and any(
                card_types.get(f) in _PAGE_HOLDER_TYPES for f in files):
            files = ([f for f in files if card_types.get(f) in _PAGE_HOLDER_TYPES]
                     + [f for f in files if card_types.get(f) not in _PAGE_HOLDER_TYPES])
        # FB-19 КК: дословные абзацы дочерних страниц карточки — амнистия
        # длинных строк по всем её page_ids (файлы выгрузки доп. страниц)
        amnesty = [idx[x] for x in extra_page_ids.get(files[0], [])
                   if x in idx and idx[x] != src]
        # доп. страницы НЕглавных файлов группы (замечание ОНБ-В 72, 2026-11-07): раньше не
        # сверялись вовсе; теперь — таблицы и кавычечные литералы, как у главной. Сторож title
        # и амнистия длинных строк — только по доп. страницам главной
        group_extra: List[Tuple[Path, Path]] = []  # (страница, карточка-владелец)
        for f in files[1:]:
            for x in extra_page_ids.get(f, []):
                if x in idx and idx[x] != src and idx[x] not in amnesty \
                        and all(idx[x] != g for g, _ in group_extra):
                    group_extra.append((idx[x], f))
        rep, ok = _run(files, src, docs, soft_markers=not strict,
                       amnesty=amnesty or None,
                       allow_sibling_docs=allow_sibling_docs, inventory=inventory,
                       group_extra=group_extra or None, outside_eco=eco_out,
                       mention_tags=m_tags, mention_labels=m_labels,
                       mention_export=m_export, mention_waived=m_waived,
                       mention_inventory=m_inv)
        if any(is_examples_signal(ln) for ln in rep):
            ex_files.add(files[0])
        # макеты Figma группы (решение 2026-08-31, модель README/main):
        # ссылки макетов живут в НЕсверяемом README-оглавлении — их
        # наличие сторожится здесь (сверка ячейки макетов отключена)
        try:
            _src_t = _fs.read_text(src, encoding="utf-8", errors="replace")
            _rd = files[0].parent / "README.md"
            if ("figma.com" in _src_t.lower() and _rd.exists()
                    and files[0].name.endswith("-main.md")
                    and "figma.com" not in _fs.read_text(_rd, encoding="utf-8", errors="replace").lower()):
                rep = rep + ["предупреждение: источник несёт ссылки "
                             "Figma, а README-оглавление группы — нет: "
                             "макеты живут в README (решение "
                             "2026-08-31), вернуть ссылки"]
        except OSError:
            pass
        # внутренние сторожа неглавных карточек группы — отдельно;
        # источник группы передаётся ТОЛЬКО каналом помилований
        # (pardon_source): без него честное «ОK» из литерала источника
        # бракует часть формы гомоглифом К-30, хотя главную карточку
        # та же страница милует (z03 ISS-03, scr-cl-01.4)
        for extra in files[1:]:
            rep2, ok2 = _run([extra], None, docs, soft_markers=not strict,
                             pardon_src=src,
                             allow_sibling_docs=allow_sibling_docs, inventory=inventory,
                             outside_eco=eco_out, mention_tags=m_tags, mention_labels=m_labels,
                       mention_export=m_export, mention_waived=m_waived,
                       mention_inventory=m_inv)
            rep = rep + [f"[{extra.name}] {ln}" for ln in rep2]
            ok = ok and ok2
            if any(is_examples_signal(ln) for ln in rep2):
                ex_files.add(extra)
        mark = "✓" if ok else "✗"
        # пустой источник (2026-10-05): ✓ без сверки — фиктивная зелень.
        # Замороженная страница (флаг unapproved_jira) — ✗: карточка по
        # ней не создаётся. Пустая без флага — ⚠ (вердикт не меняется:
        # причина неизвестна, решение человеческое). README-оглавление
        # на странице-контейнере без собственного текста — норма, не
        # трогается.
        empty_note, frozen = _empty_source_note(src)
        if empty_note and all(f.name.lower() == "readme.md" for f in files):
            empty_note, frozen = None, False
        if empty_note and frozen:
            ok = False
            mark = "✗"
        elif ok and empty_note:
            mark = "⚠"
        elif ok and any(ln.startswith(DEVIATION_PREFIX) for ln in rep):
            # снятое заметкой о санкционированном отклонении (2026-11-11): группа без ✗ — ⚠,
            # вердикт не меняется; строка о снятом видна и при ⚠ (_warns), гейт её переносит
            mark = "⚠"
        for f in files:
            counts[mark] += 1
        all_ok = all_ok and ok
        names = ", ".join(str(f.relative_to(docs)) for f in files)
        report.append(f"{mark} {names} ← {src.name}")
        if files[0] != path_first:
            report.append(f"   i главная карточка группы: {files[0].relative_to(docs)} "
                          f"(тип {card_types.get(files[0])}; по порядку путей была бы "
                          f"{path_first.relative_to(docs)})")
        if empty_note:
            report.append(f"   {empty_note}")
        if not ok:
            report.extend(f"   {ln}" for ln in rep)
        else:
            report.extend(f"   {ln}" for ln in _warns(rep))

    # проверки уровня комплекта и репозитория — реестр KIT_CHECKS (ядро kitcheck.core):
    # порядок реестра — порядок строк отчёта; вердикт — в run_checks
    _kctx = _KitCtx(docs=docs, sources=sources, strict=strict, catalog=catalog,
                    card_ids=card_ids, card_titles=card_titles,
                    fm_schema_issues=fm_schema_issues, groups=groups, idx=idx,
                    unsourced=unsourced, kit=kit, kit_note=kit_note, inventory=inventory,
                    mention_labels=m_labels, mention_with_sources=sources is not None,
                    mention_waived=m_waived, role=role)
    _k_lines, _k_ok = run_checks(KIT_CHECKS, _kctx)
    report.extend(_k_lines)
    n_ex_kit = sum(1 for ln in _k_lines if is_examples_signal(ln.strip()))
    all_ok = all_ok and _k_ok

    total = sum(counts.values())
    report.append(f"ИТОГО: файлов {total} — ✓ {counts['✓']}, "
                  f"✗ {counts['✗']}, ⚠ {counts['⚠']}, "
                  + (f"i {counts['i']}, " if counts["i"] else "")
                  + f"⚠ примеры: {len(ex_files) + n_ex_kit}; вердикт: "
                  + ("OK" if all_ok else "БРАК"))
    return report, all_ok


# --- проверки уровня комплекта и репозитория (этап 2 рефакторинга) ---
#
# Перенесены из _run_impl дословно: каждый фрагмент — функция-проверка с
# локальными report/all_ok; реестр KIT_CHECKS задаёт порядок строк отчёта.
# Новая проверка уровня комплекта — функция и строка в реестре.

@dataclass
class _KitCtx:
    """Контекст проверок уровня комплекта — итоги переписи файлов прогона."""
    docs: Path
    sources: Optional[Path]
    strict: bool
    catalog: Optional[Path]
    card_ids: Dict[Path, str]
    card_titles: Dict[Path, Tuple[str, str, str]]
    fm_schema_issues: List[Tuple[str, List[str], bool]]
    groups: Dict[str, List[Path]]
    idx: Dict[str, Path]
    unsourced: List[Tuple[Path, str]] = field(default_factory=list)  # без --sources: карточка, page_id
    kit: str = ""  # комплект прогона: путь строки «комплект …» профиля источников; "" — основной
    kit_note: Optional[str] = None  # строка i/⚠ определения комплекта по объявлениям целевого
    inventory: Optional[Path] = None  # опись выгрузки явно (--inventory)
    # ярлыки строк таблиц, которые сторож упоминаний целей не судит: (путь, строка, тег, ярлык)
    mention_labels: List[Tuple[str, int, str, str]] = field(default_factory=list)
    mention_with_sources: bool = False
    # снятое сторожами упоминаний: (вид, путь, текст) — строки i (_kc_mention_waived)
    mention_waived: List[Tuple[str, str, str]] = field(default_factory=list)
    role: object = None  # чей комплект (source_profile.KitRole); None — по месту каталога


def _kc_repo_root(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, sources = ctx.docs, ctx.sources
    report: List[str] = []
    all_ok = True
    # --- комплект-уровневые сторожа (срез 2) ---
    # чистота корня репозитория отдачи (2026-08-19): дозаход 5.5 оставил
    # в корне 7 скриптов массовых правок и __pycache__ — прибор корень
    # не видел, устное «удали» не персистентно. Инвариант: корень несёт
    # штатные каталоги (docs/sources/sandbox/.git) и markdown/точечные
    # файлы; исполняемое и кэши = брак.
    # Две топологии комплекта: стендовая (--docs = <root>/docs, root =
    # родитель) и «комплект в корне репозитория» (эталон
    # docs-account-opening-request: brd/, srs/ и корневые документы лежат
    # прямо в корне; --docs = корень). Признак второй — сам docs является
    # корнем git-репозитория (.git внутри; у worktree это файл). Прежний
    # признак «srs/ или brd/ внутри docs» был ложным: в стендовой
    # топологии docs/srs — норма, и прибор молча мерил сам комплект, а
    # на свежей миграции (srs/ ещё нет) — корень репозитория; отсюда
    # ✗ на prompts/ у первого исполнителя v2.x (2026-09-11).
    # С «--docs .» docs.parent == docs («.».parent == «.») — тот же случай.
    _docs_r = docs.resolve()
    # второй комплект исходного репозитория (строка «комплект <путь>» профиля источников в
    # README предка): корень проверки — корень репозитория, та же проверка, что в прогоне docs/
    _decl = kit_of_root(docs)
    if _decl is not None:
        root = _decl[0]
    elif (_docs_r / ".git").exists() or _docs_r.parent == _docs_r:
        root = _docs_r                      # комплект = корень репозитория
    elif (_docs_r.parent / ".git").exists():
        root = _docs_r.parent               # стендовая: <root>/docs
    elif (docs / "srs").is_dir() or (docs / "brd").is_dir() or _docs_r.name != "docs":
        # вне git: сам комплект. Родитель — корень, только если комплект лежит в docs/: сборка гейта
        # лежит прямо во временном каталоге, и без srs/ и brd/ посторонними читались все его файлы
        root = _docs_r
    else:
        root = _docs_r.parent
    # prompts/ — промпты этапов планировщика (протокол §10, инструкции
    # треков): штатный артефакт репозитория источника, не мусор
    # (инцидент 2026-09-11: первый исполнитель по плану v2.x получил
    # ✗ на PRE-01 из-за prompts/ и встал на вопрос владельцу).
    # nfr/ — каталог НФТ рядом с docs/ (шаблон nfr.md). На комплекте без
    # srs/ и brd корень проверки — папка сервиса, и без этого имени
    # каталог НФТ читается как посторонний.
    # tasks/ — постановки задач forward-режима «изменение по постановке»
    # (решение 2026-10-15): штатный каталог целевого docs-репозитория
    # bpm/, tech_docs/ — каталоги людей платформы (К-03, human_dirs): bpm/ — в корне комплекта,
    # tech_docs/ — в корне репозитория
    _ok_dirs = {"docs", "sources", "sandbox", "prompts", ".git", "brd", "srs",
                "nfr", "tasks", _docs_r.name, *HUMAN_DIRS}
    # корень домена: каталоги сервисов из таблицы корневого README законны
    # (решение владельца 2026-10-11); domain-vision.md и glossary.md —
    # markdown, он разрешён и так
    _dom = domain_context(docs)
    if _dom is not None and _dom[0] == root.resolve():
        _ok_dirs |= set(_dom[1].keys())
        _gm = domain_glossary_mode(root / "README.md")
        report.append(f"i домен: корень {root.name}, сервис "
                      + (f"«{_dom[2][0]}»" if _dom[2][1] else "без слота")
                      + " по таблице сервисов корневого README"
                      + ("; глоссарий доменный" if _gm == "domain" else
                         "; глоссарий доменный + указатели" if _gm == "pointers"
                         else ""))
    # объявленные комплекты репозитория: верхний каталог каждого корня штатный; объявленный
    # корень без каталога — ⚠ (комплект может быть ещё не заведён), вердикт не меняет.
    # Необъявленный каталог остаётся посторонним
    for _kit in declared_kits(root / "README.md"):
        _ok_dirs.add(_kit.split("/")[0])
        if not (root / _kit).is_dir():
            report.append(f"⚠ корень репозитория: комплект {_kit}/ объявлен в профиле источников "
                          "(строка «комплект …» таблицы «Разметка подсервисов»), каталога нет — "
                          "объявление без комплекта")
    # штатные не-markdown файлы GitLab-репозитория комплекта; заглушка сборки платформы —
    # по имени (К-03): рабочий скрипт того же расширения остаётся посторонним
    _ok_files = {"CODEOWNERS", "gpb-manifest.json", *BUILD_STUBS}
    for _stub in BUILD_STUBS:
        if (root / _stub).is_file():
            report.append(f"i заглушка сборки платформы: {_stub}")
    if sources is not None:
        # каталог выгрузки задаётся аргументом и не обязан зваться
        # «sources» — если он внутри корня, его вершина легитимна
        try:
            _ok_dirs.add(
                sources.resolve().relative_to(root.resolve()).parts[0])
        except (ValueError, IndexError, OSError):
            pass
    # точечные каталоги (.cursor, .claude, .vscode, .idea) — обёртки IDE,
    # в комплект не входят и в git не пушатся (гид: «только локально»);
    # как и точечные файлы, мусором не считаются (FB-01 lk-mp 2026-10-09:
    # пустой .cursor от IDE давал ✗ корня на первом же прогоне PRE-01)
    junk = sorted(
        p.name for p in root.iterdir()
        if (p.is_dir() and p.name not in _ok_dirs
            and not p.name.startswith("."))
        or (p.is_file() and not p.name.startswith(".")
            and p.name not in _ok_files
            and p.suffix.lower() not in (".md", ".markdown")))
    if junk:
        all_ok = False
        report.append(
            f"✗ корень репозитория: посторонние файлы ×{len(junk)} "
            f"({', '.join(junk[:8])}) — в корне только штатные каталоги "
            "(docs/sources/sandbox/prompts/nfr/tasks, каталоги людей bpm/ и tech_docs/), "
            "заглушка сборки HelloWorld.java/HelloWorld.js и markdown; рабочие скрипты и кэши "
            "недопустимы (скрипты, изменяющие файлы комплекта, запрещены "
            "вовсе; read-only анализ — в sandbox)")
    return report, all_ok


def _kc_matrix_registry_and_debts(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, card_ids = ctx.docs, ctx.card_ids
    report: List[str] = []
    all_ok = True
    matrix = docs / "traceability-matrix.md"
    if matrix.is_file():
        # К-22 (2026-08-18): id из frontmatter каждой карточки обязан
        # состоять в реестре ID матрицы — фантомный/авансовый ID вне
        # реестра невидим сверкам и ломает правило выдачи ID (дозаход
        # 3.1: rbac-заглушка с RBAC-001, которого нет в матрице)
        mtext = _fs.read_text(matrix, encoding="utf-8", errors="replace")
        ghosts = sorted((p, cid) for p, cid in card_ids.items()
                        if cid not in mtext)
        if ghosts:
            all_ok = False
            report.append("✗ реестр ID матрицы: фантомные id карточек "
                          "(в реестре матрицы отсутствуют — ID выдаются "
                          "по реестру, авансовые запрещены):")
            report.extend(
                f"   {p.relative_to(docs)}: id {cid} ✗"
                for p, cid in ghosts[:10])
        rep, ok = _safe(ld.check, matrix, docs, catalog_codes(), catalog_entries())
        mark = "✓" if ok else "✗"
        all_ok = all_ok and ok
        report.append(f"{mark} долги ссылок (link_debts):")
        report.extend(f"   {ln}" for ln in rep)
    else:
        all_ok = False
        report.append("✗ traceability-matrix.md: матрица не найдена — "
                      "комплект без реестра ID (обязательна, conventions "
                      "§5.3)")
    return report, all_ok


def _matrix_sync_report(docs: Path, role=None) -> Tuple[List[str], bool]:
    """Сверка выводимых разделов матрицы (`matrix_sync --check`) для отчёта
    selfcheck: (строки, есть ⚠). Матрица не по шаблону канона — одна строка
    «i … сверка пропущена»: расхождения структуры показывает сама утилита,
    в отчёт selfcheck они не попадают (решение владельца канона 2026-10-17). Отсутствие раздела
    «Источники миграции» сверке остальных не мешает (2026-12-16)."""
    try:
        import matrix_sync as ms  # noqa: E402 — утилита сама импортирует selfcheck
    except ImportError:  # импорт пакетом app.scripts.CI (тесты)
        from . import matrix_sync as ms  # type: ignore
    matrix = docs / ms.MATRIX
    text = _fs.read_text(matrix, encoding="utf-8", errors="replace").replace("\r\n", "\n")
    if ms.structure_issues(ms.parse_matrix(text)):
        return ["i матрица трассировки не по шаблону канона — сверка выводимых "
                "разделов (matrix_sync) пропущена"], False
    rep, warn = ms.check(docs, matrix, role)
    if warn:
        # одни замечания к строкам — не расхождение: пересборка их не исправляет
        head = ("⚠ выводимые разделы матрицы (matrix_sync) расходятся с документами "
                "— пересборка: matrix_sync.py --write:"
                if any(ln.startswith("⚠") and not any(n in ln for n in ms.ROW_NOTES) for ln in rep)
                else "⚠ выводимые разделы матрицы (matrix_sync): "
                     + "; ".join(n for n in ms.ROW_NOTES if any(n in ln for ln in rep)) + ":")
    else:
        rep = [ln for ln in rep if not ln.startswith("✓")]
        head = ("✓ выводимые разделы матрицы совпадают с документами (matrix_sync)"
                + (":" if rep else ""))
    return [head] + [f"   {ln}" for ln in rep], warn


def _kc_matrix_sync(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    # справочная сверка: ⚠ и i, вердикт не меняет; без матрицы молчит —
    # отсутствие матрицы — брак проверки реестра ID выше
    if not (ctx.docs / "traceability-matrix.md").is_file():
        return [], True
    role = getattr(ctx, "role", None)
    rep, _ = _safe(_matrix_sync_report, ctx.docs, *([role] if role is not None else []))
    return rep, True


def _kc_open_questions(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    oq = docs / "open-questions.md"
    if not oq.is_file():
        oq = docs.parent / "open-questions.md"
    rep, ok = _safe(ld.check_oq_order, oq)
    all_ok = all_ok and ok
    # К-17: page_id в текстах OQ — софт-сигнал (носители page_id — только
    # frontmatter и матрица; ужесточение после вычистки легаси-фона)
    wrep, _ = _safe(check_oq_page_refs, oq)
    if rep or wrep:
        report.append(("✓" if ok else "✗") + " реестр открытых вопросов:")
        report.extend(f"   {ln}" for ln in rep)
        report.extend(f"   {ln}" for ln in wrep)
    return report, all_ok


def _kc_id_slots(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, card_ids = ctx.docs, ctx.card_ids
    report: List[str] = []
    all_ok = True
    # слот части сервиса в ID (2026-09-28): таблица кодов в README комплекта
    rep, ok = _safe(check_id_slots, docs, card_ids)
    all_ok = all_ok and ok
    # ⚠ сторожа (прежняя позиция слота у карточки вызова, 2026-11-11) — строкой верхнего уровня
    warn = [ln for ln in rep if ln.startswith("⚠")]
    rep = [ln for ln in rep if not ln.startswith("⚠")]
    if rep:
        report.append(("✓" if ok else "✗") + " слот части сервиса в ID:")
        report.extend(f"   {ln}" for ln in rep)
    report.extend(warn)
    return report, all_ok


def _kc_frontmatter_schema(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    fm_schema_issues, = ctx.fm_schema_issues,
    report: List[str] = []
    all_ok = True
    # одинаковые названия разных артефактов одного типа (ПР-08 разбора
    # замечаний ОНБ-В, 2026-10-16) — читатель не различит их по названию;
    # ⚠, вердикт не трогает
    fs_rep = format_frontmatter_schema(fm_schema_issues)
    report.extend(fs_rep)
    return report, all_ok


def _kc_title_uniqueness(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, card_titles = ctx.docs, ctx.card_titles
    report: List[str] = []
    all_ok = True
    tu_rep = check_title_uniqueness(docs, card_titles)
    if tu_rep:
        report.append("⚠ одинаковые названия разных артефактов одного типа:")
        report.extend(f"   {ln}" for ln in tu_rep)
    # волна 9 ОНБ-В (ЗК-25): те же дубли по «Реестру ID» матрицы — суб-ID внутри
    # файлов групп; группы, уже названные по шапкам, не повторяются
    seen = [set(re.findall(r"[A-ZА-Я]{2,}[-\w.]*\d", ln.split(" — ")[0])) for ln in tu_rep]
    rn_rep = check_registry_name_duplicates(docs / "traceability-matrix.md", seen)
    # пакет П3 ОНБ-В, п. 3 (решение владельца 09.11, замер волны Д: на КК 8 из 10 групп — форма
    # источника, однотипные проверки полей в разных блоках): строка понижена до i, перечень
    # печатается — он нужен заходу для поиска дублей проверок. Истинный класс выделен по форме в
    # ⚠: название — метка вместо названия (латинский код без слов, «BE»; или значение `type`
    # документов комплекта, «internal-contract»)
    kit_types = {typ for typ, _t, _i in card_titles.values() if typ}
    label_rep = [ln for ln in rn_rep if registry_label_name(ln, kit_types)]
    rest_rep = [ln for ln in rn_rep if ln not in label_rep]
    if label_rep:
        report.append(f"⚠ название-метка вместо названия у разных ID одного типа (реестр "
                      f"матрицы — код контура или тип документа): групп {len(label_rep)}")
        report.extend(f"   {ln}" for ln in label_rep[:30])
    if rest_rep:
        report.append(f"i одинаковые названия разных ID одного типа (реестр матрицы): "
                      f"групп {len(rest_rep)}")
        report.extend(f"   {ln}" for ln in rest_rep[:30])
        if len(rest_rep) > 30:
            report.append(f"   … и ещё {len(rest_rep) - 30}")
    return report, all_ok


_LABEL_CODE_RE = re.compile(r"^[A-Z]{2,4}$")


def registry_label_name(line: str, kit_types: set) -> bool:
    """Строка группы дублей реестра («ID, ID — «название»»): название — метка вместо
    названия: латинский код без слов (`BE`, `FE`) или значение `type` документов комплекта."""
    m = re.search(r" — «(.*)»$", line)
    if not m:
        return False
    name = m.group(1).strip()
    return bool(_LABEL_CODE_RE.match(name)) or name.lower() in {t.lower() for t in kit_types}


# Волна 9 ОНБ-В (ЗК-05, ПР-09): два написания одного значения переносились без вопроса
# («Подтвердить» / «подтвердить», «e-mail» / «e‑mail»). Сводка близких пар по комплекту:
# литералы в кавычках и названия полей и кнопок, равные после приведения регистра, ё/е,
# пробелов и дефисов/тире, но различные дословно. Морфология не нормализуется
# («Счёт» / «Счета» — не пара). Только i.
_SPELL_NAME_RE = re.compile(r"(?:^#{2,4}\s+(?:FLD|B)-\d+\.?\s*|(?<![\w-])B-\d+\s*)«([^»\n]{2,80})»", re.M)


def spelling_key(v: str) -> str:
    v = v.lower().replace("ё", "е")
    v = re.sub(r"[\u2010-\u2015\u2212-]", "-", v)
    return re.sub(r"\s+", "", v)


def spelling_pairs(files: List[Path], docs: Path) -> List[Tuple[str, str, List[str], List[str]]]:
    """Близкие пары: (вариант A, вариант B, файлы A, файлы B) — первые два варианта
    группы, файлы — до двух на вариант."""
    seen: Dict[str, Dict[str, set]] = {}
    for p_ in files:
        try:
            text = _fs.read_text(p_, encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = p_.relative_to(docs).as_posix()
        vals = set(quoted_literals(text)) | {m.group(1).strip() for m in _SPELL_NAME_RE.finditer(text)}
        for v in vals:
            v = v.strip()
            if len(v) < 2 or not re.search(r"[A-Za-zА-Яа-яЁё]", v):
                continue
            seen.setdefault(spelling_key(v), {}).setdefault(v, set()).add(rel)
    out = []
    for _k, variants in sorted(seen.items()):
        if len(variants) < 2:
            continue
        (a, fa), (b, fb) = sorted(variants.items(), key=lambda x: (-len(x[1]), x[0]))[:2]
        out.append((a, b, sorted(fa)[:2], sorted(fb)[:2]))
    return out


def _kc_spellings(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    pairs = spelling_pairs(_kit_md(ctx.docs), ctx.docs)
    if not pairs:
        return [], True
    head = "; ".join(f"«{a}» / «{b}» ({', '.join(fa[:1] + fb[:1])})" for a, b, fa, fb in pairs[:5])
    rest = f"; ещё {len(pairs) - 5}" if len(pairs) > 5 else ""
    rep = [f"i написания: {len(pairs)} близких пар — {head}{rest} (регистр, ё/е, пробелы, "
           "дефис/тире; одно значение — один дословный вид или вопрос)"]
    rep += [f"   «{a}» ({', '.join(fa)}) / «{b}» ({', '.join(fb)})" for a, b, fa, fb in pairs[:50]]
    if len(pairs) > 50:
        rep.append(f"   … и ещё {len(pairs) - 50}")
    return rep, True


# Строки, которые пишутся только в файл отчёта --out (в консоль не печатаются):
# полные перечни под сводной строкой комплекта.
OUT_ONLY = "   · "


def _kc_branch_form(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторож формы ветвления (notation §1) — одна строка на комплект вместо строки
    на файл (решение владельца пилота 2026-10-20): у комплекта, мигрированного до
    нормализации, сотни файлов с одним и тем же ⚠ заслоняют прочие предупреждения.
    Сколько закроет нормализатор — сухим прогоном по тексту файла; остаток —
    вложенные условия, человеку. Перечень по файлам — только в --out. «То»/«иначе» без
    исхода — отдельной строкой: нормализатор их не закрывает, примеры до двух, перечень мест в --out."""
    per: List[Tuple[str, int, int]] = []
    lost: List[Tuple[str, int, str]] = []
    for p in _kit_md(ctx.docs):
        text = _fs.read_text(p, encoding="utf-8", errors="replace")
        n, rest = branch_form_counts(text)
        rel = p.relative_to(ctx.docs).as_posix()
        if n:
            per.append((rel, n, rest))
        lost += [(rel, ln, b) for ln, b in branch_no_outcome(text.splitlines())]
    rep: List[str] = []
    if per:
        per.sort(key=lambda x: (-x[1], x[0]))
        total, manual = sum(n for _f, n, _r in per), sum(r for _f, _n, r in per)
        top = ", ".join(f"{f} ×{n}" for f, n, _r in per[:3])
        more = f", и ещё {len(per) - 3} файлов" if len(per) > 3 else ""
        rep = [f"⚠ форма ветвления (notation §1): {total} мест в {len(per)} файлах; "
               f"normalize_tables.py --branch-form --write закроет {total - manual}, "
               f"вложенных условий вручную {manual} ({top}{more})"]
        rep += [f"{OUT_ONLY}{f} ×{n}" + (f" (вручную {r})" if r else "") for f, n, r in per]
    if lost:
        rep.append(f"⚠ форма ветвления: «то»/«иначе» без исхода — следующий пункт на уровне условия ×{len(lost)}")
        rep += [f"      пример: {f}:{ln}: {b!r}" for f, ln, b in lost[:2]]
        rep += [f"{OUT_ONLY}{f}:{ln}: {b}" for f, ln, b in lost]
    return rep, True


def _kc_review_guards(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторожа по разбору замечаний к миграции КК (план П1, 2026-10-22): кнопки ЭФ не по
    шаблону, страница-копия как своя, нетонкая карточка вызова, способ показа в контроле,
    вызыватель без ссылки, склейка абзацев ячейки и перенос без нормализованной копии,
    строка паспорта вне таблицы, подозрение на неверный тип function. Только ⚠, вердикт
    не меняют."""
    report: List[str] = []
    for fn in (check_button_fields, check_copy_titles, check_thick_calls,
               check_control_display_mode, check_caller_links, check_cell_glue,
               check_passport_after_table, check_function_kind_suspect):
        rep, _ = _safe(lambda f=fn: (f(ctx.docs), True))
        report.extend(rep)
    rep, _ = _safe(lambda: (check_unnormalized_sources(ctx.docs, ctx.idx), True))
    report.extend(rep)
    return report, True


def _kc_call_algorithms(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторож «в карточке вызова нет алгоритмов» (шаблон contract-call.md, раздел B, 11.11.2026):
    раздел вне состава, «Процессы» не указатель, шаги вне таблиц привязки — по строке ⚠ на признак
    с числом карточек, перечень — в --out. Только ⚠, вердикт не меняет."""
    rep, _ = _safe(lambda: (check_call_algorithms(ctx.docs), True))
    return rep, True


def _kc_call_contract_props(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторож свойств контракта и кодов параметров в карточке вызова (шаблон contract-call.md, раздел B,
    решения владельца канона 13.11.2026): колонки типа, обязательности, кратности у карточки с базовым
    контрактом — ✗ строкой на карточку; без базового контракта — ⚠ строкой комплекта; строки таблиц
    привязки без кода у карточек с базовым контрактом — ⚠, вердикт не меняют. Перечни — в --out."""
    return _safe(lambda: check_call_contract_props(ctx.docs))


def _kc_call_one_caller(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторож «карточка вызова — одна вызывающая функция» (шаблон contract-call.md, раздел B, решение
    владельца канона 16.11.2026): в одном разделе карточки две и более таблицы с подписями-ссылками на
    разные функции (процессы, экранные формы, контроли) — ✗ строкой на карточку."""
    return _safe(lambda: check_call_one_caller(ctx.docs))


def _kc_table_labels(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Ярлыки строк таблиц с тегом вне титулов (постановка 15.11): сторож упоминаний целей их не
    судит — тег в первой ячейке строки таблицы, который не открывает ни одного титула карточек
    комплекта и (при --sources) страниц выгрузки. Одна строка i на комплект со ВСЕМИ тегами и
    числом вхождений, перечень «файл:строка» — в --out: исключение не молчаливое."""
    labels = ctx.mention_labels
    if not labels:
        return [], True
    cnt: Dict[str, int] = {}
    for _rel, _n, tag, _text in labels:
        cnt[tag] = cnt.get(tag, 0) + 1
    where = ("карточек комплекта и страниц выгрузки" if ctx.mention_with_sources
             else "карточек комплекта")
    rep = ["i ярлыки строк таблиц с тегом вне титулов — не упоминания: "
           + ", ".join(f"{t} ×{c}" for t, c in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0])))
           + f" (тег в первой ячейке строки таблицы не открывает ни одного титула {where}"
           + ("; при выгрузке — и тег-подпись в любой позиции: встречается в выгрузке, но не "
              "открывает ни титула, ни текста ссылки" if ctx.mention_with_sources else "")
           + "; сторож упоминаний целей такие ярлыки не судит, перечень — в --out)"]
    rep += [f"{OUT_ONLY}{rel}" + (f":{n}" if n else "") + f" — {text}"
            for rel, n, _tag, text in sorted(labels)]
    return rep, True


_WAIVED_KINDS = (
    ("own", "упоминания собственных страниц карточки — не цели (титул страницы из "
            "confluence_page_ids шапки карточки)"),
    ("debt-prefix", "упоминания целей, засчитанные долгом матрицы по префиксу имени («[тег] "
                    "имя» в «…», имя не короче двух слов; сторож не отделяет имя от следующего "
                    "текста — сверить, что долг о той же странице)"),
    ("out-of-srs", "упоминания страниц, снятых с миграции по описи — название страницы "
                   "продолжает титул карточки комплекта, цели нет по решению (основание — из описи)"),
    ("src-label", "теговые упоминания источника с тегом-подписью в карточке не требуются (тег "
                  "встречается в выгрузке, но не открывает ни титула, ни текста ссылки)"),
    ("foreign-place", "чужие места зоны «Где используется» источника карточки вызова в карточке "
                      "не требуются (тег не открывает ни одного титула карточек комплекта; "
                      "шаблон contract-call)"),
)


def _kc_mention_waived(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Снятое сторожами упоминаний не исчезает молча (постановка 2026-11-17, ответ «Точек»
    18.11): по строке i на вид с числом и первыми примерами, перечень «файл — упоминание» — в
    --out."""
    rep: List[str] = []
    for kind, what in _WAIVED_KINDS:
        rows = sorted((rel, text) for k, rel, text in ctx.mention_waived if k == kind)
        if not rows:
            continue
        first = "; ".join(f"{rel}: «{text}»" for rel, text in rows[:3])
        rep.append(f"i {what}: {len(rows)}; первые: {first}"
                   + ("; перечень — в --out" if len(rows) > 3 else ""))
        rep += [f"{OUT_ONLY}{rel} — {text}" for rel, text in rows]
    return rep, True


def _kc_intc_algorithms(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторож «в карточке внутреннего контракта нет алгоритма» (скилл create-internal-contracts,
    шаблон internal-contracts.md, 13.11.2026): шаги в тексте, раздел вне состава, карточка вне
    каталога internal-contract/ — по строке ⚠ на признак с числом карточек, перечень — в --out.
    Только ⚠, вердикт не меняет."""
    rep, _ = _safe(lambda: (check_intc_algorithms(ctx.docs), True))
    return rep, True


def _kc_method_function_contour(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторож «контур функции метода не совпадает с контуром контракта» (шаблоны
    internal-contracts.md, function.md, 14.11.2026): пара «функция ↔ контракт» по ссылке «по
    контракту» или общей странице; контур функции — префикс ID, контракта — подкаталог
    internal-contract/<client|bank|system>/. Строка ⚠ с числом пар, перечень — в --out; вердикт
    не меняет."""
    rep, _ = _safe(lambda: (check_method_function_contour(ctx.docs), True))
    return rep, True


def _kc_function_placement(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторож «контур функции: префикс идентификатора, каталог и имя файла» (шаблон function.md,
    «Идентификация и размещение», 15.11.2026): ✗ строкой на карточку функции, у которой контур по
    префиксу ID не совпадает с подкаталогом function/<client|bank|system>/ или имя файла не
    начинается с ID строчными."""
    return _safe(lambda: check_function_placement(ctx.docs))


def _kc_charset_names(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторож имён наборов символов в записи «Допустимый алфавит» (шаблон data-model.md, правило
    «Стандартные наборы символов в типе «Строка»», ADR-006, 02.12.2026): имя вне перечня абзаца
    «Обозначения» обзора модели данных части, имя набора со ссылкой, часть без перечня — ⚠. Только ⚠,
    вердикт не меняет."""
    rep, _ = _safe(lambda: (check_charset_names(ctx.docs)[0], True))
    return rep, True


def _kc_message_attribution_unchecked(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Сторож приписки сообщения (FB-12 КК, kitcheck.checks.card_controls._fc_message_attribution) не
    выполнен: у карточного файла контролей страница не указана или на ней нет таблицы с
    колонкой сообщения — одна i-строка на комплект вместо строки на файл. Перечень — в --out.
    Без --sources молчит: сверка с источником — миграционный слой (трек rules, срез 3)."""
    if ctx.sources is None:
        return [], True
    per: List[Tuple[str, str]] = []
    for p in sorted(ctx.docs.rglob("cards-*.md")):
        text = _fs.read_text(p, encoding="utf-8", errors="replace")
        if not is_control_cards_file(p, text):
            continue
        pids = page_ids(read_frontmatter(p) or {})
        srcs = [ctx.idx[x] for x in pids if x in ctx.idx]
        if not srcs:
            per.append((p.relative_to(ctx.docs).as_posix(), "страница не указана"
                        if not pids else "страница не сверялась"))
            continue
        if not any(message_rows(_fs.read_text(s, encoding="utf-8", errors="replace"))
                   for s in srcs):
            per.append((p.relative_to(ctx.docs).as_posix(), "нет таблицы с колонкой сообщения"))
    if not per:
        return [], True
    kinds: Dict[str, int] = {}
    for _f, k in per:
        kinds[k] = kinds.get(k, 0) + 1
    rep = [f"i сверка сообщений карточек контролей с источником не выполнена: {len(per)} файлов ("
           + ", ".join(f"{k} ×{n}" for k, n in kinds.items()) + ")"]
    rep += [f"{OUT_ONLY}{f}: {k}" for f, k in per]
    return rep, True


def _kc_unsourced_cards(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Карточки с confluence_page_ids в прогоне без --sources (Р-2 (б), трек rules, срез 3):
    вместо строки «не сверялся» на каждой — одна i-строка на комплект с числом и командой
    включения сверки; перечень (путь, page id) — в --out. С --sources и при N = 0 молчит."""
    if ctx.sources is not None or not ctx.unsourced:
        return [], True
    rep = [f"i карточек с происхождением из Confluence (confluence_page_ids): {len(ctx.unsourced)}; "
           "выгрузки в репозитории нет — сверка с источником: selfcheck.py --sources "
           "<архив src-<service-id>>"]
    rep += [f"{OUT_ONLY}{p.relative_to(ctx.docs).as_posix()}: page_id {pid}"
            for p, pid in sorted(ctx.unsourced)]
    return rep, True


def _kc_oq_classes(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Счётчик журнала открытых вопросов по классам статуса (i) и закрытие без канала (⚠, B10)."""
    oq = ctx.docs / "open-questions.md"
    if not oq.is_file():
        oq = ctx.docs.parent / "open-questions.md"
    rep, _ = _safe(lambda: (oq_class_counter(oq), True))
    # B10: запись закрыта с даты нормы закрытия без коммита, тега или «без изменений» — ✗
    # (пакет П3 ОНБ-В, решение владельца 2026-11-09)
    crep, _ = _safe(lambda: (check_oq_close_form(oq), True))
    return rep + crep, not crep


def _kc_outside_eco_by_passport(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Без выгрузки (профиль источников не читается) часть вне контура Экосистемы узнаётся по
    паспорту границы srs/<слаг>/boundary-passport.md: i-строка по каждой — признак включён,
    сторож привилегий у её карточек молчит. С выгрузкой строки части даёт сторож разметки
    (source_profile). Только i."""
    if ctx.sources is not None:
        return [], True
    rep: List[str] = []
    for slug in sorted(passport_slugs(ctx.docs)):
        part = ctx.docs / "srs" / slug
        n = sum(1 for _ in part.rglob("*.md"))
        rep.append(f"i часть вне Экосистемы {slug}: карточек {n}, признак — по паспорту границы "
                   "(профиль источников не читался)")
    return rep, True


def _kc_task_tags(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Задача объявлена введённой в журнале/состоянии координации, а тега src/<ID> нет;
    страница числится замороженной по задаче, введённой тегом (2026-10-24). Только ⚠ и i."""
    rep, _ = _safe(lambda: (check_task_tags(ctx.docs), True))
    return rep, True


def _kc_source_silent(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # пробелы постановки (conventions §6 п.5, ПР-12 разбора ОНБ-В): ⚠
    ss_rep, _ = _safe(lambda: (check_source_silent(docs), True))
    report.extend(ss_rep)
    return report, all_ok


def _kc_outside_refs(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    # текстовые отсылки за пределы комплекта (conventions §5, «комплект переносим»): ✗ (пакет П3
    # ОНБ-В, решение владельца 2026-11-09)
    rep, _ = _safe(lambda: (check_outside_refs(ctx.docs), True))
    return rep, not rep


def _kc_page_ids_in_kit(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    # К-17 на все файлы комплекта (2026-11-09): page_id страницы комплекта или адрес страницы
    # Confluence в теле документа — ✗; open-questions — прежнее правило (`_kc_open_questions`)
    rep, ok = _safe(check_page_ids_in_kit, ctx.docs, ctx.sources)
    return rep, ok


def _kc_required_sections(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # обязательные разделы шаблона (пакет 2 задача 7, ПР-05, ЗК-23): нет раздела — ⚠,
    # раздел вне шаблона — i; вердикт не трогают
    rs_rep, _ = _safe(lambda: (check_required_sections(docs), True))
    report.extend(rs_rep)
    return report, all_ok


def _kc_process_call(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # шаг процесса ↔ карточка вызова (пакет 2 задача 8, ЗК-13) — ⚠
    pc_rep, _ = _safe(lambda: (check_process_call_consistency(docs), True))
    report.extend(pc_rep)
    return report, all_ok


def _kc_readme_legend(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, card_ids = ctx.docs, ctx.card_ids
    report: List[str] = []
    all_ok = True
    # условные обозначения README (2026-10-10): самоописание комплекта
    # для внешних читателей — ⚠-сигналы, вердикт не трогают
    lg_rep, _ = _safe(lambda: (check_readme_legend(docs, card_ids), True))
    if lg_rep:
        report.append("⚠ условные обозначения README (самоописание "
                      "комплекта):")
        report.extend(f"   {ln}" for ln in lg_rep)
    return report, all_ok


def _kc_feedback_order(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # реестр замечаний команды (цикл обратной связи, модель 2026-08-17):
    # feedback.md живёт в КОРНЕ репозитория отдачи; файла нет — ок
    rep, ok = _safe(ld.check_feedback_order, docs.parent / "feedback.md")
    all_ok = all_ok and ok
    if rep:
        report.append(("✓" if ok else "✗") + " реестр замечаний команды:")
        report.extend(f"   {ln}" for ln in rep)
    return report, all_ok


def _kc_coordination_log(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # журнал координации (трек с координатором): длина записи — ⚠
    # (решение 2026-10-09: журнал должен читаться следующей сессией)
    rep, _ = _safe(ld.check_coordination_log,
                   docs.parent / "coordination-log.md")
    if rep:
        report.append("i журнал координации:")
        report.extend(f"   {ln}" for ln in rep)
    return report, all_ok


def _kc_config_params(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    rep, ok = _safe(ld.check_config_params, docs,
                    ctx.catalog if ctx.catalog is not None else canon_catalog_path())
    all_ok = all_ok and ok
    if not ok:
        report.append("✗ настраиваемые параметры:")
        report.extend(f"   {ln}" for ln in rep)
    return report, all_ok


def _kc_sources_protocol(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, sources, groups = ctx.docs, ctx.sources, ctx.groups
    report: List[str] = []
    all_ok = True
    if sources is not None:
        # сторож разметки подсервисов (П-4): без таблицы в профиле
        # возвращает пусто и молчит
        _cards = {pid: fs[0] for pid, fs in groups.items()}
        sm_rep, sm_ok = _safe(check_subservice_mapping, docs, sources, _cards, ctx.kit or None)
        all_ok = all_ok and sm_ok
        report.extend(sm_rep)
        # сторож «страница → свой комплект»: без строк «комплект …» в профиле молчит
        if ctx.kit_note:
            report.append(ctx.kit_note)
        km_rep, km_ok = _safe(check_kit_mapping, docs, sources, _cards, ctx.kit or None)
        all_ok = all_ok and km_ok
        report.extend(km_rep)
        # сторож среза канона (П-5b): без строки в профиле молчит
        cut_rep, cut_ok = _safe(check_canon_cut, sources, canon_head())
        all_ok = all_ok and cut_ok
        report.extend(cut_rep)
        # сторож полноты промптов этапов (П-5b): информационный,
        # без строки «план миграции» в профиле молчит
        sp_rep, _ = _safe(check_stage_prompts, sources)
        report.extend(sp_rep)
        # сторожа протокольной дисциплины (П-5c): скрипты и retry-лимит
        pd_rep, pd_ok = _safe(check_protocol_discipline, sources)
        all_ok = all_ok and pd_ok
        report.extend(pd_rep)
    return report, all_ok


def _kc_service_catalog_and_h1(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, catalog = ctx.docs, ctx.catalog
    report: List[str] = []
    all_ok = True
    # сторож каталога сервисов (2026-09-29): ⚠-сигналы, вердикт не
    # трогают; без каталога (dev-копия вне канона, без --catalog) молчит
    cat_rep, _ = _safe(check_service_catalog,
                       catalog if catalog is not None
                       else canon_catalog_path(), docs)
    # H1 без названия сервиса (conventions §5; пакет 2 задача 9, ЗК-26) — ⚠
    h1_rep, _ = _safe(lambda: (check_h1_service(
        docs, catalog if catalog is not None else canon_catalog_path()), True))
    report.extend(h1_rep)
    report.extend(cat_rep)
    return report, all_ok


def _kc_no_api_in_bundle(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # контракты OpenAPI/AsyncAPI — в репозитории кода (2026-10-06):
    # каталог api/ и YAML в комплекте — ⚠ до удаления владельцем;
    # ссылки матрицы «API ↔ SRS» — через HEAD, явный ref по правилу
    na_rep, _ = _safe(check_no_api_in_bundle, docs)
    report.extend(na_rep)
    return report, all_ok


def _kc_api_matrix_refs(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, strict = ctx.docs, ctx.strict
    report: List[str] = []
    all_ok = True
    ar_rep, ar_ok = _safe(check_api_matrix_refs, docs, strict)
    all_ok = all_ok and ar_ok
    report.extend(ar_rep)
    return report, all_ok


def _kc_matrix_api_coverage(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    # раздел «Покрытие: API ↔ SRS» против карточек методов (постановка 2026-11-19, П4–П5):
    # в самопроверке — ⚠ (вердикт не меняется), отказ — у гейта переноса в полном режиме;
    # пройденная строка не печатается — отчёт команды не растёт
    rep, _ = _safe(lambda: ([f"⚠ матрица «Покрытие: API ↔ SRS»: {t} (гейт переноса — ✗)"
                             for m, t in api_coverage_lines(api_coverage(ctx.docs))
                             if m == "✗"], True))
    return rep, True


def _kc_brd_layer(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    # слой BRD (постановка 2026-11-19, П6–П8): в самопроверке — ⚠, вердикт не меняется; отказ —
    # у гейта переноса в полном режиме. Без каталога сервисов и без brd/ — молчит (платформенный
    # сервис не отличить; гейт без каталога отказывает сам). Пройденные строки не печатаются
    def lines() -> Tuple[List[str], bool]:
        cat = ctx.catalog if ctx.catalog is not None else canon_catalog_path()
        info = brd_layer(ctx.docs, cat)
        tail = " (гейт переноса — ✗)"
        out: List[str] = []
        if info["catalog"] or info["brd"]:
            out += [f"⚠ слой BRD: {t}{tail}" for m, t in brd_layer_lines(info) if m == "✗"]
        out += [f"⚠ слой BRD: {t}" + (tail if m == "✗" else "")
                for m, _c, t in brd_gates_lines(ctx.docs) if m in ("✗", "⚠")]
        if info["brd"]:
            out += [f"⚠ слой BRD: {t}" + (tail if m == "✗" else "")
                    for m, t in layer_links_lines(layer_links(ctx.docs))]
        return out, True
    rep, _ = _safe(lines)
    return rep, True


def _kc_doc_types(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    # типы документов объявлены (гейт переноса TECH-029, постановка 2026-11-19, П9): тип вне набора
    # платформы не описан в README — ⚠ (гейт — ✗); тип из набора не описан — ⚠
    def lines() -> Tuple[List[str], bool]:
        readme = ctx.docs / "README.md"
        rtext = _fs.read_text(readme, encoding="utf-8", errors="replace") if readme.is_file() else ""
        return [f"⚠ типы документов: {t}" + (" (гейт переноса — ✗)" if m == "✗" else "")
                for m, t in doc_types_lines(doc_types(_kit_md(ctx.docs), rtext),
                                            readme=readme.is_file())
                if m in ("✗", "⚠")], True
    rep, _ = _safe(lines)
    return rep, True


def _kc_call_ext_base(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    # внешний вызов ведёт к контракту (гейт переноса TECH-012, постановка 2026-11-19, П11): ⚠
    rep, _ = _safe(lambda: ([f"⚠ внешний вызов: {t} (гейт переноса — ✗)"
                             for m, t in call_ext_lines(call_ext_without_contract(ctx.docs))
                             if m == "✗"], True))
    return rep, True


def _kc_similar_group_points(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # детектор похожих точек применения групп (П-5e): i-сигналы,
    # вердикт не трогают — решение о консолидации только человеческое
    sg_rep, _ = _safe(lambda: (check_similar_group_points(docs), True))
    report.extend(sg_rep)
    return report, all_ok


def _kc_bare_entity_mentions(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # голые атрибутные обращения к сущностям реестра (2026-08-29):
    # ⚠-сигналы, вердикт не трогают
    bm_rep, _ = _safe(lambda: (check_bare_entity_mentions(docs), True))
    report.extend(bm_rep)
    return report, all_ok


def _kc_named_entity_links(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # ссылки-названия на сущности без более ранней полной ссылки с ID
    # (2026-10-02): ⚠-сигналы, вердикт не трогают
    ne_rep, _ = _safe(lambda: (check_named_entity_links(docs), True))
    report.extend(ne_rep)
    return report, all_ok


def _kc_group_contours(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # согласованность контура групп контролей (полигон 2026-08-29):
    # ⚠-сигналы, вердикт не трогают — решения о контуре человеческие
    gc_rep, _ = _safe(lambda: (check_group_contours(docs), True))
    report.extend(gc_rep)
    return report, all_ok


def _kc_file_artifacts(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # сторож не-markdown артефактов files/ (сироты и битые ссылки —
    # брак: потеря приложения молчаливая)
    fa_rep, fa_ok = _safe(check_file_artifacts, docs, ctx.sources)
    all_ok = all_ok and fa_ok
    report.extend(fa_rep)
    return report, all_ok


def _kc_attachments_trace(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    """Вложение источника без следа в комплекте (attachments-block, правило 6; постановка
    2026-12-12): только при --sources; одна строка ⚠ на комплект, перечень — в --out; строка
    «не переносится» без причины — ⚠ с карточкой. Вердикт не меняет."""
    rep, _ = _safe(lambda: (check_attachments_trace(ctx.docs, ctx.sources, ctx.idx), True))
    return rep, True


def _kc_structured_examples(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, idx = ctx.docs, ctx.idx
    report: List[str] = []
    all_ok = True
    # структурные сторожа (2026-10-10): sidecar-примеры разбираются
    # (брак переноса ✗ / дефект источника ⚠), относительные ссылки
    # ведут на существующие файлы (✗)
    se_rep, se_ok = _safe(check_structured_examples, docs, idx)
    all_ok = all_ok and se_ok
    report.extend(se_rep)
    return report, all_ok


def _kc_relative_links(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    rl_rep, rl_ok = _safe(check_relative_links, docs)
    all_ok = all_ok and rl_ok
    report.extend(rl_rep)
    return report, all_ok


def _kc_link_anchors_and_ids(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    # якоря ссылок и упоминание карточки без ID (ПР-06 разбора замечаний
    # ОНБ-В, 2026-10-16) — ⚠, вердикт не трогают
    la_rep, _ = _safe(lambda: (check_link_anchors_and_ids(docs), True))
    report.extend(la_rep)
    return report, all_ok


def _kc_nfr_catalog(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, = ctx.docs,
    report: List[str] = []
    all_ok = True
    nfr_rep, nfr_ok = _safe(check_nfr_catalog, docs)
    all_ok = all_ok and nfr_ok
    report.extend(nfr_rep)
    return report, all_ok


def _kc_source_coverage(ctx: "_KitCtx") -> Tuple[List[str], bool]:
    docs, sources = ctx.docs, ctx.sources
    report: List[str] = []
    all_ok = True
    if sources is not None:
        # миграционный гейт покрытия — информационный: непокрытое —
        # остаток конвейера (судьба фиксируется долгами), не дефект
        # проверяемых карточек; на вердикт не влияет
        try:
            cov_lines, _n_unc = sc.coverage_report(sources, docs, inventory=ctx.inventory,
                                                   kit=ctx.kit)
        except Exception as e:
            cov_lines = [f"КРАШ проверки: {e!r} — покрытие не оценено"]
        report.append("i покрытие выгрузки (миграционный гейт, "
                      "информационно):")
        report.extend(f"   {ln}" for ln in cov_lines)
    return report, all_ok


KIT_CHECKS: List[Check] = [
    Check("repo_root", _kc_repo_root, affects_verdict=True),
    Check("matrix_registry_and_debts", _kc_matrix_registry_and_debts, affects_verdict=True),
    Check("matrix_sync", _kc_matrix_sync, affects_verdict=False),
    Check("open_questions", _kc_open_questions, affects_verdict=True),
    Check("id_slots", _kc_id_slots, affects_verdict=True),
    Check("frontmatter_schema", _kc_frontmatter_schema, affects_verdict=False),
    Check("title_uniqueness", _kc_title_uniqueness, affects_verdict=False),
    Check("source_silent", _kc_source_silent, affects_verdict=False),
    Check("outside_refs", _kc_outside_refs, affects_verdict=True),
    Check("page_ids_in_kit", _kc_page_ids_in_kit, affects_verdict=True),
    Check("required_sections", _kc_required_sections, affects_verdict=False),
    Check("process_call", _kc_process_call, affects_verdict=False),
    Check("readme_legend", _kc_readme_legend, affects_verdict=False),
    Check("feedback_order", _kc_feedback_order, affects_verdict=True),
    Check("coordination_log", _kc_coordination_log, affects_verdict=False),
    Check("config_params", _kc_config_params, affects_verdict=True),
    Check("sources_protocol", _kc_sources_protocol, affects_verdict=True),
    Check("service_catalog_and_h1", _kc_service_catalog_and_h1, affects_verdict=False),
    Check("no_api_in_bundle", _kc_no_api_in_bundle, affects_verdict=False),
    Check("api_matrix_refs", _kc_api_matrix_refs, affects_verdict=True),
    Check("matrix_api_coverage", _kc_matrix_api_coverage, affects_verdict=False),
    Check("brd_layer", _kc_brd_layer, affects_verdict=False),
    Check("doc_types", _kc_doc_types, affects_verdict=False),
    Check("call_ext_base", _kc_call_ext_base, affects_verdict=False),
    Check("similar_group_points", _kc_similar_group_points, affects_verdict=False),
    Check("bare_entity_mentions", _kc_bare_entity_mentions, affects_verdict=False),
    Check("named_entity_links", _kc_named_entity_links, affects_verdict=False),
    Check("group_contours", _kc_group_contours, affects_verdict=False),
    Check("file_artifacts", _kc_file_artifacts, affects_verdict=True),
    Check("attachments_trace", _kc_attachments_trace, affects_verdict=False),
    Check("structured_examples", _kc_structured_examples, affects_verdict=True),
    Check("relative_links", _kc_relative_links, affects_verdict=True),
    Check("link_anchors_and_ids", _kc_link_anchors_and_ids, affects_verdict=False),
    Check("nfr_catalog", _kc_nfr_catalog, affects_verdict=True),
    Check("source_coverage", _kc_source_coverage, affects_verdict=False),
    Check("spellings", _kc_spellings, affects_verdict=False),
    Check("branch_form", _kc_branch_form, affects_verdict=False),
    Check("review_guards", _kc_review_guards, affects_verdict=False),
    Check("call_algorithms", _kc_call_algorithms, affects_verdict=False),
    Check("call_contract_props", _kc_call_contract_props, affects_verdict=True),
    Check("call_one_caller", _kc_call_one_caller, affects_verdict=True),
    Check("intc_algorithms", _kc_intc_algorithms, affects_verdict=False),
    Check("method_function_contour", _kc_method_function_contour, affects_verdict=False),
    Check("function_placement", _kc_function_placement, affects_verdict=True),
    Check("charset_names", _kc_charset_names, affects_verdict=False),
    Check("table_labels", _kc_table_labels, affects_verdict=False),
    Check("mention_waived", _kc_mention_waived, affects_verdict=False),
    Check("message_attribution_unchecked", _kc_message_attribution_unchecked,
          affects_verdict=False),
    Check("unsourced_cards", _kc_unsourced_cards, affects_verdict=False),
    Check("oq_classes", _kc_oq_classes, affects_verdict=True),
    Check("task_tags", _kc_task_tags, affects_verdict=False),
    Check("outside_eco_by_passport", _kc_outside_eco_by_passport, affects_verdict=False),
]


# --- сторож разметки подсервисов (П-4 песочницы, 2026-08-26) ---
#
# Крупный сервис из подсервисов (conventions §3.1): таблица «Разметка
# подсервисов» в профиле источников (sources/README.md) декларирует
# «тег/ветвь выгрузки → подсервис <слаг> | core <слаг> | общая часть |
# вне Экосистемы»; путь карточки — srs/[<слаг>/]<тип>/. Сторож держит
# соответствие «источник → путь» механически (иначе разметка — устная
# договорённость). Гейт МОЛЧИТ без таблицы (обычные сервисы не
# затронуты); матчер — тег-префикс титула источника или имя
# верхнеуровневой ветви выгрузки, первая подошедшая строка выигрывает.


# --- сторож слота части сервиса в ID (2026-09-28) ---
#
# Сервис из подсервисов (conventions §3.1, схема ID «Слот части сервиса»):
# идентификатор нумерованного артефакта несёт слот части сразу после
# префикса — `FUN-DS-SYS-01`, `ENT-SHR-001`, `NTF-DS-000`. Коды частей
# объявляются один раз таблицей в README корня комплекта (колонки «Код»
# и «Каталог»); общая часть — каталог `srs/shared/`, код `SHR`. Сторож
# держит три инварианта механически: слот только у сервиса с таблицей;
# слот карточки в `srs/<каталог>/…` равен коду этого каталога по
# таблице; документ вне каталогов подсервисов (уровень сервиса, корень
# `srs/`) слота не несёт. Без таблицы и без каталогов подсервисов сторож
# молчит — обычные сервисы не затронуты. Прецедент: docs-sign (слот в
# каждом ID, таблица кодов в README) против §3.1 «подсервис в ID не
# кодируется» — решение владельца 2026-09-28 в пользу объявляемого слота.


# --- домен сервисов (решение владельца 2026-10-11) ---
#
# Доменный docs-репозиторий: в корне README с ТАБЛИЦЕЙ СЕРВИСОВ (колонки
# «Код», «Каталог» (или «service-id»), необязательно «Слот» — код либо
# «нет»), domain-vision.md и glossary.md домена; комплекты сервисов — в
# `<service-id>/`, общий сервис — `shared/`. Идентификатор артефакта
# комплекта домена несёт слот сервиса сразу после префикса
# (`FUN-REG-IDN-CL-01`, `ENT-SHR-001`), слот части — следом, как прежде.
# Без таблицы сервисов в README родителя комплекта прибор ведёт себя как
# раньше: одиночные сервисы и сервисы с частями не затронуты.


_GLOSSARY_MODE_RE = re.compile(r"Глоссарий\s*[:—-]\s*(доменный(?:\s*\+\s*указатели)?)",
                               re.I)


def domain_glossary_mode(readme: Path) -> Optional[str]:
    """Режим глоссария, объявленный в README домена (решение владельца
    2026-10-12): «доменный» — один файл домена, в комплектах глоссария нет;
    «доменный + указатели» — в каждом комплекте указатель. None — не
    объявлен (одиночный сервис либо режим не выбран)."""
    try:
        text = _fs.read_text(readme, encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = _GLOSSARY_MODE_RE.search(text)
    if not m:
        return None
    return "pointers" if "указател" in m.group(1).lower() else "domain"


# --- сторож условных обозначений README комплекта (2026-10-10) ---
# README комплекта — самоописание: внешние читатели (агенты платформы
# AI Factory по её паспорту ЭКО «Как читать» п. 2) берут из раздела
# «Условные обозначения» контуры, коды частей (таблица «Подсервисы»),
# префиксы ID и идентификатор статусной модели; где README молчит,
# действует их паспорт, а не канон миграции. Сторож держит самоописание
# полным: каждый префикс ID, встречающийся в комплекте, описан; статусная
# модель названа; поля frontmatter объяснены; таблица частей носит имя,
# по которому её ищут. Только ⚠ — действующие комплекты не ломаются;
# без README сторож называет это одним предупреждением.


# --- структурные сторожа (2026-10-10, решение владельца P-20) ---
# Два свойства комплекта, которых прибор не проверял, а валидатор
# платформы AI Factory блокирует на входе (E_STRUCTURED_FILE_INVALID,
# E_LOCAL_LINK_MISSING): sidecar-примеры JSON/YAML/XML разбираются;
# относительные ссылки в документах ведут на существующие файлы. Замер
# 2026-10-07 на КК: три невалидных JSON-примера (BOM; синтаксис), две
# битые ссылки — гейт миграции их не видел. Сторож обнаруживает, не
# лечит, и разводит причину по источнику: пример испорчен переносом
# (BOM, обрезка, склейка — в источнике тот же текст разбирается или
# пример в источнике не найден) — брак миграции ✗, чинится; пример
# невалиден уже в источнике — дефект аналитики ⚠: файл сохраняется как
# `.txt` с пометкой в карточке и записью в вопросы, не правится.


# --- сторож среза канона (П-5b, 2026-08-27) ---
# Профиль src-репозитория несёт строку «срез канона: <hash>» — источник
# истины о том, на каком каноне должен работать стенд. selfcheck знает
# свой фактический HEAD (он лежит в каноне) и сверяет сам: промпты
# заходов хэш не носят (дважды за пилот он устаревал между генерацией
# и запуском); обновление строки — осознанное действие владельца при
# приёмке правки канона, а забытое обновление — громкий ✗, не
# молчаливая работа на старом срезе. Без строки сторож молчит (мягкое
# включение, как у сторожа разметки). Dev-копия selfcheck вне канона
# (analyzer) или недоступный git — ⚠, не ✗.


def canon_head() -> Optional[str]:
    """Фактический HEAD репозитория, из которого запущен selfcheck;
    None — dev-копия вне канона или git недоступен."""
    tool_dir = Path(__file__).resolve().parent
    if tool_dir.name != "tools" or tool_dir.parent.name != "_meta":
        return None
    root = tool_dir.parent.parent
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=15)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except Exception:
        pass
    return None


# --- сторож каталога сервисов (2026-09-29) ---
# Каталог `_meta/services.json` — единственный дом адресации чужих
# сервисов (документ cross-service-addressing): по `code` ищут запись,
# по `repo` строят абсолютные ссылки на чужие комплекты. За один день
# 29.09 каталог правили три команды: поле repo в формате
# `…/-/tree/master/…?ref_type=heads` вместо `/-/tree/HEAD/…`,
# переименование кода (ломает `service:` во frontmatter комплекта и
# чужие ссылки), давний дубль кода EPR у двух записей. Прибор каталог не
# читал вовсе. Сторож: целостность каталога — ⚠-строки уровня отчёта
# (вердикт команды не трогают: каталог чинит владелец канона, а не
# команда, но сигнал виден в каждом отчёте); код документируемого
# сервиса (`service:` во frontmatter) не найден в каталоге — тоже ⚠
# (решение о переводе в ✗ — после приведения frontmatter пилота КК к
# коду каталога). Без каталога (dev-копия selfcheck вне канона и без
# --catalog) сторож молчит.


def catalog_codes() -> Optional[set]:
    """Коды сервисов каталога канона для сторожа владельцев долгов
    (link_debts); None — каталог недоступен (dev-копия вне канона)."""
    cat = canon_catalog_path()
    if cat is None:
        return None
    try:
        data = json.loads(_fs.read_text(cat, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return {s.get("code") for s in data if isinstance(s, dict) and s.get("code")}


def catalog_entries() -> Optional[list]:
    """Записи каталога канона (code, key, name) — признаки чужой цели долга
    (link_debts, волна 9 ОНБ-В); None — каталог недоступен."""
    cat = canon_catalog_path()
    if cat is None:
        return None
    try:
        data = json.loads(_fs.read_text(cat, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return [s for s in data if isinstance(s, dict)]


def canon_catalog_path() -> Optional[Path]:
    """`_meta/services.json` канона, из которого запущен selfcheck;
    None — dev-копия вне канона."""
    tool_dir = Path(__file__).resolve().parent
    if tool_dir.name != "tools" or tool_dir.parent.name != "_meta":
        return None
    cat = tool_dir.parent / "services.json"
    return cat if cat.is_file() else None


# --- сторожа протокольной дисциплины (П-5c, 2026-08-28) ---
# Замер «слабый исполнитель × компактный промпт» (ISS-02): модель
# написала генерирующий скрипт и сделала третий retry — оба прямых
# запрета протокола (§3, §6) потерялись из её внимания за два часа
# работы. Правило и образец есть — не было сторожа; закон обходов:
# ненаблюдаемое правило со временем нарушается любым исполнителем,
# вопрос лишь ёмкости. Мягкое включение: только на протокольном
# стенде (в профиле есть строка «срез канона»). confluence/ исключён
# из скана — это данные источника, не рабочие файлы исполнителя.


# План обязан иметь промпт-файл prompts/<ЭТАП>.md на КАЖДЫЙ этап
# (план-промпт v2.2 п.10); неполный пакет промптов обнаруживался
# только внимательностью приёмщика (кейс: «дособери с ISS-02 и далее»
# прочитано планировщиком как «без COM-03+»). Сторож делает неполноту
# видимой на каждом прогоне. Мягкое включение: активен только при
# строке «план миграции: <файл>» в профиле источников; этапы, чьи
# отчёты уже лежат в sandbox/ (selfcheck-<ЭТАП>*.txt), считаются
# выполненными — промпт для них не требуется. Информационный гейт:
# вердикт не трогает (неполнота пакета — не дефект комплекта docs).


# --- сторожа П-5d (2026-08-28) ---
# 1) Имя журнала: §4 фиксирует sandbox/journal.txt — самодельные имена
#    расщепляют историю стенда (два живых случая: selfcheck-journal.md
#    у слабого исполнителя d05b, дрейф имён первой редакции COM-01).
#    Замечание владельца лечит один прогон — сторож лечит класс.
# 2) Дубли реестровых ID: два CTL-000 прошли мимо всех гейтов (d01
#    ISS-02). Сторож — по секции «Реестр ID» матрицы: строки покрытия
#    легально повторяют ID и не проверяются.

def check_journal_name(journal: Path,
                       sources: Path) -> Optional[str]:
    """Строка-✗, если журнал прогона не sandbox/journal.txt стенда."""
    expected = _stand_root(sources) / "sandbox" / "journal.txt"
    if journal.resolve() == expected:
        return None
    return (f"✗ протокол §4: журнал прогона «{journal}» — единый журнал "
            "стенда ФИКСИРОВАН: sandbox/journal.txt; самодельные имена "
            "расщепляют историю (запись выполнена, но прогон "
            "аннулирован — повтори с правильным журналом)")


# --- детектор похожих точек применения групп (П-5e, 2026-08-28) ---
# Механический перенос «страница × группа → GRP» размножает одну точку
# применения, описанную разными страницами с разных сторон (живой кейс:
# три группы «Подписать и отправить» GRP-7/9/16 в cc-card-issue нашёл
# вопрос владельца, не прибор). Детектор — НЕ решатель: пары групп
# одного реестра с общим цитируемым литералом (кнопка «…», статус
# `…`) поднимаются i-строкой; решение «слить/различить как фазы» —
# только человеческое (шаг консолидации этапа). Скоуп — ОДИН реестровый
# README: совпадение кнопок между подсервисами — разные ЭФ, не дубль.


# --- сторож ссылок-названий на сущности (решение владельца 2026-10-02) ---
# Конвенции §5: первое упоминание сущности в документе — полная ссылка
# `[ENT-NNN <название>](…)`; повторное в прозе — короткой ссылкой
# `[ENT-NNN](…)` ЛИБО ссылкой с названием без ID
# `[Заявке на выпуск карты](…/ent-016-….md)` (читаемость прозы; текст
# ссылки свободный — слова в падеже предложения, совпадение с названием
# не требуется и не проверяется: морфологии в приборе нет). Обращения к
# атрибутам, формулы и таблицы связей — по-прежнему короткой ссылкой.
# Инвариант, который держит сторож: у ссылки-названия в ТОМ ЖЕ документе
# есть полная ссылка с ID на ту же цель, и она стоит раньше — иначе
# идентификатор сущности в видимом тексте документа не встречается ни
# разу. ID сущности берётся из имени файла цели (`ent-016-…`,
# `ent-shr-012-…`), поэтому правило действует только для ENT: у EXT цель
# общая (`dictionaries.md`), ID в адресе нет — там повторное упоминание
# только с ID. Документ со старой формой (одни короткие ссылки) сторож
# не трогает. Дословное наименование источника С ТЕГОМ сервиса
# (`[[КК_ВК] Заявка на выпуск карты](…)`) считается полноценным
# упоминанием наравне с полной ссылкой: тег с названием однозначно
# определяет сущность, а дословность reverse-переноса запрещает
# вставлять в текст источника ID (живой прогон 2026-10-02: на стенде
# КК ~540 таких ссылок в 65 принятых документах — первая редакция
# сторожа флаговала их все). ⚠-сигнал, вердикт не меняет —
# оформление ссылок, как у сторожа голых обращений.


# --- дельта против базлайна (протокол сдачи, 2026-08-19) ---
#
# «Монотонно падать» — неверный инвариант: честный рост находок бывает
# (снятие маскировки/починка frontmatter раскрывает скрытое — пилот-3:
# возврат тегов добавил ⚠). Верный инвариант сдачи: каждый ✗ на момент
# сдачи погашен или объяснён блокером, НОВЫЕ ✗ квалифицированы
# (раскрытие в зоне правок либо ПОРЧА вне зоны = брак дозахода —
# авария достройки 5.5: правки функций ломали prc-файлы молча).
# Протокол: старт дозахода — «--out sandbox/baseline.txt», сдача —
# «--baseline sandbox/baseline.txt», дельта-блок в сдаче дословно.

_MARKS = ("✓", "✗", "⚠")


def _verdict_map(lines) -> Dict[str, str]:
    """вердикт по единице отчёта: файл (в группах «a.md, b.md ← src» —
    каждый) или комплект-уровневый гейт (текст до двоеточия)."""
    out: Dict[str, str] = {}
    for ln in lines:
        s = ln.strip()
        if not s or s[0] not in _MARKS:
            continue
        mark, rest = s[0], s[1:].strip()
        rest = rest.split(" ← ")[0].split(":")[0].strip()
        for name in rest.split(", "):
            if name:
                out[name] = mark
    return out


def delta_report(baseline_path: Path, cur_lines: List[str]) -> List[str]:
    try:
        raw = _fs.read_text(baseline_path, encoding="utf-8", errors="replace")
    except OSError as e:
        return [f"i дельта: базлайн не прочитан ({e!r}) — сравнение "
                "пропущено"]
    base = _verdict_map(ln.lstrip("# ").rstrip()
                        for ln in raw.splitlines())
    cur = _verdict_map(cur_lines)
    n_base = sum(1 for v in base.values() if v == "✗")
    n_cur = sum(1 for v in cur.values() if v == "✗")
    closed = sorted(k for k, v in cur.items()
                    if v != "✗" and base.get(k) == "✗")
    opened = sorted(k for k, v in cur.items()
                    if v == "✗" and base.get(k) != "✗")
    out = [f"дельта против базлайна {baseline_path.name}: "
           f"✗ было {n_base} → стало {n_cur}",
           # замечание координатора КК 2026-10-05: «дельта на единицу
           # больше ИТОГО» читалась дефектом прибора
           "   (в счёт дельты входят и ✗ сторожей уровня комплекта — "
           "долги ссылок, срез канона, реестр матрицы и подобные, — "
           "поэтому число может быть больше ✗ в ИТОГО, где считаются "
           "только файлы)"]
    if closed:
        out.append(f"   закрыто ✗→✓ ×{len(closed)}: "
                   + ", ".join(closed[:10]))
    if opened:
        out.append(f"   НОВЫЕ ✗ ×{len(opened)}: " + ", ".join(opened[:10])
                   + " — каждый квалифицировать в сдаче: раскрытие в "
                   "зоне правок (в работу или блокер) либо ПОРЧА вне "
                   "зоны правок (брак дозахода)")
    if not closed and not opened:
        out.append("   изменений вердиктов нет")
    # FB-02 lk-mp (2026-10-09): «✗ было 0 → стало 0» читалось как «ничего
    # не сделано» — дельта сравнивает ВЕРДИКТЫ, не содержание; строка
    # состава показывает, что единицы отчёта прибавились/убыли; изменение
    # внутри уже существовавших файлов — по строке «изменены:» журнала
    # гейта (sandbox/journal.txt) и git-скоупу сдачи
    added = sorted(k for k in cur if k not in base)
    gone = sorted(k for k in base if k not in cur)
    comp = (f"   состав: единиц в отчёте было {len(base)} → стало {len(cur)}"
            + (f"; новых ×{len(added)}: " + ", ".join(added[:6])
               + (" …" if len(added) > 6 else "") if added else "")
            + (f"; исчезло ×{len(gone)}: " + ", ".join(gone[:6])
               + (" …" if len(gone) > 6 else "") if gone else ""))
    out.append(comp + " (дельта сравнивает вердикты; изменения внутри "
               "прежних файлов — строка «изменены:» журнала гейта)")
    return out


def main() -> int:
    # Windows-консоль cp1251 падает на ✓/✗ — печатаем с заменой, файл
    # отчёта (--out) всегда полный UTF-8 (три самодельных лаунчера
    # агентов решали ровно эту проблему — теперь она решена утилитой).
    # До argparse: текст --help тоже содержит «✗» и падал до перестройки.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(
        description="Единый диспетчер самопроверки комплекта: сам находит "
                    "карточки, сопоставляет источники по confluence_page_id "
                    "и гоняет связку проверок нормализатора; код 2 при "
                    "браке. Read-only.")
    ap.add_argument("--docs", type=Path, required=True,
                    help="корень docs/ комплекта")
    ap.add_argument("--sources", type=Path, default=None,
                    help="каталог выгрузки Confluence (reverse); без него "
                         "выполняются только внутренние сторожа карточек")
    ap.add_argument("--out", type=Path, default=None,
                    help="записать полный отчёт в файл (UTF-8) — вместо "
                         "самодельных лаунчеров и shell-редиректов "
                         "(PowerShell `>` пишет UTF-16)")
    ap.add_argument("--baseline", type=Path, default=None,
                    help="сравнить вердикты с ранее сохранённым отчётом "
                         "(--out в начале дозахода): дельта закрытых и "
                         "НОВЫХ ✗ — блок обязателен в сдаче")
    ap.add_argument("--strict", action="store_true",
                    help="полный профиль (держатели канона): маркеры "
                         "сокращения — брак; без флага — командный "
                         "профиль, маркеры — предупреждение (Р-8)")
    ap.add_argument("--allow-sibling-docs", action="store_true",
                    help="разрешить относительные ссылки в sibling-пакеты "
                         "монорепо с srs/ или brd/ (топология ЦР)")
    ap.add_argument("--catalog", type=Path, default=None,
                    help="каталог сервисов services.json для сторожа "
                         "каталога; по умолчанию — _meta/services.json "
                         "канона, из которого запущен selfcheck")
    ap.add_argument("--journal", type=Path, default=None,
                    help="дописать строку «таймстемп | ИТОГО…» в файл "
                         "журнала (хронометраж этапов дозахода: время "
                         "штампует прибор, не исполнитель — у LLM нет "
                         "часов, самодельные таймстемпы фабрикуются)")
    ap.add_argument("--raw", type=Path, default=None,
                    help="архив выгрузки sources/raw: сверка по архиву raw (FB-32) — удалённое "
                         "введённой задачи (тег src/<ID>) не должен оставаться в применённой копии "
                         "той же страницы; по умолчанию выключен")
    ap.add_argument("--introduced", type=Path, default=None,
                    help="файл с ID введённых задач (по одному в строке) вместо тегов src/* — для "
                         "прогона без git")
    ap.add_argument("--include-nested-cells", action="store_true",
                    help="сверка по архиву raw: проверять и ячейки вложенных таблиц HTML-островов (по "
                         "умолчанию пропускаются)")
    ap.add_argument("--bundle", type=Path, default=None,
                    help="каталог бандла экспортёра (confluence-tree-exporter): модуль сверки по архиву raw берётся "
                         "оттуда, рядом с critic.py; путь не угадывается")
    ap.add_argument("--inventory", type=Path, default=None,
                    help="опись выгрузки inventory.md явно; по умолчанию — в --docs, затем рядом с ним "
                         "(гейт переноса передаёт опись источника: прибор гоняется на копии docs/)")
    args = ap.parse_args()
    report, ok = run(args.docs, args.sources, strict=args.strict,
                     catalog=args.catalog, raw=args.raw, introduced=args.introduced,
                     include_nested=args.include_nested_cells, bundle=args.bundle,
                     allow_sibling_docs=args.allow_sibling_docs, inventory=args.inventory)
    if args.journal is not None and args.sources is not None:
        jwarn = check_journal_name(args.journal, args.sources)
        if jwarn:
            report.append(jwarn)
            ok = False
    if args.baseline is not None:
        report.extend(delta_report(args.baseline, report))
    if args.journal is not None:
        import json
        from datetime import datetime
        itogo = next((ln for ln in report if ln.startswith("ИТОГО")),
                     "ИТОГО: ?")
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            # изменённые с ПРОШЛОГО прогона файлы (mtime-скан docs):
            # интервал журнала и его содержимое — в одной строке,
            # повторные правки одного файла видны по-прогонно (вопрос
            # аналитика о соотнесении тихих интервалов с шагами)
            state_p = args.journal.with_suffix(
                args.journal.suffix + ".state")
            cur_mt = {str(p.relative_to(args.docs)):
                      round(p.stat().st_mtime, 2)
                      for p in sorted(args.docs.rglob("*.md"))}
            try:
                prev_mt = json.loads(_fs.read_text(state_p, encoding="utf-8"))
            except (OSError, ValueError):
                prev_mt = None
            if prev_mt is None:
                changed_note = "первый прогон (точка отсчёта)"
            else:
                changed = sorted(f for f, mt in cur_mt.items()
                                 if prev_mt.get(f) != mt)
                changed_note = ("изменены: " + ", ".join(changed[:12])
                                + (f" (+{len(changed) - 12})"
                                   if len(changed) > 12 else "")
                                if changed else "изменений файлов нет")
            args.journal.parent.mkdir(parents=True, exist_ok=True)
            with open(args.journal, "a", encoding="utf-8") as jf:
                jf.write(f"{stamp} | {itogo} | {changed_note}\n")
            state_p.write_text(json.dumps(cur_mt, ensure_ascii=False),
                               encoding="utf-8")
        except OSError as e:
            report.append(f"i журнал не записан: {e!r}")
    lines = [f"# {ln}" for ln in report]
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for ln in lines:
        if not ln.startswith("# " + OUT_ONLY):  # перечни — только в --out
            print(ln)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
