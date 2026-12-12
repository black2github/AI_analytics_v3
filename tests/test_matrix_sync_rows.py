# -*- coding: utf-8 -*-
"""matrix_sync.py --rows / --sections (12.12.2026): срез матрицы по идентификаторам без чтения
целиком. ID сравнивается целиком; печатаются разделы, где нашлась строка, с шапкой таблицы;
матрица не по шаблону — не помеха; файл матрицы не меняется; с --check и --write ключи не
сочетаются."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import matrix_sync as ms  # noqa: E402

_MATRIX = """# Матрица трассировки

Вводный текст: FUN-CL-01 упомянут вне таблицы.

## Реестр ID

| ID | Название | Файл |
|---|---|---|
| FUN-CL-01 | Функция один | `srs/function/client/fun-cl-01-a.md` |
| FUN-CL-010 | Функция десять | `srs/function/client/fun-cl-010-b.md` |
| FUN-CL-01.1 | Часть функции | `srs/function/client/fun-cl-01-a.md` |
| ENT-003 | Сущность | `srs/data-model/ent-003.md` |

## Покрытие: функции → артефакты

| Функция | Название | Данные |
|---|---|---|
| FUN-CL-010 | Функция десять | ENT-003 |
| [FUN-CL-01](srs/function/client/fun-cl-01-a.md) | Функция один | — |

## Покрытие: API ↔ SRS

### REST

| Метод | Артефакты |
| :--- | :--- |
| `GET /a` | FUN-CL-01, SCR-CL-01 |

```
| FUN-CL-01 | строка в блоке кода |
```

## Долги по ссылкам

| FROM-ID | Тип |
|---|---|
| EXT-FUN-CL-01 | нет цели |
"""


def _kit(tmp_path: Path, text: str = _MATRIX, crlf: bool = False) -> Path:
    docs = tmp_path / "docs"
    docs.mkdir()
    data = text.replace("\n", "\r\n") if crlf else text
    (docs / "traceability-matrix.md").write_bytes(data.encode("utf-8"))
    return docs


def test_whole_id_only(tmp_path):
    out = ms.matrix_rows(_kit(tmp_path), ["FUN-CL-01"])
    rows = [ln for ln in out if ln.startswith("| ") and "FUN-CL" in ln]
    # FUN-CL-010, FUN-CL-01.1 и EXT-FUN-CL-01 — другие ID; путь ссылки в нижнем регистре не совпадает
    assert rows == ["| FUN-CL-01 | Функция один | `srs/function/client/fun-cl-01-a.md` |",
                    "| [FUN-CL-01](srs/function/client/fun-cl-01-a.md) | Функция один | — |",
                    "| `GET /a` | FUN-CL-01, SCR-CL-01 |"]
    assert "## Долги по ссылкам" not in out          # раздел без строк не печатается
    assert not any("строка в блоке кода" in ln for ln in out)


def test_output_shape_with_header_and_subsection(tmp_path):
    out = ms.matrix_rows(_kit(tmp_path), ["FUN-CL-01"])
    assert out[:5] == ["## Реестр ID", "", "| ID | Название | Файл |", "|---|---|---|",
                       "| FUN-CL-01 | Функция один | `srs/function/client/fun-cl-01-a.md` |"]
    i = out.index("## Покрытие: API ↔ SRS")
    assert out[i:i + 7] == ["## Покрытие: API ↔ SRS", "", "### REST", "", "| Метод | Артефакты |",
                            "| :--- | :--- |", "| `GET /a` | FUN-CL-01, SCR-CL-01 |"]


def test_several_ids_and_missing(tmp_path):
    out = ms.matrix_rows(_kit(tmp_path), ["ENT-003", "FUN-CL-010", "XYZ-999"])
    assert [ln for ln in out if ln.startswith("## ")] == ["## Реестр ID", "## Покрытие: функции → артефакты"]
    reg = out[out.index("## Реестр ID"):out.index("## Покрытие: функции → артефакты")]
    assert sum(1 for ln in reg if ln.startswith("| FUN-CL-010") or ln.startswith("| ENT-003")) == 2
    # строка с двумя названными ID печатается один раз
    assert out.count("| FUN-CL-010 | Функция десять | ENT-003 |") == 1
    assert out[-1] == "нет строк: XYZ-999"


def test_suffix_id_found_by_itself(tmp_path):
    out = ms.matrix_rows(_kit(tmp_path), ["FUN-CL-01.1", "EXT-FUN-CL-01"])
    assert "| FUN-CL-01.1 | Часть функции | `srs/function/client/fun-cl-01-a.md` |" in out
    assert "| EXT-FUN-CL-01 | нет цели |" in out
    assert not any(ln.startswith("нет строк") for ln in out)


def test_non_template_matrix_works(tmp_path):
    text = ("# М\n\n## 1. Покрытие: функции\n\n| Функция | Роль | Экраны (SCR) |\n|---|---|---|\n"
            "| FUN-CL-01 | Клиент | SCR-CL-01 |\n\n## 5. Связи: вызовы\n\n| CALL | PROC |\n|---|---|\n"
            "| CALL-EXT-014 | FUN-CL-01 |\n")
    docs = _kit(tmp_path, text)
    assert ms.blocking_structure(ms.parse_matrix(text))      # не по шаблону
    out = ms.matrix_rows(docs, ["FUN-CL-01"])
    assert [ln for ln in out if ln.startswith("## ")] == ["## 1. Покрытие: функции", "## 5. Связи: вызовы"]


def test_sections_counts(tmp_path):
    assert ms.matrix_sections(_kit(tmp_path)) == [
        "Реестр ID: строк 4", "Покрытие: функции → артефакты: строк 2", "Покрытие: API ↔ SRS: строк 1",
        "Долги по ссылкам: строк 1"]


@pytest.mark.parametrize("args", [["--rows", "FUN-CL-01"], ["--sections"]])
def test_file_unchanged_and_exit_zero(tmp_path, capsys, args):
    docs = _kit(tmp_path, crlf=True)
    before = (docs / "traceability-matrix.md").read_bytes()
    assert ms.main(["--docs", str(docs), *args]) == 0
    assert (docs / "traceability-matrix.md").read_bytes() == before
    out = capsys.readouterr().out
    assert "\r" not in out and out.strip()


def test_missing_id_exit_zero(tmp_path, capsys):
    assert ms.main(["--docs", str(_kit(tmp_path)), "--rows", "XYZ-1, XYZ-2"]) == 0
    assert capsys.readouterr().out.splitlines() == ["нет строк: XYZ-1", "нет строк: XYZ-2"]


@pytest.mark.parametrize("extra", [["--write"], ["--check"], ["--sections"]])
def test_rows_not_combined(tmp_path, extra):
    with pytest.raises(SystemExit) as e:
        ms.main(["--docs", str(_kit(tmp_path)), "--rows", "FUN-CL-01", *extra])
    assert e.value.code == 2


def test_no_matrix(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    assert ms.matrix_rows(docs, ["FUN-CL-01"]) == ["i матрицы нет: traceability-matrix.md"]
    assert ms.matrix_sections(docs) == ["i матрицы нет: traceability-matrix.md"]
