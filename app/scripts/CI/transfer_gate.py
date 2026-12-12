# app/scripts/CI/transfer_gate.py
#
# ГЕЙТ ПЕРЕНОСА комплекта документации из рабочего репозитория миграции
# `src-<service-id>` (группа EAS) в репозиторий документации
# `docs-<service-id>` (группа EAN). Решение владельца канона 2026-10-10
# (гармонизация с платформой AI Factory, предложение P-02; чек-лист DoR
# v1.2, раздел 1 «Технологическая совместимость»).
#
# ЗАЧЕМ. Перенос — момент, после которого комплект читают не аналитики
# миграции, а внешние потребители: команда сервиса и агенты платформы.
# Платформа у себя структурную проверку гарантированно не запускает
# (ответы 07.10.2026: её валидатор — самопроверка автора «при
# необходимости»), рабочий репозиторий и журнал открытых вопросов она не
# читает. Поэтому единственное место, где техническая пригодность
# комплекта проверяется наверняка, — здесь, до переноса. Гейт даёт один
# ответ: READY (переносить можно) или NOT READY (с перечнем причин).
#
# ЧТО ДЕЛАЕТ.
#   1. Собирает комплект в ЦЕЛЕВОЙ раскладке во временном каталоге:
#      содержимое `docs/` ложится в корень (в docs-репозитории обёртки
#      `docs/` нет); служебные файлы миграции не копируются —
#      `open-questions.md`, `feedback.md`, `coordination-*.md`,
#      `*.filled.md`, `*.tables.md`, каталоги `prompts/`, `sandbox/`,
#      `sources/`, `confluence/`, `__pycache__`. Служебные файлы живут в
#      src-репозитории и остаются там. Каталог НФТ `nfr/`, лежащий рядом с
#      `docs/` (раскладка канона output/<service>/nfr), ложится в корень
#      сборки как `nfr/` — раздел целевого корня; сторож каталога НФТ видит
#      его на сборке, `--out` переносит (строка i с числом страниц). В режиме
#      репозитория документации каталог уже в корне — сборка прежняя.
#   2. Прогоняет на собранном комплекте прибор миграции `selfcheck.py`
#      С ИСТОЧНИКАМИ src-репозитория (каталог выгрузки находится сам:
#      `sources/confluence` или `confluence`) — тот же гейт, что гоняет
#      команда на стенде: дословность и полнота против источника, реестры
#      ID, матрица, слоты частей, структурные файлы, относительные
#      ссылки, самоописание README. Профиль командный; --strict включает
#      полный профиль держателей канона (маркеры сокращения — брак).
#      Любой ✗ прибора — NOT READY. Источники не найдены — прибор идёт
#      без них, об этом говорится в отчёте.
#   3. Прогоняет валидатор платформы AI Factory (копия
#      `platform/scripts/validate_analytics_docs.py`) на временном
#      git-репозитории с собранным комплектом от пустого коммита, чтобы
#      увидеть ВСЕ находки, а не дельту. Любая ошибка `E_*` — NOT READY.
#      Валидатор не найден или не запустился — NOT READY с объяснением
#      (ключ --no-validator осознанно отключает эту половину гейта).
#      Копию обновляет утилита platform_sync.py; скрипт запускается через
#      обёртку platform_yo.py (каталог скрипта в пути поиска, находки
#      буквы «ё» скрипта отключены). Проверка «ё» — ключом --yo (решение
#      владельца 12.12.2026, по умолчанию выключена): полный счёт ядром
#      платформы из копии, без предела 200; находки — ✗ (кроме title
#      шапки карточки — он не правится, отдельный счёт); каталог tasks/
#      в корне репозитория или комплекта не проверяется (замечание
#      владельца 12.12); исправление — утилита yo_fix.py.
#   Режим репозитория документации (2026-10-14): --src — целевой
#      docs-<service-id>, комплект в корне (docs/ нет, матрица в корне, либо
#      --docs .). Комплект проверяется на месте: CODEOWNERS и манифест — в
#      самом репозитории (в его корне, как их читает GitLab; комплект может
#      лежать в подкаталоге — 2026-10-28), журнал вопросов не ожидается, служебные файлы
#      миграции в корне — блокер, --out отклоняется. Отчёт — расстояние до
#      действующего стандарта, не проверка переноса.
#   4. Проверяет условия самого переноса, которых нет ни у прибора, ни у
#      валидатора:
#        - открытых вопросов в `open-questions.md` src-репозитория нет,
#          либо каждый открытый переведён в строку долга матрицы, несущую
#          вопрос целиком — формулировку, причину, ответственного, ограничение,
#          условие закрытия, источник OQ-NNN (решения владельца 2026-10-13 и
#          2026-10-14): платформа журнал src не увидит, а долг в матрице —
#          увидит — CORE-20;
#        - матрица трассировки несёт раздел «Покрытие: API ↔ SRS» (хоть
#          пустой: по нему планировщик платформы находит репозитории
#          кода; нет раздела — нет API-слоя в задачах) — SDLC-04;
#        - матрица трассировки (постановка 2026-11-19, решения владельца 19.11; сверку
#          гейт делает сам — matrix_sync, а не через обёртку selfcheck, которая при
#          отклонении структуры сверку пропускает): структура по шаблону — порядок шести
#          разделов при верном составе ⚠, прочие отклонения ✗ (SDLC-04); «Реестр ID» с
#          документами — расхождение ✗, «ID только упоминается» ⚠ (SDLC-09); покрытия
#          функций и процессов — любое расхождение, в том числе недостающая колонка
#          шаблона, ✗ с командой пересборки; «Источники миграции» ⚠ (SDLC-04); раздел
#          API пуст при карточках собственных методов (internal-contract в контуре
#          Экосистемы; карточки части вне контура и README-реестры не считаются) без
#          причины в шапке раздела — ✗; карточка метода не названа в разделе — ✗
#          (SDLC-04, conventions §5.3 п. 7);
#        - слой BRD (SDLC-06, kitcheck/checks/brd.py): у продуктового сервиса (каталог
#          сервисов, is_platform; не найден или каталог недоступен — как продуктовый)
#          нет brd/ — ✗, отсрочка ключом --brd-deferred — ⚠; секции BRD-1…5 матрицы (по
#          префиксу заголовка) и нулевые гейты таблицы BRD-5 (ведущее число ячейки) — ✗;
#          пересчёт трёх счётчиков по комплекту — ⚠; ссылка между слоями brd/ и srs/ из
#          тела документа — ✗, файлы README.md (навигация) не рассматриваются (SDLC-01,
#          conventions §5.4);
#        - README ссылается на traceability-matrix.md — ⚠ (SDLC-08);
#        - карточка внешнего вызова CALL-EXT ссылается на md базового контракта в
#          docs-external-contracts либо её ID — FROM-ID строки долга — иначе ✗ (SDLC-02);
#        - версия комплекта (CORE-05): при --out незакоммиченные изменения в каталоге
#          комплекта (без служебных файлов) или каталог не под git — ✗, без --out — ⚠ / i;
#        - каталога `api/` и YAML OpenAPI/AsyncAPI в комплекте нет
#          (контракты живут в репозитории кода) — условие переноса;
#        - `README.md` комплекта есть (точка входа внешних читателей) —
#          SDLC-08; раздел «Условные обозначения» — предупреждение;
#        - `service-vision.md`, `glossary.md` — предупреждение, если нет
#          (у платформы обязательны только для нового сервиса) — SDLC-05;
#        - типы документов вне закрытого набора платформы, описанные в «Условных
#          обозначениях» README (токен типа либо ID-префикс его документов, выведенный из
#          комплекта), перечисляются как исключения к согласованию (i), не описанные — ✗,
#          тип из набора, не описанный, — ⚠ (TRF-04 / SDLC-01); .txt-пример,
#          который разбирается, — предупреждение (FMT-01, защита от обхода);
#          каталоги карточек без README-реестра — предупреждение (SDLC-08);
#          внешние ссылки — перечень хостов для ручной проверки (CORE-09);
#          при --out — CODEOWNERS непустой (CORE-04, ✗) и gpb-manifest.json
#          разбирается, поля печатаются (SDLC-07); каталог tasks/ в
#          репозитории назначения — forward-развитие по постановкам уже
#          начато (Д-43), повторный перенос поверх запрещён (TRF-02, ✗);
#        - долги раздела матрицы «Долги по ссылкам» переезжают как есть;
#          README обязан объяснять, как читать строку долга как поручение
#          (подраздел «Долги по ссылкам» в «Условных обозначениях») —
#          иначе блокер: внешний читатель долгов не поймёт — CORE-20.
#   5. Печатает отчёт таблицей «Статус | Критерий | Проверка | Результат»:
#      критерий — из чек-листа DoR v1.2 (раздел 1), служебные метки —
#      TRF-01…05 (предложенный блок «Условия переноса»: корень без docs/,
#      служебные файлы не перенесены, нет контрактов в комплекте, типы
#      объявлены, межрепозиторные ссылки по стандарту), ПРИБОР
#      (сводка и несопоставленные находки прибора), ВАЛИДАТОР (то же для
#      валидатора платформы); легенда печатается под таблицей. Отчёт
#      прилагается к протоколу самопроверки как доказательство по
#      критериям. Итог — READY / NOT READY, код возврата 0 / 1 (2 — гейт
#      не смог отработать).
#   6. По ключу --out при READY копирует собранный комплект в клон
#      docs-репозитория (существующие файлы перезаписываются, чужие не
#      удаляются); коммит и MR делает человек. При NOT READY --out
#      игнорируется — переносить брак гейт отказывается.
#
# ЧЕГО НЕ ДЕЛАЕТ. Не правит комплект (сторож обнаруживает, не лечит).
# Не оценивает качество аналитики — это раздел 2 чек-листа DoR, отдельный
# шаг с другим исполнителем. Не коммитит и не пушит. Не трогает
# src-репозиторий.
#
# КЛЮЧИ.
#   --src <путь>        корень клона src-репозитория (обязателен)
#   --docs <имя>        каталог комплекта внутри src (по умолчанию docs)
#   --out <путь>        клон docs-репозитория: при READY сюда копируется
#                       собранный комплект; каталог должен существовать
#   --keep <путь>       оставить собранный комплект в этом каталоге
#                       (для просмотра; иначе временный каталог удаляется)
#   --validator <путь>  скрипт валидатора платформы (по умолчанию копия
#                       рядом: platform/scripts/validate_analytics_docs.py)
#   --layout <yaml>     машинная раскладка комплекта для валидатора
#                       (docs-structure.yaml проекта; прежнее имя у платформы —
#                       docs-kit-layout.yaml); без ключа —
#                       умолчания валидатора, совпадающие с раскладкой ЭКО
#   --no-validator      не запускать валидатор платформы (половина гейта
#                       отключена осознанно; в отчёте это отмечается)
#   --yo                включить проверку буквы «ё» ядром платформы (по
#                       умолчанию выключена — строка i; состояние ключа —
#                       в шапке отчёта)
#   --sources <путь>    каталог выгрузки источников для прибора (по
#                       умолчанию ищется в src: sources/confluence, confluence)
#   --questions <файл>  журнал открытых вопросов комплекта; без ключа ищется:
#                       <docs>/open-questions.md, <src>/open-questions.md,
#                       рядом с выгрузкой (родитель --sources, если это
#                       confluence/), sources/<имя комплекта>/open-questions.md
#                       (общий репозиторий нескольких комплектов, FB-04
#                       common-dictionary 2026-10-15). В рабочем репозитории
#                       ненайденный журнал — блокер CORE-20 (открытые вопросы
#                       не проверены — READY подтвердить нельзя)
#   --strict            полный профиль прибора (маркеры сокращения — ✗)
#   --log               журнал в порядке проверок вместо таблицы (по умолчанию —
#                       markdown-таблица «Статус | Критерий | Проверка | Результат»,
#                       строки сгруппированы: блокеры → предупреждения → причины →
#                       пройдено; под таблицей ИТОГ и легенда служебных меток)
#   --report <файл.md>  записать отчёт: шапка (вид допуска, коммит и ветка src,
#                       срез канона, источники, профиль прибора), таблица, раздел
#                       «Реестр долгов» (FROM-ID, цель, владелец, вопрос) и «Ручная
#                       часть протокола до подключения» — готовое приложение к
#                       протоколу чек-листа
#   --json              дополнительно вывести результат в JSON (вердикт, строки:
#                       знак, критерий, проверка, результат) — для CI
#   --after-step        лёгкий гейт после каждого захода (Д-49, 2026-10-23): та же
#                       сборка в целевой раскладке и валидатор платформы; прибор
#                       selfcheck НЕ гоняется (команда гоняет его сама, вердикт — в
#                       сдаче); критерии конца миграции понижены по закрытому
#                       списку: CORE-20 «открытые вопросы» ✗ → i, SDLC-05 ⚠ → i,
#                       SDLC-04 «раздела API ↔ SRS нет» ✗ → ⚠; проверки переноса
#                       2026-11-19 ✗ → ⚠: матрица (структура, реестр ID, покрытия,
#                       раздел API), слой BRD, секции и гейты BRD, ссылки между слоями,
#                       типы документов (TRF-04), внешний вызов → базовый контракт;
#                       остальные ✗ (TRF-01…03, SDLC-08, FMT-01, CORE-06, CORE-09,
#                       ВАЛИДАТОР) остаются ✗; корень сборки проверяется самим гейтом
#                       (посторонний каталог или не-markdown файл — ✗ TRF-01:
#                       в полном режиме это делает selfcheck на сборке);
#                       --out отклоняется. Вердикт — «ФОРМА
#                       ПЕРЕНОСИМА / ФОРМА НЕ ПЕРЕНОСИМА: блокеров N (новых M)»,
#                       слово READY не печатается
#   --baseline <отчёт.md>  прошлый отчёт гейта (--report): строки ✗ сопоставляются
#                       по критерию, проверке и результату без отдельно стоящих
#                       чисел; под итогом — «новых блокеров M: …» и «ушло K».
#                       Работает в обоих режимах; без ключа — «(новых —)»
#   --own-debts {warn,block}  долги «нет целевого артефакта» при источнике в выгрузке
#                       (строка CORE-20 «долги на собственный заход», check_own_debts):
#                       warn (по умолчанию) — ⚠ в полном режиме, вердикт не меняет;
#                       block — в полном режиме строки без записи переноса дают ✗;
#                       в режиме --after-step — i при любом значении
#   --inventory <файл>  опись выгрузки (inventory.md) явно; без ключа ищется рядом с
#                       комплектом (в корне комплекта, затем в его родителе). В
#                       репозиторий документации опись не переносится, поэтому на
#                       переходный период гейт целевого запускается с описью src:
#                       --sources <src>/sources/confluence --inventory <src>/inventory.md.
#                       Явный путь сильнее найденного; план миграции для строки долгов
#                       на собственный заход берётся рядом с этой описью. Строка отчёта
#                       «опись: …» называет, какая опись действовала; файла по ключу
#                       нет — ✗ (без тихого отката к описи рядом с комплектом)
#   --raw <каталог>     архив выгрузки sources/raw — передаётся прибору (сверка по
#                       архиву raw, как ключ selfcheck --raw); по умолчанию выключен
#   --bundle <каталог>  каталог бандла экспортёра для сверки по архиву raw (как ключ
#                       selfcheck --bundle)
#   --catalog <файл>    каталог сервисов services.json (по умолчанию — _meta/services.json
#                       канона рядом с прибором): платформенный сервис для слоя BRD; каталог
#                       недоступен и brd/ нет — ✗ «задайте --catalog»
#   --brd-deferred "<основание>; ответственный: <кто>; срок: <ГГГГ-ММ-ДД>"
#                       отсрочка слоя BRD продуктового сервиса: вместо ✗ строка ⚠ с текстом
#                       ключа; текст — в шапку отчёта и в «Ручную часть протокола»; без
#                       ответственного или срока — ✗ с названием поля
#
# ПРИМЕР.
#   python _meta/tools/transfer_gate.py --src C:\doc-as-code\EAS\src-business-cards
#   python _meta/tools/transfer_gate.py --src <src> --out C:\doc-as-code\EAN\docs-business-cards
#   python _meta/tools/transfer_gate.py --src <src> --after-step --report gate-z04.md --baseline gate-z03.md
#
# ОГРАНИЧИТЕЛИ. Асимметрия ошибок канона: сомнение трактуется в сторону
# NOT READY; гейт никогда не копирует при ненулевом числе ✗ или ошибок
# валидатора; крах любой проверки — NOT READY с текстом краха, не
# молчание.

import argparse
import fnmatch
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import selfcheck as sc  # noqa: E402
import link_debts as ld  # noqa: E402
import matrix_sync as ms  # noqa: E402
from kitcheck.md import (MIGRATION_SERVICE_NAMES, MIGRATION_SERVICE_SUFFIXES,  # noqa: E402
                         BUILD_STUBS, HUMAN_DIRS, in_human_dir)
from kitcheck.checks.matrix import api_coverage, api_coverage_lines  # noqa: E402
from kitcheck.checks.brd import (  # noqa: E402
    brd_gates_lines, brd_layer, brd_layer_lines, layer_links, layer_links_lines)
from kitcheck.checks.ids_domain import PLATFORM_TYPES, doc_types, doc_types_lines  # noqa: E402
from kitcheck.checks.call_ext_base import call_ext_lines, call_ext_without_contract  # noqa: E402
import source_coverage as cov  # noqa: E402
import platform_yo as pyo  # noqa: E402
import platform_sync as psync  # noqa: E402
from kitcheck.checks._common import domain_context  # noqa: E402
from kitcheck.fs import find_kit_file  # noqa: E402
from kitcheck.checks.source_profile import (  # noqa: E402
    _profile_path, declared_kits, kit_by_declaration, kit_of_root, kit_rows)
from kitcheck.checks.review_guards import (  # noqa: E402
    OQ_STATUS_RE, check_oq_close_form, oq_entries, oq_status_class)

_HERE = Path(__file__).resolve().parent
_DEFAULT_VALIDATOR = _HERE / "platform" / "scripts" / "validate_analytics_docs.py"
# обёртка запуска скрипта платформы (каталог скрипта в пути поиска, находки «ё» отключены)
_VALIDATOR_WRAPPER = _HERE / "platform_yo.py"

# служебные файлы миграции — в docs-репозиторий не переезжают; перечень — kitcheck/md.py
# (один дом с matrix_sync: их ID в «Реестр ID» не выводятся)
_SKIP_NAMES = MIGRATION_SERVICE_NAMES
_SKIP_SUFFIXES = MIGRATION_SERVICE_SUFFIXES
_SKIP_DIRS = {"prompts", "sandbox", "sources", "confluence", "__pycache__",
              ".git"}
# файлы корня docs-репозитория, которые не являются комплектом (режим репозитория
# документации): владельцы и манифест проверяются на месте (CORE-04 / SDLC-07), а
# не копируются во временную сборку
_REPO_ROOT_FILES = {"CODEOWNERS", "gpb-manifest.json", ".gitignore", ".gitlab-ci.yml",
                    ".gitattributes"}

# записи журнала перечисляет review_guards.oq_entries — одна граница записи со сторожем B9 и
# порядком реестра link_debts (FB-39 КК, 2026-10-28)
# строка статуса — обе формы, «- **Статус:**» и «- Статус:» (Д-49 п. 3); дом выражения —
# kitcheck/checks/review_guards.py (сторож B9 читает журнал тем же выражением)
_OQ_STATUS_RE = OQ_STATUS_RE
_OPEN_WORDS = ("открыт", "в работе", "ждёт", "ожидает", "уточня")

# соответствие строк отчёта критериям чек-листа DoR v1.2 (раздел 1)
_SELFCHECK_CRITERIA = (
    ("реестр ID матрицы", "SDLC-09"),
    ("traceability-matrix.md", "SDLC-04"),
    ("долги ссылок", "CORE-09"),
    ("слот части", "SDLC-09"),
    ("структурный файл", "FMT-01"),
    ("структурные файлы", "FMT-01"),
    ("sidecar", "FMT-01"),
    ("относительные ссылки", "CORE-06"),
    ("условные обозначения README", "SDLC-08"),
    ("матрица «API ↔ SRS»", "TRF-05"),
    ("матрица «Покрытие: API ↔ SRS»", "SDLC-04"),
    ("контракты в комплекте", "TRF-03"),
    ("файл-артефакт", "CORE-09"),
    ("битая ссылка на files", "CORE-09"),
    ("frontmatter", "SDLC-09"),
)
_VALIDATOR_CRITERIA = {
    "E_FRONTMATTER_INVALID": "SDLC-09", "E_FRONTMATTER_EMPTY_FIELD": "SDLC-09",
    "E_FRONTMATTER_DUPLICATE_KEY": "SDLC-09", "E_DOCUMENT_IDENTITY_MISSING": "SDLC-09",
    "E_DECLARED_ID_DUPLICATE": "SDLC-09", "E_LOCAL_LINK_MISSING": "CORE-06",
    "E_LOCAL_LINK_OUTSIDE_REPOSITORY": "CORE-09", "E_LOCAL_REF_UNRESOLVED": "FMT-01",
    "E_STRUCTURED_FILE_INVALID": "FMT-01", "E_OPERATION_ID_DUPLICATE": "SDLC-04",
    "E_PATH_PARAMETER_UNBOUND": "SDLC-04", "E_PATH_OUTSIDE_REPOSITORY": "CORE-09",
    "E_TRACEABILITY_MISSING": "SDLC-04", "E_TRACEABILITY_DUPLICATE": "SDLC-04",
    "E_KIT_DOCS_WRAPPER": "TRF-01",
}

# закрытый набор `type` платформы — один дом с самопроверкой: ids_domain.PLATFORM_TYPES
_PLATFORM_TYPES = PLATFORM_TYPES
_README_MATRIX_LINK_RE = re.compile(r"\]\((?:\./)?traceability-matrix\.md(?:#[^)]*)?\)")
_SERVICE_DIRS = {"examples", "files", "img", "assets", "images",
                 "tasks"}  # постановки задач forward (type: task) — не карточки
_EXT_LINK_RE = re.compile(r"\]\((https?://[^)\s]+)")
_OQ_REF_RE = re.compile(r"\bOQ-\d+\b")
# критерии раздела 1, у которых автоматической проверки нет — ручная с доказательством
_MANUAL_SECTION1 = (
    ("SDLC-02", "обратные ссылки от внешних контрактов к потребителям — строки «Потребители» в "
                "контракте docs-external-contracts (ссылки из карточек CALL-EXT на базовый контракт "
                "проверяет гейт)"),
    ("SDLC-03", "справочники в Git и связь в обе стороны — до решения канона о владельце общих "
                "справочников и обратном индексе"),
    ("CORE-09", "внешние ссылки (http) — доступность для платформы и агентов; гейт даёт только "
                "перечень хостов"),
    ("SDLC-07", "CODEOWNERS и gpb-manifest.json — проверяются гейтом только при --out; "
                "обязательные поля манифеста определяет владелец платформы"),
)
# ручные пункты протокола до технического подключения (комментарии платформы 13.10.2026),
# которые гейт закрыть не может
_MANUAL_BEFORE_CONNECT = (
    ("CORE-01, CORE-02", "назначение сервиса, потребители, перечень подключаемых возможностей и "
                         "исключения — разделы README «О сервисе» и «Границы комплекта» либо "
                         "service-vision.md; подтверждает владелец документации"),
    ("CORE-10", "термины назначения и границ определены (глоссарий или README)"),
    ("CORE-18", "происхождение правил — confluence_page_ids и дословность у мигрированного "
                "комплекта по построению; подтверждение правил задачи — до разработки, платформа"),
    ("SDLC-10", "оценка качества заявленного объёма по разделу 2 чек-листа и реестр долгов "
                "(приложен ниже) — отчёт, не READY"),
    ("SDLC-01", "типы и поля вне набора платформы (перечень в таблице гейта, TRF-04) — "
                "согласовать как исключения по стандарту платформы"),
    ("SDLC-06", "независимая сверка BRD с карточками (verify-brd-vs-srs) выполнена, отчёт "
                "приложен — механически не проверяется"),
)


# проверка по умолчанию для критерия (когда строка не задаёт свою)
_DEFAULT_CHECK = {
    "SDLC-04": "матрица трассировки", "SDLC-05": "концепция и глоссарий",
    "SDLC-08": "README комплекта", "SDLC-09": "идентификаторы и frontmatter",
    "CORE-06": "относительные ссылки", "CORE-09": "ссылки и артефакты",
    "CORE-20": "открытые вопросы и долги", "FMT-01": "структурные файлы",
    "CORE-05": "версия комплекта", "SDLC-06": "слой BRD",
    "SDLC-02": "внешний вызов → базовый контракт",
    "TRF-01": "корень без обёртки docs/", "TRF-02": "служебные файлы миграции",
    "TRF-03": "контракты в комплекте", "TRF-04": "типы документов объявлены",
    "TRF-05": "межрепозиторные ссылки", "ПРИБОР": "прибор selfcheck",
    "ВАЛИДАТОР": "валидатор платформы",
}
_LEGEND = ("Критерии — чек-лист DoR v1.2, раздел «Технологическая совместимость»; проверка "
           "автоматическая там, где реализована, остальные критерии раздела — ручная с доказательством "
           "(перечень в отчёте). TRF-01…05 — предложенный блок «Условия переноса» (корень без docs/, "
           "служебные файлы не перенесены, нет контрактов в комплекте, типы объявлены, межрепозиторные "
           "ссылки по стандарту) — до решения рабочей группы коды предварительные. ПРИБОР — сводная "
           "строка прибора миграции selfcheck и его находки без сопоставленного критерия; ВАЛИДАТОР — "
           "то же для валидатора платформы AI Factory; РЕЖИМ — строка о раскладке, когда гейт "
           "проверяет репозиторий документации на месте (комплект в корне --src). Статусы: ✗ блокер и ⚠ предупреждение — проверено "
           "автоматически; i к сведению — автоматически НЕ проверено, нужна ручная проверка с "
           "доказательством (не считать пройденным); «не применяется» пишется словами с причиной.")
_STATUS_LABEL = {"✗": "✗ блокер", "⚠": "⚠ предупреждение", "i": "i к сведению", "✓": "✓ пройдено"}
_STATUS_ORDER = {"✗": 0, "⚠": 1, "i": 2, "✓": 3}


class Gate:
    """Записи гейта: (знак, критерий, проверка, результат). Таблица — по умолчанию,
    сгруппирована блокеры → предупреждения → к сведению → пройдено; журнал (--log) —
    в порядке выполнения проверок."""

    def __init__(self) -> None:
        self.lines: List[Tuple[str, str, str, str]] = []
        self.blockers = 0

    def add(self, mark: str, crit: str, text: str, check: Optional[str] = None) -> None:
        if mark == "✗":
            self.blockers += 1
        self.lines.append((mark, crit, check or _DEFAULT_CHECK.get(crit, crit.lower()), text))

    def render(self) -> List[str]:
        """Журнал: знак [критерий] результат — в порядке проверок."""
        return [f"{m} [{c}] {t}" for m, c, _, t in self.lines]

    def render_table(self) -> List[str]:
        esc = lambda x: x.replace("|", "\\|").replace("\n", " ")  # noqa: E731
        out = ["| Статус | Критерий | Проверка | Результат |", "|---|---|---|---|"]
        for m, c, k, t in sorted(self.lines, key=lambda r: _STATUS_ORDER.get(r[0], 9)):
            out.append(f"| {_STATUS_LABEL.get(m, m)} | {esc(c)} | {esc(k)} | {esc(t)} |")
        return out

    def as_dicts(self) -> List[dict]:
        return [{"mark": m, "criterion": c, "check": k, "text": t} for m, c, k, t in self.lines]

    def downgrade(self, rules: Tuple[Tuple[str, str, str, str], ...], note: str = "") -> None:
        """Понизить строки по закрытому списку (знак, критерий, проверка → новый знак):
        лёгкий режим --after-step (Д-49 п. 1). Строка вне списка не меняется."""
        out = []
        for m, c, k, t in self.lines:
            for frm, crit, check, to in rules:
                if m == frm and c == crit and k == check:
                    if m == "✗":
                        self.blockers -= 1
                    if to == "✗":
                        self.blockers += 1
                    m, t = to, t + note
                    break
            out.append((m, c, k, t))
        self.lines = out


# лёгкий режим --after-step (Д-49 п. 1): понижаются только критерии конца миграции —
# закрытый список (знак, критерий, проверка, новый знак); всё остальное — как в полном
# режиме, ✗ формы (TRF-01…04, SDLC-08, FMT-01, CORE-06, CORE-09, ВАЛИДАТОР) остаются ✗
_AFTER_STEP_NOTE = " (проверяется полным гейтом перед переносом)"
_AFTER_STEP_DOWNGRADE = (
    ("✗", "CORE-20", "открытые вопросы", "i"),
    ("⚠", "SDLC-05", "service-vision.md", "i"),
    ("⚠", "SDLC-05", "glossary.md", "i"),
    ("✗", "SDLC-04", "матрица: раздел «Покрытие: API ↔ SRS»", "⚠"),
    # проверки переноса 2026-11-19 (П1–П3): в ходе миграции — предупреждение
    ("✗", "SDLC-04", "матрица: структура", "⚠"),
    ("✗", "SDLC-09", "матрица: реестр ID", "⚠"),
    ("✗", "SDLC-04", "матрица: покрытия", "⚠"),
    # П6–П8: слой BRD, секции и гейты, ссылки между слоями
    ("✗", "SDLC-06", "слой BRD", "⚠"),
    ("✗", "SDLC-06", "секции и гейты BRD", "⚠"),
    ("✗", "SDLC-01", "ссылки между слоями BRD и SRS", "⚠"),
    # П9, П11: тип вне набора не описан; внешний вызов без базового контракта
    ("✗", "TRF-04", "типы документов", "⚠"),
    ("✗", "SDLC-02", "внешний вызов → базовый контракт", "⚠"),
)
# корень целевой раскладки (лёгкий режим, Д-49): штатные каталоги комплекта в корне
# репозитория документации. api/ — отдельный блокер TRF-03, здесь не дублируется; служебные
# каталоги вложений (files/, img/ …) — как у карточек корня
_TARGET_ROOT_DIRS = {"brd", "srs", "nfr", "tasks", "api", *HUMAN_DIRS} | _SERVICE_DIRS


def check_staged_root(gate: "Gate", staged: Path) -> None:
    """Лёгкий режим: посторонние каталоги и не-markdown файлы в корне сборки — ✗ TRF-01.
    В полном режиме тот же дефект ловит сторож корня selfcheck на сборке (✗ ПРИБОР); лёгкий
    режим selfcheck не гоняет, поэтому проверяет корень сам — иначе `docs/archive/` уехал бы
    в корень репозитория документации незамеченным (КК, 2026-10-23)."""
    junk = sorted(
        p.name + ("/" if p.is_dir() else "") for p in staged.iterdir()
        if not p.name.startswith(".")
        and ((p.is_dir() and p.name not in _TARGET_ROOT_DIRS)
             or (p.is_file() and p.suffix.lower() not in (".md", ".markdown")
                 and p.name not in BUILD_STUBS)))
    if junk:
        gate.add("✗", "TRF-01", f"в корне целевой раскладки посторонние каталоги и файлы: "
                 f"{', '.join(junk[:8])}{'…' if len(junk) > 8 else ''} — в корне репозитория "
                 "документации только разделы комплекта (brd/, srs/, nfr/, tasks/) и "
                 "markdown; перенести внутрь раздела или удалить", check="корень целевой раскладки")
    else:
        gate.add("✓", "TRF-01", "в корне целевой раскладки только разделы комплекта и markdown",
                 check="корень целевой раскладки")


_NUM_RE = re.compile(r"(?<![\w.\-/])\d+(?:[.,]\d+)?(?![\w\-/])")


def _blocker_key(crit: str, check: str, text: str) -> Tuple[str, str, str]:
    """Ключ сопоставления строки ✗ с прошлым отчётом (--baseline): критерий, проверка и
    результат без отдельно стоящих чисел — «битые ссылки: 30 из 7263» и «…: 31 из 7270»
    один блокер. Числа в составе идентификаторов и имён (proc-001, OQ-55, v2) остаются —
    иначе новый блокер в соседнем файле спрятался бы за старым; номер строки «файл.md:12»
    — отдельное число, заменяется."""
    return (crit.strip(), check.strip(), _NUM_RE.sub("#", " ".join(text.split())))


def read_baseline(path: Path) -> Optional[List[Tuple[str, str, str]]]:
    """Строки ✗ прошлого отчёта гейта (его же таблица «Статус | Критерий | Проверка |
    Результат»); None — таблицы гейта в файле нет."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    rows: List[Tuple[str, str, str]] = []
    seen_head = False
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("| Статус | Критерий | Проверка | Результат |"):
            seen_head = True
            continue
        if not seen_head or not s.startswith("|"):
            continue
        cells = [c.replace("\\|", "|").strip()
                 for c in re.split(r"(?<!\\)\|", s.strip().strip("|"))]
        if len(cells) == 4 and cells[0].startswith("✗"):
            rows.append(_blocker_key(cells[1], cells[2], cells[3]))
    return rows if seen_head else None


def baseline_delta(gate: "Gate", base: List[Tuple[str, str, str]]
                   ) -> Tuple[List[Tuple[str, str, str]], int]:
    """(новые блокеры, ушло K) — сопоставление строк ✗ как мультимножеств ключей."""
    left: Dict[Tuple[str, str, str], int] = {}
    for k in base:
        left[k] = left.get(k, 0) + 1
    new: List[Tuple[str, str, str]] = []
    for m, c, k, t in gate.lines:
        if m != "✗":
            continue
        key = _blocker_key(c, k, t)
        if left.get(key):
            left[key] -= 1
        else:
            new.append((c, k, " ".join(t.split())))
    return new, sum(left.values())


# шапки собранного комплекта: условия переноса и «Затронуто» реестра долгов читают их четыре
# раза — кэш на прогон (очищается в run_gate); на КК ~1500 чтений → ~390
_FM_CACHE: Dict[Path, dict] = {}


def _fm(f: Path) -> dict:
    if f not in _FM_CACHE:
        _FM_CACHE[f] = sc.read_frontmatter(f) or {}
    return _FM_CACHE[f]


# --- шаг 1: сборка комплекта в целевой раскладке ---------------------------

def stage_kit(docs: Path, target: Path) -> Tuple[int, List[str]]:
    """Скопировать комплект без служебных файлов. (файлов, пропущено)."""
    copied = 0
    skipped: List[str] = []
    for p in sorted(docs.rglob("*")):
        rel = p.relative_to(docs)
        # точечные каталоги (.cursor, .claude, .vscode) — локальные обёртки IDE,
        # в комплект не входят (гид «Перенос комплекта», шаблон cursor/)
        if any(part in _SKIP_DIRS or part.startswith(".") for part in rel.parts):
            continue
        if p.is_dir():
            continue
        if p.name in _SKIP_NAMES or p.name.endswith(_SKIP_SUFFIXES):
            skipped.append(rel.as_posix())
            continue
        if len(rel.parts) == 1 and p.name in _REPO_ROOT_FILES:
            continue
        dst = target / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
        copied += 1
    return copied, skipped


def stage_nfr(docs: Path, target: Path) -> Optional[Tuple[str, int]]:
    """Каталог НФТ рядом с docs/ (раскладка канона output/<service>/nfr) — в корень сборки как
    nfr/. (вид, страниц): «перенесён» — скопирован; «два каталога» — nfr/ есть и внутри docs/,
    не копируется. Каталога рядом с docs/ нет — None."""
    sib = docs.parent / "nfr"
    if not sib.is_dir():
        return None
    pages = sorted(p for p in sib.rglob("*") if p.is_file()
                   and not any(x.startswith(".") for x in p.relative_to(sib).parts))
    n = sum(1 for p in pages if p.suffix.lower() == ".md")
    if (docs / "nfr").is_dir():
        return "два каталога", n
    for p in pages:
        dst = target / "nfr" / p.relative_to(sib)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
    return "перенесён", n


# --- шаг 4: условия переноса --------------------------------------------------

def question_candidates(src_root: Path, docs: Path,
                        sources: Optional[Path] = None,
                        explicit: Optional[Path] = None) -> List[Path]:
    """Где гейт ищет журнал open-questions.md, по порядку. Явный путь — первый;
    далее комплект и корень src; рядом с выгрузкой (sources/<service-id>/ —
    родитель каталога confluence/); sources/<имя комплекта>/ — общий
    репозиторий нескольких комплектов, где комплект лежит в
    output/<service-id>/, а журнал — в sources/<service-id>/ (FB-04
    common-dictionary 2026-10-15: оба прежних кандидата были пусты, гейт
    выдал READY при 13 открытых вопросах без долга)."""
    cands: List[Path] = []
    if explicit is not None:
        cands.append(explicit)
    cands += [docs / "open-questions.md", src_root / "open-questions.md"]
    if sources is not None:
        near = sources.parent if sources.name == "confluence" else sources
        cands.append(near / "open-questions.md")
    if docs.name and docs.name not in ("docs", "."):
        cands.append(src_root / "sources" / docs.name / "open-questions.md")
    out: List[Path] = []
    for c in cands:
        if c not in out:
            out.append(c)
    return out


# поле записи журнала «Комплект: <путь корня комплекта от корня репозитория>» — журнал один на
# исходный репозиторий с несколькими комплектами (строки «комплект …» профиля источников); та же
# терпимость к оформлению, что у строки «Статус» (с жирным и без)
_OQ_KIT_RE = re.compile(r"^\s*-\s*(?:\*\*Комплект:?\*\*:?|Комплект:)\s*([^\n]+)$", re.M)
_OQ_PID_RE = re.compile(r"(?<!\d)(\d{6,})(?!\d)")


def _oq_kit_scope(src_root: Path, sources: Optional[Path]):
    """(объявленные комплекты, {page_id: комплект} строк с матчером page_id) по профилю
    источников; None — строк «комплект …» нет, поле записи не читается (прежнее поведение)."""
    profile = _profile_path(sources)[1] if sources is not None else src_root / "README.md"
    krows = kit_rows(profile)
    if not krows:
        return None
    pids: Dict[str, str] = {}
    for matcher, path in krows:
        if matcher.isdigit():
            pids.setdefault(matcher, path)
    return declared_kits(profile), pids


def _oq_entry_kit(num: str, head: str, body: str, scope, here: Optional[str],
                  warns: List[str], opened: bool) -> Optional[str]:
    """Комплект записи журнала: путь из поля «Комплект»; без поля и «docs» — основной (None).
    Значение вне объявленных — ⚠ с номером, запись за основным (в сторону сохранения). Запись без
    поля, открытая и называющая страницу второго комплекта (page_id в заголовке или теле), — ⚠ в
    прогоне основного комплекта; запись остаётся за основным."""
    kits, pids = scope
    m = _OQ_KIT_RE.search(body)
    if m:
        val = m.group(1).strip().strip("`*").strip().strip("/")
        if val in kits:
            return val
        if val != "docs":
            warns.append(f"OQ-{num}: поле «Комплект: {val}» не совпало ни с одним комплектом "
                         "профиля источников (строки «комплект …») и не «docs» — запись считается "
                         "за основным комплектом; поправить значение поля")
        return None
    if opened and here is None:
        hit = next(((pid, pids[pid]) for pid in _OQ_PID_RE.findall(head + "\n" + body)
                    if pid in pids), None)
        if hit is not None:
            warns.append(f"OQ-{num}: открытая запись без поля «Комплект» называет страницу "
                         f"{hit[0]}, объявленную в комплект {hit[1]}/ — запись считается за "
                         f"основным комплектом; если вопрос того комплекта — поле «Комплект: "
                         f"{hit[1]}»")
    return None


def open_questions(src_root: Path, docs: Path, sources: Optional[Path] = None,
                   explicit: Optional[Path] = None, kit: Optional[str] = None,
                   kit_info: Optional[dict] = None) -> Tuple[Optional[Path], List[str]]:
    """Файл журнала и список открытых OQ (пусто — открытых нет). kit — комплект прогона
    (путь строки «комплект …»; "" — основной; None — журнал целиком, как прежде): при строках
    «комплект …» в профиле считаются только записи своего комплекта по полю «Комплект».
    kit_info — сюда пишутся «warns» (строки ⚠) и «other» (открытых записей других комплектов)."""
    scope = _oq_kit_scope(src_root, sources) if kit is not None else None
    here = kit or None
    warns: List[str] = []
    other = 0
    for cand in question_candidates(src_root, docs, sources, explicit):
        if cand.is_file():
            text = cand.read_text(encoding="utf-8", errors="replace")
            opened: List[str] = []
            for num, _head, body in oq_entries(text):
                st = _OQ_STATUS_RE.search(body)
                status = st.group(1).strip().lower() if st else ""
                # класс — по первому слову статуса, как у сторожа B9: «закрыт (…; переоткрыть
                # при …)» — закрыт, подстрока «открыт» внутри пояснения не открывает вопрос (КК,
                # 7 записей); «частично» — открыт (асимметрия ошибок)
                cls = oq_status_class(status) if st else ""
                is_open = not st or cls in ("открыт", "частично") or (
                    cls == "прочие" and any(w in status for w in _OPEN_WORDS))
                if scope is not None and _oq_entry_kit(num, _head, body, scope, here, warns,
                                                       is_open) != here:
                    other += 1 if is_open else 0
                    continue
                if is_open:
                    opened.append(f"OQ-{num}" + ("" if st else " (без строки «Статус»)"))
            if kit_info is not None and scope is not None:
                kit_info.update(warns=warns, other=other)
            return cand, opened
    return None, []


# --- матрица: структура, реестр ID, покрытия (постановка 2026-11-19, П1–П3) ---
#
# Сверку выводимых разделов гейт делает сам (matrix_sync), а не через обёртку selfcheck: та при
# любом отклонении структуры печатает одну строку «i … сверка пропущена», и комплект с матрицей,
# расходящейся с документами, проходил гейт без строки о связях. Решения владельца 19.11:
# порядок шести разделов при верном составе — ⚠, прочие отклонения структуры — ✗; сверка
# разделов идёт при любой структуре; расхождение реестра — ✗ (кроме «ID только упоминается» —
# ⚠); расхождение покрытий функций и процессов, в том числе недостающая колонка шаблона, — ✗ с
# командой пересборки; «Источники миграции» — ⚠ (происхождение, не связи). В режиме --after-step
# все эти строки — ⚠ (_AFTER_STEP_DOWNGRADE).

def _sync_parts(lines: List[str], limit: int = 3) -> List[str]:
    """Строки отчёта matrix_sync («   вид ×N: a; b; …») → «вид ×N (a, b, c…)»."""
    out = []
    for ln in lines:
        head, sep, items = ln.strip().partition(": ")
        if not sep or "×" not in head:
            out.append(ln.strip())
            continue
        its = [x.strip() for x in items.split("; ") if x.strip() and x.strip() != "…"]
        out.append(f"{head} ({', '.join(its[:limit])}{'…' if len(its) > limit else ''})")
    return out


def check_matrix_sync(gate: Gate, staged: Path, docs: Path) -> None:
    matrix = staged / ms.MATRIX
    cmd = f"matrix_sync.py --docs {docs.as_posix()} --write"
    try:
        text = matrix.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        sections = ms.parse_matrix(text)
        kit = ms.Kit(staged, matrix)
        found = ms.structure_findings(sections)
    except Exception as e:  # noqa: BLE001
        gate.add("✗", "SDLC-04", f"сверка матрицы упала: {e!r} — связи не проверены",
                 check="матрица: структура")
        return
    block = [t for c, t in found if c == ms.BLOCK]
    if block:
        gate.add("✗", "SDLC-04", f"структура матрицы не по шаблону ×{len(found)}: "
                 + "; ".join(t for _c, t in found)
                 + " — раздел вне шаблона переносится в приложение «## Приложение. …» после "
                   "разделов шаблона; пересборка matrix_sync.py --write до исправления структуры "
                   "не работает", check="матрица: структура")
    elif found:
        gate.add("⚠", "SDLC-04", f"{found[0][1]} — сверка разделов выполнена, --write порядок "
                 "сохраняет; перестановка — вручную", check="матрица: структура")
    else:
        gate.add("✓", "SDLC-04", "структура матрицы по шаблону", check="матрица: структура")
    by_key: Dict[str, "ms.Section"] = {}
    for s in sections:
        by_key.setdefault(s.key, s)
    reg = by_key.get("registry")
    if reg is not None:
        try:
            rf = ms.registry_findings(reg, kit)
        except Exception as e:  # noqa: BLE001
            rf = [(f"сверка упала: {e!r}", ["—"])]
        soft_kinds = (ms.REG_MENTION, ms.REG_SERVICE)
        hard = [(k, v) for k, v in rf if k not in soft_kinds]
        miss = ms.missing_template_columns(reg)
        if miss:
            hard.append((f"нет колонки {', '.join(f'«{c}»' for c in miss)} — --write добавит",
                         []))
        def _fmt(items):  # noqa: E306
            return "; ".join(f"{k}" + (f" ×{len(v)} ({', '.join(v[:5])}"
                                       f"{'…' if len(v) > 5 else ''})" if v else "")
                             for k, v in items)
        if hard:
            gate.add("✗", "SDLC-09", f"«{reg.title}» расходится с документами: {_fmt(hard)} — "
                     f"строки из документов вносит пересборка ({cmd}), снятие ID — ручной строкой "
                     "реестра (conventions §5)", check="матрица: реестр ID")
        mention = [(k, v) for k, v in rf if k in soft_kinds]
        if mention:
            gate.add("⚠", "SDLC-09", f"«{reg.title}»: {_fmt(mention)}", check="матрица: реестр ID")
        if not hard and not mention:
            gate.add("✓", "SDLC-09", f"«{reg.title}» совпадает с документами",
                     check="матрица: реестр ID")
    for key, types, cols in (("fun", {"function"}, ms.FUN_COLS),
                             ("proc", {"process"}, ms.PROC_COLS)):
        sec = by_key.get(key)
        if sec is None:
            continue
        try:
            lines, _only = ms.check_coverage(sec, kit, types, cols)
        except Exception as e:  # noqa: BLE001
            lines = [f"сверка упала: {e!r}"]
        parts = _sync_parts(lines)
        miss = ms.missing_template_columns(sec)
        if miss:
            parts.append(f"нет колонки {', '.join(f'«{c}»' for c in miss)}")
        if parts:
            gate.add("✗", "SDLC-04", f"«{sec.title}» расходится с документами: "
                     + "; ".join(parts) + f" — связь вносится в тело документа, раздел "
                     f"пересобирается: {cmd}", check="матрица: покрытия")
        else:
            gate.add("✓", "SDLC-04", f"«{sec.title}» совпадает с документами",
                     check="матрица: покрытия")
    src_sec = by_key.get("sources")
    if src_sec is not None:
        try:
            lines = ms.check_sources(src_sec, kit)
        except Exception as e:  # noqa: BLE001
            lines = [f"сверка упала: {e!r}"]
        parts = _sync_parts(lines)
        miss = ms.missing_template_columns(src_sec)
        if miss:
            parts.append(f"нет колонки {', '.join(f'«{c}»' for c in miss)}")
        if parts:
            gate.add("⚠", "SDLC-04", f"«{src_sec.title}» расходится с документами: "
                     + "; ".join(parts) + f" — раздел о происхождении, не о связях; пересборка: "
                     f"{cmd}", check="матрица: источники миграции")
        else:
            gate.add("✓", "SDLC-04", f"«{src_sec.title}» совпадает с документами",
                     check="матрица: источники миграции")


def check_transfer_conditions(gate: Gate, src_root: Path, docs: Path,
                              staged: Path, docs_repo: bool = False,
                              sources: Optional[Path] = None,
                              questions: Optional[Path] = None,
                              kit: Optional[str] = None) -> None:
    matrix = staged / "traceability-matrix.md"
    mtext = matrix.read_text(encoding="utf-8", errors="replace") if matrix.is_file() else ""
    # правило переноса (решение владельца 2026-10-13): открытый вопрос либо
    # закрыт, либо переведён в строку долга матрицы, которая ссылается на
    # вопрос (OQ-NNN) и называет владельца; такой вопрос платформе виден
    # две формы перевода (решение 2026-10-14): (а) ответ на вопрос — отсутствующая
    # цель → строка «нет целевого артефакта…» с упоминанием OQ-NNN; (б) иначе →
    # строка «долг открытый вопрос: «…» … источник: OQ-NNN» с обязательными полями
    # ответственный / ограничение / закрытие — журнал в docs-репозиторий не
    # переезжает, вопрос должен жить в строке целиком (комментарий платформы 13.10)
    translated: set = set()
    incomplete: dict = {}
    unrecognized: List[str] = []
    if mtext:
        _reg, _debts, unrecognized = ld.parse_matrix_full(mtext)
        for _from, typ, _name, _owner, row in _debts:
            if typ.startswith("долг:"):
                f = ld.issue_fields(row) or {}
                if f.get("source"):
                    if f.get("missing"):
                        incomplete[f["source"]] = f["missing"]
                    else:
                        translated.add(f["source"])
            else:
                translated.update(_OQ_REF_RE.findall(row))
    heading = ld.debts_heading(mtext) if mtext else None
    if heading is not None and heading.lower() != ld._DEBTS_HEADING.lower():
        gate.add("✗", "CORE-20",
                 f"раздел долгов назван «{heading}» — норма «{ld._DEBTS_HEADING}»: по этому "
                 "имени раздел читают гейт и платформа (правило чтения долгов в README)",
                 check="имя раздела долгов")
    if unrecognized:
        # нераспознанный долг — непроверенное обязательство: READY с ним
        # подтвердить нельзя (ЗК-29 ОНБ-В; в самопроверке это ⚠, здесь ✗)
        gate.add("✗", "CORE-20",
                 f"строк раздела «Долги по ссылкам» не распознано: {len(unrecognized)} — "
                 "каждая строка раздела обязана быть одного из форматов долга "
                 "(см. link_debts); первая: " + unrecognized[0][:100],
                 check="нераспознанные долги")
    kit_info: dict = {}
    oq_file, opened = open_questions(src_root, docs, sources, questions, kit, kit_info)
    if kit_info:
        # журнал общий для исходного репозитория с несколькими комплектами: считаются записи
        # своего комплекта (поле «Комплект»), чужие — числом, без молчаливого пропуска
        gate.add("i", "CORE-20", f"журнал вопросов общий для репозитория: считаются записи "
                 f"комплекта {kit + '/' if kit else 'основной docs/'} (поле «Комплект»; без поля — "
                 f"основной); открытых записей других комплектов: {kit_info['other']}",
                 check="открытые вопросы")
        for w in kit_info["warns"]:
            gate.add("⚠", "CORE-20", w, check="поле «Комплект» журнала вопросов")
    if oq_file is None and docs_repo:
        gate.add("i", "CORE-20", "режим репозитория документации: журнал open-questions.md "
                 "сюда не переезжает (TRF-02), открытые вопросы комплекта — строки долга вида "
                 "«открытый вопрос» в матрице (реестр долгов отчёта)",
                 check="открытые вопросы")
    elif oq_file is None:
        # FB-04 common-dictionary (2026-10-15): предупреждение давало READY
        # при 13 открытых вопросах без долга — журнал просто лежал в
        # sources/<service-id>/. Непроверенные вопросы — не подтверждённый
        # CORE-20, READY подтвердить нельзя (асимметрия ошибок)
        looked = ", ".join(
            c.relative_to(src_root).as_posix() if c.is_relative_to(src_root)
            else c.as_posix()
            for c in question_candidates(src_root, docs, sources, questions))
        gate.add("✗", "CORE-20", "журнал open-questions.md не найден — открытые "
                 f"вопросы не проверены, READY подтвердить нельзя (искали: {looked}); "
                 "укажите --questions <файл> или положите журнал в одно из этих мест",
                 check="открытые вопросы")
    else:
        still_open = [o for o in opened if o.split(" ")[0] not in translated
                      and o.split(" ")[0] not in incomplete]
        moved = [o for o in opened if o.split(" ")[0] in translated]
        partial = [o.split(" ")[0] for o in opened if o.split(" ")[0] in incomplete]
        if partial:
            gate.add("✗", "CORE-20", "строки долга из вопроса неполны: "
                     + "; ".join(f"{q} — нет полей {', '.join(incomplete[q])}" for q in partial[:6])
                     + " — вопрос должен жить в строке целиком: формулировка, причина, "
                       "ответственный, ограничение, закрытие (журнал в docs-репозиторий не переезжает)",
                     check="открытые вопросы")
        if still_open:
            gate.add("✗", "CORE-20", f"открытые вопросы без долга в матрице: {len(still_open)} "
                     f"({', '.join(still_open[:8])}{'…' if len(still_open) > 8 else ''}) — "
                     "платформа журнал src не читает; закрыть либо перевести в строку долга "
                     "матрицы, которая несёт вопрос целиком: формулировку, причину, ответственного, "
                     "ограничение, условие закрытия и источник OQ-NNN (если ответ — отсутствующий "
                     "документ, допустима строка долга по ссылке с упоминанием OQ-NNN)",
                     check="открытые вопросы")
        elif not partial:
            gate.add("✓", "CORE-20", f"открытых вопросов без долга нет ({oq_file.name})",
                     check="открытые вопросы")
        if moved:
            gate.add("i", "CORE-20", f"переведены в долги матрицы: {len(moved)} "
                     f"({', '.join(moved[:8])}{'…' if len(moved) > 8 else ''}) — вопрос не решён, "
                     "но виден платформе целиком, с ответственным и ограничением",
                     check="открытые вопросы")
        # запись, закрытая словами без канала (коммит, тег или «без изменений»; норма закрытия
        # с 2026-11-03), проходит выше как закрытая — блокер переноса (замечание ОНБ-В 77;
        # ⚠ с 2026-11-07, ✗ — пакет П3, решение владельца 2026-11-09 по замеру: КК 39 закрытий,
        # ложных 0). Признак — сторож формы закрытия review_guards: один дом, второго регэкспа нет
        for ln in check_oq_close_form(oq_file):
            gate.add("✗", "CORE-20", ln[2:] if ln.startswith(("✗ ", "⚠ ")) else ln,
                     check="форма закрытия вопросов")
    if matrix.is_file():
        check_matrix_sync(gate, staged, docs)
        cov = api_coverage(staged)
        if cov and cov["section"]:
            # П4–П5 (постановка 2026-11-19): пустой раздел при карточках собственных методов без
            # причины в шапке раздела и карточка метода в контуре Экосистемы, не названная в
            # разделе, — ✗; карточки части вне контура и README-реестры не считаются
            for mark, text in api_coverage_lines(cov):
                gate.add(mark, "SDLC-04", text, check="матрица: раздел «Покрытие: API ↔ SRS»")
        else:
            gate.add("✗", "SDLC-04", "раздела нет — "
                     "планировщик платформы определяет по нему репозитории кода; "
                     "раздел обязателен даже пустым (шаблон матрицы)",
                     check="матрица: раздел «Покрытие: API ↔ SRS»")
    # (отсутствие матрицы — ✗ прибора, здесь не дублируем)

    api_dirs = [p for p in staged.rglob("api") if p.is_dir()]
    yamls = []
    for f in staged.rglob("*.y*ml"):
        if f.suffix.lower() in (".yaml", ".yml"):
            head = f.read_text(encoding="utf-8", errors="replace")[:2000]
            if re.search(r"^(openapi|asyncapi):", head, re.M):
                yamls.append(f.relative_to(staged).as_posix())
    if api_dirs or yamls:
        what = ", ".join([d.relative_to(staged).as_posix() + "/" for d in api_dirs]
                         + yamls[:3])
        gate.add("✗", "TRF-03", f"контракты в комплекте ({what}) — OpenAPI/AsyncAPI "
                 "живут в api-specification/ репозитория кода, копии в "
                 "docs-репозиторий не переносятся", check="контракты в комплекте")
    else:
        gate.add("✓", "TRF-03", "каталога api/ и YAML-контрактов нет", check="контракты в комплекте")

    readme = staged / "README.md"
    rtext = readme.read_text(encoding="utf-8", errors="replace") if readme.is_file() else ""
    if not readme.is_file():
        gate.add("✗", "SDLC-08", "README.md комплекта отсутствует — точка входа "
                 "внешних читателей (шаблон docs-readme.md)", check="README комплекта")
    else:
        if sc._LEGEND_HEAD_RE.search(rtext):
            gate.add("✓", "SDLC-08", "README.md есть, раздел «Условные обозначения» есть",
                     check="README комплекта")
        else:
            gate.add("⚠", "SDLC-08", "README.md без раздела «Условные обозначения» — "
                     "внешние читатели не узнают контуры, части и типы комплекта",
                     check="README комплекта")
    # домен (решение владельца 2026-10-12): при режиме «Глоссарий: доменный»,
    # объявленном в README домена (в docs-репо — корень, в src — профиль),
    # глоссария в комплекте нет по правилу, не по недосмотру
    gmode = (sc.domain_glossary_mode(docs.parent / "README.md")
             or sc.domain_glossary_mode(src_root / "README.md"))
    for name, crit in (("service-vision.md", "SDLC-05"), ("glossary.md", "SDLC-05")):
        if (staged / name).is_file():
            gate.add("✓", crit, f"{name} есть", check=name)
        elif name == "glossary.md" and gmode == "domain":
            gate.add("✓", crit, "glossary.md в комплекте нет по правилу: режим "
                     "«Глоссарий: доменный» объявлен в README домена", check=name)
        else:
            gate.add("⚠", crit, f"{name} отсутствует (у платформы обязателен только "
                     "для нового сервиса; чек-лист DoR требует)", check=name)
    nested = [p for p in staged.rglob("docs") if p.is_dir()]
    if nested:
        gate.add("✗", "TRF-01", "внутри комплекта есть каталог docs/ — обёртка "
                 "недопустима (валидатор платформы: E_KIT_DOCS_WRAPPER)", check="обёртка docs/")
    # TRF-04 / SDLC-01: типы документов вне закрытого набора платформы — перечень
    # исключений к согласованию (комментарий платформы: объявление в README не равно
    # согласованию, если стандарт требует согласования)
    # П9 (постановка 2026-11-19): тип вне набора, не описанный в README, — ✗ (прежде i); описан —
    # i «исключение к согласованию»; тип из набора, не описанный, — ⚠. «Описан» — токен типа в
    # «Условных обозначениях» либо объявленный ID-префикс его документов (префикс — из комплекта,
    # не из словаря); один дом с самопроверкой — ids_domain.doc_types
    # каталоги людей (bpm/, tech_docs/ — К-03) правят люди: не типы, не реестры, не ссылки
    kit_md = [f for f in sorted(staged.rglob("*.md")) if not in_human_dir(f, staged)]
    for mark, text in doc_types_lines(doc_types(kit_md, rtext),
                                      readme=readme.is_file()):
        gate.add(mark, "TRF-04", text, check="типы документов")
    # П10: README — точка входа: ссылка на матрицу трассировки (SDLC-08); подраздел «Долги по
    # ссылкам» проверяется строкой CORE-20 «перенесённые долги»
    if readme.is_file():
        if _README_MATRIX_LINK_RE.search(rtext):
            gate.add("✓", "SDLC-08", "README ссылается на traceability-matrix.md",
                     check="README: ссылка на матрицу")
        else:
            gate.add("⚠", "SDLC-08", "README не ссылается на traceability-matrix.md — внешний "
                     "читатель не найдёт матрицу трассировки из точки входа",
                     check="README: ссылка на матрицу")
    # П11: карточка внешнего вызова ведёт к базовому контракту (SDLC-02)
    for mark, text in call_ext_lines(call_ext_without_contract(staged)):
        gate.add(mark, "SDLC-02", text, check="внешний вызов → базовый контракт")
    # SDLC-08: каталоги карточек без README-реестра
    no_readme: List[str] = []
    for d in sorted({f.parent for f in kit_md if _fm(f).get("id")}):
        if d == staged or d.name in _SERVICE_DIRS:
            continue
        if not (d / "README.md").is_file():
            no_readme.append(d.relative_to(staged).as_posix())
    if no_readme:
        gate.add("⚠", "SDLC-08", f"каталоги с карточками без README-реестра: {len(no_readme)} "
                 f"({', '.join(no_readme[:6])}{'…' if len(no_readme) > 6 else ''}) — подключению не "
                 "мешает (обязателен README корня); реестр может быть общим в родительском каталоге, "
                 "тогда укажите это в README комплекта",
                 check="README каталогов")
    # FMT-01: защита от обхода — файл .txt в examples/, который разбирается как
    # JSON/XML, был рабочим примером, переименованным ради PASS. Разбор — тот же строгий, что у
    # selfcheck (artifacts._parse_structured): JSON — только по виду «{…}»/«[…]», XML — «<…».
    # YAML здесь не пробуется: он принимает JSON с висячей запятой (КК intc-001/005, гейт 5.4 —
    # гейт считал «рабочим» пример, который selfcheck видит невалидным), а прозу — как скаляр
    parse_txt: List[str] = []
    for f in staged.rglob("*.txt"):
        if "examples" not in f.relative_to(staged).parts or in_human_dir(f, staged):
            continue
        raw = f.read_bytes().lstrip(b"\xef\xbb\xbf")
        head = raw.lstrip()[:1]
        ext = ".json" if head in (b"{", b"[") else ".xml" if head == b"<" else None
        if ext and sc._parse_structured(raw, ext) is None:
            parse_txt.append(f.relative_to(staged).as_posix())
    if parse_txt:
        gate.add("⚠", "FMT-01", f"пример помечен фрагментом (.txt), но разбирается: "
                 f"{', '.join(parse_txt[:5])}{'…' if len(parse_txt) > 5 else ''} — проверьте "
                 "назначение файла, ожидаемый формат и источник: готовый рабочий пример несёт "
                 "расширение формата, .txt — только для фрагментов и примеров, невалидных в источнике",
                 check="структурные файлы")
    # CORE-09: внешние ссылки — доступность для платформы проверяется человеком
    hosts: Dict[str, int] = {}
    for f in kit_md:
        text = f.read_text(encoding="utf-8", errors="replace")
        for u in _EXT_LINK_RE.findall(text):
            h = re.sub(r"^https?://([^/]+).*$", r"\1", u)
            hosts[h] = hosts.get(h, 0) + 1
    if hosts:
        gate.add("i", "CORE-09", "внешних ссылок " + str(sum(hosts.values())) + ": "
                 + ", ".join(f"{h} ×{n}" for h, n in sorted(hosts.items(), key=lambda x: -x[1])[:6])
                 + " — доступность для платформы и агентов проверяется вручную",
                 check="внешние ссылки")
    # долги, переживающие перенос (решение 2026-10-10, P-18): строки
    # раздела «Долги по ссылкам» едут как есть, а правило их чтения как
    # поручений объявляет README («Условные обозначения» → «Долги по
    # ссылкам»); есть долги без правила — внешний читатель их не поймёт
    if matrix.is_file():
        _, debts = ld.parse_matrix(mtext)
        if debts:
            cross = sum(1 for d in debts if d[3])
            n_issue = sum(1 for d in debts if d[1].startswith("долг:"))
            has_rule = readme.is_file() and "Долги по ссылкам" in rtext
            mark = "✓" if has_rule else "✗"
            gate.add(mark, "CORE-20",
                     f"перенесённые долги: {len(debts)}, из них межсервисных {cross}"
                     + (f", без отсутствующей цели {n_issue}" if n_issue else "")
                     + (" — правило чтения объявлено в README" if has_rule else
                        " — README не объясняет раздел «Долги по ссылкам» "
                        "(подраздел «Условных обозначений», шаблон docs-readme.md)"),
                     check="перенесённые долги")


# --- слой BRD (постановка 2026-11-19, П6–П8) -------------------------------------
#
# Признаки и правила — kitcheck/checks/brd.py (один дом с самопроверкой, где эти строки — ⚠).
# Здесь — знаки полного режима: нет слоя у продуктового сервиса (или сервис не найден, каталог
# недоступен) — ✗, отсрочка ключом --brd-deferred — ⚠; секции и гейты BRD-5 — ✗, пересчёт трёх
# счётчиков — ⚠; ссылка между слоями из тела документа — ✗; файлы README.md — навигация, проверкой
# не рассматриваются.

def check_brd(gate: Gate, staged: Path, catalog: Optional[Path],
              deferred: Optional[str]) -> dict:
    try:
        info = brd_layer(staged, catalog)
    except Exception as e:  # noqa: BLE001
        gate.add("✗", "SDLC-06", f"проверка слоя BRD упала: {e!r}", check="слой BRD")
        return {}
    for mark, text in brd_layer_lines(info, deferred):
        gate.add(mark, "SDLC-06", text, check="слой BRD")
    if not info["brd"]:
        return info
    try:
        for mark, chk, text in brd_gates_lines(staged):
            gate.add(mark, "SDLC-06", text, check=chk)
        links = layer_links_lines(layer_links(staged))
    except Exception as e:  # noqa: BLE001
        gate.add("✗", "SDLC-06", f"проверка секций BRD упала: {e!r}", check="секции и гейты BRD")
        return info
    for mark, text in links:
        gate.add(mark, "SDLC-01", text, check="ссылки между слоями BRD и SRS")
    if not links:
        gate.add("✓", "SDLC-01", "ссылок между слоями BRD и SRS нет (conventions §5.4)",
                 check="ссылки между слоями BRD и SRS")
    return info


# --- долги на собственный заход -------------------------------------------------
#
# Слой проверки: конвейер (таблица «Слои прибора» README канона): опись и план миграции есть,
# пока идёт перенос из выгрузки; без описи признак А не проверяется, об этом говорит строка.
#
# Долг «нет целевого артефакта» объективен, когда источника цели нет в выгрузке. Два признака
# обратного, оба по форме строки и по описи (create-artifact, «Недостающая цель ссылки»):
# Б — цель карточка вызова: её источник — страница потребителя, то есть сам FROM-ID;
# А — имя цели совпадает с титулом страницы описи вне структурных классов. Формы «у владельца»
# и «нет базового контракта» — долг за описанием на стороне владельца, в признаки не входят.
# Сопоставление имени с титулом — правило link_debts._title_match; страница с дословно тем же
# титулом решает первой, иначе замороженная «[КК_БК] X» считалась бы живой «[КК_ЛК] X». Не
# сопоставлено — долг объективный: признак сигналит приёмке и требований не снимает.
_OWN_DEBT_OTHER_TYPES = ("nfr-gap", "параметр", "base-contract")
_CALL_TYPE = "contract-call"
_CALL_SKILL_RE = re.compile(r"требуется\s+заход\s+create-contract-call", re.IGNORECASE)
# запись о переносе в хвосте строки долга: «; перенос: решение владельца <дата>, срок: <…>»
_TRANSFER_MARK_RE = re.compile(r";\s*перенос:", re.IGNORECASE)
_TRANSFER_RECORD_RE = re.compile(
    r";\s*перенос:\s*решение\s+владельца\s+(?:\d{4}-\d{2}-\d{2}|\d{2}\.\d{2}\.\d{4})\s*,"
    r"\s*срок:\s*[^;|\s]", re.IGNORECASE)
# тег в начале имени «[КК_ЛК] …»: у разных тегов — разные страницы
_TAG_RE = re.compile(r"^\[[^\]]+\]")
# строка долга сообщает, что страницы цели нет в выгрузке: «— страница NNN вне выгрузки»
_OUT_OF_EXPORT_RE = re.compile(r"вне\s+выгрузки", re.IGNORECASE)
# класс страницы здесь — по строке описи; файл выгрузки нужен classify только для «бинарных»
_NO_PAGE_FILE = Path("__файл_страницы_не_читается__")


def _inventory_titles(inventory: Path, plan: Optional[Path]
                      ) -> Tuple[List[Tuple[str, str, str]], Dict[str, str]]:
    """Страницы описи с титулом: ([(титул, page_id, класс)], {титул страницы вне структурных
    классов: page_id})."""
    inv = cov.read_inventory(inventory)
    slugs, plan_text = cov.plan_slugs(plan) if plan is not None else (set(), "")
    pages = [(r["title"], pid, cov.classify(pid, _NO_PAGE_FILE, inv, slugs, plan_text))
             for pid, r in inv.items() if r.get("title")]
    return pages, {t: pid for t, pid, cl in pages if cl == cov.GAP}


def _source_page(name: str, pages: List[Tuple[str, str, str]], live: Dict[str, str]) -> str:
    """page_id страницы описи вне структурных классов, с которой совпадает имя цели; иначе «»."""
    nn = ld._norm(name)
    exact = [(pid, cl) for t, pid, cl in pages if ld._norm(t) == nn]
    if exact:
        return next((pid for pid, cl in exact if cl == cov.GAP), "")
    # имя и титул с разными тегами — разные страницы, совпадение хвоста не основание (постановка
    # 2026-11-09, П-7: «[КК_ЗК] X» вне выгрузки сопоставлялось с «[КК_Заявки] X» описи); имя
    # без тега сопоставляется, как прежде
    tag = _TAG_RE.match(nn)
    cand = [t for t in live
            if not (tag and _TAG_RE.match(ld._norm(t))
                    and _TAG_RE.match(ld._norm(t)).group(0) != tag.group(0))]
    hit = ld._title_match(name, cand)
    return live[hit] if hit else ""


def own_target_debts(matrix_text: str, inventory: Optional[Path],
                     plan: Optional[Path]) -> dict:
    """Строки долга на собственный заход: сводка (a, b, k, partial, total) и rows — строки с
    признаком или с записью переноса. Строка с полной записью считается в k, не в a и b."""
    pages, live = _inventory_titles(inventory, plan) if inventory is not None else ([], {})
    out = {"a": 0, "b": 0, "k": 0, "partial": 0, "total": 0, "out_of_export": 0, "rows": [],
           "inventory": inventory is not None}
    for from_ids, typ, name, owner, raw in ld.parse_matrix(matrix_text)[1]:
        if typ.startswith("долг:") or typ in _OWN_DEBT_OTHER_TYPES or owner is not None:
            continue
        # строка сама говорит, что страницы цели в выгрузке нет, — не долг на собственный заход
        # (постановка 2026-11-09, П-7), из счёта исключается
        if _OUT_OF_EXPORT_RE.search(raw):
            out["out_of_export"] += 1
            continue
        out["total"] += 1
        is_call = typ.lower() == _CALL_TYPE or bool(_CALL_SKILL_RE.search(raw))
        page = "" if is_call or not name else _source_page(name, pages, live)
        sign = "Б" if is_call else "А" if page else ""
        recorded = bool(_TRANSFER_RECORD_RE.search(raw))
        partial = not recorded and bool(_TRANSFER_MARK_RE.search(raw))
        if recorded:
            out["k"] += 1
        elif sign:
            out["a" if sign == "А" else "b"] += 1
        if partial:
            out["partial"] += 1
        if sign or recorded:
            out["rows"].append({"from": ", ".join(from_ids) or "—", "type": typ,
                                "name": name or "—", "sign": sign or "—", "page_id": page or "—",
                                "transfer": "запись" if recorded else "неполная" if partial else "—"})
    return out


def check_own_debts(gate: Gate, staged: Path, docs: Path, after_step: bool,
                    mode: str = "warn",
                    kit_files: Optional[Tuple[Optional[Path], Optional[Path]]] = None
                    ) -> Optional[dict]:
    """Строка CORE-20 «долги на собственный заход». Режим --after-step — i: в ходе миграции цель
    следующего захода норма. Полный режим — ⚠, вердикт не меняет; при mode="block" строки А и Б
    без записи переноса — ✗. kit_files — (опись, план миграции), выбранные run_gate (явный
    --inventory сильнее локатора); без параметра — локатор рядом с комплектом."""
    matrix = staged / "traceability-matrix.md"
    if not matrix.is_file():
        return None
    inv, plan = kit_files if kit_files is not None else (
        find_kit_file(docs, "inventory.md"), find_kit_file(docs, "migration-plan.md"))
    res = own_target_debts(matrix.read_text(encoding="utf-8", errors="replace"), inv, plan)
    n_signed = res["a"] + res["b"]
    text = (f"долги «требуется заход» при источнике в выгрузке: А — {res['a']}, "
            f"Б (карточки вызова) — {res['b']}; с записью переноса — {res['k']}")
    if res.get("out_of_export"):
        text += f"; строк «вне выгрузки» — {res['out_of_export']} (вне счёта)"
    if res["partial"]:
        text += (f"; запись переноса без даты или срока — {res['partial']} "
                 "(такие строки считаются без записи)")
    if not res["inventory"] and res["total"]:
        text += "; описи нет — признак А не проверялся"
    if n_signed:
        text += (" — цель с источником в выгрузке создаётся в этом заходе, иначе перенос "
                 "записывается в строке долга решением владельца (create-artifact, «Недостающая "
                 "цель ссылки»); перечень — в реестре долгов отчёта (--report)")
    if not res["total"] or not (n_signed or res["k"] or not res["inventory"]):
        mark = "✓"
    elif after_step or not n_signed:
        mark = "i"
    else:
        mark = "✗" if mode == "block" else "⚠"
    gate.add(mark, "CORE-20", text, check="долги на собственный заход")
    return res


# --- шаг 2: прибор миграции -----------------------------------------------------

def kit_inventory(gate: Gate, docs: Path, inventory: Optional[Path] = None
                  ) -> Tuple[Optional[Path], Optional[Path]]:
    """(опись, план миграции) для прибора и строки долгов на собственный заход + строка отчёта
    «опись: …». Явный --inventory сильнее локатора: в репозиторий документации опись не
    переносится (stage_kit копирует только комплект), на переходный период её дают из src;
    план тогда берётся рядом с этой описью. Файла по ключу нет — ✗, без тихого отката к описи
    рядом с комплектом (асимметрия: «нашлась не та опись» хуже явного отказа)."""
    if inventory is not None:
        if not inventory.is_file():
            gate.add("✗", "ПРИБОР", f"опись (--inventory) не найдена: {inventory.as_posix()} — "
                     "помилования по описи не действуют", check="опись выгрузки")
            return None, None
        plan = inventory.parent / "migration-plan.md"
        plan = plan if plan.is_file() else None
        gate.add("i", "ПРИБОР", f"опись: {inventory.as_posix()} (внешняя, --inventory); план "
                 f"миграции: {plan.as_posix() if plan else 'рядом с описью не найден'}",
                 check="опись выгрузки")
        return inventory, plan
    inv = find_kit_file(docs, "inventory.md")
    if inv is None:
        gate.add("i", "ПРИБОР", "опись: не найдена — помилования по описи не действуют (доводы "
                 "прибора по описи, признак А долгов на собственный заход); репозиторий "
                 "документации на переходный период — --inventory <src>/inventory.md",
                 check="опись выгрузки")
        return None, find_kit_file(docs, "migration-plan.md")
    gate.add("i", "ПРИБОР", f"опись: {inv.as_posix()}", check="опись выгрузки")
    return inv, find_kit_file(docs, "migration-plan.md")


def find_sources(src_root: Path) -> Optional[Path]:
    for rel in ("sources/confluence", "confluence"):
        if (src_root / rel).is_dir():
            return src_root / rel
    return None


def run_selfcheck(gate: Gate, staged: Path, sources: Optional[Path],
                  strict: bool, inventory: Optional[Path] = None,
                  raw: Optional[Path] = None, bundle: Optional[Path] = None,
                  kit: str = "", catalog: Optional[Path] = None) -> None:
    """selfcheck на собранной копии комплекта. inventory — опись выгрузки источника
    (inventory.md рядом с docs/ или в корне репозитория документации, либо явный --inventory):
    в копию она не переносится, а доводы прибора по описи (копия страницы метода, страница вне
    подсервиса) без неё не срабатывают — гейт расходился бы с прямым прогоном того же дерева.
    raw, bundle — ключи selfcheck --raw / --bundle как есть. kit — комплект прогона в исходном
    репозитории с несколькими комплектами (строка «комплект <путь>» профиля; "" — основной):
    копия лежит во временном каталоге, по её месту комплект не определить — передаётся явно."""
    try:
        report, ok = sc.run(staged, sources, strict=strict, inventory=inventory,
                            raw=raw, bundle=bundle, kit=kit, catalog=catalog)
    except Exception as e:  # noqa: BLE001
        gate.add("✗", "ПРИБОР", f"selfcheck упал: {e!r} — комплект не проверен")
        return
    block: Optional[Tuple[str, str, str]] = None  # (знак подстрок, критерий, проверка)
    for ln in report:
        s = ln.rstrip()
        st = s.strip()
        if not st or st.startswith("ИТОГО") or st.startswith("i "):
            block = None
            continue
        if s.startswith("   ") and st.startswith("предупреждение: санкционированное отклонение"):
            # снятое заметкой о санкционированном отклонении (2026-11-11, card_deviation): строка
            # группы — предупреждение гейта и при ✗, и при ⚠ группы; вердикт не меняет
            gate.add("⚠", "ПРИБОР", st, check="санкционированное отклонение")
            continue
        if block is not None and s.startswith("   "):
            gate.add(block[0], block[1], st, check=block[2])  # подстроки — причины
            continue
        block = None
        if st.startswith(("✓", "✗", "⚠")):
            mark = st[0]
            crit = next((c for key, c in _SELFCHECK_CRITERIA if key in st), "ПРИБОР")
            if mark == "✗":
                gate.add(mark, crit, st[1:].strip())
                if st.endswith(":"):
                    block = ("i", crit, st[1:].strip().rstrip(":"))  # причины — информационно
            elif mark == "⚠" and "условные обозначения README" in st:
                block = ("⚠", "SDLC-08", "самоописание README")  # подстроки — сами сигналы
            elif not s.startswith(" ") and st.startswith("⚠ примеры:"):
                # класс «примеры» (содержимое примера — не брак): строка уровня комплекта
                # (структурный файл не разбирается) — ⚠ того же критерия, текст как в selfcheck;
                # строки карточек (с отступом) — в счётчике «⚠ примеры» строки ИТОГО
                gate.add("⚠", crit, st[1:].strip(), check="примеры")
            elif not s.startswith(" ") and st.startswith("⚠ карточка вызова — "):
                # сторож «в карточке вызова нет алгоритмов» (шаблон contract-call.md, 11.11.2026):
                # строка с числом карточек на признак, без блокировки; перечень — в --out selfcheck;
                # i-строки сторожа гейт не переносит
                gate.add("⚠", crit, st[1:].strip(), check="карточка вызова без алгоритмов")
            elif not s.startswith(" ") and st.startswith("⚠ карточка внутреннего контракта — "):
                # сторож «в карточке внутреннего контракта нет алгоритма» (шаблон
                # internal-contracts.md, 13.11.2026) — так же, как сторож карточек вызова: строка
                # с числом карточек на признак, без блокировки; перечень — в --out selfcheck
                gate.add("⚠", crit, st[1:].strip(), check="карточка контракта без алгоритма")
            elif not s.startswith(" ") and st.startswith("⚠ функция метода — "):
                # сторож «контур функции метода не совпадает с контуром контракта» (шаблоны
                # internal-contracts.md, function.md, 14.11.2026): строка с числом пар, без
                # блокировки; перечень — в --out selfcheck
                gate.add("⚠", crit, st[1:].strip(), check="контур функции метода")
    total = next((ln for ln in report if ln.startswith("ИТОГО")), "")
    mode = ("полный профиль" if strict else "командный профиль") + (
        f", источники {sources.as_posix()}" if sources else ", БЕЗ источников")
    gate.add("✓" if ok else "✗", "ПРИБОР",
             f"{total.replace('ИТОГО: ', '')}", check=f"selfcheck ({mode})")


# --- шаг 3: валидатор платформы -------------------------------------------------

def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=120)


def run_validator(gate: Gate, staged: Path, validator: Path,
                  layout: Optional[Path]) -> Optional[dict]:
    if not validator.is_file():
        gate.add("✗", "ВАЛИДАТОР", f"валидатор платформы не найден: {validator} — "
                 "половина гейта не выполнена (осознанный пропуск — --no-validator)")
        return None
    # временный git-репозиторий: пустой коммит → комплект, чтобы валидатор
    # показал все находки, а не дельту относительно базы
    try:
        for args in (("init", "-q"), ("config", "user.email", "gate@local"),
                     ("config", "user.name", "transfer-gate"),
                     ("commit", "-q", "--allow-empty", "-m", "empty")):
            r = _git(staged, *args)
            if r.returncode != 0:
                raise RuntimeError(r.stderr.strip()[:200])
        base = _git(staged, "rev-parse", "HEAD").stdout.strip()
        _git(staged, "add", "-A")
        r = _git(staged, "commit", "-q", "-m", "kit")
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip()[:200])
    except Exception as e:  # noqa: BLE001
        gate.add("✗", "ВАЛИДАТОР", f"не удалось подготовить git-репозиторий для "
                 f"валидатора: {e} — половина гейта не выполнена")
        return None
    # обёртка: каталог скрипта в пути поиска (-I его не добавляет — v0.14.0 импортирует
    # соседний russian_yo), находки «ё» скрипта отключены — полный счёт делает check_yo
    cmd = [sys.executable, "-I", str(_VALIDATOR_WRAPPER), str(validator),
           "--repo", str(staged), "--role", "SA",
           "--base-ref", base, "--head-ref", "HEAD", "--format", "json",
           "--max-findings", "200"]
    if layout is not None:
        cmd += ["--layout", str(layout)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=600)
    except Exception as e:  # noqa: BLE001
        gate.add("✗", "ВАЛИДАТОР", f"валидатор не запустился: {e!r}")
        return None
    if r.returncode == 2 or not r.stdout.strip():
        gate.add("✗", "ВАЛИДАТОР", "валидатор не смог завершить проверку: "
                 + (r.stderr.strip().splitlines() or ["(без вывода)"])[-1][:200])
        return None
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        gate.add("✗", "ВАЛИДАТОР", "валидатор вернул не JSON: " + r.stdout[:120])
        return None
    findings = data.get("findings", [])
    for f in findings:
        code = f.get("code", "E_?")
        crit = _VALIDATOR_CRITERIA.get(code, "ВАЛИДАТОР")
        where = f.get("path", "?") + (f":{f['line']}" if f.get("line") else "")
        gate.add("✗", crit, f"{where}: {f.get('detail', '')}"[:300], check=f"валидатор {code}")
    summary = data.get("summary", {})
    errors = summary.get("errors", len(findings))
    if errors == 0:
        gate.add("✓", "ВАЛИДАТОР", "ошибок нет", check="валидатор платформы")
    elif summary.get("truncated"):
        gate.add("✗", "ВАЛИДАТОР", f"валидатор платформы: ошибок {errors}, показаны "
                 f"первые {len(findings)}")
    return data


# --- шаг 3а: буква «ё» ядром платформы (ключ --yo) --------------------------------
# Решения владельца 12.12.2026: проверка включается ключом --yo, по умолчанию выключена и
# видна строкой i; считает ядро russian_yo копии со словарём копии (platform_yo.yo_findings —
# validate() скрипта на том же снимке, полный счёт без предела 200); находки — ✗; каталог
# tasks/ в корне репозитория или комплекта проверкой «ё» не читается (замечание владельца
# 12.12; прочие находки скрипта в tasks/ — как были); исправление — yo_fix.py, гейт только
# читает.
_YO_OFF = "буква «ё»: проверка выключена — ключ --yo; исправление — yo_fix.py"
_YO_CHECK = "буква «ё»"


def check_yo(gate: Gate, staged: Path, validator: Path, layout: Optional[Path],
             yo: bool, no_validator: bool, validator_ran: bool) -> Optional[dict]:
    if not yo:
        gate.add("i", "ВАЛИДАТОР", _YO_OFF, check=_YO_CHECK)
        return None
    if no_validator:
        gate.add("⚠", "ВАЛИДАТОР", "буква «ё»: проверка запрошена ключом --yo, но не "
                 "выполнена — валидатор отключён ключом --no-validator", check=_YO_CHECK)
        return None
    if not validator_ran or not (staged / ".git").exists():
        gate.add("⚠", "ВАЛИДАТОР", "буква «ё»: проверка запрошена ключом --yo, но не "
                 "выполнена — валидатор платформы не запустился", check=_YO_CHECK)
        return None
    try:
        found = pyo.yo_findings(staged, layout, validator.parent.parent)
    except Exception as e:  # noqa: BLE001
        gate.add("⚠", "ВАЛИДАТОР", f"буква «ё»: проверка запрошена ключом --yo, но не "
                 f"выполнена — ядро копии не загрузилось: {e!r}"[:300], check=_YO_CHECK)
        return None
    s = pyo.summary(found)
    a = s["all"]
    gate.add("i", "ВАЛИДАТОР",
             f"буква «ё»: находок ядра {a['total']} — пропусков {a[pyo.MISSING]} (вне кавычек "
             f"{a[pyo.OUTSIDE]}, внутри кавычек {a[pyo.INSIDE]}, позиция не определена "
             f"{a[pyo.UNKNOWN]}), неверных пометок yo-exact {a[pyo.EXCEPTION]}, файлов не "
             f"разобрано {a[pyo.UNCHECKED]}; {pyo.TITLE} {a[pyo.TITLE]} в {s['title_files']} "
             "файлах — не правится (дословное наименование страницы-источника); каталог tasks/ "
             "не проверяется", check=_YO_CHECK)
    a = s["rest"]  # в ✗ — без title шапки (решение владельца 12.12)
    if a["total"]:
        first = ", ".join(f"{p} ({n})" for p, n in s["files"][:3])
        parts = [f"пропусков {a[pyo.MISSING]} (вне кавычек {a[pyo.OUTSIDE]}, внутри кавычек "
                 f"{a[pyo.INSIDE]}, позиция не определена {a[pyo.UNKNOWN]})"]
        if a[pyo.EXCEPTION]:
            parts.append(f"неверных пометок yo-exact {a[pyo.EXCEPTION]}")
        if a[pyo.UNCHECKED]:
            parts.append(f"файлов не разобрано для проверки «ё» {a[pyo.UNCHECKED]}: "
                         + ", ".join(s["unchecked_files"]))
        gate.add("✗", "ВАЛИДАТОР",
                 "буква «ё»: " + "; ".join(parts) + f" в {len(s['files'])} файлах; первые: "
                 f"{first} — перечень и исправление: yo_fix.py", check=_YO_CHECK)
    else:
        gate.add("✓", "ВАЛИДАТОР", "буква «ё»: находок нет", check=_YO_CHECK)
    return s


# --- шаг 6: копирование при READY ----------------------------------------------

def copy_out(staged: Path, out: Path) -> Tuple[int, str]:
    if not out.is_dir():
        return 0, f"--out: каталог не существует: {out}"
    n = 0
    for p in sorted(staged.rglob("*")):
        rel = p.relative_to(staged)
        if ".git" in rel.parts or p.is_dir():
            continue
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
        n += 1
    return n, ""


# Репозиторий с несколькими комплектами (2026-10-28, docs-common-dictionary: двадцать
# справочников по подкаталогам, один CODEOWNERS в корне с правилами по каталогам). GitLab
# читает CODEOWNERS только из корня репозитория, docs/ и .gitlab/ — файл в подкаталоге
# комплекта владельцев не назначает. Поэтому в режиме репозитория документации владельцы
# и манифест ищутся не в корне комплекта, а в корне домена (родитель с таблицей сервисов
# в README — тот же признак, что у selfcheck «i домен: корень …»), иначе в вершине
# git-репозитория; комплект в корне репозитория — поведение прежнее.
_CODEOWNERS_PLACES = ("CODEOWNERS", "docs/CODEOWNERS", ".gitlab/CODEOWNERS")
# шапка секции GitLab: «[Имя]», «^[Имя]», «[Имя][2]», за ней — владельцы секции по умолчанию
_CO_SECTION_RE = re.compile(r"^\^?\[([^\]]+)\](?:\[\d+\])?(.*)$")
# правило по умолчанию: покрывает весь репозиторий, владельца каталога комплекта не называет
_CO_DEFAULT_PATTERNS = {"*", "**", "/*", "/**"}


def repo_root_for(kit: Path) -> Path:
    """Корень, где GitLab читает CODEOWNERS для комплекта: корень домена, иначе
    вершина git-репозитория (git недоступен — подъём по родителям до каталога с .git);
    ничего не найдено — сам комплект (прежнее поведение)."""
    kit = kit.resolve()
    dom = domain_context(kit)
    if dom is not None:
        return dom[0].resolve()
    try:
        r = subprocess.run(["git", "-C", str(kit), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        if r.returncode == 0 and r.stdout.strip():
            top = Path(r.stdout.strip()).resolve()
            if kit == top or top in kit.parents:
                return top
    except (OSError, subprocess.SubprocessError):
        pass
    for d in (kit, *kit.parents):
        if (d / ".git").exists():
            return d
    return kit


def _co_rules(text: str) -> List[Tuple[str, str, str]]:
    """(шаблон, владельцы, секция) по строкам CODEOWNERS; правило без владельцев берёт
    владельцев секции по умолчанию."""
    rules: List[Tuple[str, str, str]] = []
    sec, sec_owners = "", ""
    for raw in text.splitlines():
        ln = raw.strip()
        if not ln or ln.startswith("#"):
            continue
        m = _CO_SECTION_RE.match(ln)
        if m:
            sec, sec_owners = m.group(1).strip(), m.group(2).strip()
            continue
        pat, _, owners = ln.partition(" ")
        rules.append((pat, owners.strip() or sec_owners, sec))
    return rules


def _co_covers(pat: str, rel: str) -> bool:
    """Шаблон CODEOWNERS покрывает каталог комплекта rel (путь от корня через «/»):
    правила gitignore в упрощённом виде — ведущий «/» или «/» внутри шаблона — от корня,
    завершающий «/» или «/**» — каталог и всё под ним; шаблон из одного имени без «/» —
    каталог с таким именем на любом уровне."""
    p = pat
    if p.endswith("/**"):
        p = p[:-3]
    p = p.rstrip("/")
    anchored = p.startswith("/") or "/" in p.lstrip("/")
    parts = [x for x in p.strip("/").split("/") if x]
    comps = rel.split("/")
    if not parts:
        return False
    if anchored:
        return (len(parts) <= len(comps)
                and all(fnmatch.fnmatchcase(c, x) for c, x in zip(comps, parts)))
    return any(fnmatch.fnmatchcase(c, parts[0]) for c in comps)


# Плейсхолдер вместо владельца (замечание ОНБ-В 62, 2026-11-07): строка CODEOWNERS с
# «@REPLACE_…» среди владельцев — заготовка не заполнена, владелец не назначен. Дефект по
# форме, ложных срабатываний нет — ✗
_CO_PLACEHOLDER_RE = re.compile(r"(?<!\S)@REPLACE_\S*")


def _co_placeholders(text: str) -> List[str]:
    """Строки CODEOWNERS (без комментариев) с плейсхолдером «@REPLACE_…»."""
    return [ln.strip() for ln in text.splitlines()
            if ln.strip() and not ln.strip().startswith("#") and _CO_PLACEHOLDER_RE.search(ln)]


def _add_co_placeholders(gate: Gate, place: str, text: str) -> None:
    bad = _co_placeholders(text)
    if bad:
        gate.add("✗", "CORE-04", f"CODEOWNERS ({place}): плейсхолдер вместо владельца в строках "
                 f"×{len(bad)} — " + "; ".join(f"«{b[:60]}»" for b in bad[:4])
                 + ("; …" if len(bad) > 4 else "")
                 + " — владелец не назначен, заготовку заполнить", check="владельцы документации")


# Паспорт gpb-manifest.json: обязательные поля секции teamInfo и словарь projectType —
# из копии схемы техбука cookbook/devops/assets/gpb-manifest-setup/teamInfo_section_schema.json
# (eco-techbook 85b7caa, 2026-10-21; definitions.teamInfo: required, properties.projectType.enum).
# Правка схемы техбука — правка этих значений. Валидатор jsonschema не вводится (закрытый
# контур, новой зависимости нет). null в контактных полях — норма стандарта («нет
# контакта — null»), не сигнал; плейсхолдер «REPLACE_…» в строковом поле — ⚠ по форме
_TEAMINFO_REQUIRED = ("team", "projectType", "platform")
_PROJECT_TYPES = frozenset({"ECO_BE", "ECO_FE", "ECO_QA", "ECO_AN"})


def _manifest_placeholders(data, path: str = "") -> List[str]:
    """Пути строковых полей манифеста со значением-плейсхолдером «REPLACE_…»."""
    out: List[str] = []
    if isinstance(data, dict):
        for k, v in data.items():
            out.extend(_manifest_placeholders(v, f"{path}.{k}" if path else str(k)))
    elif isinstance(data, list):
        for i, v in enumerate(data):
            out.extend(_manifest_placeholders(v, f"{path}[{i}]"))
    elif isinstance(data, str) and "REPLACE_" in data:
        out.append(f"{path}={data[:40]}")
    return out


def _manifest_issues(data: dict, placeholders: bool = True) -> List[str]:
    """Находки паспорта: плейсхолдеры (без `placeholders` — не перечисляются: гейт печатает их
    отдельной строкой ✗), пустые обязательные поля teamInfo, тип вне словаря."""
    issues: List[str] = []
    ph = _manifest_placeholders(data) if placeholders else []
    if ph:
        issues.append(f"плейсхолдер в полях ×{len(ph)}: " + ", ".join(ph[:6])
                      + (" …" if len(ph) > 6 else ""))
    ti = data.get("teamInfo")
    if not isinstance(ti, dict):
        issues.append("секции teamInfo нет — обязательна по схеме паспорта (поля "
                      + ", ".join(_TEAMINFO_REQUIRED) + ")")
        return issues
    empty = [k for k in _TEAMINFO_REQUIRED if ti.get(k) is None or ti.get(k) == ""]
    if empty:
        issues.append("teamInfo: нет или пусто обязательных полей — " + ", ".join(empty))
    pt = ti.get("projectType")
    if pt not in (None, "") and pt not in _PROJECT_TYPES:
        issues.append(f"teamInfo.projectType «{pt}» вне словаря схемы ("
                      + ", ".join(sorted(_PROJECT_TYPES)) + ")")
    return issues


def _check_codeowners(gate: Gate, kit: Path, root: Path, where: str) -> None:
    """CORE-04: CODEOWNERS по правилам GitLab (корень, docs/, .gitlab/ корня)"""
    found: Optional[Tuple[str, str]] = None
    for place in _CODEOWNERS_PLACES:
        f = root / place
        if f.is_file():
            text = f.read_text(encoding="utf-8", errors="replace")
            if any(ln.strip() and not ln.strip().startswith("#") for ln in text.splitlines()):
                found = (place, text)
                break
    rel = kit.relative_to(root).as_posix()
    dead = kit / "CODEOWNERS"
    if found is None:
        tail = (f"; файл {rel}/CODEOWNERS GitLab не читает и не засчитывается"
                if dead.is_file() else "")
        gate.add("✗", "CORE-04", f"CODEOWNERS нет ни в одном месте, где его читает GitLab "
                 f"({', '.join(str(root / x) for x in _CODEOWNERS_PLACES)}) или он пуст — "
                 f"владелец документации комплекта {rel} не назначен (чек-лист: обязательно до "
                 f"подключения){tail}", check="владельцы документации")
        return
    place, text = found
    _add_co_placeholders(gate, place, text)
    rules = _co_rules(text)
    specific = [(p, o) for p, o, _s in rules
                if p not in _CO_DEFAULT_PATTERNS and _co_covers(p, rel)]
    if specific:
        pat, owners = specific[-1]
        gate.add("✓", "CORE-04", f"CODEOWNERS {where} ({place} корня репозитория): комплект "
                 f"{rel} покрыт правилом «{pat}» — {owners or 'владельцы секции не указаны'}",
                 check="владельцы документации")
    else:
        # секции GitLab действуют все сразу — правило «*» каждой секции показывается
        dflt = [f"«{p} {o}»".replace(" »", "»") + (f" [{sc}]" if sc else "")
                for p, o, sc in rules if p in _CO_DEFAULT_PATTERNS]
        shown = "; ".join(dflt) if dflt else "по умолчанию"
        gate.add("⚠", "CORE-04", f"владельцы комплекта {rel} назначены только правилом по "
                 f"умолчанию {shown} — добавить строку для каталога комплекта «/{rel}/» в "
                 f"{place} корня репозитория", check="владельцы документации")
    if dead.is_file():
        gate.add("i", "CORE-04", f"{rel}/CODEOWNERS GitLab не читает (владельцев назначает только "
                 "файл в корне репозитория, docs/ или .gitlab/) — можно удалить",
                 check="владельцы документации")


def _manifest_fields(mf: Path) -> str:
    try:
        data = json.loads(mf.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return f"не разбирается как JSON: {e}"
    if not isinstance(data, dict):
        return type(data).__name__
    named = [f"{k}={data[k]}" for k in ("name", "title") if k in data]
    return ", ".join(named) if named else "поля: " + ", ".join(sorted(data.keys()))


def check_target_repo(gate: Gate, out: Optional[Path], in_place: bool = False) -> None:
    """CORE-04 / SDLC-07: владельцы и манифест живут в репозитории назначения —
    проверяются при --out либо на месте (in_place: режим репозитория документации,
    когда --src и есть репозиторий назначения; комплект может лежать в подкаталоге —
    тогда ищутся в корне домена или git-репозитория); поля манифеста определяет владелец
    платформы, поэтому они печатаются для ручной сверки, а не сверяются."""
    if out is None:
        gate.add("i", "SDLC-07", "CODEOWNERS и gpb-manifest.json проверяются в репозитории "
                 "назначения — запустите гейт с --out <клон docs-репозитория>",
                 check="CODEOWNERS и манифест")
        return
    if not out.is_dir():
        gate.add("✗", "TRF-01", f"--out: каталог назначения не существует: {out}",
                 check="репозиторий назначения")
        return
    if not in_place and (out / "tasks").is_dir():
        # сторож forward (Д-43, 2026-10-15): после закрытия миграции правки
        # делаются в docs-репозитории задачами по постановкам tasks/<JIRA-ID>.md;
        # повторный перенос комплекта поверх затёр бы их — блокер, копирования нет
        gate.add("✗", "TRF-02", "в репозитории назначения есть каталог tasks/ — "
                 "forward-развитие уже начато, повторный перенос поверх запрещён "
                 "(правило: после закрытия миграции правки делаются в docs-репозитории)",
                 check="репозиторий назначения")
    where = "в репозитории документации" if in_place else "в репозитории назначения"
    kit = out
    if in_place:
        root = repo_root_for(out)
        if root != out.resolve():
            kit = out.resolve()
            out = root
    if kit is out:
        co = out / "CODEOWNERS"
        co_text = co.read_text(encoding="utf-8", errors="replace") if co.is_file() else ""
        if any(ln.strip() and not ln.strip().startswith("#") for ln in co_text.splitlines()):
            gate.add("✓", "CORE-04", f"CODEOWNERS {where} есть и непустой",
                     check="владельцы документации")
            _add_co_placeholders(gate, "CODEOWNERS", co_text)
        else:
            gate.add("✗", "CORE-04", f"CODEOWNERS в {out} отсутствует или пуст — владелец "
                     "документации не назначен (чек-лист: обязательно до подключения)",
                     check="владельцы документации")
    else:
        _check_codeowners(gate, kit, out, where)
        kit_mf = kit / "gpb-manifest.json"
        if kit_mf.is_file():
            # нужен ли платформе манифест на комплект внутри репозитория — вопрос к
            # платформе, гейт его не решает: печать без требования
            gate.add("i", "SDLC-07", f"манифест комплекта {kit.relative_to(out).as_posix()}/"
                     f"gpb-manifest.json: {_manifest_fields(kit_mf)}", check="манифест")
    mf = out / "gpb-manifest.json"
    if not mf.is_file():
        gate.add("⚠", "SDLC-07", f"gpb-manifest.json в {out} нет — обязателен по стандарту "
                 "repo-topology §3; поля — по требованиям платформы", check="манифест")
        return
    try:
        data = json.loads(mf.read_text(encoding="utf-8-sig"))
        keys = ", ".join(sorted(data.keys())) if isinstance(data, dict) else type(data).__name__
        gate.add("✓", "SDLC-07", f"gpb-manifest.json разбирается; поля: {keys} — обязательный "
                 "состав сверить вручную по требованиям платформы", check="манифест")
    except (OSError, ValueError) as e:
        gate.add("✗", "SDLC-07", f"gpb-manifest.json не разбирается как JSON: {e}", check="манифест")
        return
    # поля паспорта по схеме техбука (замечание ОНБ-В 62): плейсхолдер «REPLACE_…» — ✗ (дефект
    # по форме, как «@REPLACE_» в CODEOWNERS; пакет П3, решение владельца 2026-11-09, замер:
    # docs-business-cards 93bfe66 — 1, emailItLeader); пустые обязательные поля teamInfo и тип
    # вне словаря — ⚠
    if isinstance(data, dict):
        ph = _manifest_placeholders(data)
        if ph:
            gate.add("✗", "SDLC-07", f"gpb-manifest.json: плейсхолдер в полях ×{len(ph)}: "
                     + ", ".join(ph[:6]) + (" …" if len(ph) > 6 else ""), check="манифест")
        for issue in _manifest_issues(data, placeholders=False):
            gate.add("⚠", "SDLC-07", f"gpb-manifest.json: {issue}", check="манифест")


# --- версия комплекта (CORE-05, постановка 2026-11-19, П12) ----------------------
#
# Перенос только из зафиксированной версии: при --out незакоммиченные изменения в каталоге
# комплекта (без служебных файлов миграции, которые не переносятся) — ✗, версию комплекта нельзя
# получить повторно; без --out — ⚠ (проверено рабочее дерево; шапка отчёта говорит то же о
# репозитории). Каталог не под git: при --out — ✗ (сомнение — в сторону отказа), без — i.

def kit_dirty(docs: Path) -> Optional[List[str]]:
    """Пути каталога комплекта с незакоммиченными изменениями (относительно комплекта; без
    служебных файлов миграции); None — каталог не под git или git недоступен."""
    def g(*args: str) -> Optional[subprocess.CompletedProcess]:
        try:
            return subprocess.run(["git", "-C", str(docs), *args], capture_output=True,
                                  timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
    top = g("rev-parse", "--show-toplevel")
    if top is None or top.returncode != 0 or not top.stdout.strip():
        return None
    root = Path(top.stdout.decode("utf-8", "replace").strip()).resolve()
    st = g("status", "--porcelain=v1", "-z", "--untracked-files=all", "--", ".")
    if st is None or st.returncode != 0:
        return None
    toks = st.stdout.decode("utf-8", "replace").split("\0")
    out: List[str] = []
    n = 0
    while n < len(toks):
        tok = toks[n]
        n += 1
        if len(tok) < 4:
            continue
        code, path = tok[:2], tok[3:]
        if code[0] in "RC":
            n += 1  # -z: за переименованием идёт прежний путь
        try:
            rel = (root / path).resolve().relative_to(docs.resolve())
        except ValueError:
            continue
        if (any(part in _SKIP_DIRS or part.startswith(".") for part in rel.parts)
                or rel.name in _SKIP_NAMES or rel.name.endswith(_SKIP_SUFFIXES)):
            continue
        out.append(rel.as_posix())
    return out


def check_kit_version(gate: Gate, docs: Path, out: Optional[Path],
                      nfr_dir: Optional[Path] = None) -> None:
    """CORE-05: всё, что гейт кладёт в сборку, — каталог комплекта и каталог НФТ рядом с ним
    (nfr_dir, когда гейт перенёс его в сборку), — из версии, которую можно получить повторно.
    Пути каталога НФТ в строке — «../nfr/…» (относительно каталога комплекта)."""
    dirty = kit_dirty(docs)
    if dirty is not None and nfr_dir is not None:
        nd = kit_dirty(nfr_dir)
        dirty = None if nd is None else dirty + [f"../nfr/{p}" for p in nd]
    if dirty is None:
        if out is not None:
            gate.add("✗", "CORE-05", "каталог комплекта не под git — версию комплекта нельзя "
                     "получить повторно; перенос — только из коммита", check="версия комплекта")
        else:
            gate.add("i", "CORE-05", "каталог комплекта не под git — версия не фиксируется",
                     check="версия комплекта")
        return
    if dirty:
        what = f"{len(dirty)} ({', '.join(dirty[:5])}{'…' if len(dirty) > 5 else ''})"
        where = ("в каталоге комплекта и каталоге НФТ рядом с ним" if nfr_dir is not None
                 else "в каталоге комплекта")
        if out is not None:
            gate.add("✗", "CORE-05", f"перенос из рабочего дерева: версию комплекта нельзя получить "
                     f"повторно — незакоммиченных изменений {where} {what}; "
                     "закоммитить и повторить", check="версия комплекта")
        else:
            gate.add("⚠", "CORE-05", f"незакоммиченные изменения {where}: {what} — "
                     "проверено рабочее дерево, не коммит; перенос (--out) — только из коммита",
                     check="версия комплекта")
        return
    gate.add("✓", "CORE-05", "каталог комплекта без незакоммиченных изменений"
             + (" (и каталог НФТ ../nfr/ рядом с ним)" if nfr_dir is not None else ""),
             check="версия комплекта")


# --- оркестровка ----------------------------------------------------------------

def detect_layout(src_root: Path, docs_name: str) -> Tuple[Optional[Path], bool]:
    """(каталог комплекта, режим репозитория документации). Рабочий репозиторий
    миграции несёт комплект в `docs/`; репозиторий документации (целевой,
    `docs-<service-id>`) — в корне: там есть матрица трассировки, а `docs/` нет.
    Ключ --docs . включает режим явно. Комплект команды в репозитории домена
    (`--src <клон> --docs <каталог>`, каталог — строка таблицы «Комплекты команд»
    README домена, матрица трассировки в нём) — тоже репозиторий документации: режим
    определяется по объявлению домена, а не по форме ключей (решение постановщика 15.11)."""
    docs = src_root / docs_name
    if docs_name in (".", "") or docs.resolve() == src_root.resolve():
        return src_root, True
    if docs.is_dir():
        if (docs / "traceability-matrix.md").is_file() and domain_context(docs) is not None:
            return docs, True
        return docs, False
    if (src_root / "traceability-matrix.md").is_file():
        return src_root, True
    return None, False


def run_gate(src_root: Path, docs_name: str = "docs", out: Optional[Path] = None,
             keep: Optional[Path] = None, validator: Optional[Path] = None,
             layout: Optional[Path] = None, no_validator: bool = False,
             sources: Optional[Path] = None, strict: bool = False,
             fmt: str = "log",
             questions: Optional[Path] = None, after_step: bool = False,
             baseline: Optional[Path] = None,
             own_debts: str = "warn",
             inventory: Optional[Path] = None, raw: Optional[Path] = None,
             bundle: Optional[Path] = None, catalog: Optional[Path] = None,
             brd_deferred: Optional[str] = None,
             yo: bool = False) -> Tuple[List[str], bool, dict]:
    """fmt: "log" — журнал в порядке проверок (по умолчанию для вызова из кода и
    тестов); "table" — markdown-таблица с группировкой и легендой меток.

    Режим репозитория документации (2026-10-14): если комплект лежит в корне
    --src (целевой `docs-<service-id>`), гейт проверяет его на месте — без
    сборки «из docs/», без ожидания журнала вопросов, с проверкой CODEOWNERS и
    манифеста в самом репозитории; --out в этом режиме не имеет смысла и
    отклоняется. Отчёт читается как расстояние комплекта до действующего
    стандарта, а не как проверка переноса.

    Лёгкий режим after_step (Д-49 п. 1): та же сборка и валидатор платформы, прибор
    selfcheck не гоняется (вердикт прибора — в сдаче захода), критерии конца миграции
    понижены по закрытому списку _AFTER_STEP_DOWNGRADE, --out отклоняется; вердикт —
    «ФОРМА ПЕРЕНОСИМА / ФОРМА НЕ ПЕРЕНОСИМА», слово READY не печатается. baseline —
    прошлый отчёт гейта (--report): под итогом новые и ушедшие блокеры (оба режима)."""
    _FM_CACHE.clear()
    gate = Gate()
    docs, docs_repo = detect_layout(src_root, docs_name)
    if docs is None:
        gate.add("✗", "TRF-01", f"каталог комплекта не найден: {src_root / docs_name} "
                 "(рабочий репозиторий несёт комплект в docs/; у репозитория документации "
                 "матрица трассировки лежит в корне — тогда гейт сам включает режим "
                 "репозитория документации)")
        lines = gate.render() + [f"ИТОГ: {_verdict(False, after_step)}"]
        return lines, False, {"verdict": _verdict(False, after_step), "lines": gate.lines}
    if docs_repo and out is not None:
        gate.add("✗", "TRF-01", "--out не применим в режиме репозитория документации: "
                 "--src уже является репозиторием назначения")
        lines = gate.render() + [f"ИТОГ: {_verdict(False, after_step)}"]
        return lines, False, {"verdict": _verdict(False, after_step), "lines": gate.lines}
    if after_step and out is not None:
        gate.add("✗", "TRF-01", "--out не применим в режиме --after-step: лёгкий гейт "
                 "проверяет форму после захода, перенос — только полным гейтом")
        lines = gate.render() + [f"ИТОГ: {_verdict(False, after_step)}"]
        return lines, False, {"verdict": _verdict(False, after_step), "lines": gate.lines}
    tmp = None
    if keep is not None:
        staged = keep
        if staged.exists():
            shutil.rmtree(staged)
        staged.mkdir(parents=True)
    else:
        tmp = tempfile.mkdtemp(prefix="transfer-gate-")
        staged = Path(tmp)
    try:
        copied, skipped = stage_kit(docs, staged)
        nfr_staged: Optional[Path] = None   # каталог НФТ рядом с docs/, перенесённый в сборку
        if docs_repo:
            gate.add("i", "РЕЖИМ", "репозиторий документации: комплект проверяется на месте "
                     "(в корне --src); условия переноса читаются как соответствие действующей "
                     "раскладке, а не как проверка переноса", check="раскладка")
            gate.add("✓", "TRF-01", f"комплект в корне репозитория документации: {copied} файлов",
                     check="комплект в целевой раскладке")
            if skipped:
                gate.add("✗", "TRF-02", f"служебные файлы миграции лежат в репозитории "
                         f"документации: {', '.join(skipped[:6])}{'…' if len(skipped) > 6 else ''} "
                         "— удалить (журналы и черновики остаются в рабочем репозитории)",
                         check="служебные файлы миграции")
            else:
                gate.add("✓", "TRF-02", "служебных файлов миграции в репозитории нет",
                         check="служебные файлы миграции")
        else:
            gate.add("✓", "TRF-01", f"собран в корне без обёртки docs/: {copied} файлов",
                     check="комплект в целевой раскладке")
            gate.add("✓", "TRF-02", f"служебных файлов миграции не перенесено: {len(skipped)}"
                     + (f" ({', '.join(skipped[:4])}{'…' if len(skipped) > 4 else ''})" if skipped
                        else " (в docs/ их не было)"),
                     check="служебные файлы миграции")
            if not after_step:
                nfr_st = stage_nfr(docs, staged)
                if nfr_st and nfr_st[0] == "два каталога":
                    gate.add("✗", "TRF-01", "два каталога НФТ: docs/nfr/ и nfr/ рядом с docs/ — "
                             "какой действует, гейт не решает; оставить один", check="каталог НФТ")
                elif nfr_st:
                    nfr_staged = docs.parent / "nfr"
                    gate.add("i", "TRF-01", f"каталог НФТ: {nfr_st[1]} страниц — в сборке, раздел "
                             "nfr/ целевого корня", check="каталог НФТ")
        if sources is None:
            sources = find_sources(src_root)
        # второй комплект исходного репозитория (строка «комплект <путь>» профиля источников):
        # опись, план миграции и журнал вопросов — общие для репозитория, в его корне.
        # В репозитории документации комплект прогона — по объявлениям целевого (name манифеста
        # корня домена + каталог таблицы «Комплекты команд»), если задана выгрузка
        if docs_repo:
            kit, kit_note = kit_by_declaration(docs, sources)
            if kit_note:
                gate.add(kit_note[0], "РЕЖИМ", kit_note[2:], check="раскладка")
        else:
            _decl = kit_of_root(docs)
            kit = _decl[1] if _decl is not None else ""
        if kit and not docs_repo:
            gate.add("i", "РЕЖИМ", f"комплект {kit}/ объявлен в профиле источников (строка "
                     "«комплект …»): прибор и покрытие считают страницы других комплектов "
                     "репозитория классом «другой комплект»; опись, план и журнал вопросов — "
                     "общие для репозитория", check="раскладка")
        if after_step:
            gate.add("i", "ПРИБОР", "selfcheck не гонялся (режим --after-step), вердикт "
                     "прибора — в сдаче", check="прибор selfcheck")
            check_staged_root(gate, staged)
        elif sources is None and docs_repo:
            gate.add("i", "ПРИБОР", "режим репозитория документации: выгрузки источников здесь "
                     "нет по построению — прибор идёт по внутренним сторожам; сверка с "
                     "источником — в рабочем репозитории (--sources, если нужна)")
        elif sources is None:
            gate.add("⚠", "ПРИБОР", "каталог выгрузки источников не найден "
                     "(sources/confluence, confluence) — прибор идёт без сверки "
                     "с источником; задайте --sources")
        kit_files = kit_inventory(gate, docs, inventory)
        if not after_step:
            run_selfcheck(gate, staged, sources, strict, kit_files[0], raw, bundle, kit,
                          catalog)
        check_transfer_conditions(gate, src_root, docs, staged, docs_repo,
                                  sources, questions, kit)
        # каталог сервисов: явный --catalog сильнее каталога канона рядом с прибором
        brd_info = check_brd(gate, staged, catalog or sc.canon_catalog_path(), brd_deferred)
        if after_step:
            gate.downgrade(_AFTER_STEP_DOWNGRADE, _AFTER_STEP_NOTE)
        own = check_own_debts(gate, staged, docs, after_step, own_debts, kit_files)
        check_target_repo(gate, docs if docs_repo else out, in_place=docs_repo)
        check_kit_version(gate, docs, out, nfr_staged)
        if no_validator:
            gate.add("⚠", "ВАЛИДАТОР", "валидатор платформы отключён ключом "
                     "--no-validator — структурная половина гейта не выполнена")
            vdata = None
        else:
            vdata = run_validator(gate, staged, validator or _DEFAULT_VALIDATOR, layout)
        check_yo(gate, staged, validator or _DEFAULT_VALIDATOR, layout, yo, no_validator,
                 vdata is not None)
        ready = gate.blockers == 0
        n_warn = sum(1 for m, _, _, _ in gate.lines if m == "⚠")
        lines = gate.render_table() if fmt == "table" else gate.render()
        if fmt == "table":
            lines.append("")
        delta: Optional[Tuple[List[Tuple[str, str, str]], int]] = None
        base_err = ""
        if baseline is not None:
            base = read_baseline(baseline)
            if base is None:
                base_err = (f"✗ --baseline: в {baseline} нет таблицы гейта «Статус | Критерий | "
                            "Проверка | Результат» — дельта не посчитана")
            else:
                delta = baseline_delta(gate, base)
        new_txt = "—" if delta is None else str(len(delta[0]))
        if after_step:
            lines.append(f"ИТОГ: {_verdict(ready, True)}" + ("" if ready else
                         f": блокеров {gate.blockers}") + f" (новых {new_txt}), "
                         f"предупреждений {n_warn}")
        else:
            lines.append(f"ИТОГ: {'READY' if ready else 'NOT READY'} — блокеров {gate.blockers}"
                         + (f" (новых {new_txt})" if baseline is not None else "")
                         + f", предупреждений {n_warn}")
        if base_err:
            lines.append(base_err)
        if delta is not None:
            new, gone = delta
            lines.append(f"новых блокеров {len(new)}" + (": " if new else "")
                         + "; ".join(f"[{c}] {t[:160]}" for c, _, t in new[:20])
                         + ("…" if len(new) > 20 else ""))
            lines.append(f"ушло {gone} (относительно {baseline.name})")
        if fmt == "table":
            lines.append("")
            lines.append(_LEGEND)
        if out is not None:
            if ready:
                n, err = copy_out(staged, out)
                lines.append(f"✗ --out: {err}" if err else
                             f"✓ перенесено в {out}: {n} файлов; коммит и MR — человек")
                if err:
                    ready = False
            else:
                lines.append("✗ --out пропущен: при NOT READY гейт не переносит")
        if keep is not None:
            lines.append(f"i собранный комплект оставлен в {keep}")
        debts_rows: List[dict] = []
        mpath = staged / "traceability-matrix.md"
        if mpath.is_file():
            _, debts = ld.parse_matrix(mpath.read_text(encoding="utf-8", errors="replace"))
            referrers = card_referrers(staged) if debts else {}
            for from_ids, typ, name, owner, row in debts:
                oq = ", ".join(sorted(set(_OQ_REF_RE.findall(row))))
                issue = ld.issue_fields(row) if typ.startswith("долг:") else None
                kind = issue["kind"] if issue else "нет цели"
                affected = sorted({r for fid in from_ids for r in referrers.get(fid, ())})
                debts_rows.append({
                    "from": ", ".join(from_ids) or "—", "type": typ,
                    "name": name or "—",
                    "owner": (issue.get("responsible") if issue else owner) or "аналитик сервиса",
                    "cross": bool(owner), "oq": oq or "—", "kind": kind,
                    "affected": affected,
                    "closure": (issue.get("closure") if issue else None) or _CLOSURE_BY_KIND[kind]})
        return lines, ready, {"verdict": _verdict(ready, after_step),
                              "after_step": after_step,
                              "new_blockers": None if delta is None else len(delta[0]),
                              "blockers": gate.blockers, "warnings": n_warn,
                              "lines": gate.as_dicts(),
                              "src": str(src_root), "sources": str(sources) if sources else None,
                              "inventory": str(kit_files[0]) if kit_files[0] else None,
                              "strict": strict, "debts": debts_rows, "own_debts": own,
                              "docs_repo": docs_repo,
                              "brd_deferred": (brd_deferred if brd_deferred is not None
                                               and not (brd_info or {}).get("brd")
                                               and not (brd_info or {}).get("platform")
                                               else None),
                              "src_git": src_git_state(src_root),
                              "validator": validator_origin(validator or _DEFAULT_VALIDATOR,
                                                            layout, no_validator),
                              "yo": yo}
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)


# условие закрытия долга по виду (решение 2026-10-14; дом правила — README комплекта,
# «Долги по ссылкам»); поле «закрытие:» строки второго формата уточняет его для долга
_CLOSURE_BY_KIND = {
    "нет цели": "цель появилась, имя заменено ссылкой, содержание цели проверено (не заглушка)",
    "открытый вопрос": "ответ записан ответственным в карточке FROM-ID, строка снята",
    "противоречие": "осталась одна формулировка, вторая исправлена ответственным",
    "правило на изображении": "правило записано текстом в карточке по подтверждению владельца",
    "источник недоступен": "доступ получен либо материал перенесён с указанием источника",
}
_MD_LINK_RE = re.compile(r"\]\(([^)\s#]+\.md)(?:#[^)]*)?\)")


def _verdict(ready: bool, after_step: bool) -> str:
    if after_step:
        return "ФОРМА ПЕРЕНОСИМА" if ready else "ФОРМА НЕ ПЕРЕНОСИМА"
    return "READY" if ready else "NOT READY"


def card_referrers(staged: Path) -> Dict[str, List[str]]:
    """ID карточки → ID карточек, ссылающихся на неё относительной ссылкой («Затронуто»
    долгом шире FROM-ID — комментарий платформы 13.10; считает прибор, не человек).
    Матрица и README-реестры не считаются: они ссылаются на всё."""
    id_of: Dict[Path, str] = {}
    for f in staged.rglob("*.md"):
        fid = _fm(f).get("id")
        if fid and f.name.lower() != "readme.md":
            id_of[f.resolve()] = str(fid)
    out: Dict[str, set] = {}
    for f in staged.rglob("*.md"):
        if f.name.lower() in ("readme.md", "traceability-matrix.md"):
            continue
        src_id = id_of.get(f.resolve())
        if not src_id:
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        for rel in _MD_LINK_RE.findall(text):
            try:
                target = (f.parent / rel).resolve()
            except OSError:
                continue
            tid = id_of.get(target)
            if tid and tid != src_id:
                out.setdefault(tid, set()).add(src_id)
    return {k: sorted(v) for k, v in out.items()}


def validator_origin(validator: Path, layout: Optional[Path], disabled: bool) -> str:
    """Происхождение копии валидатора для шапки отчёта (ответ платформы 13.10: отчёту
    нужны версии инструмента и раскладки). Берётся из origin.json копии (пишет
    platform_sync.py: коммит базы знаний, дата, версия навыка), без него — из README рядом
    с копией (прежние копии); режим — временный git-репозиторий от пустого коммита, поэтому
    все находки считаются новыми."""
    if disabled:
        return "отключён ключом --no-validator"
    readme = validator.parent.parent / "README.md"
    origin = "копия без README о происхождении"
    meta = psync.read_origin(validator.parent.parent)
    if meta and meta.get("commit"):
        origin = (f"копия design-knowledge-base `{meta['commit'][:7]}` от "
                  f"{str(meta.get('commit_date') or '?')[:10]}, artifact-consistency "
                  f"v{meta.get('skill_version') or '?'}")
    elif readme.is_file():
        txt = readme.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"снимок[^\n]*?от (\d{4}-\d{2}-\d{2})", txt)
        sha = re.search(r"коммит\s+`([0-9a-f]{7,40})`", txt)
        ver = re.search(r"artifact-consistency`?\s*v(\d+(?:\.\d+)*)", txt)
        origin = ("копия от " + (m.group(1) if m else "?")
                  + (f", eco-config `{sha.group(1)[:7]}`" if sha else "")
                  + (f", artifact-consistency v{ver.group(1)}" if ver else ""))
    lay = f"раскладка `{layout}`" if layout else "раскладка — умолчания валидатора (ЭКО)"
    return f"{origin}; {lay}; режим — временный git-репозиторий от пустого коммита, все находки новые"


def src_git_state(src_root: Path) -> dict:
    """Коммит, ветка и признак незакоммиченных изменений src-репозитория (CORE-05/07):
    отчёт фиксирует, какая версия документации проверена."""
    def g(*args: str) -> str:
        try:
            r = subprocess.run(["git", "-C", str(src_root), *args], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=30)
            return r.stdout.strip() if r.returncode == 0 else ""
        except Exception:  # noqa: BLE001
            return ""
    commit = g("rev-parse", "--short", "HEAD")
    return {"commit": commit or "не git-репозиторий",
            "branch": g("rev-parse", "--abbrev-ref", "HEAD") or "—",
            "dirty": bool(g("status", "--porcelain")) if commit else False,
            # автор проверки — из git-конфигурации того, кто запустил гейт
            # (комментарий платформы 13.10: отчёту нужны автор, дата, версии)
            "author": g("config", "user.name") or "не указан"}


def canon_cut_of(src_root: Path) -> str:
    """Срез канона из строки профиля источников (README.md src-репозитория)."""
    for cand in (src_root / "README.md", src_root / "sources" / "README.md"):
        if cand.is_file():
            m = sc._CANON_CUT_RE.search(cand.read_text(encoding="utf-8", errors="replace"))
            if m:
                return m.group(1)
    return "не указан"


def run_gate_table_lines(data: dict) -> List[str]:
    """Таблица из уже собранных данных (когда на экран печатался журнал)."""
    g = Gate()
    for r in data.get("lines", []):
        g.add(r["mark"], r["criterion"], r["text"], r.get("check"))
    lines = g.render_table()
    nb = data.get("new_blockers")
    new_txt = "—" if nb is None else str(nb)
    if data.get("after_step"):
        itog = (f"ИТОГ: {data.get('verdict')}" + ("" if not data.get("blockers") else
                f": блокеров {data.get('blockers', 0)}") + f" (новых {new_txt}), "
                f"предупреждений {data.get('warnings', 0)}")
    else:
        itog = (f"ИТОГ: {data.get('verdict')} — блокеров {data.get('blockers', 0)}"
                + (f" (новых {new_txt})" if nb is not None else "")
                + f", предупреждений {data.get('warnings', 0)}")
    lines += ["", itog, "", _LEGEND]
    return lines


def write_report(path: Path, src_root: Path, table_lines: List[str], data: dict) -> None:
    import datetime as _dt
    git = data.get("src_git") or {}
    repo_kind = ("Репозиторий документации (режим проверки на месте: комплект в корне, перенос не "
                 "выполняется)" if data.get("docs_repo") else "Рабочий репозиторий")
    head = [f"# Гейт переноса: {src_root.name}", ""]
    if data.get("after_step"):
        head += ["Режим: после захода (--after-step) — форма комплекта в целевой раскладке; "
                 "прибор selfcheck не гонялся, критерии конца миграции понижены; перенос — "
                 "только полным гейтом.", ""]
    head += [
            f"Дата: {_dt.date.today().isoformat()}. Вид допуска: **техническое подключение сервиса** "
            "(допуск задач к разработке — платформа). "
            f"{repo_kind}: `{src_root}`, коммит `{git.get('commit', '?')}`, ветка "
            f"`{git.get('branch', '?')}`"
            + (", **есть незакоммиченные изменения** — проверено рабочее дерево, не коммит"
               if git.get("dirty") else "") + ". "
            f"Автор проверки: {git.get('author', 'не указан')}. "
            f"Срез канона по профилю: `{canon_cut_of(src_root)}`. "
            f"Источники: `{data.get('sources') or 'не найдены'}`; опись: "
            f"`{data.get('inventory') or 'не найдена'}`; профиль прибора: "
            f"{'полный' if data.get('strict') else 'командный'}. Валидатор платформы: "
            f"{data.get('validator') or 'не запускался'}. Проверка буквы «ё»: "
            f"{'включена ключом --yo' if data.get('yo') else 'выключена (ключ --yo)'}. "
            "Инструмент — `transfer_gate.py`; "
            "таблица — приложение к протоколу самопроверки чек-листа DoR (раздел «Технологическая "
            "совместимость»).", ""]
    if data.get("brd_deferred"):
        head += [f"Слой BRD отложен (--brd-deferred): {data['brd_deferred']}.", ""]
    body = list(table_lines)
    # реестр долгов (комментарии платформы 13.10: до подключения обязателен реестр долгов с
    # владельцем; долг ограничивает использование карточки FROM-ID до закрытия)
    debts = data.get("debts") or []
    body += ["", "## Реестр долгов", ""]
    if debts:
        n_issue = sum(1 for d in debts if d.get("kind", "нет цели") != "нет цели")
        body += [f"Строк в разделе матрицы «Долги по ссылкам»: {len(debts)}, из них межсервисных "
                 f"{sum(1 for d in debts if d['cross'])}, без отсутствующей цели {n_issue} (имя раздела "
                 "историческое: раздел содержит все долги комплекта). Правило чтения — README комплекта, "
                 "«Условные обозначения» → «Долги по ссылкам». Долг ограничивает использование затронутых "
                 "карточек: карточки FROM-ID и карточек, которые на неё ссылаются; до закрытия задача, "
                 "реализующая или меняющая их поведение, допускается к разработке только по записанному "
                 "решению владельца документации. Условие закрытия — по виду долга; поле «закрытие» строки "
                 "уточняет его.", "",
                 "| FROM-ID | Вид | Цель или формулировка | Ответственный | Затронуто (ссылаются на FROM-ID) "
                 "| Условие закрытия | Из вопроса |", "|---|---|---|---|---|---|---|"]
        esc = lambda x: str(x).replace("|", "\\|")  # noqa: E731
        for d in debts:
            kind = d.get("kind", "нет цели")
            kind_txt = f"нет цели: {d['type']}" if kind == "нет цели" else kind
            aff = d.get("affected") or []
            aff_txt = (f"{len(aff)}: " + ", ".join(aff[:6]) + ("…" if len(aff) > 6 else "")) if aff else "—"
            body.append(f"| {esc(d['from'])} | {esc(kind_txt)} | {esc(d['name'])} | {esc(d['owner'])} | "
                        f"{esc(aff_txt)} | {esc(d.get('closure', ''))} | {esc(d['oq'])} |")
        own_rows = (data.get("own_debts") or {}).get("rows") or []
        if own_rows:
            body += ["", "### Долги «требуется заход» при источнике в выгрузке", "",
                     "Признак А — имя цели совпало с титулом страницы описи вне структурных классов; "
                     "Б — цель карточка вызова, её источник — страница потребителя. Цель с источником "
                     "в выгрузке создаётся в этом заходе, иначе перенос записывается в строке долга "
                     "решением владельца.", "",
                     "| FROM-ID | Признак | Тип цели | Цель | page_id страницы описи | Перенос |",
                     "|---|---|---|---|---|---|"]
            body += [f"| {esc(r['from'])} | {r['sign']} | {esc(r['type'])} | {esc(r['name'])} | "
                     f"{r['page_id']} | {r['transfer']} |" for r in own_rows]
    else:
        body.append("Долгов в матрице нет.")
    body += ["", "## Ручная часть протокола до подключения", "",
             "Гейт закрывает автоматические критерии раздела 1. До технического подключения человек "
             "дополнительно подтверждает (комментарии платформы к DoR v1.2, 13.10.2026):", ""]
    body += [f"- **{c}** — {t}" for c, t in _MANUAL_BEFORE_CONNECT]
    if data.get("brd_deferred"):
        body.append(f"- **SDLC-06** — слой BRD отложен ключом --brd-deferred: {data['brd_deferred']}; "
                    "подтверждает владелец документации")
    body += ["", "Критерии раздела 1 без автоматической проверки (ручная с доказательством):", ""]
    body += [f"- **{c}** — {t}" for c, t in _MANUAL_SECTION1]
    body += ["", "Поля решения (заполняет владелец): разрешённый объём разработки; запрещённый или "
             "непроверенный объём; решение и подтвердивший владелец."]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(head + body) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Гейт переноса комплекта src-<service> → docs-<service>: READY / NOT READY; "
                    "--after-step — форма после захода: ФОРМА ПЕРЕНОСИМА / НЕ ПЕРЕНОСИМА")
    ap.add_argument("--src", required=True, type=Path, help="корень клона src-репозитория")
    ap.add_argument("--docs", default="docs",
                    help="каталог комплекта внутри src (docs); «.» — комплект в корне (режим "
                         "репозитория документации; включается и сам, если docs/ нет, а матрица "
                         "трассировки лежит в корне)")
    ap.add_argument("--out", type=Path, default=None,
                    help="клон docs-репозитория: при READY сюда копируется комплект")
    ap.add_argument("--keep", type=Path, default=None,
                    help="оставить собранный комплект в этом каталоге")
    ap.add_argument("--validator", type=Path, default=None,
                    help="скрипт валидатора платформы (по умолчанию копия рядом)")
    ap.add_argument("--layout", type=Path, default=None,
                    help="docs-structure.yaml проекта для валидатора (прежнее имя — "
                         "docs-kit-layout.yaml)")
    ap.add_argument("--no-validator", action="store_true",
                    help="не запускать валидатор платформы (осознанно)")
    ap.add_argument("--yo", action="store_true",
                    help="проверка буквы «ё» ядром платформы (по умолчанию выключена); "
                         "исправление — yo_fix.py")
    ap.add_argument("--sources", type=Path, default=None,
                    help="каталог выгрузки источников (по умолчанию ищется в src)")
    ap.add_argument("--questions", type=Path, default=None,
                    help="журнал открытых вопросов комплекта (по умолчанию ищется: "
                         "<docs>/, <src>/, рядом с выгрузкой, sources/<имя комплекта>/)")
    ap.add_argument("--strict", action="store_true",
                    help="полный профиль прибора (маркеры сокращения — брак)")
    ap.add_argument("--log", action="store_true",
                    help="журнал в порядке проверок вместо таблицы (терминал, CI)")
    ap.add_argument("--report", type=Path, default=None,
                    help="записать таблицу с шапкой в markdown-файл (приложение к протоколу)")
    ap.add_argument("--json", action="store_true", help="дополнительно вывести JSON")
    ap.add_argument("--after-step", action="store_true",
                    help="лёгкий гейт после захода (Д-49): без повторного selfcheck, критерии конца "
                         "миграции понижены, вердикт «ФОРМА ПЕРЕНОСИМА / НЕ ПЕРЕНОСИМА», --out отклоняется")
    ap.add_argument("--baseline", type=Path, default=None,
                    help="прошлый отчёт гейта (--report): под итогом новые и ушедшие блокеры")
    ap.add_argument("--own-debts", choices=("warn", "block"), default="warn",
                    help="долги «нет целевого артефакта» при источнике в выгрузке: warn — ⚠ в полном "
                         "режиме (по умолчанию), block — ✗ в полном режиме для строк без записи "
                         "переноса; в режиме --after-step — i при любом значении")
    ap.add_argument("--inventory", type=Path, default=None,
                    help="опись выгрузки inventory.md явно (сильнее найденной рядом с комплектом); "
                         "репозиторий документации на переходный период — опись src")
    ap.add_argument("--raw", type=Path, default=None,
                    help="архив выгрузки sources/raw для прибора (как selfcheck --raw)")
    ap.add_argument("--bundle", type=Path, default=None,
                    help="каталог бандла экспортёра для сверки по архиву raw (как selfcheck --bundle)")
    ap.add_argument("--catalog", type=Path, default=None,
                    help="каталог сервисов services.json (по умолчанию — _meta/services.json канона "
                         "рядом с прибором): платформенный сервис для проверки слоя BRD")
    ap.add_argument("--brd-deferred", default=None, metavar="ТЕКСТ",
                    help="отсрочка слоя BRD продуктового сервиса: \"<основание>; ответственный: "
                         "<кто>; срок: <ГГГГ-ММ-ДД>\" — вместо ✗ строка ⚠, текст — в шапку отчёта")
    a = ap.parse_args()
    fmt = "log" if a.log else "table"
    try:
        lines, ready, data = run_gate(a.src.resolve(), a.docs, a.out, a.keep,
                                      a.validator, a.layout, a.no_validator,
                                      a.sources.resolve() if a.sources else None,
                                      a.strict, fmt,
                                      a.questions.resolve() if a.questions else None,
                                      a.after_step, a.baseline, a.own_debts,
                                      a.inventory.resolve() if a.inventory else None,
                                      a.raw.resolve() if a.raw else None,
                                      a.bundle.resolve() if a.bundle else None,
                                      a.catalog.resolve() if a.catalog else None,
                                      a.brd_deferred, a.yo)
    except Exception as e:  # noqa: BLE001
        print(f"✗ гейт не отработал: {e!r}")
        return 2
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for ln in lines:
        print(ln)
    if a.report is not None:
        write_report(a.report, a.src.resolve(), lines if fmt == "table" else
                     run_gate_table_lines(data), data)
        print(f"i отчёт записан: {a.report}")
    if a.json:
        print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
