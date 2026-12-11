"""Qt-level tests: applying a theme and driving the editor."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QPixmap  # noqa: E402
from PySide6.QtWidgets import QPushButton, QWidget  # noqa: E402

from qss_themes import Theme, ThemeRegistry  # noqa: E402
import qss_theme_editor.app as editor_app  # noqa: E402
from qss_theme_editor.app import MainWindow, validate_qss  # noqa: E402
from qss_theme_editor.preview import PreviewPanel  # noqa: E402
from qss_theme_editor.qss_doc import QssDocument  # noqa: E402
from qss_theme_editor.starter import starter_stylesheet  # noqa: E402
from qss_theme_editor.thumbnails import THUMBNAIL_SIZE  # noqa: E402

THEMES = Path(__file__).resolve().parent.parent / "themes"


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


@pytest.fixture()
def scratch_registry(tmp_path: Path) -> ThemeRegistry:
    """A throwaway copy of the themes, so create/export never touch the repo."""
    root = tmp_path / "themes"
    shutil.copytree(THEMES, root)
    return ThemeRegistry(root)


@pytest.fixture()
def scratch_window(qtbot, scratch_registry: ThemeRegistry) -> MainWindow:
    editor = MainWindow(scratch_registry, theme_name=theme_with_buttons(scratch_registry).name)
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


# -- library and theme menus --------------------------------------------------


def test_toolbar_groups_the_actions_into_two_menus(window: MainWindow) -> None:
    library = [
        action.text() for action in window.library_menu.actions() if not action.isSeparator()
    ]
    theme = [
        action.text() for action in window.theme_menu.actions() if not action.isSeparator()
    ]

    assert library == [
        "Reload from disk",
        "Export all themes…",
        "Export theme previews…",
    ]
    assert theme == ["Create new…", "Save", "Rename…", "Export copy…"]
    assert window.library_menu.title() == "Library"
    assert window.theme_menu.title() == "Theme"
    assert window.library_menu.parent() is window
    for action in window.theme_menu.actions():
        assert action.isSeparator() or action.text()


class _FakeInput:
    """Stands in for ``QInputDialog``: PySide types reject setattr."""

    answer: tuple[str, bool] = ("", False)

    @staticmethod
    def getText(*args, **kwargs):
        return _FakeInput.answer


def test_create_theme_writes_a_complete_starter(
    scratch_window: MainWindow, monkeypatch, qtbot
) -> None:
    _FakeInput.answer = ("FreshTheme", True)
    monkeypatch.setattr(editor_app, "QInputDialog", _FakeInput)

    name = scratch_window.create_theme_dialog()

    assert name == "FreshTheme"
    assert scratch_window.current_theme.name == "FreshTheme"
    names = [
        scratch_window.theme_list.item(row).text()
        for row in range(scratch_window.theme_list.count())
    ]
    assert "FreshTheme" in names

    theme = scratch_window.registry.require("FreshTheme")
    assert theme.stylesheet == starter_stylesheet()
    document = QssDocument.parse(theme.stylesheet)
    selectors = {
        part.strip() for rule in document.rules for part in rule.selector.split(",")
    }
    assert set(document.components()) <= selectors, "the starter needs a base rule per component"
    assert len(document.components()) >= 50


def test_create_theme_cancelled_changes_nothing(
    scratch_window: MainWindow, monkeypatch
) -> None:
    _FakeInput.answer = ("Ignored", False)
    monkeypatch.setattr(editor_app, "QInputDialog", _FakeInput)
    before = scratch_window.registry.names()

    assert scratch_window.create_theme_dialog() is None
    assert scratch_window.registry.names() == before


def test_export_all_themes_copies_every_theme(scratch_window: MainWindow, tmp_path: Path) -> None:
    target = tmp_path / "exported"
    written = scratch_window.export_all_themes(target)

    assert len(written) == len(scratch_window.registry)
    for theme in scratch_window.registry:
        copied = target / theme.name / theme.stylesheet_path.name
        assert copied.is_file(), f"missing {copied}"
        assert (target / theme.name / "meta.json").is_file()


def test_export_all_themes_includes_unsaved_edits(
    scratch_window: MainWindow, tmp_path: Path
) -> None:
    scratch_window.editor.setPlainText("QWidget { color: #abcdef; }")
    theme = scratch_window.current_theme

    target = tmp_path / "out"
    scratch_window.export_all_themes(target)

    exported = target / theme.name / theme.stylesheet_path.name
    assert exported.read_text(encoding="utf-8") == "QWidget { color: #abcdef; }"


def test_export_theme_previews_writes_a_square_png_per_theme(
    scratch_window: MainWindow, tmp_path: Path
) -> None:
    written = scratch_window.export_theme_previews(tmp_path / "previews")

    assert len(written) == len(scratch_window.registry)
    for path in written:
        assert path.suffix == ".png"
        assert path.is_file()
        pixmap = QPixmap(str(path))
        assert (pixmap.width(), pixmap.height()) == (THUMBNAIL_SIZE, THUMBNAIL_SIZE)


def test_preview_panel_is_a_gallery(qtbot) -> None:
    panel = PreviewPanel()
    qtbot.addWidget(panel)
    panel.set_stylesheet("QPushButton { color: #ff0000; }")
    assert "QPushButton" in panel.styleSheet()
    assert len(panel.findChildren(QPushButton)) >= 3


def test_gallery_samples_are_labelled_for_assistive_tech(qtbot) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFrame, QLabel

    panel = PreviewPanel()
    qtbot.addWidget(panel)
    buddies = {
        label.buddy()
        for label in panel.findChildren(QLabel)
        if label.buddy() is not None
    }

    unnamed = [
        sample
        for sample in panel._samples
        if sample.focusPolicy() != Qt.FocusPolicy.NoFocus
        and not sample.accessibleName()
        and sample not in buddies
    ]
    assert not unnamed, (
        "focusable gallery samples without a label: "
        f"{sorted({type(w).__name__ for w in unnamed})}"
    )
    cards = panel.findChildren(QFrame, "previewCard")
    assert cards and all(card.accessibleName() for card in cards)


def test_gallery_shows_every_component_the_themes_style(
    registry: ThemeRegistry, qtbot
) -> None:
    panel = PreviewPanel()
    qtbot.addWidget(panel)
    styled: set[str] = set()
    for theme in registry:
        styled.update(QssDocument.parse(theme.stylesheet).components())
    missing = sorted(styled - panel.covered_classes)
    assert not missing, f"the gallery does not show: {missing}"
