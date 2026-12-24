"""Render buttons, progress and the log."""

import subprocess
import sys
import tempfile
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFontDatabase, QGuiApplication
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from audiogram.config import Config
from audiogram.errors import RenderError
from audiogram.ffmpeg_cmd import format_command
from audiogram.i18n import error_text, tr
from audiogram.runner import RenderPlan
from audiogram.ui import dialogs
from audiogram.ui.tasks import RenderTask

TEST_SECONDS = 15
LOG_REFRESH_MS = 500
PROGRESS_STEPS = 1000


class RenderPanel(QWidget):
    test_requested = Signal()
    create_requested = Signal()
    save_frame_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._task: RenderTask | None = None
        self._plan: RenderPlan | None = None
        self._result: Path | None = None
        self._open_result = False
        self._elapsed = QElapsedTimer()
        self._log_timer = QTimer(self, interval=LOG_REFRESH_MS)
        self._log_timer.timeout.connect(self._refresh_log)
        self._build()

    @property
    def running(self) -> bool:
        return self._task is not None

    def start(self, cfg: Config, ffmpeg: Path | None) -> None:
        self._start(cfg, ffmpeg, None, None, open_result=False)

    def start_test(self, cfg: Config, ffmpeg: Path | None) -> None:
        """Render a short fragment into the temporary folder and open it."""
        folder = Path(tempfile.gettempdir()) / "AudiogramStudio"
        folder.mkdir(exist_ok=True)
        # A new name every time, because the previous test may still be open in a player.
        output = folder / f"test-{datetime.now():%Y-%m-%d_%H-%M-%S}.mp4"
        cfg = replace(cfg, files=replace(cfg.files, output=output))
        self._start(cfg, ffmpeg, cfg.video.test_start, TEST_SECONDS, open_result=True)

    def cancel(self) -> None:
        if self._task is not None:
            self.status.setText(tr("render.cancelling"))
            self.cancel_button.setEnabled(False)
            self._task.cancel()

    def stop(self) -> None:
        """Cancel and wait until ffmpeg has stopped and its file is removed."""
        if self._task is not None:
            self._task.cancel()
            self._task.wait()

    def adopt(self, old: "RenderPanel") -> None:
        """Take over the last result and the log. The status is dropped with its language."""
        self._plan, self._result = old._plan, old._result
        self.log.setPlainText(old.log.toPlainText())
        self.log_toggle.setChecked(old.log_toggle.isChecked())
        self.copy_button.setEnabled(self._plan is not None)
        self.progress.setValue(old.progress.value())
        self._update_buttons()

    def show_status(self, text: str) -> None:
        self.status.setText(text)

    def _build(self) -> None:
        self.test_button = QPushButton(tr("render.test"))
        self.test_button.clicked.connect(self.test_requested)
        self.frame_button = QPushButton(tr("render.save_frame"))
        self.frame_button.clicked.connect(self.save_frame_requested)
        self.create_button = QPushButton(tr("render.create"))
        self.create_button.clicked.connect(self.create_requested)
        self.cancel_button = QPushButton(tr("render.cancel"), enabled=False)
        self.cancel_button.clicked.connect(self.cancel)
        self.progress = QProgressBar(maximum=PROGRESS_STEPS, textVisible=False)
        self.status = QLabel(wordWrap=True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.open_button = QPushButton(tr("render.open"), visible=False)
        self.open_button.clicked.connect(self._open)
        self.show_button = QPushButton(tr("render.show"), visible=False)
        self.show_button.clicked.connect(self._show_in_folder)
        self.log_toggle = QToolButton(text=tr("log.title"), checkable=True, autoRaise=True)
        self.log_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.log_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.log_toggle.toggled.connect(self._toggle_log)
        self.copy_button = QPushButton(tr("log.copy"), enabled=False)
        self.copy_button.clicked.connect(self._copy_command)
        self.log = QPlainTextEdit(readOnly=True, visible=False)
        self.log.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.log.setFixedHeight(180)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        actions = (self.test_button, self.frame_button, None, self.cancel_button)
        layout.addLayout(_row(*actions, self.create_button))
        layout.addWidget(self.progress)
        status_row = _row(self.status, self.open_button, self.show_button)
        status_row.setStretch(0, 1)
        layout.addLayout(status_row)
        layout.addLayout(_row(self.log_toggle, None, self.copy_button))
        layout.addWidget(self.log)

    def _start(
        self,
        cfg: Config,
        ffmpeg: Path | None,
        start: float | None,
        duration: float | None,
        *,
        open_result: bool,
    ) -> None:
        self._plan = None
        self._result = None
        self._open_result = open_result
        self.log.clear()
        self.progress.setValue(0)
        self.status.setText(tr("render.preparing"))
        self._task = RenderTask(self)
        self._task.prepared.connect(self._on_prepared)
        self._task.progress.connect(self._on_progress)
        self._task.done.connect(self._on_done)
        self._task.failed.connect(self._on_failed)
        self._update_buttons()
        self._elapsed.start()
        self._task.render(cfg, ffmpeg, start, duration)

    def _on_prepared(self, plan: RenderPlan) -> None:
        self._plan = plan
        self.copy_button.setEnabled(True)
        self._log_timer.start()

    def _on_progress(self, fraction: float) -> None:
        if not self.cancel_button.isEnabled():  # a late signal after cancelling
            return
        self.progress.setValue(int(fraction * PROGRESS_STEPS))
        elapsed = self._elapsed.elapsed() / 1000
        left = format_time(elapsed / fraction - elapsed) if fraction > 0 else "…"
        self.status.setText(
            tr(
                "render.progress",
                percent=int(fraction * 100),
                elapsed=format_time(elapsed),
                left=left,
            )
        )

    def _on_done(self, path: Path) -> None:
        self._finish()
        self._result = path
        self.progress.setValue(PROGRESS_STEPS)
        elapsed = format_time(self._elapsed.elapsed() / 1000)
        self.status.setText(tr("render.done", elapsed=elapsed, path=path))
        self._update_buttons()
        if self._open_result:
            self._open()

    def _on_failed(self, error: Exception) -> None:
        self._finish()
        self.progress.setValue(0)
        if isinstance(error, RenderError) and error.code == "cancelled":
            self.status.setText(error_text(error))
            return
        self.status.setText(tr("render.failed"))
        dialogs.show_error(self, error)

    def _finish(self) -> None:
        self._log_timer.stop()
        self._refresh_log()
        self._task.deleteLater()
        self._task = None
        self._update_buttons()

    def _update_buttons(self) -> None:
        self.test_button.setEnabled(not self.running)
        self.create_button.setEnabled(not self.running)
        self.cancel_button.setEnabled(self.running)
        self.open_button.setVisible(self._result is not None)
        self.show_button.setVisible(self._result is not None)

    def _refresh_log(self) -> None:
        if self._plan is None or not self._plan.log.exists():
            return
        text = self._plan.log.read_text(encoding="utf-8", errors="replace")
        if text != self.log.toPlainText():
            self.log.setPlainText(text)
            self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def _toggle_log(self, shown: bool) -> None:
        self.log.setVisible(shown)
        self.log_toggle.setArrowType(Qt.ArrowType.DownArrow if shown else Qt.ArrowType.RightArrow)

    def _copy_command(self) -> None:
        if self._plan is not None:
            QGuiApplication.clipboard().setText(format_command(self._plan.cmd))

    def _open(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._result)))

    def _show_in_folder(self) -> None:
        path = str(self._result)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", path])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._result.parent)))


def format_time(seconds: float) -> str:
    minutes, rest = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes}:{rest:02}"


def _row(*widgets: QWidget | None) -> QHBoxLayout:
    """Return a horizontal layout; None stands for a stretch."""
    layout = QHBoxLayout()
    for widget in widgets:
        if widget is None:
            layout.addStretch()
        else:
            layout.addWidget(widget)
    return layout
