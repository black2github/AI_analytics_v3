# tests/test_structural_facts.py
"""Сторож реестра структурных фактов (решение владельца 2026-10-06):
сигнатуры факта ищутся по канону и сверяются со списком потребителей."""
from pathlib import Path

from app.scripts.CI import structural_facts as sf


def _write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


REG = """# Реестр

## SF-01. Контракты API живут в репозитории кода

- Факт: контракты — в `api-specification/` репозитория кода.
- Дом: `_meta/migration/addressing.md` (§2, §5.2)

```сигнатуры
api-specification
docs/api/
```

```потребители
_meta/skills/create-docs-readme.md
_meta/templates/docs-readme.md
```

```вне-учёта
_meta/references/*
```
"""


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "canon"
    _write(repo / "_meta/structural-facts.md", REG)
    _write(repo / "_meta/migration/addressing.md",
           "Контракты живут в `api-specification/` репозитория кода.\n")
    _write(repo / "_meta/skills/create-docs-readme.md",
           "Каталог `api/` не ожидается; контракты — api-specification.\n")
    _write(repo / "_meta/templates/docs-readme.md",
           "Раньше было docs/api/, теперь нет.\n")
    _write(repo / "_meta/references/snapshot.md",
           "Снимок техбука: api-specification/ ...\n")
    _write(repo / "_meta/skills/create-function.md", "Ничего про контракты.\n")
    _write(repo / "output/svc/docs/api/README.md", "docs/api/ в комплекте\n")
    return repo


def test_parse_registry():
    facts = sf.parse_registry(REG)
    assert len(facts) == 1
    f = facts[0]
    assert f.sid == "SF-01" and f.title.startswith("Контракты API")
    assert f.homes == ["_meta/migration/addressing.md"]
    assert f.signatures == ["api-specification", "docs/api/"]
    assert f.consumers == ["_meta/skills/create-docs-readme.md",
                           "_meta/templates/docs-readme.md"]
    assert f.excluded == ["_meta/references/*"]


def test_all_listed_is_ok(tmp_path):
    repo = _repo(tmp_path)
    lines, ok = sf.check(repo)
    assert ok, lines
    assert lines == ["✓ SF-01 «Контракты API живут в репозитории кода»: сигнатуры в 3 "
                     "файлах, все в реестре (дом 1, потребителей 2)"]


def test_unlisted_file_with_signature_warned(tmp_path):
    # «тридцать первый файл»: новый скилл с сигнатурой вне реестра
    repo = _repo(tmp_path)
    _write(repo / "_meta/skills/create-process.md",
           "Контракты лежат в api-specification/ репозитория.\n")
    lines, ok = sf.check(repo)
    assert not ok
    assert any(ln.startswith("⚠ SF-01: сигнатура `api-specification` в файле "
                             "_meta/skills/create-process.md — файла нет в списке")
               for ln in lines), lines


def test_stale_consumer_warned(tmp_path):
    repo = _repo(tmp_path)
    _write(repo / "_meta/templates/docs-readme.md", "Без упоминаний.\n")
    lines, ok = sf.check(repo)
    assert not ok
    assert any("потребитель _meta/templates/docs-readme.md сигнатур больше не "
               "содержит" in ln for ln in lines), lines


def test_missing_listed_file_warned(tmp_path):
    repo = _repo(tmp_path)
    (repo / "_meta/skills/create-docs-readme.md").unlink()
    lines, ok = sf.check(repo)
    assert not ok
    assert any("назван файл _meta/skills/create-docs-readme.md, которого нет"
               in ln for ln in lines), lines


def test_excluded_and_outputs_not_scanned(tmp_path):
    # НЕсрабатывание: снимок в references (вне учёта) и комплект в output/
    # с сигнатурами не дают предупреждений
    repo = _repo(tmp_path)
    _write(repo / "_meta/references/other.md", "docs/api/ тоже тут\n")
    _write(repo / "output/x/docs/api/y.md", "api-specification\n")
    lines, ok = sf.check(repo)
    assert ok, lines


def test_no_registry(tmp_path):
    lines, ok = sf.check(tmp_path)
    assert not ok and "не найден" in lines[0]


def test_cli_strict_exit_code(tmp_path):
    repo = _repo(tmp_path)
    assert sf.main(["--repo", str(repo)]) == 0
    _write(repo / "_meta/skills/new.md", "docs/api/\n")
    assert sf.main(["--repo", str(repo)]) == 0
    assert sf.main(["--repo", str(repo), "--strict"]) == 1


# --- цепочка файлов шагов (2026-12-12) ------------------------------------------------------

CHAIN_REG = """# Реестр

## SF-10. Шаги режима C

- Факт: правила лежат в файлах шагов.
- Дом: `_meta/skills/create-artifact.md` (указатель)
- Предел строк: 12
- Оглавление: `_meta/wrap/SKILL.md`

```сигнатуры
change/step-
```

```потребители
_meta/wrap/SKILL.md
```

```цепочка
_meta/skills/change/step-1-a.md
_meta/skills/change/step-2-b.md
_meta/skills/change/step-3-c.md
```
"""


def _step(next_name=None, extra=""):
    tail = (f"Открой файл [`{next_name}`]({next_name}).\n" if next_name
            else "Это последний шаг.\n")
    return f"# Шаг\n\n## Что сделать\n\n1. Правило.\n{extra}\n## Дальше\n\n{tail}"


def _chain_repo(tmp_path: Path, reg: str = CHAIN_REG) -> Path:
    repo = tmp_path / "canon"
    _write(repo / "_meta/structural-facts.md", reg)
    _write(repo / "_meta/skills/create-artifact.md",
           "Файлы шагов: `_meta/skills/change/step-1-a.md` и далее.\n")
    _write(repo / "_meta/wrap/SKILL.md",
           "Папка `change/step-…`: `step-1-a.md`, `step-2-b.md`, `step-3-c.md`.\n")
    c = repo / "_meta/skills/change"
    _write(c / "step-1-a.md", _step("step-2-b.md"))
    _write(c / "step-2-b.md", _step("step-3-c.md"))
    _write(c / "step-3-c.md", _step())
    return repo


def _warns(lines):
    return [ln for ln in lines if ln.startswith("⚠")]


def test_parse_chain_block_and_lines():
    f = sf.parse_registry(CHAIN_REG)[0]
    assert f.chain == ["_meta/skills/change/step-1-a.md", "_meta/skills/change/step-2-b.md",
                       "_meta/skills/change/step-3-c.md"]
    assert f.chain_limit == "12" and f.chain_toc == "_meta/wrap/SKILL.md"
    assert f.signatures == ["change/step-"]


def test_record_without_chain_block_unchanged(tmp_path):
    # запись без блока «цепочка» — прежняя строка ✓, без слов о цепочке
    f = sf.parse_registry(REG)[0]
    assert f.chain is None and f.chain_limit is None and f.chain_toc is None
    lines, ok = sf.check(_repo(tmp_path))
    assert ok and "цепочка" not in lines[0]


def test_chain_ok_line(tmp_path):
    lines, ok = sf.check(_chain_repo(tmp_path))
    assert ok, lines
    assert lines == ["✓ SF-10 «Шаги режима C»: сигнатуры в 2 файлах, все в реестре (дом 1, "
                     "потребителей 1); цепочка: файлов 3, наибольшая длина — 9 из 12 строк"]


def test_chain_missing_file(tmp_path):
    repo = _chain_repo(tmp_path)
    (repo / "_meta/skills/change/step-2-b.md").unlink()
    lines, ok = sf.check(repo)
    assert not ok
    assert _warns(lines) == ["⚠ SF-10: файла цепочки _meta/skills/change/step-2-b.md нет"]


def test_chain_extra_step_file_in_folder(tmp_path):
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-4-x.md", _step())
    lines, ok = sf.check(repo)
    assert not ok
    assert _warns(lines) == ["⚠ SF-10: файл шага _meta/skills/change/step-4-x.md вне цепочки — "
                             "внести в блок ```цепочка по порядку либо убрать файл"]


def test_chain_other_files_in_folder_not_warned(tmp_path):
    # НЕсрабатывание: в папке шагов другие файлы, не step-*.md
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/README.md", "Оглавление папки.\n")
    _write(repo / "_meta/skills/change/notes-step.md", "Заметки.\n")
    lines, ok = sf.check(repo)
    assert ok, lines


def test_chain_file_over_limit(tmp_path):
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-2-b.md", _step("step-3-c.md", "2. Ещё.\n" * 4))
    lines, ok = sf.check(repo)
    assert not ok
    assert _warns(lines) == ["⚠ SF-10: файл шага _meta/skills/change/step-2-b.md — 13 строк, "
                             "предел 12: сократить или разделить шаг"]


def test_chain_file_at_limit_not_warned(tmp_path):
    # НЕсрабатывание на границе: ровно предел строк
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-2-b.md", _step("step-3-c.md", "2. Ещё.\n" * 3))
    lines, ok = sf.check(repo)
    assert ok, lines
    assert "наибольшая длина — 12 из 12 строк" in lines[0]


def test_chain_limit_read_from_registry(tmp_path):
    # предел — из записи реестра: поднят до 20, тот же файл проходит
    repo = _chain_repo(tmp_path, CHAIN_REG.replace("Предел строк: 12", "Предел строк: 20"))
    _write(repo / "_meta/skills/change/step-2-b.md", _step("step-3-c.md", "2. Ещё.\n" * 5))
    lines, ok = sf.check(repo)
    assert ok, lines


def test_chain_limit_missing_or_not_number(tmp_path):
    repo = _chain_repo(tmp_path, CHAIN_REG.replace("- Предел строк: 12\n", ""))
    lines, ok = sf.check(repo)
    assert not ok and any("нет строки «- Предел строк: <число>»" in ln for ln in lines)
    repo = _chain_repo(tmp_path / "b", CHAIN_REG.replace("Предел строк: 12", "Предел строк: сто"))
    lines, ok = sf.check(repo)
    assert not ok and any("предел строк цепочки «сто» — не число" in ln for ln in lines)


def test_chain_no_next_section(tmp_path):
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-1-a.md",
           "# Шаг\n\n## Что сделать\n\nОткрой `step-2-b.md`.\n")
    lines, ok = sf.check(repo)
    assert not ok
    assert _warns(lines) == ["⚠ SF-10: в файле шага _meta/skills/change/step-1-a.md нет раздела "
                             "«## Дальше» — переход к следующему шагу не задан"]


def test_chain_next_without_next_name(tmp_path):
    # имя следующего файла названо выше «Дальше», но не в нём — предупреждение
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-1-a.md",
           "# Шаг\n\n## Что сделать\n\nПотом будет `step-2-b.md`.\n\n## Дальше\n\nОткрой файл "
           "шага 2.\n")
    lines, ok = sf.check(repo)
    assert not ok
    assert _warns(lines) == ["⚠ SF-10: в разделе «## Дальше» файла _meta/skills/change/"
                             "step-1-a.md не названо имя следующего файла step-2-b.md"]


def test_chain_next_names_wrong_file(tmp_path):
    # «Дальше» ведёт через шаг: имя следующего не названо
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-1-a.md", _step("step-3-c.md"))
    lines, ok = sf.check(repo)
    assert not ok
    assert any("не названо имя следующего файла step-2-b.md" in ln for ln in lines)


def test_chain_name_boundary(tmp_path):
    # имя следующего файла внутри другого имени — не названо
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-1-a.md", _step("old-step-2-b.md"))
    lines, ok = sf.check(repo)
    assert not ok
    assert any("не названо имя следующего файла step-2-b.md" in ln for ln in lines)


def test_chain_last_file_names_step(tmp_path):
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-3-c.md", _step("step-1-a.md"))
    lines, ok = sf.check(repo)
    assert not ok
    assert _warns(lines) == ["⚠ SF-10: в разделе «## Дальше» последнего файла _meta/skills/"
                             "change/step-3-c.md названо имя файла шага step-1-a.md — "
                             "последний шаг никуда не ведёт"]


def test_chain_last_file_names_other_md_not_warned(tmp_path):
    # НЕсрабатывание: последний «Дальше» называет не файл шага
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-3-c.md",
           "# Шаг\n\n## Дальше\n\nКоммит — по `create-artifact.md`, шаг коммита.\n")
    lines, ok = sf.check(repo)
    assert ok, lines


def test_chain_next_not_last_section(tmp_path):
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-2-b.md",
           _step("step-3-c.md") + "## Примечание\n")
    lines, ok = sf.check(repo)
    assert not ok
    assert _warns(lines) == ["⚠ SF-10: в файле шага _meta/skills/change/step-2-b.md раздел "
                             "«## Дальше» не последний (после него «## Примечание») — "
                             "перенести в конец файла"]


def test_chain_headings_in_code_and_level3_not_sections(tmp_path):
    # НЕсрабатывание: «## …» в блоке кода и «### …» после «Дальше» — не разделы второго уровня
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/skills/change/step-2-b.md",
           "# Шаг\n\n## Дальше\n\nОткрой `step-3-c.md`.\n\n### Пример\n\n```md\n"
           "## Заголовок карточки\n```\n")
    lines, ok = sf.check(repo)
    assert ok, lines


def test_chain_toc_missing_name(tmp_path):
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/wrap/SKILL.md", "Папка `change/step-…`: `step-1-a.md`, `step-3-c.md`.\n")
    lines, ok = sf.check(repo)
    assert not ok
    assert _warns(lines) == ["⚠ SF-10: оглавление _meta/wrap/SKILL.md не называет файл шага "
                             "step-2-b.md"]


def test_chain_toc_names_extra_step(tmp_path):
    repo = _chain_repo(tmp_path)
    _write(repo / "_meta/wrap/SKILL.md", "Папка `change/step-…`: `step-1-a.md`, `step-2-b.md`, "
                                         "`step-3-c.md`, `step-4-old.md`.\n")
    lines, ok = sf.check(repo)
    assert not ok
    assert _warns(lines) == ["⚠ SF-10: оглавление _meta/wrap/SKILL.md называет файл "
                             "step-4-old.md вне цепочки"]


def test_chain_toc_file_missing_or_line_missing(tmp_path):
    repo = _chain_repo(tmp_path)
    (repo / "_meta/wrap/SKILL.md").unlink()
    lines, ok = sf.check(repo)
    assert any("файла оглавления _meta/wrap/SKILL.md нет" in ln for ln in lines)
    repo = _chain_repo(tmp_path / "b", CHAIN_REG.replace(
        "- Оглавление: `_meta/wrap/SKILL.md`\n", ""))
    lines, ok = sf.check(repo)
    assert not ok and any("нет строки «- Оглавление: <путь>»" in ln for ln in lines)


def test_chain_lines_without_block_warned(tmp_path):
    # опечатка в имени блока — строки предела и оглавления без блока не теряются молча
    reg = CHAIN_REG.replace("```цепочка\n", "```цепочки\n")
    repo = _chain_repo(tmp_path, reg)
    lines, ok = sf.check(repo)
    assert not ok
    assert any("строки «Предел строк» или «Оглавление» есть, блока ```цепочка нет" in ln
               for ln in lines), lines


def test_chain_empty_block(tmp_path):
    reg = CHAIN_REG.split("```цепочка")[0] + "```цепочка\n```\n"
    repo = _chain_repo(tmp_path, reg)
    lines, ok = sf.check(repo)
    assert not ok and any("блок ```цепочка пуст" in ln for ln in lines)


def test_chain_cli_strict(tmp_path):
    repo = _chain_repo(tmp_path)
    assert sf.main(["--repo", str(repo), "--strict"]) == 0
    _write(repo / "_meta/skills/change/step-9-z.md", _step())
    assert sf.main(["--repo", str(repo)]) == 0
    assert sf.main(["--repo", str(repo), "--strict"]) == 1
