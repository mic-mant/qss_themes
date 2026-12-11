"""The QSS model and the designer: parse, edit, commit into the stylesheet."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QColorDialog,
    QDialogButtonBox,
    QFileDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextBrowser,
)

from qss_themes import Theme, ThemeRegistry  # noqa: E402
from qss_theme_editor.components import SUPPORTED_CLASSES, sample_widget  # noqa: E402
from qss_theme_editor.app import MainWindow  # noqa: E402
from qss_theme_editor.designer import (  # noqa: E402
    BorderField,
    BoxField,
    ColorField,
    DesignerPanel,
    GradientField,
    PropertyField,
    format_color,
    format_gradient,
    infer_kind,
    parse_box,
    parse_color,
    parse_gradient,
    split_border,
)
from qss_theme_editor.qss_doc import QssDocument, base_widget  # noqa: E402

THEMES = Path(__file__).resolve().parent.parent / "themes"


def theme_names() -> list[str]:
    return sorted(p.name for p in THEMES.iterdir() if (p / "meta.json").is_file())


NAMES = theme_names()


@pytest.fixture(scope="module")
def registry() -> ThemeRegistry:
    return ThemeRegistry()


def theme_with(registry: ThemeRegistry, component: str) -> Theme:
    for theme in registry:
        if component in QssDocument.parse(theme.stylesheet).components():
            return theme
    pytest.skip(f"no theme styles {component}")


def theme_with_colour_button(registry: ThemeRegistry) -> Theme:
    for theme in registry:
        document = QssDocument.parse(theme.stylesheet)
        rule = document.find("QPushButton")
        if rule and any(parse_color(declaration.value) for declaration in rule.declarations):
            return theme
    pytest.skip("no theme has a coloured QPushButton rule")


def theme_with_image_rule(registry: ThemeRegistry) -> tuple[Theme, str]:
    for theme in registry:
        for rule in QssDocument.parse(theme.stylesheet).rules:
            for declaration in rule.declarations:
                if declaration.property == "image" and declaration.value.startswith("url("):
                    return theme, rule.selector
    pytest.skip("no theme uses image: url(...)")


def first_colour_field(fields: dict) -> tuple[str, PropertyField]:
    for name, field in fields.items():
        if parse_color(field.value()):
            return name, field
    raise AssertionError(f"no colour field among {sorted(fields)}")


# -- document model ----------------------------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_document_matches_the_file(name: str) -> None:
    meta = json.loads((THEMES / name / "meta.json").read_text(encoding="utf-8"))
    text = (THEMES / name / str(meta["stylesheet"])).read_text(encoding="utf-8")
    document = QssDocument.parse(text)

    assert len(document.rules) == text.count("{")
    for rule in document.rules:
        assert text[rule.end - 1] == "}"
        assert rule.selector
        for declaration in rule.declarations:
            assert text[declaration.value_start : declaration.value_end] == declaration.value


def test_apply_changes_touches_only_the_value(registry: ThemeRegistry) -> None:
    theme = theme_with_colour_button(registry)
    text = theme.stylesheet
    document = QssDocument.parse(text)
    rule = document.find("QPushButton")
    rule_index = document.rules.index(rule)
    declaration_index, declaration = next(
        (index, item) for index, item in enumerate(rule.declarations) if parse_color(item.value)
    )

    patched = document.apply_changes({(rule_index, declaration_index): "#123456"})

    assert len(patched) == len(text) - len(declaration.value) + len("#123456")
    assert patched.count("{") == text.count("{") == patched.count("}")
    assert patched.replace("#123456", declaration.value, 1) == text


def test_base_widget_grouping() -> None:
    assert base_widget("QPushButton") == "QPushButton"
    assert base_widget("QPushButton:hover") == "QPushButton"
    assert base_widget("QComboBox::drop-down") == "QComboBox"
    assert base_widget("QTabBar::tab:selected, QTabBar::tab:hover") == "QTabBar"


def test_themes_style_the_usual_widgets(registry: ThemeRegistry) -> None:
    seen: set[str] = set()
    for theme in registry:
        seen.update(QssDocument.parse(theme.stylesheet).components())
    for expected in ("QWidget", "QPushButton", "QComboBox", "QScrollBar", "QTabWidget"):
        assert expected in seen


def test_every_styled_component_has_a_sample_widget(registry: ThemeRegistry) -> None:
    styled: set[str] = set()
    for theme in registry:
        styled.update(QssDocument.parse(theme.stylesheet).components())
    missing = sorted(styled - set(SUPPORTED_CLASSES))
    assert not missing, f"the designer cannot render: {missing}"


def test_editor_covers_the_widgets_the_apps_use() -> None:
    # The PySide apps this theme set serves: artstation_downloader, musicLO and
    # video_barcode_gen. Every class they build is selectable in the designer.
    expected = {
        "QMainWindow",
        "QDialog",
        "QWidget",
        "QFrame",
        "QGroupBox",
        "QLabel",
        "QPushButton",
        "QToolButton",
        "QToolBar",
        "QMenuBar",
        "QMenu",
        "QStatusBar",
        "QLineEdit",
        "QTextEdit",
        "QTextBrowser",
        "QPlainTextEdit",
        "QComboBox",
        "QSpinBox",
        "QCheckBox",
        "QProgressBar",
        "QScrollBar",
        "QScrollArea",
        "QSplitter",
        "QTabWidget",
        "QTabBar",
        "QTableWidget",
        "QTableView",
        "QTreeView",
        "QListView",
        "QHeaderView",
        "QDialogButtonBox",
        "QMessageBox",
        "QFileDialog",
    }
    missing = sorted(expected - set(SUPPORTED_CLASSES))
    assert not missing, f"no designer sample for: {missing}"


@pytest.mark.parametrize(
    ("class_name", "widget_type"),
    [
        ("QTextBrowser", QTextBrowser),
        ("QDialogButtonBox", QDialogButtonBox),
        ("QMessageBox", QMessageBox),
        ("QFileDialog", QFileDialog),
        ("QColorDialog", QColorDialog),
    ],
)
def test_dialog_and_browser_samples_are_real_widgets(
    qtbot, class_name: str, widget_type: type
) -> None:
    sample = sample_widget(class_name)
    qtbot.addWidget(sample)
    assert isinstance(sample, widget_type) or sample.findChildren(widget_type)


def test_colour_notations() -> None:
    rgba = parse_color("rgba(10, 20, 30, 128)")
    assert rgba is not None
    assert (rgba.red(), rgba.green(), rgba.blue()) == (10, 20, 30)
    assert rgba.alpha() == 128
    assert format_color(rgba, "rgba(0, 0, 0, 128)") == "rgba(10, 20, 30, 128)"
    assert format_color(QColor("#ff0000"), "#000000") == "#ff0000"
    assert format_color(QColor("#ff0000"), "rgb(0, 0, 0)") == "rgb(255, 0, 0)"
    assert parse_color("qlineargradient(spread:pad, x1:0)") is None
    assert parse_color("") is None


def test_rgba_alpha_is_the_qss_scale() -> None:
    # QSS reads an integer rgba() alpha as 0-255: the theme's 100 is 39% opaque
    # (Qt paints rgba(255, 0, 0, 128) as roughly half red over white).
    colour = parse_color("rgba(0, 113, 255, 100)")
    assert colour is not None
    assert colour.alpha() == 100
    assert parse_color("rgba(0, 113, 255, 50%)").alpha() == 128
    assert format_color(colour, "rgba(0, 0, 0, 0)") == "rgba(0, 113, 255, 100)"


def test_colour_field_has_no_text_copy(qtbot) -> None:
    field = ColorField("#ff0000")
    qtbot.addWidget(field)
    assert field.value() == "#ff0000"
    assert not field.findChildren(QLineEdit), "the swatch must not repeat its value as text"


def test_gradient_field_has_no_text_copy(qtbot) -> None:
    field = GradientField(GRADIENT)
    qtbot.addWidget(field)
    assert field.value() == GRADIENT
    # spin boxes and the editable combo keep internal line edits; the gradient
    # itself must not add a text copy of the value
    assert not [
        line for line in field.findChildren(QLineEdit) if line.parent() is field
    ], "the gradient controls must not repeat the value"


# -- border shorthands -------------------------------------------------------


def test_split_border_shorthand() -> None:
    assert split_border("1px solid #FF00FF") == ("1px", "solid", "#FF00FF")
    assert split_border("#FF00FF solid 1px") == ("1px", "solid", "#FF00FF")
    assert split_border("solid #fff") == ("", "solid", "#fff")
    assert split_border("1px dashed rgba(0, 0, 0, 0.5)") == (
        "1px",
        "dashed",
        "rgba(0, 0, 0, 0.5)",
    )
    assert split_border(f"2px solid {GRADIENT}") == ("2px", "solid", GRADIENT)
    assert split_border("1px transparent") is None  # no style keyword
    assert split_border("none") is None


def test_border_field_exposes_width_style_and_colour(qtbot) -> None:
    field = BorderField("1px solid #FF00FF")
    qtbot.addWidget(field)
    assert field.value() == "1px solid #FF00FF"

    field.color_field.set_value("#00ff00")
    assert field.value() == "1px solid #00ff00"

    field.width_box.setValue(3)
    assert field.value() == "3px solid #00ff00"

    field.style_combo.setCurrentText("dashed")
    assert field.value() == "3px dashed #00ff00"


def test_border_property_uses_the_border_editor(qtbot) -> None:
    field = PropertyField("border", "1px solid #FF00FF")
    qtbot.addWidget(field)
    assert field.mode == "border"
    assert field.value() == "1px solid #FF00FF"
    field.border.color_field.set_value("#0000ff")
    assert field.value() == "1px solid #0000ff"


def test_border_colour_commit_reaches_the_stylesheet(qtbot) -> None:
    qss = "QPlainTextEdit {\n    border: 1px solid #FF00FF;\n    color: #a9b7c6;\n}\n"
    panel = DesignerPanel()
    qtbot.addWidget(panel)
    panel.load(QssDocument.parse(qss))
    panel.select_component("QPlainTextEdit")
    panel.select_rule("QPlainTextEdit")

    field = panel.fields()["border"]
    assert field.mode == "border"
    field.border.color_field.set_value("#00ff00")

    assert panel.pending_count == 1
    assert "border: 1px solid #00ff00;" in panel.committed_text()


# -- gradients ---------------------------------------------------------------

#: the value from the Aqua/Ubuntu sheets, used as the round-trip fixture
GRADIENT = (
    "qlineargradient(spread:pad, x1:0.5, y1:1, x2:0.5, y2:0, "
    "stop:0 rgba(0, 113, 255, 255), stop:1 rgba(91, 171, 252, 255))"
)


def test_parse_gradient_round_trips_the_value() -> None:
    gradient = parse_gradient(GRADIENT)
    assert gradient is not None
    assert gradient.spread == "pad"
    assert gradient.start == (0.5, 1.0)
    assert gradient.end == (0.5, 0.0)
    assert [stop.color.name() for stop in gradient.stops] == ["#0071ff", "#5babfc"]
    # an untouched gradient keeps its notation, alpha scale included
    assert format_gradient(gradient) == GRADIENT
    assert parse_gradient("1px solid #FF00FF") is None
    assert parse_gradient("qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #fff)") is None


def test_every_bundled_gradient_is_understood(registry: ThemeRegistry) -> None:
    """The editor must open every gradient the themes ship, not just the simple ones."""
    pattern = re.compile(r"qlineargradient\((?:[^()]|\([^()]*\))*\)", re.IGNORECASE)
    found = 0
    for theme in registry:
        path = THEMES / theme.name / str(theme.meta["stylesheet"])
        for match in pattern.finditer(path.read_text(encoding="utf-8")):
            found += 1
            gradient = parse_gradient(match.group(0))
            assert gradient is not None, f"{theme.name}: {match.group(0)[:90]}"
            # rendering is canonical, but never loses a stop or a colour
            rendered = parse_gradient(format_gradient(gradient))
            assert rendered is not None
            assert [stop.color.name() for stop in rendered.stops] == [
                stop.color.name() for stop in gradient.stops
            ]
            assert rendered.coords == gradient.coords
    assert found > 100, "expected the bundled sheets to hold gradients"


def test_gradient_property_uses_the_gradient_editor(qtbot) -> None:
    field = PropertyField("background-color", GRADIENT)
    qtbot.addWidget(field)
    assert field.mode == "gradient"
    assert field.value() == GRADIENT

    field.gradient.set_stop_color(0, QColor("#ff0000"))
    assert "stop:0 rgba(255, 0, 0, 255)" in field.value()

    field.gradient.set_points(0, 1, 1, 0)
    assert field.value().startswith(
        "qlineargradient(spread:pad, x1:0, y1:1, x2:1, y2:0,"
    )
    assert field.gradient.points() == (0.0, 1.0, 1.0, 0.0)

    field.gradient.add_stop()
    assert len(field.gradient.stop_colors()) == 3
    field.gradient.remove_stop(1)
    assert len(field.gradient.stop_colors()) == 2


def test_gradient_field_can_be_created_from_scratch(qtbot) -> None:
    field = GradientField("qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #000000, stop:1 #ffffff)")
    qtbot.addWidget(field)
    field.set_stop_position(0, 0.25)
    assert "stop:0.25 #000000" in field.value()
    # loading another value replaces the controls
    field.set_value(
        "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff0000, stop:1 #00ff00)"
    )
    assert field.value() == (
        "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff0000, stop:1 #00ff00)"
    )
    assert [colour.name() for colour in field.stop_colors()] == ["#ff0000", "#00ff00"]


# -- type selector -----------------------------------------------------------


def test_kind_selector_lists_what_the_property_accepts(qtbot) -> None:
    field = PropertyField("background-color", GRADIENT)
    qtbot.addWidget(field)
    kinds = [field.kind_combo.itemData(index) for index in range(field.kind_combo.count())]
    assert kinds == ["color", "gradient"]
    assert field.mode == "gradient"
    assert not field.kind_combo.isHidden()

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("color"))
    assert field.mode == "color"
    assert field.gradient is None and field.color is not None
    assert field.value() == "#0071ff"

    # going back restores the theme's own text, not a rebuilt one
    field.kind_combo.setCurrentIndex(field.kind_combo.findData("gradient"))
    assert field.mode == "gradient"
    assert field.value() == GRADIENT


def test_kind_selector_converts_between_keyword_and_number(qtbot) -> None:
    field = PropertyField("font-weight", "bold")
    qtbot.addWidget(field)
    assert field.mode == "choice"
    assert [field.kind_combo.itemData(index) for index in range(field.kind_combo.count())] == [
        "choice",
        "number",
    ]

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("number"))
    assert field.mode == "number"
    assert field.value() == "700"

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("choice"))
    assert field.mode == "choice"
    assert field.value() == "bold"


def test_kind_selector_switches_between_one_value_and_four(qtbot) -> None:
    field = PropertyField("padding", "0 8px 0 8px")
    qtbot.addWidget(field)
    assert field.mode == "box"
    assert field.value() == "0 8px"

    field.box.spins[1].setValue(12)
    field.box.spins[3].setValue(12)
    assert field.value() == "0 12px"

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("number"))
    assert field.mode == "number"
    assert field.value() == "0"


def test_kind_selector_offers_none_for_a_background(qtbot) -> None:
    field = PropertyField("background", "#101010")
    qtbot.addWidget(field)
    kinds = [field.kind_combo.itemData(index) for index in range(field.kind_combo.count())]
    assert kinds == ["color", "gradient", "none"]

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("none"))
    assert field.mode == "none"
    assert field.value() == "none"


def test_kind_selector_keeps_a_theme_value_untouched(qtbot) -> None:
    """Opening a theme must select its kind without rewriting the value."""
    value = "rgba(0, 113, 255, 100)"
    field = PropertyField("border-color", value)
    qtbot.addWidget(field)
    assert field.mode == "color"
    assert field.value() == value


def test_kind_switch_commits_the_new_notation(qtbot) -> None:
    qss = (
        "QPushButton {\n    background-color: "
        "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff0000, stop:1 #00ff00);\n}\n"
    )
    panel = DesignerPanel()
    qtbot.addWidget(panel)
    panel.load(QssDocument.parse(qss))
    panel.select_component("QPushButton")

    field = panel.fields()["background-color"]
    assert field.kind == "gradient"
    field.kind_combo.setCurrentIndex(field.kind_combo.findData("color"))
    assert panel.pending_count == 1
    assert "background-color: #ff0000;" in panel.committed_text()

    # back to the theme's own notation: the original text returns, nothing pending
    field.kind_combo.setCurrentIndex(field.kind_combo.findData("gradient"))
    assert panel.pending_count == 0
    assert "background-color: qlineargradient(" in panel.committed_text()


def test_infer_kind_matches_the_theme_notation() -> None:
    assert infer_kind("background-color", "#000000") == "color"
    assert infer_kind("background-color", GRADIENT) == "gradient"
    assert infer_kind("background-color", "transparent") == "color"
    assert infer_kind("background", "none") == "none"
    assert infer_kind("border", "1px solid #FF00FF") == "border"
    assert infer_kind("image", "url(icons/svg/checkbox-checked.svg)") == "icon"
    assert infer_kind("padding", "4px") == "number"
    assert infer_kind("padding", "0 8px 0 8px") == "box"
    assert infer_kind("font-weight", "500") == "number"
    assert infer_kind("font-weight", "bold") == "choice"
    assert infer_kind("font-family", '"Segoe UI"') == "text"


def test_border_property_can_hold_a_gradient(qtbot) -> None:
    value = f"2px solid {GRADIENT}"
    field = PropertyField("border", value)
    qtbot.addWidget(field)
    assert field.mode == "border"
    assert field.value() == value

    border = field.border
    assert border.colour_mode == "gradient"
    border.gradient.set_stop_color(1, QColor("#000000"))
    assert border.value().startswith("2px solid qlineargradient(")
    assert "stop:1 rgba(0, 0, 0, 255)" in border.value()

    # folding the gradient back into one colour keeps width and style
    border.mode_combo.setCurrentIndex(0)
    assert border.colour_mode == "colour"
    assert border.value() == "2px solid #0071ff"

    # and switching again starts a gradient from that colour
    border.mode_combo.setCurrentIndex(1)
    assert border.colour_mode == "gradient"
    assert border.value().startswith("2px solid qlineargradient(spread:pad")
    assert "rgba(0, 113, 255, 255)" in border.value()


def test_border_with_an_rgba_colour_uses_the_border_editor(qtbot) -> None:
    field = PropertyField("border-left", "1px solid rgba(0, 113, 255, 100)")
    qtbot.addWidget(field)
    assert field.mode == "border"
    assert field.border.colour_mode == "colour"
    assert field.value() == "1px solid rgba(0, 113, 255, 100)"


def test_every_border_gradient_in_the_themes_is_editable(qtbot, registry: ThemeRegistry) -> None:
    """No bundled rule may leave ``border: … qlineargradient(...)`` as plain text."""
    pattern = re.compile(r"qlineargradient\((?:[^()]|\([^()]*\))*\)", re.IGNORECASE)
    checked = 0
    for theme in registry:
        path = THEMES / theme.name / str(theme.meta["stylesheet"])
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", path.read_text(encoding="utf-8")):
            for chunk in body.split(";"):
                prop, _, value = chunk.partition(":")
                prop = prop.strip()
                value = " ".join(value.split())
                if not prop.startswith("border") or prop.endswith("-color"):
                    continue
                if not pattern.search(value):
                    continue
                checked += 1
                field = PropertyField(prop, value)
                qtbot.addWidget(field)
                assert field.mode == "border", (
                    f"{theme.name} {selector}: {value[:70]} is not editable"
                )
    assert checked >= 8, f"expected border shorthands with gradients, found {checked}"


def test_border_gradient_commit_reaches_the_stylesheet(qtbot) -> None:
    qss = f"QGroupBox {{\n    border: 2px solid {GRADIENT};\n}}\n"
    panel = DesignerPanel()
    qtbot.addWidget(panel)
    panel.load(QssDocument.parse(qss))
    panel.select_component("QGroupBox")

    field = panel.fields()["border"]
    assert field.mode == "border"
    field.border.gradient.set_points(0, 0, 0, 1)

    assert panel.pending_count == 1
    assert (
        "border: 2px solid qlineargradient(spread:pad, x1:0, y1:0, x2:0, y2:1,"
        in panel.committed_text()
    )


def test_gradient_edit_commits_into_the_stylesheet(qtbot) -> None:
    qss = f"QPushButton {{\n    background-color: {GRADIENT};\n    color: #ffffff;\n}}\n"
    panel = DesignerPanel()
    qtbot.addWidget(panel)
    panel.load(QssDocument.parse(qss))
    panel.select_component("QPushButton")
    panel.select_rule("QPushButton")

    field = panel.fields()["background-color"]
    assert field.mode == "gradient"
    field.gradient.set_stop_color(1, QColor("#000000"))

    assert panel.pending_count == 1
    committed = panel.committed_text()
    assert "stop:0 rgba(0, 113, 255, 255)" in committed
    assert "stop:1 rgba(0, 0, 0, 255)" in committed
    assert "color: #ffffff;" in committed


# -- designer panel ----------------------------------------------------------


@pytest.fixture()
def panel(qtbot, registry: ThemeRegistry) -> DesignerPanel:
    theme = theme_with(registry, "QPushButton")
    widget = DesignerPanel()
    qtbot.addWidget(widget)
    widget.load(QssDocument.parse(theme.stylesheet), tuple(theme.meta["assets"]))
    widget.set_stylesheet(theme.qss)
    return widget


def test_panel_lists_components_and_builds_a_sample(panel: DesignerPanel) -> None:
    assert "QPushButton" in panel.component_names()
    panel.select_component("QPushButton")
    assert any(selector.startswith("QPushButton") for selector in panel.rule_selectors())
    panel.select_rule("QPushButton")
    assert panel.fields()
    assert panel.sample_host.findChildren(QPushButton), "sample widget missing"


def test_field_edits_stay_pending(panel: DesignerPanel) -> None:
    panel.select_component("QPushButton")
    panel.select_rule("QPushButton")
    prop, field = first_colour_field(panel.fields())
    original = field.value()

    field.set_value("#123456")

    assert panel.pending_count == 1
    assert "#123456" in panel.committed_text()
    assert field.value() == "#123456"

    panel.clear_pending()
    assert panel.pending_count == 0
    assert panel.fields()[prop].value() == original
    assert "#123456" not in panel.committed_text()


def test_finder_reaches_state_rules(qtbot) -> None:
    qss = (
        "QPushButton {\n    color: #ffffff;\n}\n"
        "QPushButton:hover {\n    border-bottom-color: #FF00FF;\n}\n"
    )
    panel = DesignerPanel()
    qtbot.addWidget(panel)
    panel.load(QssDocument.parse(qss))

    assert panel.find_combo.count() == 2
    assert panel.find_property("border-bottom-color") == "QPushButton:hover"
    assert panel.rule_combo.currentText() == "QPushButton:hover"

    field = panel.fields()["border-bottom-color"]
    assert field.mode == "color"
    field.set_value("#00ff00")
    assert "border-bottom-color: #00ff00;" in panel.committed_text()
    assert panel.find_property("no-such-property") is None


def test_finder_jumps_to_a_hover_rule_in_the_themes(registry: ThemeRegistry, qtbot) -> None:
    target = None
    for theme in registry:
        for rule in QssDocument.parse(theme.stylesheet).rules:
            if ":hover" not in rule.selector:
                continue
            declaration = next(
                (item for item in rule.declarations if item.property == "border-bottom-color"),
                None,
            )
            if declaration is not None:
                target = (theme, rule.selector, declaration)
                break
        if target is not None:
            break
    if target is None:
        pytest.skip("no theme styles a hover border-bottom-color")

    theme, selector, declaration = target
    panel = DesignerPanel()
    qtbot.addWidget(panel)
    panel.load(QssDocument.parse(theme.stylesheet), tuple(theme.meta["assets"]))

    # a bare property name lands on the first rule defining it ...
    assert panel.find_property("border-bottom-color") is not None
    assert "border-bottom-color" in panel.fields()

    # ... and the query can be narrowed to that exact rule
    assert panel.find_property(f"{selector} \u00b7 border-bottom-color") == selector
    assert panel.rule_combo.currentText() == selector

    field = panel.fields()["border-bottom-color"]
    assert field.value() == declaration.value
    expected = "color" if parse_color(declaration.value) else "text"
    if parse_gradient(declaration.value) is not None:
        expected = "gradient"
    assert field.mode == expected

    # searching by value also finds it
    assert panel.find_property(declaration.value) is not None


def test_image_property_gets_an_icon_picker(registry: ThemeRegistry, qtbot) -> None:
    theme, selector = theme_with_image_rule(registry)
    panel = DesignerPanel()
    qtbot.addWidget(panel)
    panel.load(QssDocument.parse(theme.stylesheet), tuple(theme.meta["assets"]))

    panel.select_component(base_widget(selector))
    panel.select_rule(selector)
    image_field = panel.fields()["image"]
    assert image_field.mode == "icon"
    assert image_field.value().startswith("url(")

    replacements = [ref for ref in theme.meta["assets"] if ref.endswith(".svg")]
    alternative = next((ref for ref in replacements if ref not in image_field.value()), None)
    if alternative is None:
        pytest.skip("only one icon available")
    image_field.set_value(f"url({alternative})")
    assert f"url({alternative})" in panel.committed_text()


# -- editor integration ------------------------------------------------------


@pytest.fixture()
def window(qtbot, registry: ThemeRegistry, tmp_path: Path) -> MainWindow:
    # committing writes to disk, so give the window a throw-away copy of the themes
    root = tmp_path / "themes"
    shutil.copytree(THEMES, root)
    name = theme_with_colour_button(registry).name
    editor = MainWindow(ThemeRegistry(root), theme_name=name)
    editor._ask_before_discard = False
    qtbot.addWidget(editor)
    return editor


def test_editor_offers_designer_and_source_tabs(window: MainWindow) -> None:
    assert window.tabs.count() == 2
    assert window.tabs.tabText(0) == "Designer"
    assert window.tabs.tabText(1) == "Stylesheet"
    assert "QPushButton" in window.designer.component_names()


def test_commit_writes_into_the_text_and_preview(window: MainWindow, qtbot) -> None:
    window.designer.select_component("QPushButton")
    window.designer.select_rule("QPushButton")
    _prop, field = first_colour_field(window.designer.fields())
    field.set_value("#00ff00")
    assert window.designer.pending_count == 1

    with qtbot.waitSignal(window.preview_applied, timeout=3000):
        qtbot.mouseClick(window.designer.commit_button, Qt.MouseButton.LeftButton)

    assert "#00ff00" in window.stylesheet_text
    assert "#00ff00" in window.preview.styleSheet()
    assert window.designer.pending_count == 0
    assert "Committed 1 change" in window.statusBar().currentMessage()
    assert "saved" in window.statusBar().currentMessage()
    assert "*" not in window.windowTitle()

    # the commit is on disk, not only in the editor
    on_disk = window.current_theme.stylesheet_path.read_text(encoding="utf-8")
    assert "#00ff00" in on_disk
    reopened = MainWindow(ThemeRegistry(window.registry.root), theme_name=window.current_theme.name)
    qtbot.addWidget(reopened)
    assert "#00ff00" in reopened.stylesheet_text


def test_pending_edits_reach_both_previews_before_the_commit(window: MainWindow, qtbot) -> None:
    window.designer.select_component("QPushButton")
    window.designer.select_rule("QPushButton")
    _prop, field = first_colour_field(window.designer.fields())
    on_disk = window.current_theme.stylesheet_path.read_text(encoding="utf-8")

    field.set_value("#00ff00")

    # the component sample follows at once, the gallery within the debounce
    assert "#00ff00" in window.designer.sample_qss
    qtbot.waitUntil(lambda: "#00ff00" in window.preview.styleSheet(), timeout=3000)

    # nothing is committed yet: the file and the source editor still hold the old value
    assert window.designer.pending_count == 1
    assert "#00ff00" not in window.stylesheet_text
    assert window.current_theme.stylesheet_path.read_text(encoding="utf-8") == on_disk

    # discarding puts both previews back on the committed text
    window.designer.clear_pending()
    assert "#00ff00" not in window.designer.sample_qss
    qtbot.waitUntil(lambda: "#00ff00" not in window.preview.styleSheet(), timeout=3000)


def test_source_edits_refresh_the_designer(window: MainWindow) -> None:
    window.tabs.setCurrentWidget(window._source_tab)
    window.editor.setPlainText(window.stylesheet_text + "\nQToolBox { color: #abcdef; }\n")
    assert "QToolBox" in window.designer.component_names()


def test_save_theme_persists_and_survives_a_reopen(qtbot, tmp_path: Path) -> None:
    root = tmp_path / "themes"
    shutil.copytree(THEMES, root)
    registry = ThemeRegistry(root)
    name = registry.names()[0]

    window = MainWindow(registry, theme_name=name)
    window._ask_before_discard = False
    qtbot.addWidget(window)

    marker = "QToolBox { color: #abcdef; }"
    window.tabs.setCurrentWidget(window._source_tab)
    window.editor.setPlainText(window.stylesheet_text + "\n" + marker + "\n")

    path = window.save_theme()
    assert path is not None
    assert path.read_text(encoding="utf-8").endswith(marker + "\n")
    assert "*" not in window.windowTitle()
    assert "Saved" in window.statusBar().currentMessage()

    meta = json.loads((root / name / "meta.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()

    # reopening the theme (new window, new registry) still has the change
    reopened = MainWindow(ThemeRegistry(root), theme_name=name)
    qtbot.addWidget(reopened)
    assert marker in reopened.stylesheet_text


def test_rename_from_the_editor(qtbot, tmp_path: Path) -> None:
    root = tmp_path / "themes"
    shutil.copytree(THEMES, root)
    registry = ThemeRegistry(root)
    original = registry.names()[0]

    editor = MainWindow(registry, theme_name=original)
    editor._ask_before_discard = False
    qtbot.addWidget(editor)

    renamed = f"{original}Renamed"
    editor.rename_current_theme(renamed)

    assert (root / renamed / f"{renamed}.qss").is_file()
    assert not (root / original).exists()
    assert editor.current_theme.name == renamed
    assert editor.stylesheet_text.startswith(f"/* {renamed} - Qt Style Sheet")

    names = [editor.theme_list.item(row).text() for row in range(editor.theme_list.count())]
    assert renamed in names
    assert original not in names
    assert "Renamed" in editor.statusBar().currentMessage()
    assert json.loads((root / renamed / "meta.json").read_text(encoding="utf-8"))["name"] == renamed


# -- malformed values ---------------------------------------------------------


def test_gradient_rejects_non_finite_numbers() -> None:
    template = (
        "qlineargradient(x1:{value}, y1:0, x2:1, y2:0, stop:0 #fff, stop:1 #000)"
    )
    for value in ("nan", "inf", "-inf", "1e999"):
        assert parse_gradient(template.format(value=value)) is None

    assert parse_gradient(
        "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:nan #fff, stop:1 #000)"
    ) is None
    assert parse_gradient(template.format(value="0.25")) is not None


def test_malformed_gradient_keeps_its_text_and_clears_the_preview(qtbot) -> None:
    field = GradientField(GRADIENT)
    qtbot.addWidget(field)
    malformed = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 notacolour, stop:1 #000)"

    field.set_value(malformed)

    assert field.value() == malformed
    assert field.points() == (0.0, 0.0, 1.0, 0.0)
    assert "not a gradient value" in field.preview.toolTip()
    assert field.preview.accessibleDescription() == malformed


@pytest.mark.parametrize(
    "value",
    ["", "   ", "qlineargradient(", "rgba(", "#", "1px solid", "url(", "rgb(a, b, c)"],
)
def test_parsers_never_raise_on_malformed_text(value: str) -> None:
    color = parse_color(value)
    assert color is None or color.isValid()
    parse_gradient(value)
    parse_box(value)
    split_border(value)


# -- kind conversion edge cases ----------------------------------------------


def test_border_field_keeps_a_non_pixel_width_unit(qtbot) -> None:
    field = BorderField("1em solid #ffffff")
    qtbot.addWidget(field)

    # the unit belongs to the theme's notation: editing the number keeps it
    assert field.value() == "1em solid #ffffff"
    field.width_box.setValue(3)
    assert field.value() == "3em solid #ffffff"


def test_box_field_keeps_mixed_units_and_collapses_equal_sides(qtbot) -> None:
    field = BoxField("1px 2em 1px 2em")
    qtbot.addWidget(field)

    assert field.value() == "1px 2em"
    field.spins[3].setValue(4)
    assert field.value() == "1px 2em 1px 4em"


def test_kind_switch_keeps_mixed_unit_sides(qtbot) -> None:
    field = PropertyField("padding", "1px 2em 1px 2em")
    qtbot.addWidget(field)
    assert field.mode == "box"

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("number"))
    assert field.value() == "1px"

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("box"))
    assert field.value() == "1px 2em"


def test_invalid_alpha_is_shown_as_a_broken_colour(qtbot) -> None:
    assert parse_color("rgba(10, 20, 30, nope)") is None

    field = ColorField("rgba(10, 20, 30, nope)")
    qtbot.addWidget(field)
    assert field.value() == "rgba(10, 20, 30, nope)"
    assert "not a colour value" in field.swatch.toolTip()


def test_none_to_colour_starts_black_and_none_comes_back(qtbot) -> None:
    field = PropertyField("background", "none")
    qtbot.addWidget(field)
    assert field.mode == "none"

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("color"))
    assert field.value() == "#000000"

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("none"))
    assert field.value() == "none"


def test_icon_to_none_and_back_keeps_the_reference(qtbot) -> None:
    icons = ("icons/svg/chevron-down.svg", "icons/svg/chevron-up.svg")
    field = PropertyField("background-image", "url(icons/svg/chevron-up.svg)", icons)
    qtbot.addWidget(field)
    assert field.mode == "icon"

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("none"))
    assert field.value() == "none"

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("icon"))
    assert field.value() == "url(icons/svg/chevron-up.svg)"


def test_colour_to_gradient_and_back_restores_the_colour(qtbot) -> None:
    field = PropertyField("background-color", "rgba(10, 20, 30, 128)")
    qtbot.addWidget(field)
    assert field.mode == "color"

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("gradient"))
    assert field.mode == "gradient"
    assert "rgba(10, 20, 30, 128)" in field.value()

    field.kind_combo.setCurrentIndex(field.kind_combo.findData("color"))
    assert field.value() == "rgba(10, 20, 30, 128)"


# -- keyboard and accessibility ----------------------------------------------

#: one value per editable kind the designer offers
KIND_SAMPLES = (
    ("background-color", "#ff0000"),
    ("background-color", GRADIENT),
    ("padding", "4px"),
    ("padding", "1px 2px"),
    ("border", "1px solid #ff0000"),
    ("font-weight", "bold"),
    ("background-image", "url(icons/svg/chevron-down.svg)"),
)


def test_colour_swatch_names_its_value_and_shows_focus(qtbot) -> None:
    field = ColorField("#FF00FF")
    qtbot.addWidget(field)

    assert field.swatch.accessibleName() == "Colour"
    assert field.swatch.accessibleDescription() == "#FF00FF"
    # the inline swatch style replaces the widget style, so it carries its own ring
    assert "QPushButton:focus" in field.swatch.styleSheet()
    assert field.swatch.focusPolicy() != Qt.FocusPolicy.NoFocus


def test_gradient_direction_moves_handles_with_the_keyboard(qtbot) -> None:
    field = GradientField(GRADIENT)
    qtbot.addWidget(field)
    field.show()
    direction = field.direction
    direction.setFocus()
    assert direction.focusPolicy() == Qt.FocusPolicy.StrongFocus
    assert direction.accessibleName() == "Gradient direction"

    x1, y1, x2, y2 = field.points()
    QTest.keyClick(direction, Qt.Key.Key_Left)
    assert field.points()[0] == pytest.approx(x1 - 0.05)
    assert "start" in direction.accessibleDescription()

    # Space selects the other handle; the arrow keys then move that one
    QTest.keyClick(direction, Qt.Key.Key_Space)
    assert "end" in direction.accessibleDescription()
    QTest.keyClick(direction, Qt.Key.Key_Down)
    assert field.points()[3] == pytest.approx(min(1.0, y2 + 0.05))


def test_gradient_stops_are_named_for_assistive_tech(qtbot) -> None:
    field = GradientField(GRADIENT)
    qtbot.addWidget(field)
    names = {child.accessibleName() for child in field.findChildren(QPushButton)}

    assert "Stop 1 colour" in names
    assert "Remove stop 1" in names
    assert "Add gradient stop" in names
    assert field.preview.accessibleName() == "Gradient preview"
    assert field.preview.accessibleDescription() == field.value()


@pytest.mark.parametrize(("prop", "value"), KIND_SAMPLES)
def test_every_kind_focuses_a_named_editor(qtbot, prop: str, value: str) -> None:
    field = PropertyField(prop, value, ("icons/svg/chevron-down.svg",))
    qtbot.addWidget(field)
    field.show()
    field.activateWindow()
    QApplication.processEvents()
    assert field.mode != "none"
    assert field.kind_combo.accessibleName() == f"{prop} kind"

    field.focus_editor()
    focused = QApplication.focusWidget()
    assert focused is not None and field.isAncestorOf(focused), (
        f"{field.mode}: focus_editor() did not reach this field"
    )
    assert focused.accessibleName(), f"{field.mode}: focused control has no accessible name"


def test_none_kind_shows_the_cleared_value(qtbot) -> None:
    field = PropertyField("background", "none")
    qtbot.addWidget(field)
    field.show()

    assert field.mode == "none"
    assert field.value() == "none"
    assert field.findChild(QLabel, "noneValue") is not None


def test_designer_pickers_and_sample_are_named(qtbot) -> None:
    panel = DesignerPanel()
    qtbot.addWidget(panel)
    panel.load(QssDocument.parse("QPushButton {\n    color: #abcdef;\n}\n"))

    assert panel.component_combo.accessibleName() == "Component"
    assert panel.rule_combo.accessibleName() == "Rule"
    assert panel.find_combo.accessibleName() == "Find property"
    assert panel.sample_host.accessibleName() == "QPushButton sample"
    assert panel.sample_host.accessibleDescription()
