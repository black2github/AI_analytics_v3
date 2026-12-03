# tests/test_extint_registry.py
"""extint_registry --check (срез С3.1, решение Д-44): реестры docs-external-contracts —
README папок АС, корневой реестр систем, поля шапки карточек, адреса потребителей."""
from pathlib import Path

from app.scripts.CI import extint_registry as er

HEAD = "https://gitlab.gboteam.ru/EAN/docs-svc/-/blob/HEAD/srs/contract-call/external/call-ext-001-x.md"


def w(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def card(i: str, title: str = "Операция", kind: str = "operation", channel: str = "rest",
         sync: str = "sync", consumer: str = HEAD, extra_fm: str = "") -> str:
    fm = f"id: {i}\ntitle: '{title}'\ntype: external-integration\n"
    fm += f"kind: {kind}\n" if kind else ""
    fm += f"channel: {channel}\n" if channel else ""
    fm += f"sync: {sync}\n" if sync else ""
    return (f"---\n{fm}{extra_fm}---\n\n# {i}. {title}\n\n## 1. Краткое описание\n\nТекст.\n\n"
            "## Потребители\n\n| Сервис (`code` каталога) | Локальный ID | Карточка вызова |\n|---|---|---|\n"
            f"| svc | CALL-EXT-001 | [CALL-EXT-001. Вызов]({consumer}) |\n")


def readme(as_code: str, ops: list, messages: list = (), commons: list = ()) -> str:
    out = (f"---\nid: EXTINT-{as_code}-000\ntitle: 'АС — базовые контракты внешней АС'\n"
           "type: external-integration-registry\n---\n\n# Заголовок\n\nНазначение.\n\n"
           "## О системе\n\n| Поле | Значение |\n|---|---|\n| Система | АС |\n\n"
           "## Операции\n\n| ID | Название | Канал | Синхронность | Карточка |\n|---|---|---|---|---|\n")
    out += "".join(f"| {i} | {t} | {ch} | {s} | [{f}]({f}) |\n" for i, t, ch, s, f in ops)
    for title, rows in (("Сообщения и файлы", messages), ("Общие форматы и коды", commons)):
        if rows:
            out += f"\n## {title}\n\n| ID | Название | Канал | Карточка |\n|---|---|---|---|\n"
            out += "".join(f"| {i} | {t} | {ch} | [{f}]({f}) |\n" for i, t, ch, f in rows)
    return out


def root(rows: list) -> str:
    return ("# Внешние интеграции\n\n## Реестр систем\n\n| Система | Папка | README | Карточек |\n"
            "|---|---|---|---|\n" + "".join(f"| {s} | [`{p}/`]({p}/) | [README]({p}/README.md) | {n} |\n"
                                             for s, p, n in rows))


def clean_repo(tmp_path: Path) -> Path:
    """Чистая папка АС: две операции и сообщение, README и корневой реестр по шаблону."""
    repo = tmp_path / "repo"
    w(repo / "abc/extint-abc-001-op.md", card("EXTINT-ABC-001", "Операция один"))
    w(repo / "abc/extint-abc-002-op.md", card("EXTINT-ABC-002", "Операция два", channel="suv", sync="async"))
    w(repo / "abc/extint-abc-003-fmt.md", card("EXTINT-ABC-003", "Формат", kind="message", channel="kafka", sync=""))
    w(repo / "abc/README.md", readme("ABC", [
        ("EXTINT-ABC-002", "Операция два", "СУВ", "async", "extint-abc-002-op.md"),
        ("EXTINT-ABC-001", "Операция один", "REST", "sync", "extint-abc-001-op.md")],
        [("EXTINT-ABC-003", "Формат", "Kafka/СИП", "extint-abc-003-fmt.md")]))
    w(repo / "README.md", root([("АС АБЦ", "abc", 3)]))
    return repo


def text(repo: Path) -> str:
    lines, _bad = er.check(repo, limit=0)
    return "\n".join(lines)


# ---------------------------------------------------------------- несрабатывание

def test_clean_folder_silent(tmp_path):
    lines, bad = er.check(clean_repo(tmp_path), limit=0)
    assert not bad, lines
    assert lines[-2] == "✓ реестры и шапки карточек сходятся", lines


def test_message_and_common_without_sync_silent(tmp_path):
    """Несрабатывание: у message и common sync не указывается — это не ⚠."""
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-004-codes.md", card("EXTINT-ABC-004", "Коды ошибок", kind="common", channel="rest", sync=""))
    w(repo / "abc/README.md", (repo / "abc/README.md").read_text(encoding="utf-8")
      + "\n## Общие форматы и коды\n\n| ID | Название | Канал | Карточка |\n|---|---|---|---|\n"
        "| EXTINT-ABC-004 | Коды ошибок | REST | [extint-abc-004-codes.md](extint-abc-004-codes.md) |\n")
    w(repo / "README.md", root([("АС АБЦ", "abc", 4)]))
    lines, bad = er.check(repo, limit=0)
    assert not bad, lines


def test_sync_on_message_or_common_warned(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-003-fmt.md", card("EXTINT-ABC-003", "Формат", kind="message", channel="kafka", sync="async"))
    t = text(repo)
    assert "у message или common указан sync" in t and "abc/extint-abc-003-fmt.md: message" in t, t


def test_card_in_wrong_table_by_kind(tmp_path):
    """common-карточка в таблице «Сообщения и файлы» — строка не в той таблице."""
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-003-fmt.md", card("EXTINT-ABC-003", "Формат", kind="common", channel="kafka", sync=""))
    t = text(repo)
    assert "строка не в той таблице по kind" in t and "kind common, строка в «Сообщения и файлы»" in t, t


def test_channel_subdirectory_with_own_readme_silent(tmp_path):
    """Криптомодуль: карточки в подкаталоге канала, README канала по шаблону, README
    папки АС ручной и ссылается на README канала."""
    repo = clean_repo(tmp_path)
    w(repo / "cm/http/extint-cm-001-sign.md", card("EXTINT-CM-001", "Подпись"))
    w(repo / "cm/http/README.md", readme("CM", [("EXTINT-CM-001", "Подпись", "REST", "sync",
                                                 "extint-cm-001-sign.md")]))
    w(repo / "cm/README.md", "# Криптомодуль\n\nКаналы: [HTTP](http/README.md).\n")
    w(repo / "README.md", root([("АС АБЦ", "abc", 3), ("Криптомодуль", "cm", 1)]))
    lines, bad = er.check(repo, limit=0)
    assert not bad, lines


def test_consumer_without_call_card_silent(tmp_path):
    """Отступление ЦР (KHD-001): карточки вызова нет — локальный ID «—», ссылка на документ-
    инициатор на HEAD, в тексте ссылки экранированные скобки."""
    repo = clean_repo(tmp_path)
    fun = "https://gitlab.gboteam.ru/EAN/docs-svc/-/blob/HEAD/svc/srs/shared/function/system/fun-svc-01-x.md"
    c = card("EXTINT-ABC-001", "Операция один").replace(
        f"| svc | CALL-EXT-001 | [CALL-EXT-001. Вызов]({HEAD}) |",
        f"| svc | — (карточки вызова нет; вызов из FUN-SVC-01) | [FUN-SVC-01. \\[СВК\\] Система. Функция]({fun}) |")
    assert "FUN-SVC-01" in c
    w(repo / "abc/extint-abc-001-op.md", c)
    lines, bad = er.check(repo, limit=0)
    assert not bad, lines


# ---------------------------------------------------------------- срабатывание

def test_duplicate_id(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-001-other.md", card("EXTINT-ABC-001", "Другая"))
    t = text(repo)
    assert "дубль id" in t and "extint-abc-001-op.md, abc/extint-abc-001-other.md" in t, t


def test_same_method_name_in_one_as(tmp_path):
    # живой дубль EXTINT-F1-026 = F1-029 (решение владельца 01.11: общий базовый — один на метод);
    # сравнение без регистра, вида кавычек и лишних пробелов
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-004-op.md", card("EXTINT-ABC-004", "операция  один."))
    t = text(repo)
    assert "одинаковое название метода в одной АС" in t, t
    assert "abc: EXTINT-ABC-001, EXTINT-ABC-004 — «Операция один»" in t, t


def test_same_method_name_quote_kinds(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-001-op.md", card("EXTINT-ABC-001", 'Представление «Карты»'))
    w(repo / "abc/extint-abc-004-op.md", card("EXTINT-ABC-004", 'Представление "Карты"'))
    assert "EXTINT-ABC-001, EXTINT-ABC-004" in text(repo)


def test_same_method_name_in_different_as_silent(tmp_path):
    # НЕсрабатывание: одинаковое название в разных АС — не дубль
    repo = clean_repo(tmp_path)
    w(repo / "xyz/extint-xyz-001-op.md", card("EXTINT-XYZ-001", "Операция один"))
    assert "одинаковое название метода" not in text(repo)


def test_different_method_names_silent(tmp_path):
    # НЕсрабатывание: чистая папка АС (разные названия) — без строки
    assert "одинаковое название метода" not in text(clean_repo(tmp_path))


def test_id_differs_from_file_name(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-001-op.md", card("EXTINT-ABC-009", "Операция один"))
    t = text(repo)
    assert "id EXTINT-ABC-009, по имени файла и папке — EXTINT-ABC-001" in t, t


def test_channel_outside_dictionary(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-001-op.md", card("EXTINT-ABC-001", "Операция один", channel="grpc"))
    t = text(repo)
    assert "значение вне словаря шаблона" in t and "abc/extint-abc-001-op.md: grpc" in t, t
    assert "канал в README «REST», в карточке «—»" in t, t


def test_no_readme(tmp_path):
    repo = clean_repo(tmp_path)
    (repo / "abc/README.md").unlink()
    t = text(repo)
    assert "нет README.md каталога карточек ×1" in t and "abc/ (карточек 3)" in t, t


def test_readme_row_without_file(tmp_path):
    repo = clean_repo(tmp_path)
    (repo / "abc/extint-abc-002-op.md").unlink()
    w(repo / "README.md", root([("АС АБЦ", "abc", 2)]))
    t = text(repo)
    assert "строка README без файла" in t and "EXTINT-ABC-002 → extint-abc-002-op.md" in t, t


def test_consumer_address_on_master(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-001-op.md", card("EXTINT-ABC-001", "Операция один",
                                              consumer=HEAD.replace("/HEAD/", "/master/")))
    t = text(repo)
    assert "не на /-/blob/HEAD/" in t and "abc/extint-abc-001-op.md: /-/blob/master/ ×1" in t, t


def test_conflict_marker(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "README.md", root([("АС АБЦ", "abc", 3)]) + "<<<<<<< HEAD\nстрока\n=======\nдругая\n>>>>>>> ветка\n")
    lines, bad = er.check(repo, limit=0)
    t = "\n".join(lines)
    assert bad and "✗ маркер конфликта слияния ×2" in t, t


def test_broken_frontmatter(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-001-op.md", "---\nid: EXTINT-ABC-001\ntitle: 'Без закрытия'\n\n# Текст\n")
    t = text(repo)
    assert "✗ шапка карточки не закрыта или отсутствует" in t and "abc/extint-abc-001-op.md" in t, t


# ---------------------------------------------------------------- случаи живого прогона

def test_link_text_with_brackets_and_bare_url_are_read(tmp_path):
    """Ссылка «[CALL-EXT-001. [КК] …](…)» и голый URL в ячейке — адреса видны."""
    repo = clean_repo(tmp_path)
    c = card("EXTINT-ABC-001", "Операция один").replace(
        f"[CALL-EXT-001. Вызов]({HEAD})", "[CALL-EXT-001. [КК] Вызов](" + HEAD.replace("/HEAD/", "/trunk/") + ")")
    c += "| svc2 | CALL-EXT-002 | " + HEAD.replace("/HEAD/", "/master/") + " |\n"
    w(repo / "abc/extint-abc-001-op.md", c)
    t = text(repo)
    assert "abc/extint-abc-001-op.md: /-/blob/master/ ×1, /-/blob/trunk/ ×1" in t, t


def test_readme_not_by_template_single_line_no_table_checks(tmp_path):
    """README не по шаблону — одна строка, построчная сверка не выполняется."""
    repo = clean_repo(tmp_path)
    w(repo / "abc/README.md", "# АС АБЦ\n\n| Карточка | Описание |\n|---|---|\n| x | y |\n")
    t = text(repo)
    assert "README не по шаблону" in t and "abc/README.md" in t, t
    assert "карточки нет в таблицах README" not in t, t


# ---------------------------------------------------------------- --write (С3.2)

def test_write_keeps_manual_sections_and_adds_missing_card(tmp_path):
    """Несрабатывание по ручному: «О системе», текст раздела и «Примеры обмена» — байт в байт."""
    repo = clean_repo(tmp_path)
    rd = repo / "abc/README.md"
    t = rd.read_text(encoding="utf-8").replace(
        "| Система | АС |", "| Система | АС АБЦ, владелец — банк |\n| Каналы | REST и СУВ |").replace(
        "## Операции\n\n", "## Операции\n\nРучной абзац раздела.\n\n") + "\n## Примеры обмена\n\nРучной текст.\n"
    rd.write_text(t, encoding="utf-8")
    w(repo / "abc/extint-abc-004-new.md", card("EXTINT-ABC-004", "Новая операция", channel="mq"))
    w(repo / "README.md", root([("АС АБЦ", "abc", 4)]))
    report, code = er.write(repo)
    assert code == 0, report
    new = rd.read_text(encoding="utf-8")
    for keep in ("| Система | АС АБЦ, владелец — банк |", "| Каналы | REST и СУВ |", "Ручной абзац раздела.",
                 "## Примеры обмена\n\nРучной текст.", "Назначение."):
        assert keep in new, keep
    assert "EXTINT-ABC-004" in new and "| MQ " in new, new
    lines, bad = er.check(repo, limit=0)
    assert not bad, lines


def test_write_orders_by_channel_then_number_and_is_idempotent(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-005-dup.md", card("EXTINT-ABC-001", "Дубль", channel="rest"))
    w(repo / "README.md", root([("АС АБЦ", "abc", 4)]))
    report, code = er.write(repo)
    assert code == 0, report
    ops = (repo / "abc/README.md").read_text(encoding="utf-8").split("## Операции")[1].split("## Сообщения и файлы")[0]
    ids = [ln.split("|")[1].strip() for ln in ops.splitlines() if ln.startswith("| EXTINT")]
    assert ids == ["EXTINT-ABC-002", "EXTINT-ABC-001", "EXTINT-ABC-001"], ids   # СУВ раньше REST; дубль — обе
    rd = repo / "abc/README.md"
    before, mtime = rd.read_bytes(), rd.stat().st_mtime_ns
    report, code = er.write(repo)
    assert code == 0 and "не перезаписаны" in report[-1], report
    assert rd.read_bytes() == before and rd.stat().st_mtime_ns == mtime


def test_db_channel_in_dictionary_after_otsgds(tmp_path):
    """Канал db («БД»: представление БД, DBLink) — решение владельца 19.10 (С4, карточки !37); без ⚠, после ОТСГДС."""
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-007-view.md", card("EXTINT-ABC-007", "Представление БД", channel="db"))
    w(repo / "abc/extint-abc-008-otsgds.md", card("EXTINT-ABC-008", "Сообщение ОТСГДС", channel="otsgds", sync="async"))
    w(repo / "README.md", root([("АС АБЦ", "abc", 4)]))
    report, code = er.write(repo)
    assert code == 0, report
    ops = (repo / "abc/README.md").read_text(encoding="utf-8").split("## Операции")[1]
    rows = [[c.strip() for c in ln.split("|")[1:4]] for ln in ops.splitlines() if ln.startswith("| EXTINT")]
    ids = [r[0] for r in rows]
    assert ids.index("EXTINT-ABC-008") < ids.index("EXTINT-ABC-007"), rows
    assert [r[2] for r in rows if r[0] == "EXTINT-ABC-007"] == ["БД"], rows
    lines, bad = er.check(repo, limit=0)
    assert not bad, lines


def test_soap_and_otsgds_channels_in_dictionary_order(tmp_path):
    """Словарь после решений 18.10: soap после REST, otsgds после MQ; оба — без ⚠."""
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-004-soap.md", card("EXTINT-ABC-004", "SOAP-метод", channel="soap"))
    w(repo / "abc/extint-abc-005-otsgds.md", card("EXTINT-ABC-005", "Сообщение ОТСГДС", channel="otsgds",
                                                  sync="async"))
    w(repo / "abc/extint-abc-006-mq.md", card("EXTINT-ABC-006", "Сообщение MQ", channel="mq", sync="async"))
    w(repo / "README.md", root([("АС АБЦ", "abc", 6)]))
    report, code = er.write(repo)
    assert code == 0, report
    ops = (repo / "abc/README.md").read_text(encoding="utf-8").split("## Операции")[1].split("## Сообщения и файлы")[0]
    rows = [[c.strip() for c in ln.split("|")[1:4]] for ln in ops.splitlines() if ln.startswith("| EXTINT")]
    assert [r[0] for r in rows] == ["EXTINT-ABC-002", "EXTINT-ABC-001", "EXTINT-ABC-004",
                                    "EXTINT-ABC-006", "EXTINT-ABC-005"], rows   # СУВ, REST, SOAP, MQ, ОТСГДС
    assert rows[2][2] == "SOAP" and rows[4][2] == "ОТСГДС", rows
    lines, bad = er.check(repo, limit=0)
    assert not bad, lines


def test_write_creates_readme_by_template(tmp_path):
    repo = clean_repo(tmp_path)
    (repo / "abc/README.md").unlink()
    (repo / "abc/examples").mkdir()
    report, code = er.write(repo)
    assert code == 0 and "создано по шаблону ×1" in "\n".join(report), report
    new = (repo / "abc/README.md").read_text(encoding="utf-8")
    assert new.startswith("---\nid: EXTINT-ABC-000\ntitle: 'АС АБЦ — базовые контракты внешней АС'\n"), new
    assert "Назначение АС: в источниках не задано." in new and "[examples/](examples/)" in new, new
    assert "## Сообщения и файлы" in new and "## Общие форматы и коды" not in new and "Вложения" not in new, new
    # шапка-указатель — дословно по шаблону канона
    assert "Здесь — базовые контракты АС АБЦ: операции, сообщения и общие форматы с параметрами, кодами\n" in new, new
    lines, bad = er.check(repo, limit=0)
    assert not bad, lines


def test_write_creates_readme_without_examples_directory(tmp_path):
    repo = clean_repo(tmp_path)
    (repo / "abc/README.md").unlink()
    er.write(repo)
    new = (repo / "abc/README.md").read_text(encoding="utf-8")
    assert "| Примеры         | —" in new, new
    assert new.endswith("## Примеры обмена\n\nПримеров обмена нет: каталога `examples/` в папке нет.\n"), new
    assert "[`examples/`](examples/)" not in new, new


def test_write_refuses_readme_not_by_template_and_row_without_file(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "xyz/extint-xyz-001-op.md", card("EXTINT-XYZ-001", "Операция"))
    w(repo / "xyz/README.md", "# XYZ\n\n| Карточка | Описание |\n|---|---|\n| x | y |\n")
    (repo / "abc/extint-abc-002-op.md").unlink()
    before_x, before_a = (repo / "xyz/README.md").read_bytes(), (repo / "abc/README.md").read_bytes()
    report, code = er.write(repo)
    t = "\n".join(report)
    assert code == 2 and "xyz/README.md: README не по шаблону" in t, t
    assert "abc/README.md: строка «Операции» без файла: EXTINT-ABC-002" in t, t
    assert (repo / "xyz/README.md").read_bytes() == before_x
    assert (repo / "abc/README.md").read_bytes() == before_a


def test_write_refuses_directory_with_card_without_kind(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-004-nokind.md", card("EXTINT-ABC-004", "Без вида", kind=""))
    before = (repo / "abc/README.md").read_bytes()
    report, code = er.write(repo)
    assert code == 2 and "нет kind или вне operation | message | common ×1: extint-abc-004-nokind.md" in "\n".join(report), report
    assert (repo / "abc/README.md").read_bytes() == before


def test_write_root_registry_counts_and_names_kept(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "README.md", "# Внешние интеграции\n\nВводный текст.\n\n" + root([("Ручное имя АБЦ", "abc", 1)]).split("\n", 2)[2]
      + "\n## Прочее\n\nХвост.\n")
    w(repo / "new/extint-new-001-op.md", card("EXTINT-NEW-001", "Операция"))
    report, code = er.write(repo)
    assert code == 0, report
    t = (repo / "README.md").read_text(encoding="utf-8")
    assert "Вводный текст." in t and "## Прочее\n\nХвост." in t, t
    assert "| Ручное имя АБЦ | [`abc/`](abc/) | [README](abc/README.md) | 3 " in t, t
    assert "[`new/`](new/)" in t and "| 1 " in t.split("[`new/`](new/)")[1].split("\n")[0], t
    lines, bad = er.check(repo, limit=0)
    assert not bad, lines


def test_write_root_without_section_untouched(tmp_path):
    repo = clean_repo(tmp_path)
    w(repo / "README.md", "# Внешние интеграции\n\n## Реестр\n\nстарый реестр карточек\n")
    before = (repo / "README.md").read_bytes()
    report, code = er.write(repo)
    assert code == 0 and "реестр систем не пересобран" in "\n".join(report), report
    assert (repo / "README.md").read_bytes() == before


def test_write_keeps_crlf_and_bom(tmp_path):
    repo = clean_repo(tmp_path)
    rd = repo / "abc/README.md"
    rd.write_bytes(b"\xef\xbb\xbf" + rd.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    w(repo / "abc/extint-abc-004-new.md", card("EXTINT-ABC-004", "Новая", channel="file"))
    w(repo / "README.md", root([("АС АБЦ", "abc", 4)]))
    report, code = er.write(repo)
    assert code == 0, report
    b = rd.read_bytes()
    assert b.startswith(b"\xef\xbb\xbf") and b.count(b"\n") == b.count(b"\r\n"), b[:80]


def test_name_without_title_is_h1_without_id_and_warned(tmp_path):
    """Пересмотр развилки 7 (18.10): без title «Название» = H1 карточки без ID, ⚠ «нет title» остаётся."""
    repo = clean_repo(tmp_path)
    c = card("EXTINT-ABC-004", "ВРЕМЕННО").replace("title: 'ВРЕМЕННО'\n", "").replace(
        "# EXTINT-ABC-004. ВРЕМЕННО", "# EXTINT-ABC-004. Получение списка по H1")
    w(repo / "abc/extint-abc-004-noname.md", c)
    w(repo / "README.md", root([("АС АБЦ", "abc", 4)]))
    report, code = er.write(repo)
    assert code == 0, report
    rd = (repo / "abc/README.md").read_text(encoding="utf-8")
    row = next(ln for ln in rd.splitlines() if ln.startswith("| EXTINT-ABC-004"))
    assert "| Получение списка по H1 " in row and "ВРЕМЕННО" not in row, row
    lines, bad = er.check(repo, limit=0)
    t = "\n".join(lines)
    assert bad and "нет title (в реестре — H1 карточки без ID) ×1" in t, t
    assert "строка README расходится" not in t, t


def test_write_inserts_message_and_common_sections_in_template_order(tmp_path):
    """README только с «Операциями»: --write вставляет «Сообщения и файлы», затем «Общие форматы и коды»
    после «Операций» и перед ручным «Примеры обмена»; при создании README порядок тот же."""
    repo = clean_repo(tmp_path)
    w(repo / "abc/README.md", readme("ABC", [
        ("EXTINT-ABC-002", "Операция два", "СУВ", "async", "extint-abc-002-op.md"),
        ("EXTINT-ABC-001", "Операция один", "REST", "sync", "extint-abc-001-op.md")])
      + "\n## Примеры обмена\n\nРучной текст.\n")
    w(repo / "abc/extint-abc-004-codes.md", card("EXTINT-ABC-004", "Коды ошибок", kind="common", channel="rest", sync=""))
    w(repo / "README.md", root([("АС АБЦ", "abc", 4)]))
    report, code = er.write(repo)
    assert code == 0, report
    t = (repo / "abc/README.md").read_text(encoding="utf-8")
    pos = [t.index(h) for h in ("## Операции", "## Сообщения и файлы", "## Общие форматы и коды", "## Примеры обмена")]
    assert pos == sorted(pos), pos
    assert "Ручной текст." in t and "Односторонний обмен:" in t and "Общее для операций АС" in t, t
    lines, bad = er.check(repo, limit=0)
    assert not bad, lines
    (repo / "abc/README.md").unlink()
    report, code = er.write(repo)
    t = (repo / "abc/README.md").read_text(encoding="utf-8")
    pos = [t.index(h) for h in ("## Операции", "## Сообщения и файлы", "## Общие форматы и коды", "## Примеры обмена")]
    assert code == 0 and pos == sorted(pos), (report, pos)


# ---------------------------------------------------------------- режим одной папки (--as)

def two_as_repo(tmp_path: Path) -> Path:
    """Две папки АС. `abc` — своя: новая карточка 004 без строки в README. `xyz` — чужая: её README
    и строка корневого реестра расходятся с карточками (как реестры trunk на 02.12.2026)."""
    repo = clean_repo(tmp_path)
    w(repo / "abc/extint-abc-004-new.md", card("EXTINT-ABC-004", "Новая операция"))
    w(repo / "xyz/extint-xyz-001-op.md", card("EXTINT-XYZ-001", "Чужая операция", channel="kafka", sync="async"))
    w(repo / "xyz/extint-xyz-002-op.md", card("EXTINT-XYZ-002", "Чужая вторая"))
    w(repo / "xyz/README.md", readme("XYZ", [
        ("EXTINT-XYZ-001", "Прежнее название", "kafka", "async", "extint-xyz-001-op.md")]))
    w(repo / "README.md", "# Внешние интеграции\n\n## Реестр систем\n\n" + "\n".join(er.aligned(
        er.ROOT_COLS, [["АС АБЦ", "[`abc/`](abc/)", "[README](abc/README.md)", "3"],
                       ["АС Икс", "[`xyz/`](xyz/)", "[README](xyz/README.md)", "7"]])) + "\n\n## Прочее\n\nХвост.\n")
    return repo


def test_write_one_folder_leaves_other_folders_bytes(tmp_path):
    """Главный случай: чужой README и чужая строка корневого реестра расходятся с карточками —
    в режиме одной папки они остаются байт в байт, своя папка пересобрана."""
    repo = two_as_repo(tmp_path)
    foreign = (repo / "xyz/README.md").read_bytes()
    root_before = (repo / "README.md").read_text(encoding="utf-8").split("\n")
    report, code = er.write(repo, "abc")
    assert code == 0, report
    assert report[0].startswith("i режим одной папки: abc/"), report
    assert (repo / "xyz/README.md").read_bytes() == foreign
    assert "extint-abc-004-new.md" in (repo / "abc/README.md").read_text(encoding="utf-8")
    root_after = (repo / "README.md").read_text(encoding="utf-8").split("\n")
    changed = [(a, b) for a, b in zip(root_before, root_after) if a != b]
    assert len(root_before) == len(root_after) and len(changed) == 1, changed
    assert "[`abc/`](abc/)" in changed[0][1] and "| 4 " in changed[0][1], changed
    assert any("[`xyz/`](xyz/)" in ln and "| 7 " in ln for ln in root_after), root_after
    assert "xyz" not in "\n".join(report), report


def test_write_whole_repo_still_rebuilds_all_folders(tmp_path):
    """Ограничитель: без --as поведение прежнее — пересобираются все папки и все строки корня."""
    repo = two_as_repo(tmp_path)
    report, code = er.write(repo)
    assert code == 0, report
    assert "extint-xyz-002-op.md" in (repo / "xyz/README.md").read_text(encoding="utf-8")
    t = (repo / "README.md").read_text(encoding="utf-8")
    assert any("[`xyz/`](xyz/)" in ln and "| 2 " in ln for ln in t.split("\n")), t


def test_write_one_folder_is_idempotent(tmp_path):
    repo = two_as_repo(tmp_path)
    er.write(repo, "abc")
    snap = {p: p.read_bytes() for p in repo.rglob("*.md")}
    report, code = er.write(repo, "abc")
    assert code == 0 and "файлы не перезаписаны" in "\n".join(report), report
    assert all(p.read_bytes() == b for p, b in snap.items())


def test_write_one_folder_inserts_missing_root_row_in_folder_order(tmp_path):
    """Новая папка АС: строки в корневом реестре нет — вставляется по порядку имён папок,
    README создаётся по шаблону; чужие строки не меняются."""
    repo = two_as_repo(tmp_path)
    w(repo / "mid/extint-mid-001-op.md", card("EXTINT-MID-001", "Операция"))
    before = (repo / "README.md").read_text(encoding="utf-8").split("\n")
    report, code = er.write(repo, "mid")
    assert code == 0, report
    assert (repo / "mid/README.md").is_file()
    after = (repo / "README.md").read_text(encoding="utf-8").split("\n")
    added = [ln for ln in after if ln not in before]
    assert len(after) == len(before) + 1 and len(added) == 1, added
    assert "[`mid/`](mid/)" in added[0] and "[README](mid/README.md)" in added[0] and "| 1 " in added[0], added
    order = [ln.split("[`")[1].split("/")[0] for ln in after if "[`" in ln]
    assert order == ["abc", "mid", "xyz"], order
    assert [ln for ln in before if ln not in after] == []


def test_write_one_folder_keeps_unaligned_foreign_rows(tmp_path):
    """Корневая таблица, набранная руками без выравнивания: чужие строки и заголовок — как были."""
    repo = two_as_repo(tmp_path)
    w(repo / "README.md", root([("Ручное имя АБЦ", "abc", 1), ("АС Икс", "xyz", 7)]))
    before = (repo / "README.md").read_text(encoding="utf-8").split("\n")
    report, code = er.write(repo, "abc")
    assert code == 0, report
    after = (repo / "README.md").read_text(encoding="utf-8").split("\n")
    changed = [(a, b) for a, b in zip(before, after) if a != b]
    assert len(changed) == 1 and "Ручное имя АБЦ" in changed[0][1] and "| 4 " in changed[0][1], changed


def test_write_one_folder_keeps_crlf_of_root(tmp_path):
    repo = two_as_repo(tmp_path)
    rd = repo / "README.md"
    rd.write_bytes(rd.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    report, code = er.write(repo, "abc")
    assert code == 0, report
    b = rd.read_bytes()
    assert b.count(b"\n") == b.count(b"\r\n") and b"| 4 " in b, b[:120]


def test_write_one_folder_ignores_foreign_root_row_without_folder(tmp_path):
    """Чужая строка корня без папки в полном режиме — отказ; в режиме одной папки это не её дело."""
    repo = two_as_repo(tmp_path)
    t = (repo / "README.md").read_text(encoding="utf-8")
    w(repo / "README.md", t.replace("\n\n## Прочее", "\n| Снятая АС | [`gone/`](gone/) | — | 2 |\n\n## Прочее"))
    report, code = er.write(repo, "abc")
    assert code == 0, report
    assert "[`gone/`](gone/)" in (repo / "README.md").read_text(encoding="utf-8")
    _report, code_all = er.write(repo)
    assert code_all == 2


def test_check_one_folder_reports_only_its_findings(tmp_path):
    repo = two_as_repo(tmp_path)
    all_lines, bad_all = er.check(repo, limit=0)
    assert bad_all and "xyz/" in "\n".join(all_lines)
    lines, bad = er.check(repo, limit=0, only="abc")
    t = "\n".join(lines)
    assert bad and "abc/extint-abc-004-new.md" in t and "abc: карточек в реестре 3, в папке 4" in t, t
    assert "xyz" not in t, t
    assert lines[-1] == "ИТОГО (папка abc/): карточек 4; ✗ 0, ⚠ 2", lines[-1]


def test_check_one_folder_clean_after_write(tmp_path):
    """После --write --as своя папка сходится, хотя репозиторий в целом — нет."""
    repo = two_as_repo(tmp_path)
    er.write(repo, "abc")
    lines, bad = er.check(repo, limit=0, only="abc")
    assert not bad and lines[-2] == "✓ реестры и шапки карточек сходятся", lines
    assert er.check(repo, limit=0)[1]


def test_check_one_folder_sees_duplicate_id_in_other_folder(tmp_path):
    """Дубль id ищется по всему репозиторию; чужой дубль без участия своей папки не показывается."""
    repo = two_as_repo(tmp_path)
    er.write(repo)
    w(repo / "xyz/extint-xyz-003-dup.md", card("EXTINT-ABC-001", "Чужой дубль"))
    w(repo / "xyz/extint-xyz-004-a.md", card("EXTINT-XYZ-009", "Чужая пара один"))
    w(repo / "xyz/extint-xyz-005-b.md", card("EXTINT-XYZ-009", "Чужая пара два"))
    t = "\n".join(er.check(repo, limit=0, only="abc")[0])
    assert "дубль id" in t and "EXTINT-ABC-001: abc/extint-abc-001-op.md, xyz/extint-xyz-003-dup.md" in t, t
    assert "EXTINT-XYZ-009" not in t, t


def test_main_one_folder_unknown_folder_is_launch_error(tmp_path, capsys):
    repo = two_as_repo(tmp_path)
    snap = {p: p.read_bytes() for p in repo.rglob("*.md")}
    assert er.main(["--repo", str(repo), "--write", "--as", "nope"]) == 2
    assert "нет папки АС «nope»" in capsys.readouterr().out
    assert all(p.read_bytes() == b for p, b in snap.items())
    assert er.main(["--repo", str(repo), "--write", "--as", "abc/"]) == 0
    assert er.main(["--repo", str(repo), "--check", "--as", "abc"]) == 0


# ---------------------------------------------------------------- блок «Приложенные артефакты»

ATT_NOTE = "схема или спецификация структуры в files/ без блока «Приложенные артефакты»"
ATT_BLOCK = ("\n## Приложенные артефакты\n\n| Файл | Происхождение | Роль |\n|---|---|---|\n"
             "| [op.xsd](files/op.xsd) | получен от команды АС, 2026-11-27, версия 0.3 | нормативная схема (структура) |\n")


def att_repo(tmp_path: Path, body_add: str, files: dict) -> Path:
    """Чистая папка АС; к карточке 001 дописан текст body_add, в папку положены файлы."""
    repo = clean_repo(tmp_path)
    p = repo / "abc/extint-abc-001-op.md"
    w(p, p.read_text(encoding="utf-8") + body_add)
    for rel, content in files.items():
        w(repo / "abc" / rel, content)
    return repo


def test_schema_in_files_without_attachments_block_warned(tmp_path):
    """Прогон 03.12: схема владельца записана строкой «Документация», блока нет."""
    repo = att_repo(tmp_path, "\nДокументация: [op.xsd](files/op.xsd) (получена от команды АС).\n",
                    {"files/op.xsd": "<xs:schema/>"})
    t = text(repo)
    assert ATT_NOTE in t and "abc/extint-abc-001-op.md: files/op.xsd" in t, t


def test_schema_in_files_with_attachments_block_silent(tmp_path):
    """Несрабатывание: блок есть — в том числе при второй ссылке на схему из текста карточки."""
    repo = att_repo(tmp_path, "\nСтруктура — по [схеме](files/op.xsd).\n" + ATT_BLOCK, {"files/op.xsd": "<xs:schema/>"})
    lines, bad = er.check(repo, limit=0)
    assert not bad and ATT_NOTE not in "\n".join(lines), lines


def test_text_document_and_payload_in_files_silent(tmp_path):
    """Несрабатывание: текстовый документ владельца и сообщение-пример в files/ — не схема."""
    repo = att_repo(tmp_path, "\nСм. [описание](files/spec.docx), [ответ](files/answer.json), [настройки](files/conf.yaml).\n",
                    {"files/spec.docx": "docx", "files/answer.json": '{"status": 0, "gk": {"state": "ACTIVE"}}',
                     "files/conf.yaml": "host: example\nport: 8080\n"})
    assert ATT_NOTE not in text(repo)


def test_json_schema_and_openapi_in_files_warned(tmp_path):
    """JSON Schema и OpenAPI узнаются по содержимому, не по расширению."""
    repo = att_repo(tmp_path, "\nСм. [схему](files/op.schema.json) и [спецификацию](files/api.yaml).\n",
                    {"files/op.schema.json": '{"$schema": "https://json-schema.org/draft/2020-12/schema", "$defs": {}}',
                     "files/api.yaml": "openapi: 3.0.1\ninfo:\n  title: x\n"})
    t = text(repo)
    assert "abc/extint-abc-001-op.md: files/op.schema.json, files/api.yaml" in t, t
    assert er.is_schema_file(repo / "abc/files/op.schema.json") and er.is_schema_file(repo / "abc/files/api.yaml")


def test_schema_link_in_code_or_examples_silent(tmp_path):
    """Несрабатывание: ссылка в блоке кода и схема в examples/ (прежняя раскладка — отдельная задача)."""
    repo = att_repo(tmp_path, "\n```\n[op.xsd](files/op.xsd)\n```\n\nСм. [схему](examples/extint-abc-001-request.xsd).\n",
                    {"files/op.xsd": "<xs:schema/>", "examples/extint-abc-001-request.xsd": "<xs:schema/>"})
    assert ATT_NOTE not in text(repo)


def test_attachments_block_note_scoped_by_one_folder(tmp_path):
    """Режим одной папки: чужая карточка без блока в отчёт своей папки не попадает."""
    repo = two_as_repo(tmp_path)
    p = repo / "xyz/extint-xyz-001-op.md"
    w(p, p.read_text(encoding="utf-8") + "\nСм. [схему](files/x.xsd).\n")
    w(repo / "xyz/files/x.xsd", "<xs:schema/>")
    assert ATT_NOTE in "\n".join(er.check(repo, limit=0)[0])
    assert ATT_NOTE not in "\n".join(er.check(repo, limit=0, only="abc")[0])
