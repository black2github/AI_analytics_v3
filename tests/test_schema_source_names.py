# -*- coding: utf-8 -*-
"""Постановка прибору 2026-12-11 (стенд g5): источник --source — схема JSON владельца. Вместо сверки
кавычечных литералов — сверка имён свойств схемы (ключи «properties» на любой глубине, включая
«$defs»); ключевые слова, имена определений, тексты и значения примеров не требуются. Источник JSON
без признака схемы, OpenAPI и схема без свойств — как до правки. Схема синтетическая, имена выдуманы.

И структурный файл в каталоге обёртки IDE (.opencode/, .cursor/, .claude/) сторож структурных файлов
не учитывает."""
import json
import shutil
from pathlib import Path

from app.scripts.CI.kitcheck.checks.artifacts import check_structured_examples
from app.scripts.CI.kitcheck.checks.card_run import run_check
from app.scripts.CI.kitcheck.checks.card_source import schema_property_names

_LONG = "Пояснение к полю для длины схемы, с ключевыми словами object и integer. " * 6
SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Синтетическая проверка",
    "description": "Корневое пояснение схемы",
    "type": "object",
    "required": ["alpha_code", "omega_part"],
    "additionalProperties": False,
    "properties": {
        "alpha_code": {"type": "string", "description": _LONG, "pattern": "^[0-9]{5}$",
                       "examples": ["12345"]},
        "beta_flag": {"type": "boolean", "description": _LONG},
        "omega_part": {"$ref": "#/$defs/gamma_block"},
        "kappa_kind": {"type": "string", "enum": ["FIRST_KIND", "SECOND_KIND"], "description": _LONG},
    },
    "patternProperties": {"^x-[a-z]+$": {"type": "string"}},
    "$defs": {
        # короткий объект: вхождения «delta_num» сейчас целиком в машинной записи (класс «снят»)
        "gamma_block": {"type": "object", "properties": {"delta_num": {"type": "integer"}}},
        "zeta_block": {"type": "object", "description": _LONG,
                       "properties": {"epsilon_text": {"type": "string", "format": "date",
                                                       "description": _LONG}}},
    },
}
NAMES = ["alpha_code", "beta_flag", "omega_part", "kappa_kind", "delta_num", "epsilon_text"]

CARD = ("---\nid: EXTINT-SYN-001\ntitle: 'Синтетическая проверка'\ntype: external-integration\n"
        "kind: operation\nchannel: rest\n---\n\n# EXTINT-SYN-001. Синтетическая проверка\n\n"
        "## Параметры\n\n| Параметр | Описание |\n|---|---|\n{rows}\n")


def _card(tmp_path: Path, names, name="extint-syn-001.md") -> Path:
    p = tmp_path / name
    p.write_text(CARD.replace("{rows}", "\n".join(f"| `{n}` | поле обмена |" for n in names)),
                 encoding="utf-8")
    return p


def _schema(tmp_path: Path, obj=None, name="syn.schema.json") -> Path:
    p = tmp_path / "files" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(SCHEMA if obj is None else obj, ensure_ascii=False, indent=2),
                 encoding="utf-8")
    return p


def _lit_lines(rep):
    return [ln for ln in rep if "кавычечные литералы источника" in ln]


def test_schema_is_long_and_names_collected():
    assert len(json.dumps(SCHEMA, ensure_ascii=False, indent=2)) > 2000
    assert schema_property_names(SCHEMA) == NAMES


def test_property_named_like_keyword_is_a_name():
    obj = {"$schema": "x", "properties": {"properties": {"type": "object",
                                                          "properties": {"enum": {"type": "string"}}},
                                          "$defs": {"type": "string"}}}
    assert schema_property_names(obj) == ["properties", "enum", "$defs"]


def test_full_card_passes_without_keyword_literals(tmp_path):
    rep, ok = run_check([_card(tmp_path, NAMES)], _schema(tmp_path))
    assert ok, rep
    assert f"имена свойств схемы: все {len(NAMES)} на месте ✓" in rep, rep
    assert not _lit_lines(rep), rep
    assert not any("'description'" in ln or "'gamma_block'" in ln for ln in rep), rep
    assert any(ln.startswith("i схема JSON владельца:") for ln in rep), rep


def test_removed_short_defs_property_is_reject(tmp_path):
    rep, ok = run_check([_card(tmp_path, [n for n in NAMES if n != "delta_num"])], _schema(tmp_path))
    assert not ok, rep
    assert any(ln.startswith("имена свойств схемы: в карточке отсутствуют 1 из 6 ✗")
               and "'delta_num'" in ln for ln in rep), rep


def test_name_inside_longer_word_is_not_found(tmp_path):
    names = [n for n in NAMES if n != "delta_num"] + ["delta_num_ext"]
    rep, ok = run_check([_card(tmp_path, names)], _schema(tmp_path))
    assert not ok and any("'delta_num'" in ln and "✗" in ln for ln in rep), rep


_ACC = {"$schema": "x", "type": "object", "properties": {"account": {"type": "string"}}}


def test_name_not_found_inside_hyphen_or_underscore_word(tmp_path):
    # уточнение «Change режим» 11.12: дефис — знак имени, «account» не засчитывается в «account-id»
    # и в «account_closed»
    rep, ok = run_check([_card(tmp_path, ["account-id", "account_closed"])],
                        _schema(tmp_path, _ACC, name="acc.schema.json"))
    assert not ok and any("'account'" in ln and "✗" in ln for ln in rep), rep


def test_hyphenated_name_found_whole_and_part_not_counted(tmp_path):
    # имя с дефисом находится целиком; «request» внутри «x-request-id» не засчитывается
    obj = {"$schema": "x", "type": "object",
           "properties": {"x-request-id": {"type": "string"}, "request": {"type": "object"}}}
    src = _schema(tmp_path, obj, name="h.schema.json")
    rep, ok = run_check([_card(tmp_path, ["x-request-id"])], src)
    assert any("отсутствуют 1 из 2 ✗" in ln and "'request'" in ln and "'x-request-id'" not in ln
               for ln in rep), rep
    rep, ok = run_check([_card(tmp_path, ["x-request-id", "request"])], src)
    assert "имена свойств схемы: все 2 на месте ✓" in rep, rep


def test_name_inside_path_is_found(tmp_path):
    # точка и «/» — разделители: параметр пишется путём
    obj = {"$schema": "x", "type": "object",
           "properties": {"req1": {"type": "object", "properties": {"goz_account": {"type": "string"}}}}}
    rep, ok = run_check([_card(tmp_path, ["req1/goz_account"])], _schema(tmp_path, obj, name="p.schema.json"))
    assert "имена свойств схемы: все 2 на месте ✓" in rep, rep


def test_pattern_properties_key_not_required(tmp_path):
    rep, ok = run_check([_card(tmp_path, NAMES)], _schema(tmp_path))
    assert ok and not any("x-[a-z]" in ln for ln in rep), rep


def test_call_card_does_not_relieve_names(tmp_path):
    call = tmp_path / "call-ext-001.md"
    call.write_text("---\nid: CALL-EXT-001\ntitle: 'Вызов'\ntype: contract-call\n---\n\n"
                    "# CALL-EXT-001\n\n`delta_num` — передаётся.\n", encoding="utf-8")
    rep, ok = run_check([_card(tmp_path, [n for n in NAMES if n != "delta_num"])], _schema(tmp_path),
                        call_cards=[call])
    assert not ok and any("'delta_num'" in ln and "✗" in ln for ln in rep), rep


# ---------------------------------------------------------------- как до правки

def _same_as_text_source(tmp_path: Path, src: Path, names):
    """Тот же файл с расширением .txt проходит прежний путь сверки литералов: отчёты равны."""
    card = _card(tmp_path, names)
    txt = src.with_suffix(".txt")
    shutil.copyfile(src, txt)
    rep_json, ok_json = run_check([card], src)
    rep_txt, ok_txt = run_check([card], txt)
    return rep_json, ok_json, rep_txt, ok_txt


def test_json_message_example_unchanged(tmp_path):
    msg = tmp_path / "files" / "msg.json"
    msg.parent.mkdir(parents=True)
    msg.write_text(json.dumps({"alpha_code": "12345", "status": "ACCEPTED_NOW"}), encoding="utf-8")
    rep_json, ok_json, rep_txt, ok_txt = _same_as_text_source(tmp_path, msg, ["alpha_code"])
    assert (rep_json, ok_json) == (rep_txt, ok_txt)
    assert not any("схема JSON владельца" in ln for ln in rep_json)


def test_openapi_json_unchanged(tmp_path):
    src = _schema(tmp_path, {"openapi": "3.0.0", "paths": {"/x": {"get": {"parameters": [
        {"name": "query_param_one", "in": "query"}]}}},
        "components": {"schemas": {"A": {"type": "object", "properties": {"alpha_code": {}}}}}},
        name="api.json")
    rep_json, ok_json, rep_txt, ok_txt = _same_as_text_source(tmp_path, src, ["alpha_code"])
    assert (rep_json, ok_json) == (rep_txt, ok_txt)
    assert not any("схема JSON владельца" in ln for ln in rep_json)


def test_schema_without_properties_checks_literals_as_before(tmp_path):
    src = _schema(tmp_path, {"$schema": "x", "type": "string", "enum": ["CODE_ONE", "CODE_TWO"]},
                  name="codes.schema.json")
    rep_json, ok_json, rep_txt, ok_txt = _same_as_text_source(tmp_path, src, ["CODE_ONE"])
    note = "i схема JSON владельца: имён свойств в схеме нет — кавычечные литералы сверяются как прежде"
    assert note in rep_json
    assert ([ln for ln in rep_json if ln != note], ok_json) == (rep_txt, ok_txt)
    assert any("'CODE_TWO'" in ln for ln in rep_txt), rep_txt


def test_enum_schema_lost_value_reported_as_before(tmp_path):
    # схема-перечень длиннее порога машинной записи, значение enum убрано из карточки: прежний путь
    # сверки литералов — массив enum короткий и остаётся машинной записью, поэтому значение
    # называется строкой «⚠ примеры», не ✗ (как до правки; замер 11.12, сообщено «Change режим»)
    src = _schema(tmp_path, {"$schema": "x", "type": "string", "description": _LONG * 3,
                             "enum": ["CODE_ONE", "CODE_TWO"]}, name="codes2.schema.json")
    rep_json, ok_json, rep_txt, ok_txt = _same_as_text_source(tmp_path, src, ["CODE_ONE"])
    assert any(ln.startswith("⚠ примеры:") and "'CODE_TWO'" in ln for ln in rep_json), rep_json
    note = "i схема JSON владельца: имён свойств в схеме нет — кавычечные литералы сверяются как прежде"
    assert ([ln for ln in rep_json if ln != note], ok_json) == (rep_txt, ok_txt)


def test_markdown_source_unchanged(tmp_path):
    src = tmp_path / "src.md"
    src.write_text("---\ntitle: 'Синтетическая проверка'\n---\n\n<p>Ответ \"Принято банком\".</p>\n",
                   encoding="utf-8")
    rep, ok = run_check([_card(tmp_path, NAMES)], src)
    assert not ok and any("'Принято банком'" in ln for ln in _lit_lines(rep)), rep
    assert not any("схема JSON владельца" in ln for ln in rep)


# ------------------------------------------- структурный файл в каталоге обёртки IDE

def _kit(tmp_path: Path) -> Path:
    docs = tmp_path / "docs"
    (docs / "srs" / "x").mkdir(parents=True)
    (docs / "srs" / "x" / "card.md").write_text("# Карточка\n\nтекст\n", encoding="utf-8")
    return docs


def test_ide_wrapper_json_not_counted(tmp_path):
    docs = _kit(tmp_path)
    for d in (".opencode", ".cursor", ".claude"):
        (docs / d).mkdir()
        (docs / d / "opencode.json").write_text('{"a": 1}', encoding="utf-8")
    rep, ok = check_structured_examples(docs, {})
    assert ok and rep == [], rep


def test_same_json_outside_wrapper_still_warned(tmp_path):
    docs = _kit(tmp_path)
    (docs / ".opencode").mkdir()
    (docs / ".opencode" / "opencode.json").write_text('{"a": 1}', encoding="utf-8")
    (docs / "srs" / "x" / "opencode.json").write_text('{"a": 1}', encoding="utf-8")
    rep, ok = check_structured_examples(docs, {})
    assert ok
    warn = [ln for ln in rep if "без ссылающейся карточки" in ln]
    assert len(warn) == 1 and "srs/x/opencode.json" in warn[0], rep
