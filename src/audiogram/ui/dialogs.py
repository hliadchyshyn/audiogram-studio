"""Modal dialogs, in one place so that tests can replace them."""

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from audiogram.i18n import error_text, tr


def show_error(parent: QWidget, error: Exception) -> None:
    box = QMessageBox(QMessageBox.Icon.Warning, tr("app.title"), error_text(error), parent=parent)
    box.setDetailedText(str(error))
    box.exec()


def show_message(parent: QWidget, text: str) -> None:
    QMessageBox.information(parent, tr("app.title"), text)


def confirm(parent: QWidget, text: str) -> bool:
    answer = QMessageBox.question(parent, tr("app.title"), text)
    return answer == QMessageBox.StandardButton.Yes


def ask_open(parent: QWidget, file_filter: str) -> Path | None:
    name, _ = QFileDialog.getOpenFileName(parent, tr("app.title"), "", file_filter)
    return Path(name) if name else None


def ask_save(parent: QWidget, file_filter: str, suffix: str, suggested: str = "") -> Path | None:
    name, _ = QFileDialog.getSaveFileName(parent, tr("app.title"), suggested, file_filter)
    if not name:
        return None
    if name.lower().endswith(suffix):
        return Path(name)
    # The system dialog has not asked about the name with the added suffix.
    path = Path(name + suffix)
    if path.exists() and not confirm(parent, tr("ask.overwrite", path=path)):
        return None
    return path
