"""Give every theme the same widget geometry as Ubuntu.

The bundled themes come from different sources, so their buttons, fields and
tabs are padded and sized differently. Switching themes then moves the layout
around, which shows in the gallery and in the square previews, where some
widgets are cut off by the frame.

This script makes Ubuntu the layout template: every metric declaration
(padding, margin, border radius and width, width, height, min-width,
min-height, spacing and font size) takes Ubuntu's value for the same selector,
including the shorthand/longhand forms of the same property. A metric Ubuntu
sets but a theme leaves open is appended to the theme's rule; a metric Ubuntu
does not set is removed, so no theme can be taller or wider than Ubuntu.
Colours and the font family are never touched: after this, switching theme
changes the colours only.

Usage::

    python scripts/uniform_metrics.py            # rewrite themes in place
    python scripts/uniform_metrics.py --check    # exit 1 when a theme differs
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEMES_DIR = ROOT / "themes"
REFERENCE = "Ubuntu"

# Run from a checkout without installing the packages first.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

#: Declarations that decide how much room a widget takes.
METRICS = frozenset(
    {
        "padding",
        "padding-top",
        "padding-right",
        "padding-bottom",
        "padding-left",
        "margin",
        "margin-top",
        "margin-right",
        "margin-bottom",
        "margin-left",
        "border-width",
        "border-top-width",
        "border-right-width",
        "border-bottom-width",
        "border-left-width",
        "border-radius",
        "border-top-left-radius",
        "border-top-right-radius",
        "border-bottom-right-radius",
        "border-bottom-left-radius",
        "width",
        "height",
        "min-width",
        "min-height",
        "max-width",
        "max-height",
        "spacing",
        "font-size",
    }
)
#: Declarations that decide how tall a line of text is.
TYPOGRAPHY = frozenset({"font-family", "font-weight"})

#: Shorthands and the longhands they expand to, in CSS order.
BOX_SHORTHANDS: dict[str, tuple[str, ...]] = {
    "padding": ("padding-top", "padding-right", "padding-bottom", "padding-left"),
    "margin": ("margin-top", "margin-right", "margin-bottom", "margin-left"),
    "border-width": (
        "border-top-width",
        "border-right-width",
        "border-bottom-width",
        "border-left-width",
    ),
    "border-radius": (
        "border-top-left-radius",
        "border-top-right-radius",
        "border-bottom-right-radius",
        "border-bottom-left-radius",
    ),
}
COMPONENTS = {
    component: (shorthand, index)
    for shorthand, components in BOX_SHORTHANDS.items()
    for index, component in enumerate(components)
}
#: Shorthands whose first length is the border width.
BORDER_SHORTHANDS = frozenset(
    {"border", "border-top", "border-right", "border-bottom", "border-left"}
)
LENGTH_RE = re.compile(r"^-?\d+(?:\.\d+)?(?:px|pt|em|%)$")
STATE_RE = re.compile(r"(?<!:):[a-z!-]+$")
QUALIFIER_RE = re.compile(r"(?:[#.][\w-]+|\[[^\]]*\])$")
SUBCONTROL_RE = re.compile(r"::[a-z-]+$")


def selector_key(selector: str) -> str:
    return " ".join(selector.split()).lower()


def border_width(value: str) -> str | None:
    """The width token of a ``border`` shorthand, if it has one."""
    for token in value.split():
        if LENGTH_RE.match(token):
            return token
    return None


def box_part(value: str, index: int) -> str:
    """The ``index`` component of a one-to-four value box shorthand."""
    parts = value.split()
    if not parts:
        return value
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return parts[0] if index in (0, 2) else parts[1]
    if len(parts) == 3:
        return (parts[0], parts[1], parts[1], parts[2])[index]
    return parts[index] if index < len(parts) else parts[-1]


def candidates(key: str) -> list[str]:
    """The selector and its less specific forms, most specific first.

    ``qtabbar::tab:hover:!selected`` looks in ``qtabbar::tab:hover``, then in
    ``qtabbar::tab``. A sub-control never falls back to the widget itself: a
    widget's padding says nothing about a drop-down arrow's padding.
    """
    keys = [key]
    while True:
        current = keys[-1]
        for pattern in (STATE_RE, QUALIFIER_RE):
            match = pattern.search(current)
            if match:
                keys.append(current[: match.start()])
                break
        else:
            break
    if "::" in key and (match := SUBCONTROL_RE.search(keys[-1])):
        keys.append(keys[-1][: match.start()])
    return keys


def read_theme(
    stylesheet: str,
) -> tuple[dict[tuple[str, str], str], set[str], dict[str, str]]:
    """Ubuntu metrics, the selectors it names and each selector's spelling."""
    from qss_theme_editor.qss_doc import QssDocument

    table: dict[tuple[str, str], str] = {}
    selectors: set[str] = set()
    labels: dict[str, str] = {}
    for rule in QssDocument.parse(stylesheet).rules:
        for selector in rule.selector.split(","):
            key = selector_key(selector)
            selectors.add(key)
            labels.setdefault(key, selector.strip())
            for declaration in rule.declarations:
                prop = declaration.property
                value = " ".join(declaration.value.split())
                if prop in METRICS or prop in TYPOGRAPHY:
                    table[(key, prop)] = value
                elif prop in BORDER_SHORTHANDS:
                    width = border_width(value)
                    if width:
                        table[(key, f"{prop}#width")] = width
    return table, selectors, labels


def lookup(table: dict[tuple[str, str], str], key: str, prop: str) -> str | None:
    for candidate in candidates(key):
        value = table.get((candidate, prop))
        if value is not None:
            return value
    return None


def metric_value(
    table: dict[tuple[str, str], str], key: str, prop: str
) -> str | None:
    """Ubuntu's value for ``prop``, expanding a shorthand when needed."""
    value = lookup(table, key, prop)
    if value is not None:
        return value
    if prop in COMPONENTS:
        shorthand, index = COMPONENTS[prop]
        value = lookup(table, key, shorthand)
        if value is not None:
            return box_part(value, index)
    if prop == "border-width":
        return lookup(table, key, "border#width")
    if prop.endswith("-width"):
        side = prop[: -len("-width")]
        for shorthand in ("border", side):
            value = lookup(table, key, f"{shorthand}#width")
            if value is not None:
                return value
    return None


def family(prop: str) -> str:
    """The metric a declaration sets, with shorthands and longhands merged."""
    if prop == "border-width" or prop in BOX_SHORTHANDS["border-width"]:
        return "border"
    if prop in BORDER_SHORTHANDS:
        return "border"
    if prop in COMPONENTS:
        return COMPONENTS[prop][0]
    if prop in BOX_SHORTHANDS:
        return prop
    if prop in {"width", "min-width", "max-width"}:
        return "width"
    if prop in {"height", "min-height", "max-height"}:
        return "height"
    return prop


def rule_parts(rule) -> list[str]:
    return [selector_key(part) for part in rule.selector.split(",")]


def replacement(
    table: dict[tuple[str, str], str], key: str, prop: str, value: str
) -> str | None:
    """The value to write in place of this declaration, or ``None``."""
    if prop in METRICS:
        wanted = metric_value(table, key, prop)
        return wanted if wanted is not None and wanted != value else None
    if prop in TYPOGRAPHY:
        wanted = lookup(table, key, prop)
        return wanted if wanted is not None and wanted != value else None
    if prop in BORDER_SHORTHANDS:
        wanted = lookup(table, key, f"{prop}#width")
        if wanted is None and prop != "border":
            wanted = lookup(table, key, "border#width")
        current = border_width(value)
        if wanted is None:
            return None
        if current is None:
            # ``border: none`` draws no frame at all; keep Ubuntu's thickness
            # with an invisible frame so the box around the content is equal.
            if value.strip().lower() in {"none", "0", "0px"}:
                return f"{wanted} solid transparent"
            return None
        if wanted == current:
            return None
        tokens = value.split()
        tokens[tokens.index(current)] = wanted
        return " ".join(tokens)
    return None


STYLE_PROPERTIES = frozenset(
    {
        "border-style",
        "border-top-style",
        "border-right-style",
        "border-bottom-style",
        "border-left-style",
    }
)


def additions(
    table: dict[tuple[str, str], str],
    key: str,
    declared: set[str],
    properties: set[str] | None = None,
) -> list[tuple[str, str]]:
    """Ubuntu metrics this selector leaves open or only partly sets."""
    properties = set() if properties is None else properties
    extra: list[tuple[str, str]] = []
    # A frame without a width on every side is thinner than Ubuntu's, so give
    # it Ubuntu's border width; an invisible frame keeps the theme's look.
    if not properties & {"border", "border-width"}:
        width = metric_value(table, key, "border-width")
        sides = properties & set(BOX_SHORTHANDS["border-width"])
        if width is not None and (sides or properties & STYLE_PROPERTIES):
            extra.append(("border-width", width))
            declared.add("border")
        elif width is not None and "::indicator" in key and "image" in properties:
            # Indicator states drawn from an image carry no frame; Ubuntu's do,
            # so an invisible one keeps the checkbox the same size.
            extra.append(("border", f"{width} solid transparent"))
            declared.add("border")
    for (ref_key, prop), value in table.items():
        if ref_key != key or "#" in prop:
            continue
        if prop in TYPOGRAPHY:
            if prop not in declared:
                extra.append((prop, value))
                declared.add(prop)
            continue
        if prop in BOX_SHORTHANDS:
            if prop in declared:
                continue
            # A theme that pads one side must pad the other three as well.
            missing = [
                (component, box_part(value, index))
                for index, component in enumerate(BOX_SHORTHANDS[prop])
                if component not in declared
            ]
            if not missing:
                continue
            extra.extend(missing)
            declared.add(prop)
        elif family(prop) not in declared:
            extra.append((prop, value))
            declared.add(family(prop))
    return extra


def uniform(
    stylesheet: str,
    table: dict[tuple[str, str], str],
    ubuntu_selectors: set[str],
    labels: dict[str, str] | None = None,
) -> str:
    """Return ``stylesheet`` with Ubuntu's metrics in place."""
    from qss_theme_editor.qss_doc import QssDocument

    document = QssDocument.parse(stylesheet)
    changes: dict[tuple[int, int], str] = {}
    overrides: dict[str, dict[str, str]] = {}
    for index, rule in enumerate(document.rules):
        selectors = [part.strip() for part in rule.selector.split(",")]
        keys = [selector_key(selector) for selector in selectors]
        for declaration_index, declaration in enumerate(rule.declarations):
            prop = declaration.property
            current = " ".join(declaration.value.split())
            wanted = [replacement(table, key, prop, current) for key in keys]
            found = {value for value in wanted if value is not None}
            if not found:
                continue
            if len(found) == 1 and None not in wanted:
                changes[(index, declaration_index)] = found.pop()
                continue
            # One rule, several widgets that Ubuntu pads differently: keep the
            # shared declaration and add a small rule per widget at the end.
            for selector, value in zip(selectors, wanted):
                if value is not None and value != current:
                    overrides.setdefault(selector, {})[prop] = value
    text = document.apply_changes(changes)

    # Remove the metrics Ubuntu does not set for a selector it knows: a
    # min-height Ubuntu never uses would keep that theme's fields taller.
    document = QssDocument.parse(text)
    removals: list[tuple[int, int]] = []
    for index, rule in enumerate(document.rules):
        keys = rule_parts(rule)
        for declaration_index, declaration in enumerate(rule.declarations):
            prop = declaration.property
            if prop not in METRICS:
                continue
            if not all(
                metric_value(table, key, prop) is None
                and any(candidate in ubuntu_selectors for candidate in candidates(key))
                for key in keys
            ):
                continue
            removals.append((index, declaration_index))
    text = remove_declarations(document, removals)

    # Drop the rules the removals emptied, then add what Ubuntu has and the
    # theme still lacks (a metric the theme never declared at all).
    document = QssDocument.parse(text)
    kept = [rule for rule in document.rules if rule.declarations]
    if len(kept) != len(document.rules):
        text = remove_rules(document, kept)
        document = QssDocument.parse(text)

    declared: dict[str, set[str]] = {}
    properties: dict[str, set[str]] = {}
    for rule in document.rules:
        for key in rule_parts(rule):
            for declaration in rule.declarations:
                declared.setdefault(key, set()).add(family(declaration.property))
                properties.setdefault(key, set()).add(declaration.property)
    insertions: dict[int, list[tuple[str, str]]] = {}
    for index, rule in enumerate(document.rules):
        keys = rule_parts(rule)
        extra: list[tuple[str, str]] = []
        for key in keys:
            for prop, value in additions(
                table,
                key,
                declared.setdefault(key, set()),
                properties.setdefault(key, set()),
            ):
                if any(
                    metric_value(table, other, prop) not in (None, value)
                    for other in keys
                ):
                    continue
                if (prop, value) not in extra:
                    extra.append((prop, value))
        if extra:
            insertions[index] = extra

    if insertions:
        text = add_declarations(document, insertions)
        document = QssDocument.parse(text)

    # A theme can border its QFrame; every QLabel inherits QFrame, so the frame
    # would add 2 px around the label that Ubuntu's QLabel does not have.
    if last_value(document, "qlabel", "border") is None and frame_has_border(document):
        overrides.setdefault("QLabel", {}).setdefault("border", "none")

    if labels:
        present = {key for rule in document.rules for key in rule_parts(rule)}
        missing = missing_rule_block(table, labels, present)
        if missing:
            text = text.rstrip("\n") + "\n\n" + missing
            document = QssDocument.parse(text)

    block = override_block(document, overrides)
    if block:
        text = text.rstrip("\n") + "\n\n" + block

    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines) + "\n"


def missing_rule_block(
    table: dict[tuple[str, str], str],
    labels: dict[str, str],
    present: set[str],
) -> str:
    """Rules for the Ubuntu selectors a theme never styles.

    Without them a theme keeps the platform item padding, arrow size or
    drop-down width, and the widget is not the size Ubuntu's is.
    """
    blocks: list[str] = []
    for key, selector in labels.items():
        if key in present:
            continue
        lines: list[tuple[str, str]] = []
        for (ref_key, prop), value in table.items():
            if ref_key != key or prop not in METRICS | TYPOGRAPHY:
                continue
            lines.append((prop, value))
        for side in ("border", "border-top", "border-right", "border-bottom", "border-left"):
            width = table.get((key, f"{side}#width"))
            if width:
                lines.append((side, f"{width} solid transparent"))
        if not lines:
            continue
        body = "".join(f"    {prop}: {value};\n" for prop, value in lines)
        blocks.append(f"{selector} {{\n{body}}}\n")
    return "\n".join(blocks)


def frame_has_border(document) -> bool:
    """True when the theme's QFrame rule draws a frame."""
    for rule in document.rules:
        if "qframe" not in rule_parts(rule):
            continue
        for declaration in rule.declarations:
            if declaration.property == "border":
                value = " ".join(declaration.value.split()).lower()
                if value not in {"none", "0", "0px", "0 solid transparent"}:
                    return True
    return False


def last_value(document, key: str, prop: str) -> str | None:
    """The value the last rule for ``key`` gives ``prop``, if any."""
    result = None
    for rule in document.rules:
        if key not in rule_parts(rule):
            continue
        for declaration in rule.declarations:
            if declaration.property == prop:
                result = " ".join(declaration.value.split())
    return result


def override_block(
    document, overrides: dict[str, dict[str, str]]
) -> str:
    """Rules that give one selector of a shared rule its own Ubuntu metrics."""
    blocks: list[str] = []
    for selector, props in overrides.items():
        missing = [
            (prop, value)
            for prop, value in props.items()
            if last_value(document, selector_key(selector), prop) != value
        ]
        if not missing:
            continue
        body = "".join(f"    {prop}: {value};\n" for prop, value in missing)
        blocks.append(f"{selector} {{\n{body}}}\n")
    return "\n".join(blocks)


def _declaration_span(document, rule, declaration) -> tuple[int, int]:
    """Span covering a whole declaration, including its separating whitespace."""
    text = document.text
    start = max(
        text.rfind(";", rule.start, declaration.value_start),
        text.rfind("{", rule.start, declaration.value_start),
    )
    end = text.find(";", declaration.value_end)
    end = len(text) if end == -1 else end + 1
    line_start = text.rfind("\n", rule.start, declaration.value_start) + 1
    line_end = text.find("\n", declaration.value_end)
    line_end = len(text) if line_end == -1 else line_end + 1
    line = text[line_start:line_end]
    pattern = re.compile(
        r"^[ \t]*" + re.escape(declaration.property) + r"\s*:[^;{}]*;[ \t]*$"
    )
    if pattern.match(line):
        return line_start, line_end
    return start + 1, end


def remove_declarations(document, removals: list[tuple[int, int]]) -> str:
    """Delete declarations (with their line) from the parsed document."""
    spans = sorted(
        {
            _declaration_span(
                document,
                document.rules[rule],
                document.rules[rule].declarations[declaration],
            )
            for rule, declaration in removals
        },
        reverse=True,
    )
    text = document.text
    for start, end in spans:
        text = text[:start] + text[end:]
    return text


def remove_rules(document, kept) -> str:
    text = document.text
    spans: list[tuple[int, int]] = []
    keep = {rule.start for rule in kept}
    for rule in document.rules:
        if rule.start in keep:
            continue
        start = rule.start
        end = rule.end
        while end < len(text) and text[end] in "\r\n":
            end += 1
        spans.append((start, end))
    for start, end in sorted(spans, reverse=True):
        text = text[:start] + text[end:]
    return text


def add_declarations(
    document, insertions: dict[int, list[tuple[str, str]]]
) -> str:
    text = document.text
    edits: list[tuple[int, str]] = []
    for index, extra in insertions.items():
        rule = document.rules[index]
        multiline = "\n" in text[rule.start : rule.end]
        block = "".join(
            f"    {prop}: {value};\n" if multiline else f" {prop}: {value};"
            for prop, value in extra
        )
        edits.append((rule.end - 1, block))
    for position, block in sorted(edits, reverse=True):
        text = text[:position] + block + text[position:]
    return text


def check_theme(
    theme_dir: Path,
    table: dict[tuple[str, str], str],
    selectors: set[str],
    labels: dict[str, str],
) -> tuple[int, str]:
    """Return ``(differs, new text)`` for one theme directory."""
    meta = json.loads((theme_dir / "meta.json").read_text(encoding="utf-8"))
    qss_path = theme_dir / str(meta.get("stylesheet") or f"{theme_dir.name}.qss")
    text = qss_path.read_text(encoding="utf-8")
    if theme_dir.name == REFERENCE:
        return 0, text
    updated = uniform(text, table, selectors, labels)
    return (1 if updated != text else 0), updated


def update_meta(theme_dir: Path, text: str) -> None:
    meta_path = theme_dir / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    data = text.encode("utf-8")
    meta["sha256"] = hashlib.sha256(data).hexdigest()
    meta["bytes"] = len(data)
    meta_path.write_bytes((json.dumps(meta, indent=2) + "\n").encode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="do not write; exit 1 when a theme does not match Ubuntu",
    )
    args = parser.parse_args(argv)

    reference_dir = THEMES_DIR / REFERENCE
    reference_path = reference_dir / f"{REFERENCE}.qss"
    if not reference_path.is_file():
        raise SystemExit(f"missing reference theme: {reference_path}")
    table, selectors, labels = read_theme(reference_path.read_text(encoding="utf-8"))

    theme_dirs = sorted(p for p in THEMES_DIR.iterdir() if (p / "meta.json").is_file())
    differing = 0
    for theme_dir in theme_dirs:
        changed, text = check_theme(theme_dir, table, selectors, labels)
        differing += changed
        if not changed:
            continue
        if args.check:
            print(f"{theme_dir.name:<15} metrics differ from {REFERENCE}")
            continue
        qss_path = theme_dir / f"{theme_dir.name}.qss"
        qss_path.write_bytes(text.encode("utf-8"))
        update_meta(theme_dir, text)
        print(f"{theme_dir.name:<15} aligned to {REFERENCE}")

    if args.check:
        if differing:
            print(f"{differing} theme(s) do not use the {REFERENCE} metrics")
            return 1
        print(f"all {len(theme_dirs)} themes use the {REFERENCE} metrics")
    return 0


if __name__ == "__main__":
    sys.exit(main())
