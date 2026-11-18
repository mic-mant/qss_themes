"""A tiny QSS model: rules, declarations and character offsets.

The editor needs to change single values without reformatting the rest of the
stylesheet, so parsing keeps the exact span of every declaration value. Applying
a change writes only those spans back, leaving formatting, ordering and comments
untouched.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Mapping

__all__ = ["Declaration", "Rule", "QssDocument", "base_widget", "SELECTOR_SPLIT_RE"]

SELECTOR_SPLIT_RE = re.compile(r"(?<!\\)[,]")


@dataclass(frozen=True)
class Declaration:
    """One ``property: value`` pair and where its value sits in the text."""

    property: str
    value: str
    value_start: int
    value_end: int


@dataclass(frozen=True)
class Rule:
    """One selector block and its declarations."""

    selector: str
    declarations: tuple[Declaration, ...]
    start: int
    end: int

    @property
    def properties(self) -> tuple[str, ...]:
        return tuple(declaration.property for declaration in self.declarations)


def base_widget(selector: str) -> str:
    """The widget class a selector belongs to.

    ``QPushButton:hover`` -> ``QPushButton``;
    ``QTabBar::tab:selected, QTabBar::tab:hover`` -> ``QTabBar``.
    """
    first = SELECTOR_SPLIT_RE.split(selector, maxsplit=1)[0].strip()
    head = re.split(r"[:\[#.\s]", first, maxsplit=1)[0].strip()
    return head or first or selector


def _parse_declaration(segment: str, offset: int) -> Declaration | None:
    colon = segment.find(":")
    if colon == -1:
        return None
    prop = segment[:colon].strip()
    if not prop:
        return None
    raw_value = segment[colon + 1 :]
    lead = len(raw_value) - len(raw_value.lstrip())
    value = raw_value.strip()
    if not value:
        return None
    start = offset + colon + 1 + lead
    return Declaration(prop.lower(), value, start, start + len(value))


class QssDocument:
    """Parsed stylesheet: immutable text plus rules and declaration offsets."""

    def __init__(self, text: str, rules: Iterable[Rule] = ()) -> None:
        self.text = text
        self.rules = tuple(rules)

    # -- parsing --------------------------------------------------------------

    @classmethod
    def parse(cls, text: str) -> "QssDocument":
        rules: list[Rule] = []
        length = len(text)
        index = 0
        while index < length:
            char = text[index]
            if char.isspace():
                index += 1
                continue
            if text.startswith("/*", index):
                close = text.find("*/", index + 2)
                index = length if close == -1 else close + 2
                continue

            brace = text.find("{", index)
            if brace == -1:
                break
            selector = text[index:brace].strip()

            declarations: list[Declaration] = []
            segment_start = brace + 1
            cursor = segment_start
            depth = 0
            end = length
            while cursor < length:
                if text.startswith("/*", cursor):
                    close = text.find("*/", cursor + 2)
                    cursor = length if close == -1 else close + 2
                    continue
                current = text[cursor]
                if current == "(":
                    depth += 1
                elif current == ")":
                    depth = max(0, depth - 1)
                elif depth == 0 and current in ";}":
                    declaration = _parse_declaration(
                        text[segment_start:cursor], segment_start
                    )
                    if declaration is not None:
                        declarations.append(declaration)
                    segment_start = cursor + 1
                    if current == "}":
                        end = cursor + 1
                        break
                cursor += 1

            if selector:
                rules.append(
                    Rule(selector=selector, declarations=tuple(declarations), start=index, end=end)
                )
            index = max(end, cursor + 1 if cursor >= length else cursor)

        return cls(text, rules)

    # -- queries --------------------------------------------------------------

    def find(self, selector: str) -> Rule | None:
        """First rule whose selector matches exactly (case-insensitively)."""
        wanted = selector.strip().lower()
        for rule in self.rules:
            if rule.selector.strip().lower() == wanted:
                return rule
        return None

    def components(self) -> dict[str, list[int]]:
        """Widget class -> indexes of the rules that style it, in file order.

        Every selector of a comma-separated rule counts, so ``QTreeView,
        QListView { ... }`` shows up under both components instead of only the
        first one.
        """
        groups: dict[str, set[int]] = {}
        for index, rule in enumerate(self.rules):
            for selector in SELECTOR_SPLIT_RE.split(rule.selector):
                widget = base_widget(selector.strip())
                if widget:
                    groups.setdefault(widget, set()).add(index)
        return {name: sorted(indexes) for name, indexes in groups.items()}

    @property
    def selectors(self) -> tuple[str, ...]:
        return tuple(rule.selector for rule in self.rules)

    # -- editing --------------------------------------------------------------

    def apply_changes(self, changes: Mapping[tuple[int, int], str]) -> str:
        """Return the text with the given ``(rule, declaration)`` values replaced."""
        edits: list[tuple[int, int, str]] = []
        for (rule_index, declaration_index), new_value in changes.items():
            declaration = self.rules[rule_index].declarations[declaration_index]
            if new_value == declaration.value:
                continue
            edits.append((declaration.value_start, declaration.value_end, new_value))

        text = self.text
        for start, end, new_value in sorted(edits, reverse=True):
            text = text[:start] + new_value + text[end:]
        return text

    def with_changes(self, changes: Mapping[tuple[int, int], str]) -> "QssDocument":
        return type(self).parse(self.apply_changes(changes))

    def __len__(self) -> int:
        return len(self.rules)

    def __repr__(self) -> str:
        return f"<QssDocument rules={len(self.rules)}>"
