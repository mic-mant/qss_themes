"""The QSS model and the designer: parse, edit, commit into the stylesheet."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QPushButton  # noqa: E402

from qss_themes import Theme, ThemeRegistry  # noqa: E402
from qss_theme_editor.app import MainWindow  # noqa: E402
from qss_theme_editor.designer import (  # noqa: E402
    BorderField,
    DesignerPanel,
    PropertyField,
    format_color,
    parse_color,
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


def test_colour_notations() -> None:
    rgba = parse_color("rgba(10, 20, 30, 0.5)")
    assert rgba is not None
    assert (rgba.red(), rgba.green(), rgba.blue()) == (10, 20, 30)
    assert format_color(rgba, "rgba(0, 0, 0, 0.4)") == "rgba(10, 20, 30, 0.5)"
    assert format_color(QColor("#ff0000"), "#000000") == "#ff0000"
    assert format_color(QColor("#ff0000"), "rgb(0, 0, 0)") == "rgb(255, 0, 0)"
    assert parse_color("qlineargradient(spread:pad, x1:0)") is None
    assert parse_color("") is None


# -- border shorthands -------------------------------------------------------


def test_split_border_shorthand() -> None:
    assert split_border("1px solid #FF00FF") == ("1px", "solid", "#FF00FF")
    assert split_border("#FF00FF solid 1px") == ("1px", "solid", "#FF00FF")
    assert split_border("solid #fff") == ("", "solid", "#fff")
    assert split_border("1px dashed rgba(0, 0, 0, 0.5)") is None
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
    assert field.mode == ("color" if parse_color(declaration.value) else "text")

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
