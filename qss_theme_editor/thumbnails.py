"""Square theme thumbnails rendered from one small, shared interface.

Every preview uses the same miniature widget set, so a grid of thumbnails is
comparable at a glance instead of showing a different composition per theme.
The stylesheet is applied to the whole sample before it is grabbed; the result is
a 300x300 image suitable for the README and the ``docs/previews`` gallery.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Mapping, Protocol

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QTabBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

__all__ = [
    "THUMBNAIL_SIZE",
    "IMAGE_FORMATS",
    "ThumbnailPreview",
    "render_thumbnail",
    "save_thumbnail",
    "generate_theme_thumbnails",
]

#: Side of the square preview, in pixels.
THUMBNAIL_SIZE = 300

#: Image formats the generator can write, mapped to the Qt writer name.
IMAGE_FORMATS = {"png": "PNG", "webp": "WEBP"}


class _Theme(Protocol):
    """The part of :class:`qss_themes.Theme` the thumbnail generator needs."""

    name: str
    slug: str
    qss: str


def _bold(widget: QWidget) -> None:
    font = widget.font()
    font.setBold(True)
    widget.setFont(font)


class ThumbnailPreview(QWidget):
    """A compact interface used as the common subject of every thumbnail.

    The widget is exactly ``size`` square. It intentionally uses only standard
    Qt widgets, so the theme under test styles the whole sample through the same
    selectors it uses in a real application.
    """

    def __init__(
        self,
        title: str = "Theme preview",
        *,
        size: int = THUMBNAIL_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("thumbnailPreview")
        self.setFixedSize(size, size)
        self._title = title
        self._build()

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(4)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)
        title = QLabel(self._title)
        title.setObjectName("thumbnailTitle")
        _bold(title)
        header.addWidget(title, 1)
        menu = QToolButton()
        menu.setObjectName("thumbnailMenu")
        menu.setText("...")
        menu.setAutoRaise(True)
        header.addWidget(menu, 0)
        outer.addLayout(header)

        tabs = QTabBar()
        tabs.setObjectName("thumbnailTabs")
        tabs.addTab("UI")
        tabs.addTab("Code")
        tabs.addTab("Docs")
        tabs.setCurrentIndex(0)
        tabs.setExpanding(False)
        tabs.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        outer.addWidget(tabs)

        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        search = QLineEdit()
        search.setPlaceholderText("Search…")
        search.setClearButtonEnabled(True)
        search_row.addWidget(search, 1)
        density = QComboBox()
        density.addItems(["Compact", "Comfortable"])
        density.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        search_row.addWidget(density, 0)
        outer.addLayout(search_row)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        apply = QPushButton("Apply")
        apply.setDefault(True)
        reset = QPushButton("Reset")
        pin = QToolButton()
        pin.setText("Pin")
        pin.setCheckable(True)
        pin.setChecked(True)
        buttons.addWidget(apply, 1)
        buttons.addWidget(reset, 1)
        buttons.addWidget(pin, 0)
        outer.addLayout(buttons)

        toggles = QHBoxLayout()
        toggles.setSpacing(10)
        enabled = QCheckBox("Enabled")
        enabled.setChecked(True)
        automatic = QRadioButton("Auto")
        automatic.setChecked(True)
        toggles.addWidget(enabled)
        toggles.addWidget(automatic)
        toggles.addStretch(1)
        outer.addLayout(toggles)

        values = QHBoxLayout()
        values.setSpacing(8)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(62)
        values.addWidget(slider, 1)
        spin = QSpinBox()
        spin.setRange(0, 100)
        spin.setValue(62)
        spin.setFixedWidth(62)
        values.addWidget(spin, 0)
        outer.addLayout(values)

        progress = QProgressBar()
        progress.setRange(0, 100)
        progress.setValue(68)
        progress.setTextVisible(True)
        outer.addWidget(progress)

        listing = QListWidget()
        listing.setObjectName("thumbnailList")
        # One row: themes with larger paddings cannot fit two in the canvas, and
        # a cut row would hide the theme's selection colour.
        listing.addItem("Component gallery")
        listing.setCurrentRow(0)
        listing.setAlternatingRowColors(True)
        listing.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        listing.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        listing.setMinimumHeight(34)
        outer.addWidget(listing, 1)

    def set_stylesheet(self, qss: str) -> None:
        """Apply ``qss`` to the sample and all of its children."""
        self.setStyleSheet(qss)


def render_thumbnail(
    qss: str,
    *,
    title: str = "Theme preview",
    size: int = THUMBNAIL_SIZE,
) -> QPixmap:
    """Render ``qss`` into a square pixmap of exactly ``size`` pixels.

    A :class:`QApplication` must already exist. The sample is shown with
    ``WA_DontShowOnScreen`` while it is grabbed, so Qt lays it out and polishes
    it without opening a window; the platform font database stays available,
    which the headless ``offscreen`` platform cannot guarantee.
    """
    app = QApplication.instance()
    if app is None:
        raise RuntimeError("render_thumbnail() needs a QApplication instance")

    preview = ThumbnailPreview(title, size=size)
    preview.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    preview.set_stylesheet(qss)
    preview.show()
    app.processEvents()
    pixmap = preview.grab()
    preview.close()
    preview.deleteLater()
    app.processEvents()

    if (pixmap.width(), pixmap.height()) != (size, size):
        pixmap = pixmap.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return pixmap


def save_thumbnail(
    pixmap: QPixmap,
    path: str | Path,
    *,
    image_format: str = "PNG",
) -> Path:
    """Write ``pixmap`` to ``path``; return the path written."""
    fmt = image_format.upper()
    if fmt not in IMAGE_FORMATS.values():
        allowed = ", ".join(sorted(IMAGE_FORMATS.values()))
        raise ValueError(f"unsupported preview format {image_format!r}; use {allowed}")

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not pixmap.save(str(target), fmt):
        raise OSError(f"could not write thumbnail: {target}")
    return target


def generate_theme_thumbnails(
    themes: Iterable[_Theme],
    directory: str | Path,
    *,
    size: int = THUMBNAIL_SIZE,
    image_format: str = "PNG",
    overrides: Mapping[str, str] | None = None,
) -> list[Path]:
    """Render one square preview per theme into ``directory``.

    Files are named after the theme slug (``critical.png``), so they are stable
    when the display name contains underscores or capitals. ``overrides`` maps a
    theme name to an absolute-``url()`` stylesheet, which lets the editor include
    its unsaved text for the open theme.
    """
    fmt = image_format.upper()
    if fmt not in IMAGE_FORMATS.values():
        allowed = ", ".join(sorted(IMAGE_FORMATS.values()))
        raise ValueError(f"unsupported preview format {image_format!r}; use {allowed}")
    extension = "webp" if fmt == "WEBP" else "png"

    written: list[Path] = []
    for theme in themes:
        qss = overrides.get(theme.name) if overrides else None
        pixmap = render_thumbnail(
            qss if qss is not None else theme.qss,
            title=theme.name,
            size=size,
        )
        target = Path(directory) / f"{theme.slug}.{extension}"
        written.append(save_thumbnail(pixmap, target, image_format=fmt))
    return written
