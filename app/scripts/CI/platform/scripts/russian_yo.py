"""Проверка ограниченного набора однозначных написаний ё без изменения документов."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterator

import yaml


WORD = re.compile(r"(?<![\w/@\\])(?<!\w\.)[А-Яа-яЁё]+(?![\w/@\\]|\.\w)")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.*?)\1(?!`)")
LINK = re.compile(r"(!?\[[^\]]*\])\((?:\\.|[^)])*\)")
TECHNICAL = re.compile(r"https?://[^\s<>]+|[\w.+-]+@[\w.-]+|(?<!\w)(?:[A-Za-z]:[\\/]|\.{0,2}/)[^\s<>]+")
COMMENT = re.compile(r"<!--[\s\S]*?-->")
EXACT = re.compile(r"<!--[ \t]*yo-exact:[ \t]*(.*?)[ \t]*-->")
HUMAN_FIELDS = {"title", "summary", "description"}
DATA_FIELDS = {"example", "examples", "enum", "const", "default"}


def load_forms(path: Path) -> dict[str, str]:
    """Отсутствующий или повреждённый словарь — сбой проверки, а не пустой результат."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("russian-yo.json: unsupported dictionary version")
    forms = data.get("forms")
    if not isinstance(forms, list) or not forms:
        raise ValueError("russian-yo.json: forms must be a non-empty list")
    result = {}
    for form in forms:
        if not isinstance(form, str) or not re.fullmatch(r"[а-яё]+", form) or "ё" not in form:
            raise ValueError("russian-yo.json: expected lowercase Russian form with ё")
        plain = form.replace("ё", "е")
        if plain in result or plain in {"все", "всем", "осел", "села", "счета"}:
            raise ValueError("russian-yo.json: duplicate or ambiguous form")
        result[plain] = form
    return result


def blank(match: re.Match[str]) -> str:
    return "".join("\n" if char == "\n" else " " for char in match.group())


def visible_lines(text: str, *, frontmatter: bool = False, source: str | None = None) -> Iterator[tuple[int, str]]:
    """Сохраняет номера строк; Gherkin — текст требований, остальные fences — код."""
    lines = text.splitlines()
    original_lines = source.splitlines() if source is not None else lines
    start = 0
    if frontmatter and lines and lines[0].strip() == "---":
        closing = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if closing is None:
            return  # основная проверка frontmatter выдаёт структурную ошибку
        start = closing + 1
    fence: tuple[str, int, bool] | None = None
    for index in range(start, len(lines)):
        line = lines[index]
        marker = FENCE.match(line)
        if marker:
            delimiter, info = marker.groups()
            if fence is None:
                fence = (delimiter[0], len(delimiter), info.strip().lower() == "gherkin")
            elif delimiter[0] == fence[0] and len(delimiter) >= fence[1] and not info.strip():
                fence = None
            continue
        if fence is not None and not fence[2]:
            continue
        original = original_lines[index]
        if fence is None and (original.startswith("    ") or original.startswith("\t")):
            continue
        yield index + 1, line


def scan_line(line: str, forms: dict[str, str]) -> Iterator[tuple[str, str]]:
    """Возвращает код/описание; исключение действует ровно на один фрагмент этой строки."""
    visible = COMMENT.sub(blank, line)
    for annotation in EXACT.finditer(line):
        try:
            value = json.loads(annotation.group(1))
            if not isinstance(value, dict) or set(value) != {"text", "reason"}:
                raise ValueError()
            literal, reason = value["text"], value["reason"]
            if not isinstance(literal, str) or not literal.strip() or len(literal) > 200:
                raise ValueError()
            if not isinstance(reason, str) or not reason.strip() or "\n" in literal:
                raise ValueError()
            if visible.count(literal) != 1:
                raise ValueError()
            offset = visible.index(literal)
            visible = visible[:offset] + " " * len(literal) + visible[offset + len(literal):]
        except (ValueError, TypeError):
            yield "E_RUSSIAN_YO_EXCEPTION", "yo-exact: нужен единственный точный фрагмент этой строки и причина"
    # Неполная аннотация не должна молча отключать проверку.
    starts = re.findall(r"<!--[ \t]*yo-exact:", INLINE_CODE.sub(blank, line))
    if len(starts) != len(list(EXACT.finditer(line))):
        yield "E_RUSSIAN_YO_EXCEPTION", "yo-exact: некорректная аннотация"
    visible = INLINE_CODE.sub(blank, visible)
    visible = LINK.sub(lambda match: match.group(1) + " " * (len(match.group()) - len(match.group(1))), visible)
    visible = re.sub(r"<[^>]*>", blank, visible)
    visible = TECHNICAL.sub(blank, visible)
    for match in WORD.finditer(visible):
        original = match.group()
        correct = forms.get(original.lower().replace("ё", "е"))
        if correct is None or original.lower() == correct:
            continue
        # Уже правильные ё сохраняются, даже если в слове несколько е/ё.
        if any(char.lower() == "ё" and correct[i] != "ё" for i, char in enumerate(original)):
            continue
        yield "E_RUSSIAN_YO_MISSING", f"{original.lower()} → {correct}"


def scalar_nodes(text: str, *, api: bool) -> Iterator[yaml.ScalarNode]:
    """Выбирает только человеческие поля; точные значения контрактов не сканируются."""
    root = yaml.compose(text)
    if not isinstance(root, yaml.MappingNode):
        return
    keys = {key.value for key, _ in root.value if isinstance(key, yaml.ScalarNode)}
    if api and not keys.intersection({"openapi", "asyncapi"}):
        return
    seen: set[int] = set()

    def walk(node: yaml.Node) -> Iterator[yaml.ScalarNode]:
        if id(node) in seen:
            return
        seen.add(id(node))
        if isinstance(node, yaml.MappingNode):
            for key, value in node.value:
                name = key.value if isinstance(key, yaml.ScalarNode) else ""
                if name in HUMAN_FIELDS and isinstance(value, yaml.ScalarNode) and value.tag.endswith(":str"):
                    if id(value) not in seen:
                        seen.add(id(value))
                        yield value
                elif api and name not in DATA_FIELDS and not name.startswith("x-"):
                    yield from walk(value)
        elif isinstance(node, yaml.SequenceNode):
            for value in node.value:
                yield from walk(value)

    yield from walk(root)


def markdown_findings(text: str, forms: dict[str, str], *, frontmatter: bool = True) -> Iterator[tuple[int, str, str]]:
    if frontmatter:
        lines = text.splitlines()
        if lines and lines[0].strip() == "---":
            closing = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
            if closing is not None:
                try:
                    for line, code, detail in scalar_findings("\n".join(lines[1:closing]), forms, api=False):
                        yield line + 1, code, detail
                except yaml.YAMLError:
                    pass  # основная проверка frontmatter выдаёт структурную ошибку
    # Убираются и многострочные HTML-комментарии, кроме адресных аннотаций yo-exact.
    code_ranges = [match.span() for match in INLINE_CODE.finditer(text)]

    def in_code(position: int) -> bool:
        return any(start <= position < end for start, end in code_ranges)

    invalid_annotations = {
        text[:comment.start()].count("\n") + 1
        for comment in COMMENT.finditer(text)
        if "yo-exact:" in comment.group() and not EXACT.fullmatch(comment.group()) and not in_code(comment.start())
    }
    masked = COMMENT.sub(lambda m: m.group() if EXACT.fullmatch(m.group()) and not in_code(m.start()) else blank(m), text)
    for line, value in visible_lines(masked, frontmatter=frontmatter, source=text):
        if line in invalid_annotations:
            yield line, "E_RUSSIAN_YO_EXCEPTION", "yo-exact: аннотация должна быть на одной строке"
        for code, detail in scan_line(value, forms):
            yield line, code, detail


def scalar_findings(text: str, forms: dict[str, str], *, api: bool) -> Iterator[tuple[int, str, str]]:
    for node in scalar_nodes(text, api=api):
        raw = text[node.start_mark.index:node.end_mark.index]
        cursor = 0
        for _, code, detail in markdown_findings(node.value, forms, frontmatter=False):
            word = detail.split(" → ", 1)[0] if code == "E_RUSSIAN_YO_MISSING" else "yo-exact:"
            match = re.search(re.escape(word), raw[cursor:], re.IGNORECASE)
            position = cursor + match.start() if match else 0
            if match:
                cursor = position + len(word)
            yield node.start_mark.line + 1 + raw[:position].count("\n"), code, detail


def structured_findings(text: str, forms: dict[str, str]) -> Iterator[tuple[int, str, str]]:
    yield from scalar_findings(text, forms, api=True)
