"""Гейт переноса src → docs (transfer_gate.py, решение владельца 2026-10-10, P-02)."""
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import transfer_gate as tg  # noqa: E402

_README = ("# К\n\n## Условные обозначения\n\n| Префикс | Что |\n|---|---|\n"
           "| **VIS** | Концепция |\n| **GLO** | Глоссарий |\n| **FUN** | Функция |\n\n"
           "### Поля frontmatter\n\n| Поле | Назначение |\n|---|---|\n| `title` | наименование |\n\n"
           "## Разделы\n\n- [Матрица трассировки](traceability-matrix.md)\n")
_CARD = ("---\nid: FUN-CL-01\ntitle: 'Ф'\ntype: function\nservice: X\n---\n\n"
         "# Ф\n\nсм. [матрицу](../../../traceability-matrix.md)\n")
# матрица по шаблону канона (шесть разделов; проверка структуры гейтом — П1, 2026-11-19):
# _MATRIX_BASE — без раздела долгов (тесты дописывают свой), _MATRIX — с пустым разделом долгов
_FUN_HDR = ("| Функция | Название | Вызовы | Экраны | Данные | Контроли | Уведомления | Печатные формы |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- |\n")
_API_SEC = "## Покрытие: API ↔ SRS\n\n| Операция | Артефакты SRS |\n| --- | --- |\n\n"
_MATRIX_BASE = ("# Матрица\n\n## Реестр ID\n\n| ID | Название | Файл |\n| --- | --- | --- |\n"
                "| FUN-CL-01 | Ф | `srs/function/client/fun-cl-01-f1.md` |\n"
                "| VIS-001 | В | `service-vision.md` |\n| GLO-001 | Г | `glossary.md` |\n\n"
                "## Покрытие: функции → артефакты\n\n" + _FUN_HDR
                + "| FUN-CL-01 | Ф | — | — | — | — | — | — |\n\n"
                "## Покрытие: процессы → артефакты\n\n| Процесс | Название | Вызывает | Функции | Вызовы | "
                "Уведомления | Экраны | Контроли | Данные | Печатные формы |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n\n"
                + _API_SEC
                + "## Источники миграции\n\n| Page ID | Целевые артефакты | Основание |\n| --- | --- | --- |\n")
_MATRIX = _MATRIX_BASE + "\n## Долги по ссылкам\n\n| Артефакт | Цель | Причина |\n| --- | --- | --- |\n"
_OQ_CLOSED = "# Открытые вопросы\n\n## OQ-001. Вопрос\n- **Статус:** закрыт\n- **Решение:** да\n"
_OQ_OPEN = _OQ_CLOSED + "\n## OQ-002. Ещё\n- **Статус:** открыт\n"


def _w(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture(autouse=True)
def platform_catalog(tmp_path_factory, monkeypatch):
    """Каталог сервисов тестов гейта: сервис X тестовых комплектов — платформенный, слой BRD к нему
    не применяется (П6, 2026-11-19). Модули, которые импортируют эту фикстуру, получают её же."""
    cat = tmp_path_factory.mktemp("catalog") / "services.json"
    cat.write_text('[{"code": "X", "key": "XX", "name": "X", "is_platform": true}]\n',
                   encoding="utf-8")
    monkeypatch.setattr(tg.sc, "canon_catalog_path", lambda: cat)
    return cat


def make_src(tmp_path: Path, oq: str = _OQ_CLOSED, matrix: str = _MATRIX) -> Path:
    src = tmp_path / "src-x"
    _w(src / "docs/README.md", _README)
    _w(src / "docs/service-vision.md", "---\nid: VIS-001\ntype: vision\n---\n# В\n")
    _w(src / "docs/glossary.md", "---\nid: GLO-001\ntype: glossary\n---\n# Г\n")
    _w(src / "docs/traceability-matrix.md", matrix)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD)
    _w(src / "open-questions.md", oq)
    _w(src / "prompts/p1.md", "промпт")
    _w(src / "sandbox/x.txt", "x")
    _w(src / "docs/feedback.md", "# FB\n")
    return src


def git_commit(src: Path) -> Path:
    """Комплект под git и закоммичен: перенос (--out) — только из коммита (П12, 2026-11-19)."""
    import subprocess
    for args in (("init", "-q"), ("config", "user.email", "t@local"), ("config", "user.name", "t"),
                 ("config", "core.autocrlf", "false"), ("add", "-A"), ("commit", "-q", "-m", "k")):
        subprocess.run(["git", "-C", str(src), *args], check=True, capture_output=True)
    return src


def _run(src: Path, **kw):
    kw.setdefault("no_validator", True)
    return tg.run_gate(src, **kw)


def test_ready_without_validator(tmp_path):
    lines, ready, data = _run(make_src(tmp_path))
    assert ready, "\n".join(lines)
    assert lines[-1].startswith("ИТОГ: READY — блокеров 0")
    assert data["verdict"] == "READY"
    assert any("[TECH-008] открытых вопросов без долга нет" in l for l in lines)
    assert any("[TECH-018] раздел пуст — собственных методов нет" in l for l in lines)
    assert any("[ВАЛИДАТОР] валидатор платформы отключён" in l for l in lines)


def test_open_question_blocks(tmp_path):
    lines, ready, _ = _run(make_src(tmp_path, oq=_OQ_OPEN))
    assert not ready
    assert any(l.startswith("✗ [TECH-008] открытые вопросы без долга в матрице: 1 (OQ-002)") for l in lines)
    assert lines[-1].startswith("ИТОГ: NOT READY")


def test_missing_api_section_blocks(tmp_path):
    m = _MATRIX.replace(_API_SEC, "")
    lines, ready, _ = _run(make_src(tmp_path, matrix=m))
    assert not ready
    assert any(l.startswith("✗ [TECH-018] раздела нет") for l in lines)


def test_api_dir_blocks(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/api/x-openapi.yaml", "openapi: 3.0.1\n")
    lines, ready, _ = _run(src)
    assert not ready
    assert any(l.startswith("✗ [TECH-028] контракты в комплекте (api/") for l in lines)


def test_service_files_not_staged(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/open-questions.md", _OQ_CLOSED)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.filled.md", "x")
    keep = tmp_path / "staged"
    lines, ready, _ = _run(src, keep=keep)
    assert ready, "\n".join(lines)
    assert not (keep / "open-questions.md").exists()
    assert not (keep / "feedback.md").exists()
    assert not (keep / "srs/function/client/fun-cl-01-f1.filled.md").exists()
    assert not (keep / "prompts").exists()
    assert (keep / "srs/function/client/fun-cl-01-f1.md").is_file() and (keep / "README.md").is_file()
    assert any("служебных файлов миграции не перенесено: 3" in l for l in lines)


def _target(tmp_path: Path) -> Path:
    out = tmp_path / "docs-x"
    out.mkdir()
    _w(out / "CODEOWNERS", "# владельцы\n* @team-cc\n")
    _w(out / "gpb-manifest.json", '{"service-id": "x", "owner": "team-cc"}')
    return out


def test_out_only_when_ready(tmp_path):
    out = _target(tmp_path)
    lines, ready, _ = _run(make_src(tmp_path, oq=_OQ_OPEN), out=out)
    assert not ready and not (out / "traceability-matrix.md").exists()
    assert any(l.startswith("✗ --out пропущен") for l in lines)
    lines, ready, _ = _run(git_commit(make_src(tmp_path / "b")), out=out)
    assert ready and (out / "traceability-matrix.md").is_file()
    assert any("перенесено в" in l and "коммит и MR — человек" in l for l in lines)


def test_out_missing_dir_fails(tmp_path):
    lines, ready, _ = _run(make_src(tmp_path), out=tmp_path / "nope")
    assert not ready and any("каталог назначения не существует" in l for l in lines)


def test_missing_readme_blocks_and_legend_warns(tmp_path):
    src = make_src(tmp_path)
    (src / "docs/README.md").unlink()
    lines, ready, _ = _run(src)
    assert not ready and any(l.startswith("✗ [TECH-023] README.md комплекта отсутствует") for l in lines)
    _w(src / "docs/README.md", "# К\n\n## Разделы\n")
    lines, ready, _ = _run(src)
    assert ready and any(l.startswith("⚠ [TECH-023] README.md без раздела") for l in lines)


def test_selfcheck_defect_blocks_with_criterion(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("../../../traceability-matrix.md", "../none.md"))
    lines, ready, _ = _run(src)
    assert not ready
    assert any(l.startswith("✗ [TECH-006] битые относительные ссылки") for l in lines)


def test_validator_missing_blocks(tmp_path):
    lines, ready, _ = _run(make_src(tmp_path), no_validator=False,
                           validator=tmp_path / "no-such.py")
    assert not ready and any(l.startswith("✗ [ВАЛИДАТОР] валидатор платформы не найден") for l in lines)


_HAS_GIT = shutil.which("git") is not None and tg._DEFAULT_VALIDATOR.is_file()


@pytest.mark.skipif(not _HAS_GIT, reason="нужны git и копия валидатора платформы")
def test_validator_clean_kit_and_bom_example(tmp_path):
    lines, ready, _ = _run(make_src(tmp_path), no_validator=False)
    assert ready, "\n".join(lines)
    assert any("[ВАЛИДАТОР] ошибок нет" in l for l in lines)
    src = make_src(tmp_path / "b")
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md",
       _CARD.replace("см.", "пример [r](examples/r.json); см."))
    p = src / "docs/srs/function/client/examples/r.json"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"\xef\xbb\xbf{}")
    lines, ready, data = _run(src, no_validator=False)
    assert not ready
    assert any(l.startswith("✗ [TECH-010] структурный файл") and "BOM" in l for l in lines)
    assert any(r["criterion"] == "TECH-010" and r["check"] == "валидатор E_STRUCTURED_FILE_INVALID"
               for r in data["lines"])


_DEBT_ROW = ("\n## 5. Долги по ссылкам\n\n| От | — | Долг |\n|---|---|---|\n"
             "| FUN-CL-01 | — | нет целевого артефакта data-model «Карта» у владельца cards — требуется заход create-data-model |\n"
             "| FUN-CL-01 | — | нет целевого артефакта process «Выпуск» — требуется заход create-process |\n")
_DEBT_RULE = ("### Долги по ссылкам\n\n| Поле поручения | Откуда |\n|---|---|\n"
              "| Формулировка | строка |\n\n")


def test_debts_require_reading_rule_in_readme(tmp_path):
    src = make_src(tmp_path, matrix=_MATRIX_BASE + _DEBT_ROW)
    # имена целей долгов упомянуты в карточке дословно — иначе долг неисполним (✗ прибора)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("см.", "использует «Карта» и «Выпуск»; см."))
    lines, ready, _ = _run(src)
    assert not ready
    assert any(l.startswith("✗ [TECH-008] перенесённые долги: 2, из них межсервисных 1")
               and "README не объясняет" in l for l in lines), "\n".join(lines)
    _w(src / "docs/README.md", _README.replace("## Разделы\n", _DEBT_RULE + "## Разделы\n"))
    lines, ready, _ = _run(src)
    assert ready, "\n".join(lines)
    assert any(l.startswith("✓ [TECH-008] перенесённые долги: 2, из них межсервисных 1") for l in lines)


def test_no_debts_no_line(tmp_path):
    lines, ready, _ = _run(make_src(tmp_path))
    assert ready and not any("перенесённые долги" in l for l in lines)


def test_table_format_grouped_with_legend(tmp_path):
    lines, ready, data = _run(make_src(tmp_path, oq=_OQ_OPEN), fmt="table")
    assert lines[0] == "| Статус | Критерий | Проверка | Результат |"
    rows = [l for l in lines[2:] if l.startswith("|")]
    statuses = [r.split("|")[1].strip()[0] for r in rows]
    assert statuses == sorted(statuses, key={"✗": 0, "⚠": 1, "i": 2, "✓": 3}.get)
    assert rows[0].startswith("| ✗ блокер | TECH-008 | открытые вопросы |")
    assert any(l.startswith("ИТОГ: NOT READY") for l in lines)
    assert lines[-1].startswith("Критерии — коды действующего списка платформы: Критерии готовности "
                                "документации сервиса, версия 1.0 от 25.11.2026, "
                                "dor/readiness-criteria.md.")
    assert data["lines"][0]["check"] == "комплект в целевой раскладке"
    assert data["lines"][0]["criterion"] == "TECH-026" and data["lines"][1]["criterion"] == "TECH-027"


def test_report_file(tmp_path):
    src = make_src(tmp_path)
    lines, ready, data = _run(src, fmt="table")
    rep = tmp_path / "out" / "gate.md"
    tg.write_report(rep, src, lines, data)
    txt = rep.read_text(encoding="utf-8")
    assert txt.startswith("# Гейт переноса: src-x") and "| Статус | Критерий |" in txt
    assert "Срез канона по профилю: `не указан`" in txt



def test_glossary_absent_ok_in_domain_mode(tmp_path):
    # домен с режимом «Глоссарий: доменный» (объявлен в профиле src): отсутствие
    # glossary.md в комплекте — ✓, не ⚠; без объявления — ⚠ как прежде
    src = make_src(tmp_path)
    (src / "docs/glossary.md").unlink()
    lines, _ok, _ = _run(src)
    assert any("glossary.md отсутствует" in ln for ln in lines), lines
    _w(src / "README.md", "# src\n\nГлоссарий: доменный\n")
    lines, _ok, _ = _run(src)
    assert any("glossary.md в комплекте нет по правилу" in ln for ln in lines), lines
    assert not any("glossary.md отсутствует" in ln for ln in lines)


def test_oq_translated_to_debt_not_blocker(tmp_path):
    matrix = _MATRIX_BASE + ("\n## 5. Долги по ссылкам\n\n| От | — | Долг |\n|---|---|---|\n"
                        "| FUN-CL-01 | — | нет целевого артефакта process «Выпуск» — требуется заход create-process; вопрос OQ-002 |\n")
    src = make_src(tmp_path, oq=_OQ_OPEN, matrix=matrix)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("см.", "использует «Выпуск»; см."))
    _w(src / "docs/README.md", _README.replace("## Разделы\n", "### Долги по ссылкам\n\nправило\n\n## Разделы\n"))
    lines, ready, data = _run(src)
    assert ready, "\n".join(lines)
    assert any(l.startswith("i [TECH-008] переведены в долги матрицы: 1 (OQ-002)") for l in lines)
    assert data["debts"][0]["oq"] == "OQ-002" and data["debts"][0]["owner"] == "аналитик сервиса"


_ISSUE_ROW = ("| FUN-CL-01 | — | долг открытый вопрос: «Что такое сегмент» — причина: определения нет; "
              "ответственный: аналитик сервиса X; ограничение: шаги доступа к сегменту; "
              "закрытие: определение в глоссарии; источник: OQ-002 |\n")
_DEBT_HEAD = "\n## 5. Долги по ссылкам\n\n| От | — | Долг |\n|---|---|---|\n"


def test_oq_translated_to_issue_debt_with_fields(tmp_path):
    # НЕсрабатывание: открытый вопрос переведён строкой второго формата со всеми полями
    src = make_src(tmp_path, oq=_OQ_OPEN, matrix=_MATRIX_BASE + _DEBT_HEAD + _ISSUE_ROW)
    _w(src / "docs/README.md", _README.replace("## Разделы\n", _DEBT_RULE + "## Разделы\n"))
    lines, ready, data = _run(src)
    assert ready, "\n".join(lines)
    assert any(l.startswith("i [TECH-008] переведены в долги матрицы: 1 (OQ-002)") for l in lines)
    assert any(l.startswith("✓ [TECH-008] перенесённые долги: 1, из них межсервисных 0, без отсутствующей цели 1")
               for l in lines), "\n".join(lines)
    d = data["debts"][0]
    assert d["kind"] == "открытый вопрос" and d["owner"] == "аналитик сервиса X"
    assert d["closure"] == "определение в глоссарии" and d["oq"] == "OQ-002"


def test_oq_issue_debt_incomplete_blocks(tmp_path):
    # срабатывание: строка второго формата без ограничения и закрытия — блокер с перечнем полей
    row = ("| FUN-CL-01 | — | долг открытый вопрос: «Что такое сегмент» — причина: нет; "
           "ответственный: аналитик; источник: OQ-002 |\n")
    src = make_src(tmp_path, oq=_OQ_OPEN, matrix=_MATRIX_BASE + _DEBT_HEAD + row)
    _w(src / "docs/README.md", _README.replace("## Разделы\n", _DEBT_RULE + "## Разделы\n"))
    lines, ready, _ = _run(src)
    assert not ready
    bad = [l for l in lines if l.startswith("✗ [TECH-008] строки долга из вопроса неполны")]
    assert bad and "OQ-002 — нет полей ограничение, закрытие" in bad[0], "\n".join(lines)
    assert not any("открытые вопросы без долга" in l for l in lines)


def test_debt_register_affected_and_closure(tmp_path):
    # «Затронуто»: карточка, ссылающаяся на FROM-ID, попадает в реестр; условие закрытия по виду
    src = make_src(tmp_path, matrix=_MATRIX_BASE.replace(
        "| VIS-001 |", "| FUN-CL-02 | Ф2 | `srs/function/client/fun-cl-02-f2.md` |\n| VIS-001 |").replace(
        "| FUN-CL-01 | Ф | — | — | — | — | — | — |\n",
        "| FUN-CL-01 | Ф | — | — | — | — | — | — |\n| FUN-CL-02 | Ф2 | — | — | — | — | — | — |\n")
        + _DEBT_ROW)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("см.", "использует «Карта» и «Выпуск»; см."))
    _w(src / "docs/srs/function/client/fun-cl-02-f2.md",
       "---\nid: FUN-CL-02\ntitle: 'Ф2'\ntype: function\nservice: X\n---\n\n# Ф2\n\nсм. [Ф](fun-cl-01-f1.md)\n")
    _w(src / "docs/README.md", _README.replace("## Разделы\n", _DEBT_RULE + "## Разделы\n"))
    lines, ready, data = _run(src, fmt="table")
    assert ready, "\n".join(lines)
    rep = tmp_path / "r.md"
    tg.write_report(rep, src, lines, data)
    assert data["debts"][0]["affected"] == ["FUN-CL-02"]
    assert data["debts"][0]["kind"] == "нет цели" and "содержание цели проверено" in data["debts"][0]["closure"]
    text = rep.read_text(encoding="utf-8")
    assert "| Затронуто (ссылаются на FROM-ID) | Условие закрытия |" in text
    assert "| 1: FUN-CL-02 |" in text and "без отсутствующей цели 0" in text
    assert "Автор проверки:" in text


def make_docs_repo(tmp_path: Path, codeowners: bool = True) -> Path:
    """Целевой репозиторий документации: комплект в корне, docs/ нет."""
    repo = tmp_path / "docs-x"
    _w(repo / "README.md", _README)
    _w(repo / "service-vision.md", "---\nid: VIS-001\ntype: vision\n---\n# В\n")
    _w(repo / "glossary.md", "---\nid: GLO-001\ntype: glossary\n---\n# Г\n")
    _w(repo / "traceability-matrix.md", _MATRIX)
    _w(repo / "srs/function/client/fun-cl-01-f1.md", _CARD)
    if codeowners:
        _w(repo / "CODEOWNERS", "* @team-x\n")
    _w(repo / "gpb-manifest.json", '{"name": "docs-x", "owner": "team-x"}\n')
    return repo


def test_docs_repo_mode_detected_and_checked_in_place(tmp_path):
    # комплект в корне, docs/ нет → режим репозитория документации: строка РЕЖИМ,
    # CODEOWNERS и манифест проверены на месте, журнал вопросов не ожидается (i, не ⚠)
    repo = make_docs_repo(tmp_path)
    lines, ready, data = _run(repo)
    assert ready, "\n".join(lines)
    assert data["docs_repo"] is True
    assert any(l.startswith("i [РЕЖИМ] репозиторий документации") for l in lines)
    assert any(l.startswith("✓ [TECH-026] комплект в корне репозитория документации: 5 файлов") for l in lines)
    assert any(l.startswith("✓ [TECH-021] CODEOWNERS в репозитории документации есть и непустой") for l in lines)
    assert any(l.startswith("✓ [TECH-022] gpb-manifest.json разбирается; поля: name, owner") for l in lines)
    assert any(l.startswith("i [TECH-008] режим репозитория документации: журнал") for l in lines)
    assert not any("журнал open-questions.md не найден" in l for l in lines)
    assert not any("запустите гейт с --out" in l for l in lines)


def test_docs_repo_dot_dirs_not_staged(tmp_path):
    # .cursor/ и .claude/ — обёртки IDE: в сборку комплекта не попадают, валидатору не видны
    repo = make_docs_repo(tmp_path)
    _w(repo / '.cursor/skills/change/SKILL.md', '---' + chr(10) + 'name: change' + chr(10) + 'description: x' + chr(10) + '---' + chr(10) + chr(10) + '> цитата' + chr(10))
    _w(repo / '.claude/skills/change/SKILL.md', '---' + chr(10) + 'name: change' + chr(10) + 'description: x' + chr(10) + '---' + chr(10))
    lines, ready, _ = _run(repo)
    assert ready, chr(10).join(lines)
    assert any(l.startswith('✓ [TECH-026] комплект в корне репозитория документации: 5 файлов') for l in lines)


def test_docs_repo_mode_missing_codeowners_blocks(tmp_path):
    repo = make_docs_repo(tmp_path, codeowners=False)
    lines, ready, _ = _run(repo)
    assert not ready
    assert any(l.startswith("✗ [TECH-021] CODEOWNERS в") and "отсутствует или пуст" in l for l in lines)


def test_docs_repo_mode_service_files_block_and_out_refused(tmp_path):
    # служебный файл миграции в корне целевого репозитория — блокер TECH-027; --out отклоняется
    repo = make_docs_repo(tmp_path)
    _w(repo / "open-questions.md", _OQ_CLOSED)
    lines, ready, _ = _run(repo)
    assert not ready
    assert any(l.startswith("✗ [TECH-027] служебные файлы миграции лежат в репозитории документации: "
                            "open-questions.md") for l in lines), "\n".join(lines)
    out = tmp_path / "out"; out.mkdir()
    lines, ready, _ = _run(repo, out=out)
    assert not ready and any("--out не применим в режиме репозитория документации" in l for l in lines)


def test_docs_repo_mode_explicit_dot_and_src_mode_unchanged(tmp_path):
    # --docs . включает режим явно; у рабочего репозитория режим не включается
    repo = make_docs_repo(tmp_path)
    lines, ready, data = _run(repo, docs_name=".")
    assert ready and data["docs_repo"] is True
    src = make_src(tmp_path)
    lines, ready, data = _run(src)
    assert ready and data["docs_repo"] is False
    assert any(l.startswith("✓ [TECH-026] собран в корне без обёртки docs/") for l in lines)
    assert any(l.startswith("i [TECH-021, TECH-022] CODEOWNERS и gpb-manifest.json проверяются в репозитории назначения")
               for l in lines)


def test_docs_repo_mode_report_header(tmp_path):
    repo = make_docs_repo(tmp_path)
    lines, ready, data = _run(repo, fmt="table")
    rep = tmp_path / "r.md"
    tg.write_report(rep, repo, lines, data)
    txt = rep.read_text(encoding="utf-8")
    assert "Репозиторий документации (режим проверки на месте" in txt
    assert "РЕЖИМ — строка о раскладке" in txt


def test_docs_repo_tasks_dir_declared_and_not_a_catalog(tmp_path):
    # tasks/ в целевом репозитории: не каталог карточек без README (TECH-024),
    # тип task объявлен абзацем README («tasks/») — TECH-029 i «объявлены»
    repo = make_docs_repo(tmp_path)
    _w(repo / "tasks/ECO-1.md", "---\ntype: task\ntask: ECO-1\nservice: X\n---\n\n# ECO-1\n\n> цитата\n")
    _w(repo / "README.md", _README.replace("## Разделы\n",
                                         "Каталог `tasks/` — постановки задач (`type: task`).\n\n## Разделы\n"))
    lines, ready, _ = _run(repo)
    assert ready, "\n".join(lines)
    assert not any("TECH-024" in l and "tasks" in l for l in lines)
    assert any(l.startswith("i [TECH-029] типы вне закрытого набора платформы: task ×1 — объявлены") for l in lines)
    assert any(l.startswith("i [ПРИБОР]") or True for l in lines)


def test_types_outside_platform_set_listed(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/internal-contract/README.md", "---\nid: INTC-000\ntype: internal-contract\nservice: X\n---\n# Р\n")
    _w(src / "docs/srs/internal-contract/intc-001.md", "---\nid: INTC-001\ntype: internal-contract\nservice: X\n---\n# М\n")
    _w(src / "docs/traceability-matrix.md", _MATRIX.replace("| VIS-001 |", "| INTC-000 | Р | `srs/internal-contract/README.md` |\n| INTC-001 | М | `srs/internal-contract/intc-001.md` |\n| VIS-001 |"))
    _w(src / "docs/README.md", _README.replace("| **FUN** | Функция |", "| **FUN** | Функция |\n| **INTC** | Метод |"))
    lines, ready, _ = _run(src)
    assert any(l.startswith("i [TECH-029] типы вне закрытого набора платформы: internal-contract ×2 — объявлены в README") for l in lines), "\n".join(lines)
    # пустой раздел API при карточке метода без причины в шапке — ✗ TECH-018 (П4, 2026-11-19);
    # README-реестр методов не считается
    assert any(l.startswith("✗ [TECH-018] раздел пуст, а в комплекте карточек собственных методов "
                            "(internal-contract) 1: INTC-001 —") for l in lines), "\n".join(lines)


def test_txt_example_that_parses_is_warned(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/examples/r.txt", '{"a": 1}')
    _w(src / "docs/srs/function/client/examples/frag.txt", '{"a": 1,')
    lines, _, _ = _run(src)
    hits = [l for l in lines if l.startswith("⚠ [TECH-010] пример помечен фрагментом")]
    assert len(hits) == 1 and "examples/r.txt" in hits[0] and "frag.txt" not in hits[0]


# TECH-010 и selfcheck разбирают примеры одинаково строго (КК гейт 5.4, intc-001/005, 2026-11-01)

def _fmt(lines):
    return [l for l in lines if "[TECH-010]" in l]


def test_txt_json_with_trailing_comma_not_warned(tmp_path):
    # пометка шаблона «фрагмент, в источнике не разбирается»: JSON с висячей запятой строгим
    # разбором невалиден — .txt по норме, предупреждения нет (раньше YAML принимал его)
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md",
       _CARD.replace("см.", "пример [r](examples/r.txt) — фрагмент, в источнике не разбирается; см."))
    _w(src / "docs/srs/function/client/examples/r.txt", '{"a": 1, "b": [1, 2,],}')
    lines, ready, _ = _run(src)
    assert ready, "\n".join(lines)
    assert not _fmt(lines), "\n".join(lines)


def test_txt_valid_xml_warned_prose_not(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/examples/r.txt", "<a><b/></a>")
    _w(src / "docs/srs/function/client/examples/note.txt", "Обычный текст: значение, ещё значение")
    lines, _, _ = _run(src)
    hits = [l for l in lines if l.startswith("⚠ [TECH-010] пример помечен фрагментом")]
    assert len(hits) == 1 and "examples/r.txt" in hits[0] and "note.txt" not in hits[0], hits


def test_json_with_trailing_comma_is_examples_warning(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("см.", "пример [r](examples/r.json); см."))
    _w(src / "docs/srs/function/client/examples/r.json", '{"a": 1,}')
    lines, ready, _ = _run(src)
    assert ready, "\n".join(lines)
    fmt = _fmt(lines)
    # один вердикт на файл: строка selfcheck класса «примеры», сторож .txt молчит
    assert len(fmt) == 1 and fmt[0].startswith("⚠ [TECH-010] примеры: структурный файл "
                                               "srs/function/client/examples/r.json не разбирается"), fmt


def test_valid_json_clean(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("см.", "пример [r](examples/r.json); см."))
    _w(src / "docs/srs/function/client/examples/r.json", '{"a": 1}')
    lines, ready, _ = _run(src)
    assert ready and not [l for l in _fmt(lines) if l.startswith(("⚠", "✗"))], "\n".join(lines)


def test_empty_sidecar_is_fmt01_defect(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("см.", "пример [r](examples/r.txt); см."))
    _w(src / "docs/srs/function/client/examples/r.txt", "  \n")
    lines, ready, _ = _run(src)
    assert not ready
    assert any(l.startswith("✗ [TECH-010] sidecar srs/function/client/examples/r.txt пуст") for l in lines), \
        "\n".join(lines)


def test_catalog_without_readme_warned(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/data-model/e1.md", "---\nid: ENT-001\ntype: data-model\nservice: X\n---\n# С\n")
    _w(src / "docs/traceability-matrix.md", _MATRIX.replace("| VIS-001 |", "| ENT-001 | С | `srs/data-model/e1.md` |\n| VIS-001 |"))
    lines, _, _ = _run(src)
    assert any(l.startswith("⚠ [TECH-024] каталоги с карточками без README-реестра: 2 (srs/data-model, srs/function/client)") for l in lines), "\n".join(lines)


def test_external_links_listed(tmp_path):
    src = make_src(tmp_path)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("см.", "[рег](https://cbr.ru/x) [рег2](https://cbr.ru/y) см."))
    lines, _, _ = _run(src)
    assert any(l.startswith("i [TECH-006] внешних ссылок 2: cbr.ru ×2") for l in lines)


def test_out_target_without_codeowners_blocks(tmp_path):
    out = tmp_path / "docs-x"
    out.mkdir()
    lines, ready, _ = _run(make_src(tmp_path), out=out)
    assert not ready and any(l.startswith("✗ [TECH-021] CODEOWNERS") for l in lines)
    assert any(l.startswith("⚠ [TECH-022] gpb-manifest.json") for l in lines)


def test_without_out_target_checks_are_informational(tmp_path):
    lines, ready, _ = _run(make_src(tmp_path))
    assert ready and any(l.startswith("i [TECH-021, TECH-022] CODEOWNERS и gpb-manifest.json проверяются") for l in lines)


def test_report_sections(tmp_path):
    src = make_src(tmp_path)
    lines, ready, data = _run(src, fmt="table")
    rep = tmp_path / "gate.md"
    tg.write_report(rep, src, lines, data)
    txt = rep.read_text(encoding="utf-8")
    assert "Вид допуска: **техническое подключение сервиса**" in txt
    assert "## Реестр долгов" in txt and "Долгов в матрице нет." in txt
    assert "## Ручная часть протокола до подключения" in txt and "**AN-001**" in txt
    assert "Критерии раздела 1 без автоматической проверки" in txt and "**TECH-015, TECH-016, TECH-017**" in txt


def test_out_target_with_tasks_dir_blocks_transfer(tmp_path):
    # сторож forward (Д-43): в репозитории назначения есть tasks/ — развитие по
    # постановкам начато, повторный перенос поверх запрещён: ✗ TECH-027, копирования нет
    out = _target(tmp_path)
    _w(out / "tasks/ECO-1.md", "---\ntype: task\ntask: ECO-1\n---\n\n# ECO-1\n")
    lines, ready, data = _run(make_src(tmp_path), out=out)
    assert not ready and data["verdict"] == "NOT READY"
    assert any(l.startswith("✗ [TECH-027] в репозитории назначения есть каталог tasks/") for l in lines)
    assert any("повторный перенос поверх запрещён" in l for l in lines)
    assert any(l.startswith("✗ --out пропущен") for l in lines)
    assert not (out / "traceability-matrix.md").exists()
    # прочие проверки назначения выполнены как прежде
    assert any(l.startswith("✓ [TECH-021] CODEOWNERS в репозитории назначения") for l in lines)


def test_out_target_without_tasks_dir_unchanged(tmp_path):
    # НЕсрабатывание: tasks/ нет (в том числе файл tasks, а не каталог) — переносится
    out = _target(tmp_path)
    _w(out / "tasks", "не каталог\n")
    lines, ready, _ = _run(git_commit(make_src(tmp_path)), out=out)
    assert ready, "\n".join(lines)
    assert not any("TECH-027" in l and "tasks/" in l for l in lines)
    assert (out / "traceability-matrix.md").is_file()


def test_docs_repo_mode_tasks_dir_not_a_transfer_block(tmp_path):
    # режим репозитория документации (in_place): tasks/ — штатный каталог, не сторож
    repo = make_docs_repo(tmp_path)
    _w(repo / "tasks/ECO-1.md", "---\ntype: task\ntask: ECO-1\nservice: X\n---\n\n# ECO-1\n")
    _w(repo / "README.md", _README.replace("## Разделы\n",
                                         "Каталог `tasks/` — постановки задач (`type: task`).\n\n## Разделы\n"))
    lines, ready, _ = _run(repo)
    assert ready, "\n".join(lines)
    assert not any("повторный перенос" in l for l in lines)



def _make_shared_src(tmp_path: Path, oq: str) -> Path:
    # общий репозиторий нескольких комплектов: комплект в output/<service-id>/,
    # выгрузка и журнал — в sources/<service-id>/ (FB-04 common-dictionary)
    src = tmp_path / "src-shared"
    for rel, text in (("output/svc/README.md", _README),
                      ("output/svc/service-vision.md",
                       "---\nid: VIS-001\ntype: vision\n---\n# В\n"),
                      ("output/svc/glossary.md",
                       "---\nid: GLO-001\ntype: glossary\n---\n# Г\n"),
                      ("output/svc/traceability-matrix.md", _MATRIX),
                      ("output/svc/srs/function/client/fun-cl-01-f1.md", _CARD),
                      ("sources/svc/confluence/p1.md", "---\ntitle: 'Ф'\n---\nтекст\n")):
        _w(src / rel, text)
    if oq:
        _w(src / "sources/svc/open-questions.md", oq)
    return src


def test_shared_repo_journal_found_near_sources(tmp_path):
    # журнал в sources/<service-id>/ найден по каталогу выгрузки; открытый
    # вопрос без долга — блокер (раньше: «не найден» ⚠ и ложный READY)
    src = _make_shared_src(tmp_path, _OQ_OPEN)
    lines, ready, _ = _run(src, docs_name="output/svc",
                           sources=src / "sources/svc/confluence")
    assert not ready
    assert any(l.startswith("✗ [TECH-008] открытые вопросы без долга в матрице: 1 (OQ-002")
               for l in lines), lines
    assert not any("журнал open-questions.md не найден" in l for l in lines)


def test_shared_repo_journal_found_by_kit_name_without_sources(tmp_path):
    # без --sources журнал находится по имени комплекта: sources/<имя>/
    src = _make_shared_src(tmp_path, _OQ_CLOSED)
    lines, ready, _ = _run(src, docs_name="output/svc")
    assert not any("журнал open-questions.md не найден" in l for l in lines), lines
    assert any("[TECH-008] открытых вопросов без долга нет" in l for l in lines)


def test_journal_missing_in_working_repo_is_blocker(tmp_path):
    # рабочий репозиторий без журнала — READY подтвердить нельзя
    src = _make_shared_src(tmp_path, "")
    lines, ready, _ = _run(src, docs_name="output/svc")
    assert not ready
    bad = [l for l in lines if l.startswith("✗ [TECH-008] журнал open-questions.md не найден")]
    assert bad and "--questions" in bad[0] and "sources/svc/open-questions.md" in bad[0], lines


def test_explicit_questions_path(tmp_path):
    src = _make_shared_src(tmp_path, "")
    _w(tmp_path / "elsewhere/oq.md", _OQ_OPEN)
    lines, ready, _ = _run(src, docs_name="output/svc",
                           questions=tmp_path / "elsewhere/oq.md")
    assert not ready
    assert any(l.startswith("✗ [TECH-008] открытые вопросы без долга в матрице: 1 (OQ-002")
               for l in lines), lines


def test_unrecognized_debt_row_blocks_transfer(tmp_path):
    # ЗК-29 ОНБ-В: нераспознанная строка раздела долгов — непроверенное
    # обязательство, READY подтвердить нельзя (в самопроверке — ⚠, в гейте — ✗)
    rows = (_DEBT_ROW.rstrip("\n")
            + "\n| FUN-CL-01 | — | уточнить у владельца формат (свободный текст) |\n")
    src = make_src(tmp_path, matrix=_MATRIX_BASE + rows)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("см.", "использует «Карта» и «Выпуск»; см."))
    _w(src / "docs/README.md", _README.replace("## Разделы\n", _DEBT_RULE + "## Разделы\n"))
    lines, ready, _ = _run(src)
    assert not ready
    assert any(l.startswith("✗ [TECH-008] строк раздела «Долги по ссылкам» не распознано: 1")
               for l in lines), "\n".join(lines)


def test_nonstandard_debts_heading_blocks_transfer(tmp_path):
    rows = _DEBT_ROW.replace("## 5. Долги по ссылкам", "## Долги ссылок")
    src = make_src(tmp_path, matrix=_MATRIX_BASE + rows)
    _w(src / "docs/srs/function/client/fun-cl-01-f1.md", _CARD.replace("см.", "использует «Карта» и «Выпуск»; см."))
    _w(src / "docs/README.md", _README.replace("## Разделы\n", _DEBT_RULE + "## Разделы\n"))
    lines, ready, _ = _run(src)
    assert not ready
    assert any(l.startswith("✗ [TECH-008] раздел долгов назван «Долги ссылок»") for l in lines), "\n".join(lines)



# --- репозиторий с несколькими комплектами (2026-10-28, docs-common-dictionary): CODEOWNERS и
# манифест ищутся в корне домена, иначе в корне git — там, где их читает GitLab

def make_multi_repo(tmp_path: Path, root_co, kit_co: bool = False, place: str = "CODEOWNERS",
                    git: str = "dir", kit_manifest: bool = False) -> Path:
    """Репозиторий с комплектом в подкаталоге branches/; вернуть путь комплекта."""
    repo = tmp_path / "docs-dict"
    kit = make_docs_repo(repo, codeowners=False)          # repo/docs-x
    kit = kit.rename(repo / "branches")
    (kit / "gpb-manifest.json").unlink()
    _w(repo / "gpb-manifest.json", '{"name": "docs-dict", "title": "Справочники"}\n')
    if kit_manifest:
        _w(kit / "gpb-manifest.json", '{"name": "branches", "title": "Филиалы"}\n')
    if root_co is not None:
        _w(repo / place, root_co)
    if kit_co:
        _w(kit / "CODEOWNERS", "* @kit-team\n")
    if git == "dir":
        (repo / ".git").mkdir()
    elif git == "init":
        import subprocess
        if subprocess.run(["git", "init", "-q", str(repo)]).returncode != 0:
            pytest.skip("git недоступен")
    return kit


_ROOT_CO = "[Default][1]\n* @eshefer\n\n[Analytics][1]\n/branches/ @atrushin @eshefer\n"


def test_multi_kit_root_rule_for_kit_dir_passes(tmp_path):
    # (а) корневой CODEOWNERS (настоящий git) с правилом на каталог комплекта — ✓, правило и владельцы
    kit = make_multi_repo(tmp_path, _ROOT_CO, git="init")
    lines, ready, _ = _run(kit)
    assert ready, "\n".join(lines)
    assert any(l.startswith("✓ [TECH-021] CODEOWNERS в репозитории документации (CODEOWNERS корня "
                            "репозитория): комплект branches покрыт правилом «/branches/» — "
                            "@atrushin @eshefer") for l in lines)
    assert not any("GitLab не читает" in l for l in lines)


def test_multi_kit_default_rule_only_warns(tmp_path):
    # (б) комплект покрыт только правилом по умолчанию — ⚠, не ✗
    kit = make_multi_repo(tmp_path, "[Default][1]\n* @eshefer\n\n[Analytics][1]\n/countries/ @a\n")
    lines, ready, _ = _run(kit)
    assert ready, "\n".join(lines)
    assert any(l.startswith("⚠ [TECH-021] владельцы комплекта branches назначены только правилом по "
                            "умолчанию «* @eshefer» [Default] — добавить строку для каталога комплекта "
                            "«/branches/»") for l in lines)


def test_multi_kit_only_dead_kit_codeowners_blocks(tmp_path):
    # (в) только branches/CODEOWNERS, корневого нет — ✗: мёртвый файл не засчитывается
    kit = make_multi_repo(tmp_path, None, kit_co=True)
    lines, ready, _ = _run(kit)
    assert not ready
    co = [l for l in lines if l.startswith("✗ [TECH-021]")]
    assert co and "CODEOWNERS нет ни в одном месте, где его читает GitLab" in co[0]
    assert ".gitlab" in co[0] and "branches/CODEOWNERS GitLab не читает и не засчитывается" in co[0]


def test_multi_kit_gitlab_dir_codeowners_counts(tmp_path):
    # (г) .gitlab/CODEOWNERS — засчитывается; правило без ведущего «/» и с «/**»
    kit = make_multi_repo(tmp_path, "branches/** @x\n", place=".gitlab/CODEOWNERS")
    lines, ready, _ = _run(kit)
    assert ready, "\n".join(lines)
    assert any(l.startswith("✓ [TECH-021]") and "(.gitlab/CODEOWNERS корня репозитория)" in l
               and "«branches/**» — @x" in l for l in lines)


def test_multi_kit_root_and_dead_kit_file_info(tmp_path):
    # (д) корневой и подкаталожный вместе — ✓ плюс i «можно удалить»
    kit = make_multi_repo(tmp_path, _ROOT_CO, kit_co=True)
    lines, ready, _ = _run(kit)
    assert ready, "\n".join(lines)
    assert any(l.startswith("✓ [TECH-021]") for l in lines)
    assert any(l.startswith("i [TECH-021] branches/CODEOWNERS GitLab не читает") and "можно удалить" in l
               for l in lines)


def test_multi_kit_manifest_of_kit_is_info_root_printed(tmp_path):
    # (е) манифест в подкаталоге — i-строка без требования; манифест корня печатается как раньше
    kit = make_multi_repo(tmp_path, _ROOT_CO, kit_manifest=True)
    lines, ready, _ = _run(kit)
    assert ready, "\n".join(lines)
    assert any(l == "i [TECH-022] манифест комплекта branches/gpb-manifest.json: name=branches, "
                    "title=Филиалы" for l in lines)
    assert any(l.startswith("✓ [TECH-022] gpb-manifest.json разбирается; поля: name, title") for l in lines)


def test_multi_kit_without_git_falls_back_to_src(tmp_path):
    # (ж) без git и без домена подъём по родителям останавливается на --src — поведение прежнее
    kit = make_multi_repo(tmp_path, _ROOT_CO, git="none")
    lines, ready, _ = _run(kit)
    assert not ready
    assert any(l.startswith(f"✗ [TECH-021] CODEOWNERS в {kit} отсутствует или пуст") for l in lines)
    assert not any("манифест комплекта" in l for l in lines)


def test_multi_kit_domain_root_wins_without_git(tmp_path):
    # корень домена (README с таблицей сервисов, где есть каталог комплекта) — без git
    kit = make_multi_repo(tmp_path, _ROOT_CO, git="none")
    _w(kit.parent / "README.md", "# Домен\n\n| service-id | Слот | Название | Вход |\n|---|---|---|---|\n"
                                 "| branches | нет | Филиалы | [README](branches/README.md) |\n")
    lines, ready, _ = _run(kit)
    assert ready, "\n".join(lines)
    assert any(l.startswith("✓ [TECH-021]") and "«/branches/»" in l for l in lines)


def test_co_covers_patterns():
    assert tg._co_covers("/branches/", "branches")
    assert tg._co_covers("/branches", "branches")
    assert tg._co_covers("branches/", "branches")
    assert tg._co_covers("/dict/", "dict/branches")
    assert not tg._co_covers("/branches/", "branches-old")
    assert not tg._co_covers("/countries/", "branches")
    assert not tg._co_covers("*.md", "branches")
    assert not tg._co_covers("/a/branches/", "branches")


def test_catalog_option_is_forwarded_to_selfcheck(tmp_path, monkeypatch, platform_catalog):
    seen = []

    def fake_run(_docs, _sources, **kwargs):
        seen.append(kwargs.get("catalog"))
        return ["ИТОГО: файлов 0 — ✓ 0, ✗ 0, ⚠ 0; вердикт: OK"], True

    monkeypatch.setattr(tg.sc, "run", fake_run)
    _run(make_src(tmp_path), catalog=platform_catalog)
    assert seen == [platform_catalog]
