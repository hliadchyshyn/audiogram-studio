"""Settings tabs, built from the config model."""

from dataclasses import fields

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QLabel,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from audiogram.config import Config, get_value, with_value
from audiogram.i18n import tr
from audiogram.ui.fields import Editor, PathEditor, make_editor

TEXT_BLOCKS = ("podcast", "episode", "hosts")


class SettingsTabs(QTabWidget):
    changed = Signal(str, object)  # config path and new value

    def __init__(self) -> None:
        super().__init__()
        self.editors: dict[str, Editor] = {}
        self.audio_info = QLabel()
        for section in ("files", "text", "background", "cover", "wave", "video"):
            page = QWidget()
            layout = QVBoxLayout(page)
            if section == "text":
                self._add_text_groups(layout)
            else:
                names = [item.name for item in fields(getattr(Config(), section))]
                layout.addLayout(self._form([f"{section}.{name}" for name in names]))
            if section == "files":
                layout.addWidget(self.audio_info)
            layout.addStretch()
            area = QScrollArea(widgetResizable=True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            area.setWidget(page)
            self.addTab(area, tr(f"tab.{section}"))

    def set_config(self, cfg: Config) -> Config:
        """Show the config. Returns it with the values that the editors had to correct."""
        for path, editor in self.editors.items():
            editor.set_value(get_value(cfg, path))
            if editor.value() != get_value(cfg, path):
                cfg = with_value(cfg, path, editor.value())
        return cfg

    def set_default_output(self, name: str) -> None:
        editor = self.editors["files.output"]
        assert isinstance(editor, PathEditor)
        editor.set_placeholder(name)

    def _add_text_groups(self, layout: QVBoxLayout) -> None:
        text = Config().text
        for block in TEXT_BLOCKS:
            names = [item.name for item in fields(getattr(text, block))]
            group = QGroupBox(tr(f"group.{block}"))
            group.setLayout(self._form([f"text.{block}.{name}" for name in names]))
            layout.addWidget(group)
        names = [item.name for item in fields(text) if item.name not in TEXT_BLOCKS]
        group = QGroupBox(tr("group.column"))
        group.setLayout(self._form([f"text.{name}" for name in names]))
        layout.addWidget(group)

    def _form(self, paths: list[str]) -> QFormLayout:
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for path in paths:
            editor = make_editor(path)
            editor.changed.connect(lambda value, path=path: self.changed.emit(path, value))
            self.editors[path] = editor
            is_block = path.count(".") == 2
            key = f"field.block.{path.rpartition('.')[2]}" if is_block else f"field.{path}"
            form.addRow(tr(key), editor)
        return form
