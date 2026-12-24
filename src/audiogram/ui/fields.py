"""Editors for single config fields, chosen by the field type and metadata."""

from pathlib import Path
from typing import Any

from PySide6.QtCore import QEvent, QObject, QSignalBlocker, Qt, QTime, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QTimeEdit,
    QToolButton,
    QWidget,
)

from audiogram.config import field_info
from audiogram.i18n import STRINGS, tr
from audiogram.ui import dialogs

MIDNIGHT = QTime(0, 0)
SLIDER_FIELDS = ("opacity", "darken", "blur_radius", "gain")
PATH_FILTERS = {
    "files.audio": "filter.audio",
    "files.cover": "filter.image",
    "background.image": "filter.image",
}


class Editor(QWidget):
    """Base class: `changed` is emitted with the new value, but not by `set_value`."""

    changed = Signal(object)

    def _add(self, *widgets: QWidget) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for widget in widgets:
            layout.addWidget(widget)
        self.setFocusProxy(widgets[0])

    def _emit(self, *_: object) -> None:
        self.changed.emit(self.value())

    def _ignore_wheel(self, widget: QWidget) -> None:
        """Scrolling the tab must not change the value under the mouse pointer."""
        # By default the wheel also gives the focus, before the filter can check it.
        widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        widget.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Wheel and not watched.hasFocus():
            event.ignore()
            return True
        return super().eventFilter(watched, event)

    def value(self) -> Any:
        raise NotImplementedError

    def set_value(self, value: Any) -> None:
        raise NotImplementedError


class NumberEditor(Editor):
    def __init__(self, kind: type, low: float, high: float, *, with_slider: bool = False) -> None:
        super().__init__()
        self._spin = QSpinBox() if kind is int else QDoubleSpinBox(singleStep=0.05)
        self._spin.setRange(low, high)
        self._ignore_wheel(self._spin)
        self._spin.valueChanged.connect(self._emit)
        self._slider: QSlider | None = None
        if not with_slider:
            self._add(self._spin)
            return
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(low, high)
        self._ignore_wheel(self._slider)
        self._slider.valueChanged.connect(self._spin.setValue)
        self._spin.valueChanged.connect(self._slider.setValue)
        self._add(self._slider, self._spin)

    def value(self) -> float:
        return self._spin.value()

    def set_value(self, value: float) -> None:
        with QSignalBlocker(self._spin):
            # Qt fails on numbers that do not fit into 32 bits.
            self._spin.setValue(min(max(value, self._spin.minimum()), self._spin.maximum()))
        if self._slider is not None:
            with QSignalBlocker(self._slider):
                self._slider.setValue(self._spin.value())


class TimeEditor(Editor):
    """Seconds shown as hours, minutes and seconds."""

    def __init__(self) -> None:
        super().__init__()
        self._edit = QTimeEdit(displayFormat="HH:mm:ss")
        self._ignore_wheel(self._edit)
        self._edit.timeChanged.connect(self._emit)
        self._add(self._edit)

    def value(self) -> int:
        return MIDNIGHT.secsTo(self._edit.time())

    def set_value(self, value: int) -> None:
        with QSignalBlocker(self._edit):
            self._edit.setTime(MIDNIGHT.addSecs(min(max(value, 0), 24 * 3600 - 1)))


class BoolEditor(Editor):
    def __init__(self) -> None:
        super().__init__()
        self._box = QCheckBox()
        self._box.toggled.connect(self._emit)
        self._add(self._box)

    def value(self) -> bool:
        return self._box.isChecked()

    def set_value(self, value: bool) -> None:
        with QSignalBlocker(self._box):
            self._box.setChecked(value)


class ChoiceEditor(Editor):
    def __init__(self, choices: tuple[Any, ...]) -> None:
        super().__init__()
        self._choices = choices
        self._box = QComboBox()
        for choice in choices:
            key = f"choice.{choice}"
            self._box.addItem(tr(key) if key in STRINGS["uk"] else str(choice))
        self._ignore_wheel(self._box)
        self._box.currentIndexChanged.connect(self._emit)
        self._add(self._box)

    def value(self) -> Any:
        return self._choices[self._box.currentIndex()]

    def set_value(self, value: Any) -> None:
        with QSignalBlocker(self._box):
            self._box.setCurrentIndex(self._choices.index(value) if value in self._choices else 0)


class ColorEditor(Editor):
    def __init__(self) -> None:
        super().__init__()
        self._button = QPushButton()
        self._button.clicked.connect(self._choose)
        self._add(self._button)
        self.set_value("#FFFFFF")

    def value(self) -> str:
        return self._button.text()

    def set_value(self, value: str) -> None:
        color = QColor(value)
        if not color.isValid():
            color = QColor("white")
        self._button.setText(color.name().upper())
        swatch = QPixmap(16, 16)
        swatch.fill(QColor("gray"))  # a border, so that white is visible on a white button
        with QPainter(swatch) as painter:
            painter.fillRect(1, 1, 14, 14, color)
        self._button.setIcon(QIcon(swatch))

    def _choose(self) -> None:
        color = QColorDialog.getColor(QColor(self.value()), self)
        if color.isValid():
            self.set_value(color.name())
            self.changed.emit(self.value())


class LineEditor(Editor):
    def __init__(self) -> None:
        super().__init__()
        self._edit = QLineEdit()
        self._edit.textChanged.connect(self._emit)
        self._add(self._edit)

    def value(self) -> str:
        return self._edit.text()

    def set_value(self, value: str) -> None:
        with QSignalBlocker(self._edit):
            self._edit.setText(value)


class MultilineEditor(Editor):
    def __init__(self) -> None:
        super().__init__()
        self._edit = QPlainTextEdit()
        self._edit.setFixedHeight(90)
        self._edit.setTabChangesFocus(True)
        self._edit.textChanged.connect(self._emit)
        self._add(self._edit)

    def value(self) -> str:
        # toPlainText() would turn non-breaking spaces into ordinary ones.
        text = self._edit.document().toRawText()
        return text.replace("\u2029", "\n").replace("\u2028", "\n")

    def set_value(self, value: str) -> None:
        with QSignalBlocker(self._edit):
            self._edit.setPlainText(value)


class PathEditor(Editor):
    def __init__(self, path: str) -> None:
        super().__init__()
        self._is_output = path == "files.output"
        self._filter = tr(PATH_FILTERS.get(path, "filter.font"))
        self._path: Path | None = None
        self._line = QLineEdit(readOnly=True)
        self.set_placeholder(tr("editor.not_set"))
        if path.endswith(".font"):
            self.set_placeholder(tr("editor.bundled_font"))
        browse = QPushButton(tr("editor.browse"))
        browse.clicked.connect(self._browse)
        clear = QToolButton(text="✕", toolTip=tr("editor.clear"))
        clear.setAccessibleName(tr("editor.clear"))
        clear.clicked.connect(lambda: self._change(None))
        self._add(self._line, browse, clear)

    def value(self) -> Path | None:
        return self._path

    def set_value(self, value: Path | None) -> None:
        self._path = value
        self._line.setText(value.name if value else "")
        self._line.setToolTip(str(value or ""))

    def set_placeholder(self, text: str) -> None:
        self._line.setPlaceholderText(text)

    def _browse(self) -> None:
        if self._is_output:
            suggested = str(self._path or "")
            chosen = dialogs.ask_save(self, tr("filter.video"), ".mp4", suggested)
        else:
            chosen = dialogs.ask_open(self, self._filter)
        if chosen is not None:
            self._change(chosen)

    def _change(self, value: Path | None) -> None:
        self.set_value(value)
        self.changed.emit(value)


def make_editor(path: str) -> Editor:
    kind, metadata = field_info(path)
    if path == "video.test_start":
        return TimeEditor()
    if path == "text.episode.text":
        return MultilineEditor()
    if "choices" in metadata:
        return ChoiceEditor(metadata["choices"])
    if "color" in metadata:
        return ColorEditor()
    if "range" in metadata:
        with_slider = path.rpartition(".")[2] in SLIDER_FIELDS
        return NumberEditor(kind, *metadata["range"], with_slider=with_slider)
    if kind is bool:
        return BoolEditor()
    return LineEditor() if kind is str else PathEditor(path)
