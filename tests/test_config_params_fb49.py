"""FB-49: параметр своей модели и адресное подтверждение чужого параметра."""

import json

import pytest

from app.scripts.CI.link_debts import check_config_params


CATALOG = [
    {"code": "consumer", "key": "CN", "name": "[КОН] Сервис потребителя"},
    {"code": "provider", "key": "PR", "name": "[ПОСТ] Сервис поставщика"},
    {"code": "other", "key": "OT", "name": "[ИН] Другой сервис"},
]


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def kit(tmp_path, label="КОН", part=""):
    docs = tmp_path / "docs"
    card = docs / "srs" / part / "contract-call" / "call-int-001.md"
    put(card, "---\nid: CALL-INT-001\nservice: consumer\n---\n"
        f"Параметр [Настраиваемые параметры] {label}.batch_limit используется.\n")
    catalog = tmp_path / "services.json"
    put(catalog, json.dumps(CATALOG, ensure_ascii=False))
    return docs, card, catalog


def own_model(path, code="batch_limit", value="10", purpose="Размер пачки"):
    put(path, "## Настраиваемые параметры\n\n"
        "| Параметр | Значение | Назначение |\n|---|---|---|\n"
        f"| `{code}` | {value} | {purpose} |\n")


def debt(docs, from_id="CALL-INT-001", label="ПОСТ", key="batch_limit", owner="provider"):
    put(docs / "traceability-matrix.md", "## Долги по ссылкам\n\n"
        "| FROM-ID | Цель | Формулировка |\n|---|---|---|\n"
        f"| {from_id} | — | нет целевого артефакта data-model "
        f"«[Настраиваемые параметры] {label}» у владельца {owner} — "
        f"параметр {key} требуется для потребителя |\n")


def result(docs, catalog):
    return check_config_params(docs, catalog)


def test_own_parameter_without_documented_row_fails(tmp_path):
    docs, _card, catalog = kit(tmp_path)
    report, ok = result(docs, catalog)
    assert not ok and "batch_limit" in report[0]


@pytest.mark.parametrize("part", ["", "part-a"])
def test_own_parameter_in_proper_model_passes(tmp_path, part):
    docs, _card, catalog = kit(tmp_path, part=part)
    model = docs / "srs" / part / "data-model" / "dictionaries.md"
    own_model(model)
    assert result(docs, catalog) == ([], True)


def test_other_part_or_wrong_section_cannot_satisfy_own_parameter(tmp_path):
    docs, _card, catalog = kit(tmp_path, part="part-a")
    own_model(docs / "srs/part-b/data-model/dictionaries.md")
    put(docs / "srs/part-a/data-model/dictionaries.md",
        "## Общие справочники модели данных\n\n"
        "| Код | Значение | Описание |\n|---|---|---|\n"
        "| batch_limit | 10 | Чужая строка |\n")
    assert result(docs, catalog)[1] is False


def test_root_document_is_checked_without_path_error(tmp_path):
    docs, card, catalog = kit(tmp_path)
    card.unlink()
    put(docs / "service-vision.md", "---\nid: VIS-001\nservice: consumer\n---\n"
        "[Настраиваемые параметры] КОН.batch_limit\n")
    own_model(docs / "srs/data-model/dictionaries.md")
    assert result(docs, catalog) == ([], True)


def test_unknown_set_is_not_waived_by_same_code_in_own_model(tmp_path):
    docs, _card, catalog = kit(tmp_path, label="ТЕНЬ")
    own_model(docs / "srs/data-model/dictionaries.md")
    assert result(docs, catalog)[1] is False


def test_own_key_under_other_named_set_is_not_waived(tmp_path):
    docs, _card, catalog = kit(tmp_path)
    put(docs / "srs/data-model/dictionaries.md",
        "## [Настраиваемые параметры] ИН\n\n"
        "| Параметр | Значение | Назначение |\n|---|---|---|\n"
        "| batch_limit | 10 | Размер пачки |\n")
    assert result(docs, catalog)[1] is False


def test_code_in_wrong_column_or_prose_does_not_count(tmp_path):
    docs, _card, catalog = kit(tmp_path)
    put(docs / "srs/data-model/dictionaries.md",
        "## Настраиваемые параметры\n\n"
        "Здесь упомянут batch_limit.\n\n"
        "| № | Код | Имя | Значение | Описание |\n|---|---|---|---|---|\n"
        "| 1 | other_limit | batch_limit | 10 | Размер пачки |\n")
    assert result(docs, catalog)[1] is False


def test_archive_heading_containing_section_words_does_not_count(tmp_path):
    docs, _card, catalog = kit(tmp_path)
    put(docs / "srs/data-model/dictionaries.md",
        "## Архив: Настраиваемые параметры\n\n"
        "| Параметр | Значение | Назначение |\n|---|---|---|\n"
        "| batch_limit | 10 | Размер пачки |\n")
    assert result(docs, catalog)[1] is False


def test_real_numbered_code_column_is_accepted(tmp_path):
    docs, _card, catalog = kit(tmp_path)
    put(docs / "srs/data-model/dictionaries.md",
        "## [Настраиваемые параметры] КОН\n\n"
        "| № | Код | Имя | Значение | Описание |\n|---|---|---|---|---|\n"
        "| 1 | batch_limit | Пачка | 10 | Размер пачки |\n")
    assert result(docs, catalog) == ([], True)


@pytest.mark.parametrize("code,value,purpose", [
    ("other_batch_limit", "10", "Размер пачки"),
    ("batch_limit", "", "Размер пачки"),
    ("batch_limit", "10", ""),
    ("batch_limit", "10", "—"),
])
def test_unrelated_code_or_incomplete_row_fails(tmp_path, code, value, purpose):
    docs, _card, catalog = kit(tmp_path)
    own_model(docs / "srs/data-model/dictionaries.md", code, value, purpose)
    assert result(docs, catalog)[1] is False


def test_provider_parameter_with_addressed_open_debt_passes(tmp_path):
    docs, _card, catalog = kit(tmp_path, label="ПОСТ")
    debt(docs)
    assert result(docs, catalog) == ([], True)


def test_data_model_type_does_not_count_as_parameter_key(tmp_path):
    docs, card, catalog = kit(tmp_path, label="ПОСТ")
    put(card, card.read_text(encoding="utf-8").replace("batch_limit", "model"))
    debt(docs, key="other_limit")
    assert result(docs, catalog)[1] is False


def test_archived_or_closed_debt_does_not_waive(tmp_path):
    docs, _card, catalog = kit(tmp_path, label="ПОСТ")
    row = ("| CALL-INT-001 | — | нет целевого артефакта data-model "
           "«[Настраиваемые параметры] ПОСТ» у владельца provider — "
           "параметр batch_limit требуется |\n")
    put(docs / "traceability-matrix.md", "## Архив\n\n" + row +
        "\n## Долги по ссылкам\n\n| FROM-ID | Цель | Формулировка |\n|---|---|---|\n")
    assert result(docs, catalog)[1] is False
    put(docs / "traceability-matrix.md", "## Долги по ссылкам\n\n"
        "| FROM-ID | Цель | Формулировка |\n|---|---|---|\n"
        + row.rstrip()[:-2] + "; закрыт: 2026-11-29, запись |\n")
    assert result(docs, catalog)[1] is False


@pytest.mark.parametrize("changes", [
    {"from_id": "CALL-INT-002"},
    {"label": "ИН"},
    {"key": "other_limit"},
    {"owner": "other"},
    {"owner": "unknown"},
])
def test_unrelated_or_unknown_owner_debt_does_not_waive(tmp_path, changes):
    docs, _card, catalog = kit(tmp_path, label="ПОСТ")
    debt(docs, **changes)
    assert result(docs, catalog)[1] is False


def test_unrecognized_parameter_owner_does_not_get_exemption(tmp_path):
    docs, _card, catalog = kit(tmp_path, label="ТЕНЬ")
    debt(docs, label="ТЕНЬ")
    assert result(docs, catalog)[1] is False


def test_provider_parameter_with_addressed_ext_dependency_passes(tmp_path):
    docs, _card, catalog = kit(tmp_path, label="ПОСТ", part="part-a")
    put(docs / "srs/part-a/data-model/dictionaries.md",
        "## Справочники и сущности платформы\n\n### Реестр\n\n"
        "| ID | Справочник | Где ведётся | Использование в сервисе |\n"
        "|---|---|---|---|\n"
        "| EXT-001 | [Настраиваемые параметры] ПОСТ | provider | "
        "CALL-INT-001 использует batch_limit |\n")
    assert result(docs, catalog) == ([], True)


def test_ext_dependency_without_consumer_or_key_fails(tmp_path):
    docs, _card, catalog = kit(tmp_path, label="ПОСТ", part="part-a")
    put(docs / "srs/part-a/data-model/dictionaries.md",
        "## Справочники и сущности платформы\n\n### Реестр\n\n"
        "| ID | Справочник | Где ведётся | Использование в сервисе |\n"
        "|---|---|---|---|\n"
        "| EXT-001 | [Настраиваемые параметры] ПОСТ | provider | "
        "CALL-INT-002 использует other_limit |\n")
    assert result(docs, catalog)[1] is False
