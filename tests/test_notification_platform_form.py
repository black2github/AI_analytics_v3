"""Событие уведомления в форме платформы AI Factory (12.12.2026; шаблон notification.md, «Новое
событие»): цитата «>» допустима в документе notification только в разделах «Сообщения нотификации»
и «Общие шаблоны сообщений»; канал события читается из заголовка «#### Канал и получатели: …» и из
жирного абзаца «**<Канал>, <Получатели>.**»; подстановки «Тема»/«Текст» сверяются с блоком
«Подстановки» (предупреждение)."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "scripts" / "CI"))
import selfcheck as sc  # noqa: E402
import transfer_gate as tg  # noqa: E402
from app.scripts.CI.kitcheck.checks.card_notification import check_notification_structure  # noqa: E402
from tests.test_transfer_gate import make_src  # noqa: E402

CHANNELS = ("| Канал и получатели           | Транспорт     |\n"
            "| ---------------------------- | ------------- |\n"
            "| СМС, пользователи Клиента    | Платформа ЭКО |\n"
            "| E-mail, пользователи Клиента | Платформа ЭКО |\n\n"
            "### Канал и получатели: СМС, пользователи Клиента\n\n"
            "**Адрес доставки:** подтверждённый номер телефона.\n\n"
            "### Канал и получатели: E-mail, пользователи Клиента\n\n"
            "**Адрес доставки:** подтверждённый E-mail.\n")

SMS = ("**СМС, пользователи Клиента.**\n\n"
       "Текст:\n\n> Заявка `<номер заявки>` исполнена.\n\n"
       "Подстановки:\n\n- `<номер заявки>` = [ENT-001 Заявка](data-model/ent-001.md).«Номер»\n\n"
       "Пример:\n\n> *Заявка 12345 исполнена.*\n")
MAIL = ("**E-mail, пользователи Клиента.**\n\n"
        "Тема:\n\n> Заявка `<номер заявки>` исполнена\n\n"
        "Текст:\n\n> Здравствуйте, `<ФИО>`! Заявка `<номер заявки>` исполнена.\n\n"
        "Подстановки:\n\n- `<ФИО>` = [ENT-002 Клиент](data-model/ent-002.md).«ФИО»\n"
        "- `<номер заявки>` = [ENT-001 Заявка](data-model/ent-001.md).«Номер»\n\n"
        "Пример:\n\n> тема — *Заявка 12345 исполнена*; текст — *Здравствуйте, Иванов И. И.! "
        "Заявка 12345 исполнена.*\n")
EVENT = ("### NTF-01.E01. Переход заявки в статус \"ISSUED\"\n\n"
         "**Место возникновения:** Шаг №3 процесса обработки заявки.\n\n" + SMS + "\n" + MAIL)


def doc(events: str = EVENT, channels: str = CHANNELS, tail: str = "", head: str = "") -> str:
    return ("---\nid: NTF-000\ntype: notification\nservice: X\ntitle: 'Нотификация'\n---\n\n"
            "# Нотификация\n\n" + head + "## Каналы и адреса доставки\n\n" + channels
            + "\n## Сообщения нотификации\n\n" + events + tail)


def ntf(text: str):
    return check_notification_structure(text)


def _warn(rep):
    return [r for r in rep if r.startswith("предупреждение:")]


# --- канал события: две формы ------------------------------------------------------------

def test_platform_form_channels_with_cards_ok():
    rep, ok = ntf(doc())
    assert ok and not _warn(rep), rep
    assert any("ключи каналов (2)" in r and "согласованы ✓" in r for r in rep)


def test_bold_channel_without_card_rejected():
    rep, ok = ntf(doc(EVENT.replace("**СМС, пользователи Клиента.**", "**Push, пользователи Клиента.**")))
    assert not ok
    assert any("без карточки" in r and "Push, пользователи Клиента" in r for r in rep), rep


def test_bold_inside_quote_text_not_channel():
    # жирное внутри цитаты текста сообщения — не канал: карточка не требуется
    ev = EVENT.replace("> Заявка `<номер заявки>` исполнена.\n",
                       "> **Внимание, клиент.**\n>\n> Заявка `<номер заявки>` исполнена.\n", 1)
    rep, ok = ntf(doc(ev))
    assert ok, rep


def test_bold_not_separate_paragraph_or_without_inner_dot_not_channel():
    for line in ("**Внимание, клиент.** Заявка исполнена.",   # не целиком жирная строка
                 "**Push, пользователи Клиента**",              # точка не внутри выделения
                 "**Push, пользователи Клиента.**\nпродолжение абзаца"):  # не отдельный абзац
        ev = EVENT.replace("**Место возникновения:**", line + "\n\n**Место возникновения:**")
        rep, ok = ntf(doc(ev))
        assert ok, (line, rep)


def test_place_of_origin_and_block_labels_not_channels():
    rep, ok = ntf(doc())
    assert ok and not any("Место возникновения" in r for r in rep)


def test_bold_outside_event_card_not_channel():
    ev = "**Push, пользователи Клиента.**\n\n" + EVENT
    rep, ok = ntf(doc(ev))
    assert ok, rep


def test_both_forms_in_one_document():
    canon = ("### NTF-01.E02. Отказ\n\n#### Канал и получатели: СМС, пользователи Клиента\n\n"
             "**Сообщение:** Заявка <номер заявки> отклонена.\n\n**Пример:** Заявка 1 отклонена.\n\n")
    rep, ok = ntf(doc(EVENT + "\n" + canon.replace("E02", "E02")))
    assert ok and not _warn(rep), rep
    bad = canon.replace("#### Канал и получатели: СМС", "#### Канал и получатели: Push")
    rep, ok = ntf(doc(EVENT + "\n" + bad))
    assert not ok and any("Push, пользователи Клиента" in r for r in rep)


def test_canon_heading_after_platform_channel_in_same_event():
    ev = EVENT + "\n#### Канал и получатели: СМС, пользователи Клиента\n\n**Сообщение:** текст\n"
    rep, ok = ntf(doc(ev))
    assert ok, rep


# --- подстановки -------------------------------------------------------------------------

def test_substitution_not_decoded_warned():
    ev = EVENT.replace("- `<ФИО>` = [ENT-002 Клиент](data-model/ent-002.md).«ФИО»\n", "")
    rep, ok = ntf(doc(ev))
    w = _warn(rep)
    assert ok and len(w) == 1, rep
    assert "NTF-01.E01, канал «E-mail, пользователи Клиента»" in w[0] and "<ФИО>" in w[0]
    assert "без расшифровки" in w[0]


def test_substitution_decoded_but_unused_warned():
    ev = EVENT.replace("> Здравствуйте, `<ФИО>`! Заявка", "> Здравствуйте! Заявка")
    rep, ok = ntf(doc(ev))
    w = _warn(rep)
    assert ok and len(w) == 1 and "которой нет в «Тема»/«Текст»: <ФИО>" in w[0], rep


def test_substitution_in_subject_counts_and_example_not():
    # подстановка только в «Теме» — расшифрована; в «Примере» угловые скобки не считаются
    ev = EVENT.replace("> *Заявка 12345 исполнена.*", "> *Заявка <12345> исполнена.*")
    rep, ok = ntf(doc(ev))
    assert ok and not _warn(rep), rep


def test_no_substitution_block_without_substitutions_silent():
    sms = ("**СМС, пользователи Клиента.**\n\nТекст:\n\n> Заявка исполнена.\n\n"
           "Пример:\n\n> *Заявка исполнена.*\n")
    rep, ok = ntf(doc("### NTF-01.E01. Событие\n\n" + sms))
    assert ok and not _warn(rep), rep


def test_canon_form_event_substitutions_not_checked():
    canon = ("### NTF-01.E01. Отказ\n\n#### Канал и получатели: СМС, пользователи Клиента\n\n"
             "**Сообщение:** Заявка <номер заявки> отклонена.\n")
    rep, ok = ntf(doc(canon))
    assert ok and not _warn(rep), rep


# --- цитата: в разделах событий и шаблонов — да, в прочих — брак ----------------------------

def _kit(tmp_path: Path, text: str) -> Path:
    src = make_src(tmp_path)
    docs = src / "docs"
    (docs / "srs").mkdir(exist_ok=True)
    # ссылки на ENT в фикстуре без карточек модели данных — текстом (иначе битые ссылки)
    text = re.sub(r"\[(ENT-\d+ [^\]]+)\]\([^)]*\)", r"\1", text)
    (docs / "srs/ntf-notification.md").write_text(text, encoding="utf-8")
    m = docs / "traceability-matrix.md"
    t = m.read_text(encoding="utf-8")
    m.write_text(t.replace("| VIS-001 |", "| NTF-000 | Нотификация | `srs/ntf-notification.md` |\n"
                                          "| VIS-001 |", 1), encoding="utf-8")
    return docs


def _bq(rep):
    return [r for r in rep if "blockquote «>»" in r]


def test_platform_event_quotes_pass_selfcheck(tmp_path):
    docs = _kit(tmp_path, doc(tail="\n## Общие шаблоны сообщений\n\n### M-01. СМС — общий\n\n"
                                   "> Общий текст.\n"))
    rep, ok = sc.run(docs, None)
    assert ok and not _bq(rep), [r for r in rep if "ntf" in r or "✗" in r]


def test_quote_in_channels_section_rejected(tmp_path):
    docs = _kit(tmp_path, doc(channels=CHANNELS + "\n> выноска в разделе каналов\n"))
    rep, ok = sc.run(docs, None)
    assert not ok and any("×1" in r for r in _bq(rep)), rep


def test_quote_before_sections_rejected(tmp_path):
    docs = _kit(tmp_path, doc(head="> вводная выноска\n\n"))
    rep, ok = sc.run(docs, None)
    assert not ok and _bq(rep)


def test_quote_in_function_still_rejected(tmp_path):
    docs = _kit(tmp_path, doc())
    f = docs / "srs/function/client/fun-cl-01-f1.md"
    f.write_text(f.read_text(encoding="utf-8").replace("\n## ", "\n> выноска\n\n## ", 1)
                 if "\n## " in f.read_text(encoding="utf-8")
                 else f.read_text(encoding="utf-8") + "\n> выноска\n", encoding="utf-8")
    rep, ok = sc.run(docs, None)
    assert not ok and _bq(rep), rep


def test_section_named_like_ntf_in_other_type_rejected(tmp_path):
    docs = _kit(tmp_path, doc())
    f = docs / "srs/function/client/fun-cl-01-f1.md"
    f.write_text(f.read_text(encoding="utf-8") + "\n## Сообщения нотификации\n\n> текст\n",
                 encoding="utf-8")
    rep, ok = sc.run(docs, None)
    assert not ok and _bq(rep), rep


# --- фикстура гейта ------------------------------------------------------------------------

def test_gate_platform_fixture_ready_and_push_without_card_rejected(tmp_path):
    src = _kit(tmp_path / "ok", doc()).parent
    lines, ready, _ = tg.run_gate(src, no_validator=True)
    ntf_x = [l for l in lines if "ntf-notification" in l and l.startswith("✗")]
    assert not ntf_x, lines
    src2 = _kit(tmp_path / "bad", doc(EVENT.replace("**СМС, пользователи Клиента.**",
                                                     "**Push, пользователи Клиента.**"))).parent
    lines2, ready2, _ = tg.run_gate(src2, no_validator=True)
    # гейт называет файл; причина — строка самопроверки
    assert not ready2 and any(l.startswith("✗") and "ntf-notification" in l for l in lines2), lines2
    rep, ok = sc.run(src2 / "docs", None)
    assert not ok and any("без карточки" in r and "Push, пользователи Клиента" in r for r in rep)
