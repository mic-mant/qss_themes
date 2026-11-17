"""Qt-level tests: applying a theme and driving the editor."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QPixmap  # noqa: E402
from PySide6.QtWidgets import QPushButton, QWidget  # noqa: E402

from qss_themes import Theme, ThemeRegistry  # noqa: E402
from qss_theme_editor.app import MainWindow, validate_qss  # noqa: E402
from qss_theme_editor.preview import PreviewPanel  # noqa: E402
from qss_theme_editor.qss_doc import QssDocument  # noqa: E402


@pytest.fixture(scope="module")
def registry() -> ThemeRegistry:
    return ThemeRegistry()


def first_theme(registry: ThemeRegistry) -> Theme:
    theme = next(iter(registry), None)
    if theme is None:
        pytest.skip("no themes available")
    return theme


def theme_with_buttons(registry: ThemeRegistry) -> Theme:
    for theme in registry:
        if "QPushButton" in QssDocument.parse(theme.stylesheet).components():
            return theme
    pytest.skip("no theme styles QPushButton")


@pytest.fixture()
def window(qtbot, registry: ThemeRegistry) -> MainWindow:
    editor = MainWindow(registry, theme_name=theme_with_buttons(registry).name)
    editor._ask_before_discard = False
    qtbot.addWidget(editor)
    return editor


# -- applying themes ---------------------------------------------------------


def test_theme_applies_to_the_application(registry: ThemeRegistry, qapp) -> None:
    theme = theme_with_buttons(registry)
    theme.apply(qapp)
    try:
        assert qapp.styleSheet() == theme.qss
        assert "url(icons/" not in qapp.styleSheet()
    finally:
        qapp.setStyleSheet("")


def test_theme_applies_to_a_widget(registry: ThemeRegistry, qtbot) -> None:
    widget = QWidget()
    qtbot.addWidget(widget)
    theme = first_theme(registry)
    returned = theme.apply(widget)
    assert returned is widget
    assert widget.styleSheet() == theme.qss


def test_every_referenced_icon_renders(registry: ThemeRegistry, qapp) -> None:
    expected = sum(len(theme.icons) for theme in registry)
    if not expected:
        pytest.skip("no theme references icons")

    checked = 0
    for theme in registry:
        for name, path in theme.icons.items():
            pixmap = QPixmap(str(path))
            assert not pixmap.isNull(), f"{theme.name}/{name} did not render"
            image = pixmap.toImage()
            assert (image.width(), image.height()) == (16, 16)
            visible = any(
                image.pixelColor(x, y).alpha() > 0
                for x in range(image.width())
                for y in range(image.height())
            )
            assert visible, f"{theme.name}/{name} rendered fully transparent"
            checked += 1
    assert checked == expected


# -- editor ------------------------------------------------------------------


def test_window_lists_every_theme(window: MainWindow, registry: ThemeRegistry) -> None:
    assert window.theme_list.count() == len(registry)
    assert window.current_theme is not None
    assert window.current_theme.name == theme_with_buttons(registry).name
    assert window.stylesheet_text == window.current_theme.stylesheet
    assert window.info_label.text().startswith(window.current_theme.name)


def test_selecting_a_theme_loads_and_previews(window: MainWindow, registry: ThemeRegistry) -> None:
    other = next((theme for theme in registry if theme.name != window.current_theme.name), None)
    if other is None:
        pytest.skip("only one theme available")

    window.select_theme(other.name)
    assert window.current_theme.name == other.name
    assert window.stylesheet_text == other.stylesheet

    preview = window.preview.styleSheet()
    assert "url(icons/" not in preview
    if other.icons:
        assert preview.count('url("') >= len(other.icons)


def test_edits_reach_the_preview_after_the_debounce(window: MainWindow, qtbot) -> None:
    with qtbot.waitSignal(window.preview_applied, timeout=4000):
        window.editor.setPlainText("QPushButton { color: #ff0000; }")
    assert window.preview.styleSheet() == "QPushButton { color: #ff0000; }"
    assert "*" in window.windowTitle()


def test_broken_stylesheet_is_reported(window: MainWindow, qtbot) -> None:
    with qtbot.waitSignal(window.preview_applied, timeout=4000):
        window.editor.setPlainText("QWidget { color: #ffffff;")
    assert "unclosed" in window.statusBar().currentMessage()

    with qtbot.waitSignal(window.preview_applied, timeout=4000):
        window.editor.setPlainText("QWidget { color: #ffffff; }")
    assert "Preview updated" in window.statusBar().currentMessage()


@pytest.mark.parametrize(
    ("qss", "problem"),
    [
        ("QWidget { color: red; }", None),
        ("QWidget {", "unclosed"),
        ("QWidget { } }", "unexpected"),
        ("QWidget { color: rgb(1, 2; }", "parentheses"),
    ],
)
def test_validate_qss(qss: str, problem: str | None) -> None:
    result = validate_qss(qss)
    if problem is None:
        assert result is None
    else:
        assert result is not None and problem in result


def test_save_to_writes_the_editor_text(window: MainWindow, tmp_path: Path) -> None:
    window.editor.setPlainText("QWidget { color: #123456; }")
    target = window.save_to(tmp_path / "exports" / "custom.qss")
    assert target.read_text(encoding="utf-8") == "QWidget { color: #123456; }"
    assert "*" not in window.windowTitle()
    assert str(target) in window.statusBar().currentMessage()


def test_reload_discards_edits(window: MainWindow) -> None:
    original = window.current_theme.stylesheet
    window.editor.setPlainText("QWidget { nonsense }")
    window.reload_theme()
    assert window.stylesheet_text == original


def test_switching_theme_with_unsaved_edits(window: MainWindow, registry: ThemeRegistry) -> None:
    other = next((theme for theme in registry if theme.name != window.current_theme.name), None)
    if other is None:
        pytest.skip("only one theme available")

    window.editor.setPlainText("QWidget { margin: 0; }")
    window.select_theme(other.name)
    assert window.current_theme.name == other.name
    assert window.stylesheet_text == other.stylesheet


def test_preview_panel_is_a_gallery(qtbot) -> None:
    panel = PreviewPanel()
    qtbot.addWidget(panel)
    panel.set_stylesheet("QPushButton { color: #ff0000; }")
    assert "QPushButton" in panel.styleSheet()
    assert len(panel.findChildren(QPushButton)) >= 3
