# tests/test_attachments_trace.py
"""Сторож «вложение источника без следа в комплекте» (шаблон attachments-block.md, правило 6;
постановка прибору 2026-12-12 по замеру 12.12): при --sources у каждого вложения страницы-источника
(ссылки /download/attachments/ и файлы выгрузки по описи, без картинок) есть след — файл с тем же
именем в files/ или examples/, строка долга матрицы, открытый вопрос или строка «не переносится:
<причина>» блока «Приложенные артефакты». Имя только в тексте карточки следом не считается.
Одна строка ⚠ на комплект, перечень — в --out; вердикт не меняется."""
from pathlib import Path

from app.scripts.CI import selfcheck as sc
from app.scripts.CI.kitcheck.checks.attachments_trace import check_attachments_trace

OUT = "   · "
PID = "1000000001"
PID2 = "1000000002"


def w(p: Path, text: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def page(src: Path, pid: str, body: str) -> Path:
    return w(src / f"{pid}.md", f"---\ntitle: 'Страница {pid}'\nconfluence_page_id: {pid}\n---\n\n{body}")


def link(name: str, pid: str = PID) -> str:
    return f"[{name}](/download/attachments/{pid}/{name.replace(' ', '%20')}?version=1&api=v2)"


def card(docs: Path, rel: str, cid: str, body: str = "Текст.\n", pids: str = f"[{PID}]") -> Path:
    return w(docs / rel, f"---\nid: {cid}\ntitle: 'Карточка'\ntype: contract-call\n"
                         f"confluence_page_ids: {pids}\n---\n\n# {cid}. Карточка\n\n{body}")


def kit(tmp: Path, src_body: str, card_body: str = "Текст.\n"):
    docs, src = tmp / "docs", tmp / "sources"
    page(src, PID, src_body)
    card(docs, "abs/call-001.md", "CALL-001", card_body)
    return docs, src


def run(docs: Path, src: Path):
    idx, _ = sc.index_sources(src)
    return check_attachments_trace(docs, src, idx)


SRC = f"Спецификация: {link('Спецификация v0.7.docx')}.\n"


def test_no_trace_fires(tmp_path):
    docs, src = kit(tmp_path, SRC)
    rep = run(docs, src)
    assert rep[0].startswith("⚠ вложения источника без следа в комплекте: 1 (из них названы только "
                             "в тексте карточек: 0)")
    assert "первые: Спецификация v0.7.docx" in rep[0]
    assert rep[1] == f"{OUT}Спецификация v0.7.docx — страница {PID}; abs/call-001.md"


def test_name_only_in_card_text_still_fires(tmp_path):
    docs, src = kit(tmp_path, SRC, "Спецификация описана в файле «Спецификация v0.7.docx».\n")
    rep = run(docs, src)
    assert "1 (из них названы только в тексте карточек: 1)" in rep[0]
    assert rep[1].endswith("; названо в тексте карточки")


def test_file_in_files_dir_is_trace(tmp_path):
    docs, src = kit(tmp_path, SRC)
    w(docs / "abs/files/спецификация V0.7.DOCX", "x")   # без учёта регистра
    assert run(docs, src) == []


def test_file_in_examples_dir_is_trace(tmp_path):
    docs, src = kit(tmp_path, f"Пример: {link('request.xml')}\n")
    w(docs / "abs/examples/request.xml", "<a/>")
    assert run(docs, src) == []


def test_name_normalisation_not_applied(tmp_path):
    # нормализации пробелов и знаков нет (постановка 12.12, п. 3.3)
    docs, src = kit(tmp_path, SRC)
    w(docs / "abs/files/Спецификация_v0.7.docx", "x")
    assert run(docs, src)[0].startswith("⚠ вложения источника без следа в комплекте: 1")


def test_matrix_debt_is_trace(tmp_path):
    docs, src = kit(tmp_path, SRC)
    w(docs / "traceability-matrix.md", "# Матрица\n\n## Долги по ссылкам\n\n| ID | Долг |\n|---|---|\n"
                                       "| CALL-001 | файла «Спецификация v0.7.docx» нет в выгрузке |\n")
    assert run(docs, src) == []


DEBTS = "# Матрица\n\n## Долги по ссылкам\n\n| ID | Долг |\n|---|---|\n| CALL-001 | {} |\n"


def test_debt_name_inside_longer_name_not_trace(tmp_path):
    # граница имени: «a.xml» внутри «data.xml», «a.xml.bak», «a.xml-old» — не след
    docs, src = kit(tmp_path, f"{link('a.xml')}\n")
    for cell in ("файла data.xml нет в выгрузке", "файл a.xml.bak", "файл a.xml-old", "файл ba.xml"):
        w(docs / "traceability-matrix.md", DEBTS.format(cell))
        assert run(docs, src)[0].startswith("⚠ вложения источника без следа в комплекте: 1"), cell


def test_debt_name_with_boundaries_is_trace(tmp_path):
    docs, src = kit(tmp_path, f"{link('a.xml')}\n")
    for cell in ("файла «a.xml» нет", 'файла "a.xml" нет', "файла `a.xml` нет", "файл (a.xml) не выгружен",
                 "нет файла a.xml.", "a.xml", "нет файла a.xml. Запросить", "файлы a.xml, b.xml"):
        w(docs / "traceability-matrix.md", DEBTS.format(cell))
        assert run(docs, src) == [], cell


def test_open_question_name_boundary(tmp_path):
    docs, src = kit(tmp_path, f"{link('a.xml')}\n")
    w(docs / "open-questions.md", "## OQ-001\n\nФайл data.xml не выгружен.\n")
    assert run(docs, src)[0].startswith("⚠ вложения источника без следа в комплекте: 1")
    w(docs / "open-questions.md", "## OQ-001\n\nФайл a.xml не выгружен; см. data.xml.\n")
    assert run(docs, src) == []


def test_name_elsewhere_in_matrix_not_trace(tmp_path):
    docs, src = kit(tmp_path, SRC)
    w(docs / "traceability-matrix.md", "# Матрица\n\n## Реестр ID\n\n| ID | Файл |\n|---|---|\n"
                                       "| CALL-001 | Спецификация v0.7.docx |\n\n## Долги по ссылкам\n\n")
    assert run(docs, src)[0].startswith("⚠ вложения источника без следа")


def test_open_question_is_trace(tmp_path):
    docs, src = kit(tmp_path, SRC)
    w(docs / "open-questions.md", "# Открытые вопросы\n\n## OQ-001. Какая версия спецификации действует?\n\n"
                                  "Вложение «Спецификация v0.7.docx» не выгружено.\n")
    assert run(docs, src) == []


def test_open_question_one_level_up_is_trace(tmp_path):
    docs, src = kit(tmp_path, SRC)
    w(tmp_path / "open-questions.md", "## OQ-001\n\nСпецификация v0.7.docx — нет файла.\n")
    assert run(docs, src) == []


APPENDIX = ("## Приложенные артефакты\n\n| Файл | Происхождение | Роль |\n|---|---|---|\n"
            "| Спецификация v0.7.docx | страница 1000000001, срез prod-2026-08 | {role} |\n")


def test_not_moved_row_is_trace(tmp_path):
    docs, src = kit(tmp_path, SRC, APPENDIX.format(role="не переносится: прежняя версия, действует v0.9"))
    assert run(docs, src) == []


def test_not_moved_row_without_reason_warns(tmp_path):
    docs, src = kit(tmp_path, SRC, APPENDIX.format(role="не переносится:"))
    rep = run(docs, src)
    assert rep == ["⚠ вложения источника: abs/call-001.md: строка «не переносится» без причины после "
                   "двоеточия — Спецификация v0.7.docx (attachments-block, правило 6: причина словами "
                   "аналитика)"]


def test_appendix_row_with_link_and_other_role_not_trace(tmp_path):
    # строка со ссылкой — перенос (файл должен быть в files/); роль не «не переносится» — не след
    body = ("## Приложенные артефакты\n\n| Файл | Происхождение | Роль |\n|---|---|---|\n"
            "| [Спецификация v0.7.docx](files/x.docx) | страница 1 | не переносится: причина |\n"
            "| Спецификация v0.7.docx | страница 1 | справочный снимок |\n")
    docs, src = kit(tmp_path, SRC, body)
    assert run(docs, src)[0].startswith("⚠ вложения источника без следа в комплекте: 1 (из них названы "
                                        "только в тексте карточек: 1)")


def test_not_moved_row_outside_block_not_trace(tmp_path):
    body = ("## Прочее\n\n| Файл | Происхождение | Роль |\n|---|---|---|\n"
            "| Спецификация v0.7.docx | страница 1 | не переносится: прежняя версия |\n")
    docs, src = kit(tmp_path, SRC, body)
    assert run(docs, src)[0].startswith("⚠ вложения источника без следа")


def test_embedded_images_out_of_scope(tmp_path):
    # встраивание изображения — признак check_image_trace (по форме записи, без перечня расширений)
    body = (f'<img src="https://confluence.example/download/attachments/{PID}/image-2023-10-26.png?api=v2">\n'
            f"![](/download/attachments/{PID}/scan.JPG)\n")
    docs, src = kit(tmp_path, body)
    w(src / PID / "files" / "scan.JPG", "x")   # тот же файл в описи — тоже картинка страницы
    assert run(docs, src) == []


def test_plain_link_to_image_file_counted(tmp_path):
    # ссылка на файл-картинку обычной ссылкой — вложение: check_image_trace его не видит
    docs, src = kit(tmp_path, f"Макет: {link('макет.png')}\n")
    assert run(docs, src)[0].startswith("⚠ вложения источника без следа в комплекте: 1")


def test_image_embedded_on_other_page_not_counted_by_link(tmp_path):
    docs, src = kit(tmp_path, f"Схема: {link('схема.png')}\n")
    page(src, PID2, f"![](/download/attachments/{PID}/схема.png)\n")
    card(docs, "abs/call-002.md", "CALL-002", pids=f"[{PID2}]")
    assert run(docs, src) == []


def test_page_of_two_cards_trace_in_any(tmp_path):
    docs, src = kit(tmp_path, SRC)
    card(docs, "abs/call-002.md", "CALL-002",
         APPENDIX.format(role="не переносится: переписка, не документ"))
    assert run(docs, src) == []


def test_page_of_two_cards_without_trace_lists_both(tmp_path):
    docs, src = kit(tmp_path, SRC)
    card(docs, "abs/call-002.md", "CALL-002")
    rep = run(docs, src)
    assert rep[1] == f"{OUT}Спецификация v0.7.docx — страница {PID}; abs/call-001.md, abs/call-002.md"


def test_page_without_card_out_of_scope(tmp_path):
    docs, src = kit(tmp_path, "Текст.\n")
    page(src, PID2, f"{link('чужое.docx', PID2)}\n")
    assert run(docs, src) == []


def test_inventory_file_attachment_counted(tmp_path):
    # файл вложения выгрузки без ссылки в тексте — по описи (конвенция экспортёра: каталог страницы)
    docs, src = kit(tmp_path, "Текст.\n")
    w(src / PID / "files" / "Макет.pdf", "x")
    rep = run(docs, src)
    assert rep and rep[0].startswith("⚠ вложения источника без следа в комплекте: 1")
    assert "Макет.pdf" in rep[0]


def test_link_and_file_same_name_counted_once(tmp_path):
    docs, src = kit(tmp_path, f"{link('Макет.pdf')}\n")
    w(src / PID / "files" / "Макет.pdf", "x")
    assert run(docs, src)[0].startswith("⚠ вложения источника без следа в комплекте: 1 ")


def test_link_to_other_page_attachment_one_record(tmp_path):
    # ссылка на вложение другой страницы; та же ссылка с двух страниц комплекта — одна запись
    docs, src = kit(tmp_path, f"{link('общий.docx', '777')}\n")
    page(src, PID2, f"{link('общий.docx', '777')}\n")
    card(docs, "abs/call-002.md", "CALL-002", pids=f"[{PID2}]")
    rep = run(docs, src)
    assert rep[0].startswith("⚠ вложения источника без следа в комплекте: 1 ")
    assert rep[1] == f"{OUT}общий.docx — страница 777; abs/call-001.md, abs/call-002.md"


def test_link_in_code_block_of_source_counted(tmp_path):
    # перечень вложений — все ссылки страницы; законный неперенос задаётся только строкой блока
    docs, src = kit(tmp_path, f"```\n{link('a.xsd')}\n```\n")
    assert run(docs, src)[0].startswith("⚠ вложения источника без следа в комплекте: 1")


def test_first_names_and_out_list(tmp_path):
    names = [f"f{i}.docx" for i in range(7)]
    docs, src = kit(tmp_path, "\n".join(link(n) for n in names) + "\n")
    rep = run(docs, src)
    assert "первые: f0.docx; f1.docx; f2.docx; f3.docx; f4.docx; перечень — в --out" in rep[0]
    assert len([ln for ln in rep if ln.startswith(OUT)]) == 7


def test_without_sources_silent(tmp_path):
    docs, src = kit(tmp_path, SRC)
    assert check_attachments_trace(docs, None, {}) == []


def test_selfcheck_warning_does_not_change_verdict(tmp_path):
    docs, src = kit(tmp_path, SRC)
    rep_src, ok_src = sc.run(docs, src)
    line = [ln for ln in rep_src if "вложения источника без следа" in ln]
    assert len(line) == 1
    assert f"{OUT}Спецификация v0.7.docx — страница {PID}; abs/call-001.md" in rep_src  # перечень для --out
    # вердикт тот же, что у карточки со следом
    w(docs / "abs/files/Спецификация v0.7.docx", "x")
    rep_ok, ok_ok = sc.run(docs, src)
    assert not [ln for ln in rep_ok if "вложения источника без следа" in ln]
    assert ok_src == ok_ok


def test_selfcheck_without_sources_silent(tmp_path):
    docs, src = kit(tmp_path, SRC)
    rep, _ = sc.run(docs, None)
    assert not [ln for ln in rep if "вложения источника" in ln]


def test_transfer_gate_carries_warning_not_blocker(tmp_path):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_transfer_gate as ttg  # noqa: E402 — сборка комплекта и прогон гейта

    def gate(root: Path, body: str):
        src = ttg.make_src(root)
        page(src / "sources/confluence", PID, SRC)
        card(src / "docs", "srs/contract-call/call-001.md", "CALL-001", body)
        lines, ready, _ = ttg._run(src, sources=src / "sources/confluence")
        return [l for l in lines if "вложения источника" in l], ready

    got, ready = gate(tmp_path / "a", "Текст.\n")
    assert got and got[0].startswith("⚠ [ПРИБОР] вложения источника без следа в комплекте: 1 ")
    assert not any(l.startswith("✗") for l in got)
    got2, ready2 = gate(tmp_path / "b", APPENDIX.format(role="не переносится: прежняя версия"))
    assert got2 == []
    assert ready == ready2   # готовность решают другие проверки, сторож блокером не становится
