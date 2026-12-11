"""QSS Theme Editor: pick a bundled theme, design it visually, watch the result.

Run it with ``qss-theme-editor`` (after ``pip install -e ".[editor]"``) or with
``python -m qss_theme_editor``.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QAction, QFont, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from qss_themes import ThemeRegistry, ThemeNotFoundError, rewrite_urls
from qss_themes.persist import write_text_atomic
from qss_theme_editor.designer import DesignerPanel
from qss_theme_editor.preview import PreviewPanel
from qss_theme_editor.qss_doc import QssDocument
from qss_theme_editor.starter import starter_stylesheet
from qss_theme_editor.thumbnails import generate_theme_thumbnails

__all__ = [
    "MainWindow",
    "main",
    "validate_qss",
    "validate_export_target",
    "PREVIEW_DELAY_MS",
]

PREVIEW_DELAY_MS = 250


def validate_export_target(directory: str | Path, source_root: str | Path) -> Path:
    """Return the folder to export into, refusing the live themes directory.

    Copying a theme on top of itself would rewrite its files while the editor
    still holds them open, so an export target inside ``source_root`` is an
    error, not a silent skip.
    """
    root = Path(directory).expanduser()
    source = Path(source_root).resolve()
    target = root.resolve()
    if target == source or source in target.parents:
        raise ValueError(f"export into a folder outside the themes directory: {source}")
    if root.exists() and not root.is_dir():
        raise NotADirectoryError(f"export target is not a folder: {root}")
    return root


def validate_qss(text: str) -> str | None:
    """Return a readable problem with ``text``, or ``None`` when it looks fine.

    QSS has no error reporting: Qt silently drops rules it cannot parse, so the
    editor does the cheap structural checks it can (balanced braces/parentheses).
    """
    depth = 0
    for number, line in enumerate(text.splitlines(), start=1):
        for char in line:
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth < 0:
                    return f"unexpected '}}' on line {number}"
    if depth:
        return f"{depth} unclosed '{{' block(s)"
    if text.count("(") != text.count(")"):
        return "unbalanced parentheses"
    return None


class MainWindow(QMainWindow):
    """Themes on the left, designer/source in the middle, live preview on the right."""

    preview_applied = Signal()

    def __init__(
        self,
        registry: ThemeRegistry | None = None,
        theme_name: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.registry = registry if registry is not None else ThemeRegistry()
        self.current_theme = None
        self._dirty = False
        self._loading = False
        self._ask_before_discard = True

        self.setWindowTitle("QSS Theme Editor")
        self.resize(1580, 960)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(PREVIEW_DELAY_MS)
        self._timer.timeout.connect(self.apply_preview)

        self._build_ui()
        self._build_actions()
        self._populate_themes()
        if self.theme_list.count():
            self.select_theme(theme_name or self.theme_list.item(0).text())

    # -- ui -------------------------------------------------------------------

    def _build_ui(self) -> None:
        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        # theme list
        left = QWidget()
        left.setMinimumWidth(170)
        left.setMaximumWidth(300)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.addWidget(QLabel("Themes"))
        self.theme_list = QListWidget()
        self.theme_list.setObjectName("themeList")
        self.theme_list.currentRowChanged.connect(self._on_theme_selected)
        left_layout.addWidget(self.theme_list, 1)
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        self.info_label.setObjectName("themeInfo")
        left_layout.addWidget(self.info_label)

        # designer + stylesheet source
        middle = QWidget()
        middle_layout = QVBoxLayout(middle)
        middle_layout.setContentsMargins(8, 8, 8, 8)

        self.designer = DesignerPanel()
        self.designer.commit_requested.connect(self._commit_designer)
        self.designer.pending_changed.connect(self._on_pending_changed)

        source_tab = QWidget()
        source_layout = QVBoxLayout(source_tab)
        source_layout.setContentsMargins(0, 0, 0, 0)
        self.editor = QPlainTextEdit()
        self.editor.setObjectName("qssEditor")
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        editor_font = QFont("Consolas")
        editor_font.setStyleHint(QFont.StyleHint.Monospace)
        editor_font.setPointSize(10)
        self.editor.setFont(editor_font)
        self.editor.setTabStopDistance(self.editor.fontMetrics().horizontalAdvance(" ") * 4)
        self.editor.textChanged.connect(self._on_text_changed)
        source_layout.addWidget(self.editor)
        self._source_tab = source_tab

        self.tabs = QTabWidget()
        self.tabs.setObjectName("editorTabs")
        self.tabs.addTab(self.designer, "Designer")
        self.tabs.addTab(source_tab, "Stylesheet")
        middle_layout.addWidget(self.tabs, 1)

        # live preview
        self.preview = PreviewPanel()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.preview)

        splitter.addWidget(left)
        splitter.addWidget(middle)
        splitter.addWidget(scroll)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 3)
        splitter.setSizes([220, 600, 760])

        self.setCentralWidget(splitter)
        self.statusBar().showMessage("Ready")

    def _build_actions(self) -> None:
        toolbar = self.addToolBar("Actions")
        toolbar.setObjectName("toolbar")
        toolbar.setMovable(False)

        self.library_menu = QMenu("Library", self)

        self.reload_action = QAction("Reload from disk", self)
        self.reload_action.setShortcut(QKeySequence.StandardKey.Refresh)
        self.reload_action.setToolTip("Re-read the open theme from disk, dropping edits")
        self.reload_action.triggered.connect(self.reload_theme)
        self.library_menu.addAction(self.reload_action)

        self.export_all_action = QAction("Export all themes…", self)
        self.export_all_action.setToolTip("Copy every theme into a folder of your choice")
        self.export_all_action.triggered.connect(self.export_all_themes_dialog)
        self.library_menu.addAction(self.export_all_action)

        self.export_previews_action = QAction("Export theme previews…", self)
        self.export_previews_action.setToolTip(
            "Write a square 300 x 300 PNG thumbnail for every theme"
        )
        self.export_previews_action.triggered.connect(self.export_theme_previews_dialog)
        self.library_menu.addAction(self.export_previews_action)

        self.theme_menu = QMenu("Theme", self)

        self.create_action = QAction("Create new…", self)
        self.create_action.setShortcut(QKeySequence.StandardKey.New)
        self.create_action.setToolTip(
            "Add a theme that already styles every supported component"
        )
        self.create_action.triggered.connect(self.create_theme_dialog)
        self.theme_menu.addAction(self.create_action)
        self.theme_menu.addSeparator()

        self.save_theme_action = QAction("Save", self)
        self.save_theme_action.setShortcut(QKeySequence.StandardKey.Save)
        self.save_theme_action.setToolTip("Write the stylesheet into the theme file on disk")
        self.save_theme_action.triggered.connect(self.save_theme)
        self.theme_menu.addAction(self.save_theme_action)

        self.rename_action = QAction("Rename…", self)
        self.rename_action.triggered.connect(self.rename_theme_dialog)
        self.theme_menu.addAction(self.rename_action)

        self.export_action = QAction("Export copy…", self)
        self.export_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self.export_action.setToolTip("Write a standalone .qss somewhere else")
        self.export_action.triggered.connect(self.save_copy)
        self.theme_menu.addAction(self.export_action)

        self.library_button = self._menu_button(toolbar, self.library_menu)
        self.theme_button = self._menu_button(toolbar, self.theme_menu)

    def _menu_button(self, toolbar, menu: QMenu) -> QToolButton:
        """Add ``menu`` to the toolbar as a drop-down button."""
        button = QToolButton(toolbar)
        button.setText(menu.title())
        button.setMenu(menu)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        toolbar.addWidget(button)
        return button

    # -- theme handling -------------------------------------------------------

    def _populate_themes(self) -> None:
        self.theme_list.blockSignals(True)
        self.theme_list.clear()
        for theme in self.registry:
            item = QListWidgetItem(theme.name)
            item.setData(Qt.ItemDataRole.UserRole, theme.name)
            note = f" (same rules as {theme.duplicate_of})" if theme.duplicate_of else ""
            item.setToolTip(f"{theme.name}{note}\n{theme.directory}")
            self.theme_list.addItem(item)
        self.theme_list.blockSignals(False)

    def _row_for(self, name: str) -> int:
        wanted = name.strip().lower()
        for row in range(self.theme_list.count()):
            item = self.theme_list.item(row)
            if item.text().strip().lower() == wanted:
                return row
        return -1

    def _on_theme_selected(self, row: int) -> None:
        if self._loading or row < 0:
            return
        name = self.theme_list.item(row).data(Qt.ItemDataRole.UserRole)
        if self.current_theme is not None and name == self.current_theme.name:
            return
        if self._dirty and self._ask_before_discard and not self._confirm_discard(name):
            self._restore_selection()
            return
        self.load_theme(name)

    def _restore_selection(self) -> None:
        if self.current_theme is None:
            return
        row = self._row_for(self.current_theme.name)
        self._loading = True
        self.theme_list.setCurrentRow(row)
        self._loading = False

    def _confirm_discard(self, name: str) -> bool:
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            f"Discard your edits to {self.current_theme} and open {name}?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return answer == QMessageBox.StandardButton.Discard

    def select_theme(self, name: str) -> None:
        """Select a theme in the list (loads it); raises ``ThemeNotFoundError``."""
        self.registry.require(name)  # fail early with the list of known themes
        row = self._row_for(name)
        if row < 0:
            raise ThemeNotFoundError(f"theme {name!r} is not listed")
        self.theme_list.setCurrentRow(row)

    def load_theme(self, name: str) -> None:
        theme = self.registry[name]
        self.current_theme = theme
        self._loading = True
        self.editor.setPlainText(theme.stylesheet)
        self._loading = False
        self._dirty = False

        icons = len(theme.icons)
        detail = f"{theme.name}\n{icons} icon(s) · {theme.license}"
        if theme.duplicate_of:
            detail += f"\nsame rules as {theme.duplicate_of}"
        detail += f"\n{theme.directory}"
        self.info_label.setText(detail)

        self._reload_designer()
        self.apply_preview()
        self._update_title()
        self.statusBar().showMessage(
            f"Loaded {theme.name} — {len(self.designer.component_names())} components"
        )

    def reload_theme(self) -> None:
        """Re-read the current theme from disk, dropping edits."""
        if self.current_theme is None:
            return
        if self._dirty and self._ask_before_discard and not self._confirm_discard(
            f"{self.current_theme.name} (from disk)"
        ):
            return
        name = self.current_theme.name
        self.load_theme(name)
        self.statusBar().showMessage(f"Reloaded {name} from disk")

    # -- renaming -------------------------------------------------------------

    def rename_theme_dialog(self) -> str | None:
        """Ask for a new name and rename the theme on disk."""
        if self.current_theme is None:
            return None
        new_name, accepted = QInputDialog.getText(
            self, "Rename theme", "New theme name:", text=self.current_theme.name
        )
        if not accepted:
            return None
        try:
            return self.rename_current_theme(new_name)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Rename failed", str(exc))
            return None

    def rename_current_theme(self, new_name: str) -> str:
        """Rename the open theme: directory, stylesheet, header, meta, references."""
        if self.current_theme is None:
            raise RuntimeError("no theme is open")
        old_name = self.current_theme.name
        self.registry.rename(old_name, new_name)
        renamed = self.registry[new_name.strip()]

        self._populate_themes()
        self.select_theme(renamed.name)
        self.statusBar().showMessage(f"Renamed {old_name} to {renamed.name}")
        return renamed.name

    # -- creating -------------------------------------------------------------

    def create_theme_dialog(self) -> str | None:
        """Ask for a name and add a theme built from the starter stylesheet."""
        name, accepted = QInputDialog.getText(self, "Create theme", "New theme name:")
        if not accepted:
            return None
        try:
            theme = self.registry.create(name, starter_stylesheet())
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Create failed", str(exc))
            return None

        self._populate_themes()
        self.select_theme(theme.name)
        self.statusBar().showMessage(
            f"Created {theme.name} with "
            f"{len(self.designer.component_names())} supported components"
        )
        return theme.name

    # -- exporting ------------------------------------------------------------

    def export_all_themes(self, directory: str | Path) -> list[Path]:
        """Copy every theme directory into ``directory``; return the copies.

        The open theme is written with the text in the editor, so exporting does
        not silently leave unsaved edits behind.
        """
        root = validate_export_target(directory, self.registry.root)
        root.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for theme in self.registry:
            destination = root / theme.name
            shutil.copytree(theme.directory, destination, dirs_exist_ok=True)
            written.append(destination)
        if self.current_theme is not None and self._dirty:
            target_qss = root / self.current_theme.name / self.current_theme.stylesheet_path.name
            write_text_atomic(target_qss, self.stylesheet_text)
        return written

    def export_all_themes_dialog(self) -> list[Path] | None:
        """Ask for a folder and export every theme into it."""
        directory = QFileDialog.getExistingDirectory(
            self, "Export all themes", str(self.registry.root)
        )
        if not directory:
            return None
        try:
            written = self.export_all_themes(directory)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
            return None

        self.statusBar().showMessage(f"Exported {len(written)} themes to {directory}")
        QMessageBox.information(
            self,
            "Export complete",
            f"Exported {len(written)} themes to\n{directory}",
        )
        return written

    def export_theme_previews(
        self,
        directory: str | Path,
        *,
        image_format: str = "PNG",
    ) -> list[Path]:
        """Write one square 300 x 300 thumbnail per theme into ``directory``.

        The open theme is rendered from the text in the editor, so its thumbnail
        includes edits that are not saved yet.
        """
        overrides = None
        if self.current_theme is not None and self._dirty:
            overrides = {
                self.current_theme.name: rewrite_urls(
                    self.stylesheet_text, self.current_theme.directory, strict=False
                )
            }
        return generate_theme_thumbnails(
            self.registry,
            directory,
            image_format=image_format,
            overrides=overrides,
        )

    def export_theme_previews_dialog(self) -> list[Path] | None:
        """Ask for a folder and write a thumbnail per theme into it."""
        directory = QFileDialog.getExistingDirectory(
            self, "Export theme previews", str(Path.cwd())
        )
        if not directory:
            return None
        try:
            written = self.export_theme_previews(directory)
        except (OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Preview export failed", str(exc))
            return None

        self.statusBar().showMessage(
            f"Exported {len(written)} theme previews to {directory}"
        )
        return written

    # -- editing --------------------------------------------------------------

    @property
    def stylesheet_text(self) -> str:
        """The stylesheet currently in the source editor."""
        return self.editor.toPlainText()

    def _on_text_changed(self) -> None:
        if self._loading:
            return
        self._dirty = True
        self._update_title()
        if self.tabs.currentWidget() is self._source_tab:
            self._reload_designer()
        self._timer.start()

    def _update_title(self) -> None:
        name = self.current_theme.name if self.current_theme else "no theme"
        marker = " *" if self._dirty else ""
        self.setWindowTitle(f"{name}{marker} — QSS Theme Editor")

    def _icon_refs(self) -> tuple[str, ...]:
        if self.current_theme is None:
            return ()
        return tuple(
            str(asset).replace("\\", "/")
            for asset in self.current_theme.meta.get("assets", ())
            if str(asset).lower().endswith(".svg")
        )

    def _reload_designer(self) -> None:
        """Re-parse the stylesheet into the designer, dropping pending values."""
        if self.current_theme is None:
            return
        document = QssDocument.parse(self.stylesheet_text)
        self.designer.load(document, self._icon_refs())

    def _on_pending_changed(self, count: int) -> None:
        """Mirror the pending values into both previews, before any commit."""
        if self.current_theme is None:
            return
        self.designer.set_stylesheet(
            rewrite_urls(
                self.designer.committed_text(),
                self.current_theme.directory,
                strict=False,
            )
        )
        self._timer.start()
        if count:
            self.statusBar().showMessage(
                f"{count} pending change{'s' if count != 1 else ''} — "
                "the previews show them, Commit writes them into the file"
            )

    def _commit_designer(self) -> None:
        """Patch the pending values into the stylesheet and save the theme."""
        if self.current_theme is None or not self.designer.pending_count:
            return
        count = self.designer.pending_count
        name = self.current_theme.name
        text = self.designer.committed_text()

        self._loading = True
        self.editor.setPlainText(text)
        self._loading = False
        self._dirty = True

        self._reload_designer()
        saved = self.save_theme()  # also refreshes the preview
        if saved is None:
            self._update_title()
            self.statusBar().showMessage(
                f"Committed {count} change{'s' if count != 1 else ''} in memory, "
                "but saving the theme file failed"
            )
            return
        self.statusBar().showMessage(
            f"Committed {count} change{'s' if count != 1 else ''} to {name} and saved {saved}"
        )

    # -- preview --------------------------------------------------------------

    def apply_preview(self) -> None:
        """Push the stylesheet to the preview gallery and the designer sample."""
        if self.current_theme is None:
            return
        pending = self.designer.pending_count
        # uncommitted edits win: the previews are how you judge them
        text = self.designer.committed_text() if pending else self.stylesheet_text
        problem = validate_qss(text)
        qss = rewrite_urls(text, self.current_theme.directory, strict=False)
        self.preview.set_stylesheet(qss)
        self.designer.set_stylesheet(qss)

        if problem:
            self.statusBar().showMessage(f"Warning: {problem}")
        else:
            lines = text.count("\n") + 1
            note = (
                f" with {pending} pending change{'s' if pending != 1 else ''}"
                if pending
                else ""
            )
            self.statusBar().showMessage(f"Preview updated{note} — {lines} lines")
        self.preview_applied.emit()

    # -- saving ---------------------------------------------------------------

    def save_theme(self) -> Path | None:
        """Write the editor's stylesheet into the theme file on disk.

        Committing only patches the in-memory text; without this the theme file is
        untouched and the changes are gone the next time the theme is opened.
        """
        if self.current_theme is None:
            return None
        name = self.current_theme.name
        try:
            theme = self.registry.save(name, self.stylesheet_text)
        except (OSError, ValueError) as exc:
            if self._ask_before_discard:
                QMessageBox.warning(self, "Save failed", str(exc))
            self.statusBar().showMessage(f"Save failed: {exc}")
            return None

        self.current_theme = theme
        self._dirty = False
        self._update_title()
        self.apply_preview()
        self.statusBar().showMessage(f"Saved {theme.stylesheet_path}")
        return theme.stylesheet_path

    def save_to(self, path: str | Path) -> Path:
        """Write the editor contents to ``path`` (relative urls, LF, UTF-8)."""
        target = Path(path)
        write_text_atomic(target, self.stylesheet_text)
        self._dirty = False
        self._update_title()
        self.statusBar().showMessage(f"Saved {target}")
        return target

    def save_copy(self) -> Path | None:
        """Ask for a destination and export the stylesheet there."""
        if self.current_theme is None:
            return None
        suggested = str(Path.cwd() / f"{self.current_theme.name}.qss")
        path, _ = QFileDialog.getSaveFileName(
            self, "Export stylesheet", suggested, "Qt Style Sheet (*.qss);;All files (*)"
        )
        if not path:
            return None
        return self.save_to(path)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        """Offer to save unsaved edits before the window closes."""
        if not self._dirty or not self._ask_before_discard:
            event.accept()
            return
        name = self.current_theme.name if self.current_theme else "this theme"
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            f"Save your changes to {name} before closing?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if answer == QMessageBox.StandardButton.Save:
            if self.save_theme() is None:
                event.ignore()
                return
            event.accept()
        elif answer == QMessageBox.StandardButton.Discard:
            event.accept()
        else:
            event.ignore()


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="qss-theme-editor",
        description="Edit a bundled Qt stylesheet and preview it live.",
    )
    parser.add_argument(
        "--themes-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help="directory of theme folders (default: the bundled themes)",
    )
    parser.add_argument(
        "--theme",
        default=None,
        metavar="NAME",
        help="theme name or slug to open first",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point used by the ``qss-theme-editor`` console script."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    args = _parse_args(arguments)

    try:
        registry = ThemeRegistry(args.themes_dir)
    except (FileNotFoundError, NotADirectoryError, PermissionError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("QSS Theme Editor")

    try:
        window = MainWindow(registry, theme_name=args.theme)
    except ThemeNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    window.show()
    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
