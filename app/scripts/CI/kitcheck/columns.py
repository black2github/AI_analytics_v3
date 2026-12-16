# app/scripts/CI/kitcheck/columns.py
"""Валидаторы колонок (роли «путь», «тип», «обязательность», «кардинальность»), общие для
нормализатора таблиц и проверок карточки.

Перенесено из `normalize_tables.py` дословно (Д-50, 2026-10-30); `normalize_tables`
сохраняет прежние имена."""
import html as _stdhtml
import re
from typing import Dict, List, Optional, Tuple
from .html import _BR_RE, _norm_cell, _plain, _title_key
from .md import SILENT_FORMULA, norm_rule_notation


# Валидаторы колонок: подпись — (имя_роли, распознаватель заголовка, проверка значения).
# разделитель диапазона в источниках встречается и как «..», и как «-»
_CARDINALITY_RE = re.compile(r"^\[\s*\d+\s*(([.]{2}|-)\s*(\d+|[*]|[nNмМ]))?\s*\]$")
_PATH_RE = re.compile("^[\\w@\\[\\]{}().*/:#=+«»'\"-]+$", re.UNICODE)
_SENTENCE_RE = re.compile(r"[а-яё]+\s+[а-яё]+\s+[а-яё]+", re.IGNORECASE)
# ярлык markdown-ссылки чистовика «[ENT-010 Название](…)»: ID перед названием
# (как _LINK_TEXT_ID_RE в checks/card_source.py)
_LINK_ID_PREFIX_RE = re.compile(r"\[(?:[A-Z][A-Z0-9]*-)+\d{2,3}(?:\.\d+)*\s+(?=\S)")


_TYPE_TOKENS = {
    "string", "int", "integer", "long", "boolean", "bool", "guid", "uuid",
    "date", "datetime", "time", "decimal", "double", "float", "number",
    "varchar", "text", "blob", "clob", "base64", "xml", "json",
    "строка", "число", "дата", "логический", "контейнер", "блок",
}


def _is_silent_formula(v: str) -> bool:
    """Ячейка — ровно формула пробела источника «в постановке не задано» (регистр первой
    буквы и разметка жирным/курсивом не важны). Хвост «…, см. п. 3» формулой не считается."""
    v = _plain(v).strip()
    return v[:1].lower() + v[1:] == SILENT_FORMULA


def _looks_like_obligation(v: str) -> bool:
    # О/Н/У в кириллице и латинские омоглифы O/H/Y; «Да/Нет/Усл.» (словарь
    # карточек, режим --check); прочерк; пусто. Расширение по нотации
    # эталона docs-account-opening-request (разбор ✗ эталона 2026-08-21):
    # «обязателен»/«необязателен» и «Да/Нет (вход|исход)» — направление
    # параметра автор пишет в скобках той же ячейки. Строгий якорь
    # раскроя HTML (_strict) не трогаем — он держит сетки.
    # разметка снимается (_plain): авторы КК_ВК пишут «**Да**» жирным —
    # словарь сверяется с содержимым, не с оформлением (ISS-01 2026-08-27)
    # «НМ»/«ОМ» — нотация обязательности нормативных форматов ФНС
    # (необязательный/обязательный множественный): встречается в
    # справочниках-приложениях источника, переносимых дословно.
    u = _plain(v).strip().strip(".").upper()
    if u in {"", "-", "—", "О", "Н", "У", "O", "H", "Y", "ДА", "НЕТ",
             "УСЛ", "M", "М", "НМ", "ОМ", "ОБЯЗАТЕЛЕН", "НЕОБЯЗАТЕЛЕН"}:
        return True
    if re.match(r"^(ДА|НЕТ)\s*,\s*ЕСЛИ\b", u):
        # условная обязательность авторским текстом («Да, если не
        # заполнен Адрес пребывания» — КК_ВК, ISS-01 2026-08-27)
        return True
    # словарь колонки «Обяз.» — шаблон screen-form, раздел «Реестр полей»: `Да` / `Нет` /
    # «условно — <ссылка [CTL-NNN …](…)>» (замечание ОНБ-В 68, 2026-11-07). Принимается
    # «условно» (регистр первой буквы не важен) без хвоста или с хвостом « — <что угодно>»;
    # наличие и форму ссылки в хвосте сторож колонок не проверяет — это содержание
    if re.match(r"^УСЛОВНО(?:\s+—\s+\S.*)?$", u, re.S):
        return True
    return bool(re.match(r"^(ДА|НЕТ)\s*\((ВХОД|ИСХОД)\)$", u))


def _looks_like_obligation_pair(v: str) -> bool:
    """КОМБИНИРОВАННАЯ колонка «Обязательность / Уникальность» (источники
    Корпоративных Карт; блокер COM-01 2026-08-27: «Да / Да» давало 0%
    валидности и отказ нормализатора): значение — пара токенов через «/»,
    каждый по словарю обязательности; одиночный токен тоже легален.
    Валидатор выбирается ТОЛЬКО по комбинированной шапке (оба ключа) —
    в обычной колонке «Обязательность» пара остаётся браком (защита от
    съехавших ролей). Скобочное пояснение хвостом («Да / Да<br>(код ЭФ +
    Наименование)» — автор уточняет состав ключа уникальности) валидности
    не ломает: перенос всё равно дословный, валидатор лишь узнаёт роль."""
    v = _BR_RE.sub(" ", v)
    v = re.sub(r"\([^()]*\)\s*$", "", v.strip())
    return all(_looks_like_obligation(p) for p in v.split("/"))


# Логическая кратность связей модели данных (шаблон data-model, раздел
# «Связи»): «1 : N», «1 : 1», «0..1», «N : M». Расширение словаря, а не
# замена (--check; строгий якорь разбора HTML _strict не трогаем — он
# держит раскрой сеток). Инцидент src-locks 2026-08-14: агент переписал
# шаблонную нотацию под гейт ([1..N]) — конфликт правило↔гейт.
_LOGICAL_CARD_TOKEN = r"(?:\d+|[nNмМmM*])(?:\s*\.\.\s*(?:\d+|[nNмМmM*]))?"
_LOGICAL_CARD_RE = re.compile(
    rf"^{_LOGICAL_CARD_TOKEN}(?:\s*:\s*{_LOGICAL_CARD_TOKEN})?$")


def _looks_like_cardinality(v: str) -> bool:
    v = _plain(v).strip()
    return not v or bool(_CARDINALITY_RE.match(v))


def _looks_like_cardinality_logical(v: str) -> bool:
    """Роль кратн в ТАБЛИЦЕ СВЯЗЕЙ модели данных и при нормализации
    ИСТОЧНИКА: допускает и скобочную, и логическую нотацию (КК_ВК пишет
    кратность голой: «1», «0..1», бывает жирной — разметка снимается).
    В --check таблиц параметров карточки НЕ применяется — раскавычивание
    [1] → 1 там остаётся браком (защита литералов)."""
    v = _plain(v).strip()
    return (not v or bool(_CARDINALITY_RE.match(v))
            or bool(_LOGICAL_CARD_RE.match(v)))


# Ярлык структурного ряда ЭФ-таблицы полей (протяжка в колонку
# обязательности при нормализации источника)
_STRUCT_LABEL_RE = re.compile(
    r'^(раздел|блок|вкладка|кнопка|шаг|секция)\s*["«№]', re.I)
# Ярлык без кавычек: «Блок подтверждение» (2166860586, STS-03 z03 —
# ложный отказ полноты 93.8%). Ограничитель: ≤2 слова после ключевого
# и конец строки — фраза с запятой/продолжением («Блок отображается,
# если…») ярлыком не считается
_STRUCT_LABEL_BARE_RE = re.compile(
    r'^(раздел|блок|вкладка|секция)\s+[\w«»"-]+(?:\s+[\w«»"-]+)?\s*$',
    re.I)
# Ярлык строки-блока любой длины (замечание ОНБ-В 69, 2026-11-07: «Блок выбора типа
# счёта» — четыре слова — не признавался, таблица целиком уходила в отказ). Признак по
# форме, без счёта слов: первое слово из ключевых, в значении нет знаков препинания
# (, . : ; ! ?) — фраза «Блок отображается, если…» остаётся данными; сама ячейка
# объединена (значение протянуто в ≥2 ячейки строки) или единственная непустая в строке.
_STRUCT_KW_RE = re.compile(r"^(раздел|блок|вкладка|секция)\s+\S", re.I)
_STRUCT_PUNCT_RE = re.compile(r"[,.:;!?]")


def _merged_cell(row: List[str], i: int) -> bool:
    """Ячейка i — объединённая: её значение протянуто ещё хотя бы в одну ячейку строки
    (след colspan), либо остальные ячейки строки пусты."""
    v = _norm_cell(row[i])
    if not v:
        return False
    same = sum(1 for c in row if _norm_cell(c) == v)
    return same >= 2 or all(not _norm_cell(c) for j, c in enumerate(row) if j != i)


# Отсылка вместо значения обязательности: ячейка начинается с «см.» («см. описание поля»,
# «См. описание поля 2.8 …») — автор отсылает к другому месту страницы. Объявленная
# словарная эвристика (реестр в README прибора): нормализация ИСТОЧНИКА, колонка роли
# «обязат»; ячейка не значение словаря и не брак колонки — строка ⚠ «обязательность
# отсылкой», в подсчёт валидности не входит, таблица сверяется дальше (ОНБ-В,
# 2026-11-07: ЭФ организации/ИП 94.1 % при пороге 95 % из-за одной такой ячейки).
# «Да, см. п. 3» отсылкой не считается — начинается со значения, остаётся браком словаря
_SEE_REF_RE = re.compile(r"^см\.", re.I)


def _struct_label_row(row: List[str], i: int) -> bool:
    """Строка-блок таблицы полей источника: ярлык по форме в объединённой ячейке."""
    v = _plain(row[i]).strip()
    return (bool(_STRUCT_KW_RE.match(v)) and not _STRUCT_PUNCT_RE.search(v)
            and _merged_cell(row, i))


def _is_cardinality_title(low: str) -> bool:
    """Заголовок роли кратность: «Кратность», «Крат.» — но НЕ «Краткое
    описание» (ложный матч по префиксу, справочник продуктов КК_ВК)."""
    return "кратн" in low or ("крат" in low and "кратк" not in low)


# Роль «обязательность» — по совпадению нормализованного заголовка с закрытым перечнем, не по
# подстроке «обяз» (волна Д ОНБ-В, срез 2, 2026-11-09): подстрока отдавала роль колонке
# «Сообщение об ошибке» групп контролей ОНБ-В — в её шапке пример текста «"обязательное поле"»,
# и колонкам-условиям таблиц решений («Обязателен скан контракта»).
# Перечень — заголовки шаблонов канона (_meta/templates): «Обяз.» — contract-call, function,
# internal-contracts, lib-contract, data-model, screen-form; «Обязательность» — process,
# data-model (таблица атрибутов источника «… | Обязательность | Уникальность»). Формы
# источников сверх шаблонов — только строкой реестра словарных эвристик README прибора
# (основание + числа замера); новая форма вносится туда же, не молча.
_OBL_TEMPLATE_TITLES = frozenset({"обяз", "обязательность"})
_OBL_SOURCE_TITLES = frozenset({
    "обязательность заполнения",       # ОНБ-В, ЭФ «Подтверждение номера телефона»
    "обязательность поля в реестре",   # КК_ВК, маппинг импорта реестра (источник и FUN-CL-55)
    "обязательность в блоке",          # эталон open-add-account, FUN-CL-03 (параметры URL)
    "обязательный",                    # стенд, черновик функции (шапка параметров)
    "обяз-ть",                         # УЛ, ЭФ Банка «Добавление шаблона ролей»
    "обязатель-ность",                 # КК_ЛК, модель данных (перенос слова в шапке)
})
# комбинированная шапка «Обязательность / Уникальность» (обе стороны пары — свои значения)
_OBL_PAIR_TITLES = frozenset({"обязательность/уникальность", "уникальность/обязательность"})


def obligation_title_key(title: str) -> str:
    """Заголовок → ключ сверки с перечнем обязательности: `_title_key` (снят <br>, пробелы,
    регистр), снята разметка `*`/`_`, скобочное пояснение, пробелы вокруг «/», конечные
    «.»/«:»."""
    k = re.sub(r"[*_]+", "", _title_key(title))
    k = re.sub(r"\([^()]*\)", " ", k)
    k = re.sub(r"\s*/\s*", "/", k)
    return re.sub(r"\s+", " ", k).strip().rstrip(".:").strip()


def obligation_title(title: str) -> Optional[str]:
    """Роль заголовка по перечню обязательности: «pair» — комбинированная шапка с
    уникальностью, «obl» — колонка обязательности, None — не колонка обязательности."""
    k = obligation_title_key(title)
    if k in _OBL_PAIR_TITLES:
        return "pair"
    if k in _OBL_TEMPLATE_TITLES or k in _OBL_SOURCE_TITLES:
        return "obl"
    return None


def _looks_like_path(v: str) -> bool:
    v = v.strip()
    # внутренний сегмент «*» («BSDocument/*/DOCUMENTDATE») — оформление
    # контейнеров исходника в пути листа: не XML-путь, брак (intc-002
    # src-locks, 2026-08-15); контейнерная строка «X/*» — наследие, терпима
    if "/*/" in v:
        return False
    if not v:
        return True
    if _SENTENCE_RE.search(v):        # три слова подряд — это предложение, не путь
        return False
    return bool(_PATH_RE.match(v.replace(" ", "")))


# сегмент пути в угловых скобках — безымянный элемент массива («…/PostAddr/<item>/Type»),
# дословно из источника (постановка «Точек» 18.11, класс В, ESK-016 КК)
_ANGLE_SEG_RE = re.compile(r"<([A-Za-z_][\w.-]*)>")


def _angle_path(v: str, allowed) -> bool:
    """Путь с сегментами <имя>: каждый сегмент — из allowed (стоит в тексте источника как
    &lt;имя&gt;), путь без угловых скобок проходит _looks_like_path."""
    s = _stdhtml.unescape(v)
    segs = _ANGLE_SEG_RE.findall(s)
    return bool(segs) and all(x in allowed for x in segs) and _looks_like_path(
        _ANGLE_SEG_RE.sub(r"\1", s))


_XML_PATHISH_RE = re.compile(r"^[A-Za-z0-9_*/\[\]@.:#-]+$")


def _no_xml_path(v: str) -> bool:
    """В колонке названия не должно быть XML-пути (признак съехавших ролей).

    Слэш сам по себе законен в бизнес-именах («ОГРН/ОГРНИП», «Адрес рег./факт.»),
    поэтому браком считается только ПУТЬ: латиница со слэшем и без кириллицы.
    """
    v = v.strip()
    if not v or "/" not in v:
        return True
    return not _XML_PATHISH_RE.match(v.replace(" ", ""))


_COLUMN_RULES = (
    ("обязат", _looks_like_obligation),
    ("кратн", _looks_like_cardinality),
)

# Маркеры «в названии не только название» (замечания пользователя по 6-нон,
# 2026-08-09: пояснения и допустимые значения автор источника пишет прямо в
# ячейку названия). Детектор МЕХАНИЧЕСКИЙ, разнесение — работа прохода 2
# (LLM/аналитик): скрипт не решает, где кончается имя и начинается пояснение.
_TITLE_SUSPECT_RES = (
    re.compile(r"допустимые значения", re.IGNORECASE),
    re.compile(r"возможные значения", re.IGNORECASE),
    re.compile(r"[–—-]\s*обязателен", re.IGNORECASE),
    re.compile(r"пример\s*:", re.IGNORECASE),
    # Вторая строка в ячейке названия: у имени не бывает второго абзаца —
    # это пояснение (замечания 2/4 по 6-дец: «Проверка ЕИО … выполняется
    # всегда», «Время должно быть указано …», 2026-08-09)
    re.compile(r"<br", re.IGNORECASE),
    # Глагольность = предложение, не имя (замечания 1/5: «допускается
    # передача…», «Секция для связи…» — описания поведения)
    re.compile(r"\b(допускается|заполняется|передаётся|передается|выполняется|"
               r"формируется|указывается|используется|должн[оаы])\b",
               re.IGNORECASE),
    # Описания назначения (замечание 5 по 6-ундец: единственные два случая,
    # не покрытые мандатом прохода 2, — добавлены как маркеры по инциденту)
    re.compile(r"\b(секция для|ссылка на)\b", re.IGNORECASE),
)


def _title_suspicious(v: str) -> bool:
    """True — содержимое колонки «Название» несёт пояснения/значения/правила,
    которые надо разнести (название — дословно, остальное — в «Правила
    заполнения»), НЕЗАВИСИМО от заполненности остальных колонок строки."""
    v = _plain(v).strip()
    if v.startswith("="):               # «=Код должности …» — правило-присвоение
        return True
    if any(rx.search(v) for rx in _TITLE_SUSPECT_RES):
        return True
    # чистый СЛОВАРНЫЙ тип данных — не название; одиночный латинский
    # идентификатор (TraceID, SessionID) — легитимное имя параметра
    # (К-3 экзамена inkasso: generic-латиница ложно бракавала имена)
    return _bare_type_name(v)


def _bare_type_name(v: str) -> bool:
    """Ячейка названия — голый словарный тип данных («Дата», «Строка»),
    без пояснений. Единственный класс подозрительных названий, который
    милуется дословным совпадением с источником (OQ-128 «Корпоративных
    карт», 2026-10-07: поле скроллера по имени «Дата»); пояснения и
    правила в ячейке названия не милуются — их разносят."""
    vv = re.sub(r"\s+\(", "(", _plain(v).strip())
    if not vv or " " in vv or len(vv) > 24:
        return False
    return re.sub(r"[\d()\[\]]+$", "", vv).lower() in _TYPE_TOKENS


_NUMBER_TITLE_RE = re.compile(r"№{1,2}(?:п[/.]п\.?)?|п/п")
_ROW_NUMBER_RE = re.compile(r"\d+(?:\.\d+)*\.?")


def is_number_column(title: str) -> bool:
    """Колонка номера строки: «№», «№ п/п», «п/п» — шаблон модели данных её не переносит."""
    return _NUMBER_TITLE_RE.fullmatch(re.sub(r"[\s*_]+", "", _title_key(title))) is not None


def is_uniqueness_column(title: str) -> bool:
    """Колонка уникальности отдельно от обязательности: «Уникальность», «Уникаль-ность», «Уник.»."""
    return re.fullmatch(r"уник[а-я]*(?:-\s*[а-я]+)?\.?", _title_key(title).strip("*_ ")) is not None


def is_row_number(cell: str) -> bool:
    """Значение — номер строки («3», «1.2») или пусто, а не код, который карточка обязана нести."""
    v = re.sub(r"[\s*_]+", "", cell)
    return not v or _ROW_NUMBER_RE.fullmatch(v) is not None


def is_pair_column(title: str) -> bool:
    """Заголовок называет и обязательность, и уникальность (порядок — любой)."""
    k = _title_key(title)
    return "обяз" in k and "уник" in k


def _is_section_row(row: List[str]) -> bool:
    """Строка-раздел внутри таблицы («<td colspan=5>Реквизиты операции»):
    протяжка colspan повторяет одно значение на всю ширину сетки. Из СЕТКИ
    такие строки не удаляются (содержимое автора), но в подсчёт валидности
    ролей не входят — это заголовок группы, а не данные (блокер COM-01
    Корпкарт 2026-08-27: заголовки групп 2FA считались строками данных).
    Признак — доминирующее БУКВЕННОЕ значение, занявшее ≥3 ячеек и не
    меньше половины ширины строки (след протяжки colspan); кроме него
    допустима максимум одна непустая ячейка — авторский номер раздела
    (2FA: «1 | Реквизиты операции ×5 | пусто»). Ограничители (все — с
    тестами на НЕсрабатывание): строка с единственным заполненным
    значением — данные, не раздел (иначе маскировался бы съехавший
    профиль — гейт test_refuses_below_threshold); повторы токенов
    обязательности («Нет» в булевых колонках) и небуквенных значений
    (прочерки, числа) — данные."""
    if len(row) < 3:
        return False
    non_empty = [_norm_cell(v) for v in row if _norm_cell(v)]
    if len(non_empty) < 3:
        return False
    val = max(set(non_empty), key=non_empty.count)
    cnt = non_empty.count(val)
    if cnt < 3 or 2 * cnt < len(row):
        return False
    if len(non_empty) - cnt > 1:
        return False
    if _looks_like_obligation(val) or not re.search(r"[а-яёa-z]", val):
        return False
    # формула, повторённая в ячейках строки параметра, — данные, не заголовок группы:
    # иначе строка выпала бы из подсчёта, а таблица из таких строк дала бы 0% [0/0]
    if _is_silent_formula(val):
        return False
    return True


def validate_columns(headers: List[str], rows: List[List[str]],
                     path_index: Optional[int] = 0,
                     source_literals: Optional[Dict[str, set]] = None,
                     source_mode: bool = False,
                     angle_segments: Optional[set] = None) -> List[dict]:
    """Проверка СМЫСЛА колонок (инвариант строк её не заменяет — урок
    разжалования итерации 3): для каждой колонки с распознанной ролью считает
    долю валидных значений. Возвращает список отчётов по колонкам.

    source_literals (роль → дословные значения той же роли в ИСТОЧНИКЕ):
    значение вне словаря роли, но дословно совпадающее с ячейкой источника,
    браком не считается — дословность переноса сильнее словаря (ложный БРАК
    жанра 3 file-storage, 2026-08-10: автор постановки написал «[1]» в
    колонке обязательности). Совпадение ищется ТОЛЬКО в колонке той же роли:
    «[1] где-то в источнике» переписанную кратность не оправдывает.

    angle_segments (имена сегментов <имя>, стоящих в тексте источника как &lt;имя&gt;): путь с
    такими сегментами валиден (класс В, постановка 2026-11-18); без источника — как прежде."""
    report: List[dict] = []
    # сигнатура таблицы связей МД («Связь | Сущность | Кратность …»):
    # роль кратн допускает логическую нотацию «1 : N» (шаблон data-model);
    # в таблицах параметров послабления нет (src-locks, 2026-08-14)
    hdr_keys = [_title_key(h) for h in headers]
    links_table = any("связ" in h for h in hdr_keys) and any(
        "сущност" in h for h in hdr_keys)
    # строки-разделы (протяжка colspan на всю ширину) — не данные:
    # исключаются из подсчёта валидности, из сетки не удаляются
    data_rows = [r for r in rows if not _is_section_row(r)]
    for i, title in enumerate(headers):
        low = _title_key(title)
        check = None
        role = None
        if path_index is not None and i == path_index:
            role, check = "путь", _looks_like_path
            if angle_segments:
                check = (lambda v, _a=angle_segments:
                         _looks_like_path(v) or _angle_path(v, _a))
        elif obligation_title(title) == "pair":
            # комбинированная шапка «Обязательность / Уникальность»
            role, check = "обязат", _looks_like_obligation_pair
        else:
            # обязательность — по перечню заголовков (obligation_title), кратность — по
            # префиксу («Крат.»); «Краткое описание» кратностью НЕ является
            if obligation_title(title) == "obl":
                role, check = "обязат", _looks_like_obligation
            elif _is_cardinality_title(low):
                role, check = "кратн", _looks_like_cardinality
            if role == "обязат" and source_mode:
                # структурный ряд ЭФ-таблицы полей («Раздел "…"»,
                # «Блок "…"», «Вкладка "…"») протягивается источником
                # в колонку обязательности — это ярлык ряда, не
                # значение (отказы z01/z03 ISS-03 на 2166860242 и
                # 2166860176); в --check карточек послабления нет
                base_obl = check
                check = (lambda v, _b=base_obl:
                         _b(v) or bool(_STRUCT_LABEL_RE.match(
                             _plain(v).strip()))
                         or bool(_STRUCT_LABEL_BARE_RE.match(
                             _plain(v).strip())))
            if role == "кратн" and (links_table or source_mode):
                # source_mode (нормализация ИСТОЧНИКА, ISS-01 2026-08-27):
                # авторская нотация кратности КК_ВК — голая логическая
                # («1», «0..1»); защита от раскавычивания [1] → 1 живёт
                # в --check КАРТОЧКИ (source_mode=False) и не ослаблена
                check = _looks_like_cardinality_logical
            if check is None and ("назван" in low or "наимен" in low
                                  or "параметр" in low) \
                    and "бд" not in low and "dev" not in low:
                # «[DEV] Название поля в таблице БД» — колонка физимён,
                # роль «название» ей не назначается (ложные
                # «подозрительные названия» на путях eco_*, ISS-01)
                role, check = "название", _no_xml_path
        if check is None:
            continue
        # формула пробела источника в карточке валидна в любой роли: шаблоны канона
        # заполняют ею пробел (module-interface, 2026-11-04); при нормализации ИСТОЧНИКА
        # послабления нет — там формулы быть не должно
        col_rows = data_rows
        out_of_profile: List[str] = []
        struct_labels: List[str] = []
        see_refs: List[Tuple[int, str]] = []
        if role == "обязат" and source_mode:
            # ярлыки рядов, принятые по словам «раздел/блок/вкладка/секция/…» (объявленная
            # словарная эвристика, реестр в README прибора) — видны отчёту нормализатора числом
            # и перечнем, а не снимаются молча
            base_dict = (_looks_like_obligation_pair if obligation_title(title) == "pair"
                         else _looks_like_obligation)
            struct_labels = [
                r[i] for r in data_rows if i < len(r) and not base_dict(r[i])
                and (_STRUCT_LABEL_RE.match(_plain(r[i]).strip())
                     or _STRUCT_LABEL_BARE_RE.match(_plain(r[i]).strip())
                     or _struct_label_row(r, i))]
            # строка-блок любой длины — ярлык ряда (валидна); прочая объединённая ячейка
            # вне словаря — «строка вне профиля таблицы»: в подсчёт не входит, видна
            # строкой ⚠, сверка таблицы продолжается (замечание ОНБ-В 69): объединённая
            # через колонки ячейка не может свидетельствовать о съехавшем профиле, а отказ
            # по таблице целиком — молчаливая потеря копии
            col_rows = []
            # номер строки — по строкам таблицы (строки-разделы в счёте), как в выходе
            for n, r in enumerate(rows, 1):
                if _is_section_row(r):
                    continue
                if i < len(r) and not check(r[i]) and not _struct_label_row(r, i):
                    if _merged_cell(r, i):
                        out_of_profile.append(r[i])
                        continue
                    if _SEE_REF_RE.match(_plain(r[i]).strip()):
                        see_refs.append((n, r[i]))
                        continue
                col_rows.append(r)
        bad = [r[i] for r in col_rows if i < len(r) and not check(r[i])
               and (source_mode or not _is_silent_formula(r[i]))
               and not (role == "обязат" and source_mode and _struct_label_row(r, i))]
        wl =(source_literals or {}).get(role) or set()
        # ячейка названия с правилом в нотации техбука — та же запись, что в источнике
        # (md.norm_rule_notation; FB-02 сервиса «Обновление сведений», 2026-11-18)
        wl_rule = {norm_rule_notation(w) for w in wl} if role == "название" else set()

        def _in_wl(v: str, _wl=wl, _wl_rule=wl_rule) -> bool:
            # ярлык ссылки чистовика «[ENT-010 Название](…)» несёт ID, которого
            # в названии источника нет: сравниваем и без ID (ID — адрес
            # карточки, не часть названия; fun-cl-55 КК, 2026-11-01)
            k = _norm_cell(v)
            if not k:
                return False
            k2 = _norm_cell(_LINK_ID_PREFIX_RE.sub("[", v))
            if k in _wl or k2 in _wl:
                return True
            return bool(_wl_rule) and (norm_rule_notation(k) in _wl_rule
                                       or norm_rule_notation(k2) in _wl_rule)

        pardoned = [v for v in bad if _in_wl(v)]
        bad = [v for v in bad if not _in_wl(v)]
        total = len(col_rows) or 1
        suspicious = ([r[i] for r in data_rows if i < len(r) and r[i].strip()
                       and _title_suspicious(r[i])]
                      if role == "название" else [])
        # Подозрительное название, ДОСЛОВНО стоящее в колонке названий
        # ИСТОЧНИКА, — его содержимое, не дефект переноса: голый словарный
        # тип (OQ-128 КК, 2026-10-07) и — с 2026-11-01 (решение владельца
        # канона по ложным ✗ гейта КК: call-ext-033 «Указывается либо ФИО
        # держателя…», fun-cl-55 «не заполняется», правило «Если … то» в
        # колонке «Наименование поля ЭФ») — любое пояснение/значение/правило:
        # разнести его карточка не может без потери дословности, а
        # дословность по странице сильнее шаблонной формы. Пересказанное
        # или склеенное исполнителем название (в источнике дословно нет) —
        # ✗ как прежде.
        susp_pardoned = [v for v in suspicious if _in_wl(v)]
        suspicious = [v for v in suspicious if v not in susp_pardoned]
        angle = ([r[i] for r in col_rows if i < len(r) and not _looks_like_path(r[i])
                  and _angle_path(r[i], angle_segments)]
                 if role == "путь" and angle_segments else [])
        report.append({
            "angle_paths": len(angle),
            "angle_names": sorted({x for v in angle
                                   for x in _ANGLE_SEG_RE.findall(_stdhtml.unescape(v))}),
            "column": title, "role": role, "index": i,
            "bad": len(bad), "total": len(col_rows),
            "valid_pct": round(100 * (len(col_rows) - len(bad)) / total, 1),
            "out_of_profile": out_of_profile,
            "struct_labels": struct_labels,
            "see_refs": see_refs,
            "suspicious": suspicious[:5], "suspicious_count": len(suspicious),
            "suspicious_pardoned": susp_pardoned[:3],
            "suspicious_pardoned_count": len(susp_pardoned),
            "samples": bad[:3],
            "pardoned": pardoned[:3], "pardoned_count": len(pardoned),
        })
    return report
