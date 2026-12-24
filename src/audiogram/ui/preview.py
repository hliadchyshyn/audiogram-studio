"""Live preview of the frame with a sample wave on top."""

import math
import random
from dataclasses import replace

from PIL import Image
from PySide6.QtCore import QLineF, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from audiogram.config import BASE_HEIGHT, BASE_WIDTH, Config, WaveConfig
from audiogram.frame import render_frame
from audiogram.i18n import tr
from audiogram.ui.tasks import Task

DEBOUNCE_MS = 150
SAMPLE_PEAK = 0.3  # of the full volume, like an ordinary voice recording


class Preview(QWidget):
    rendered = Signal(list)  # layout and picture warnings
    failed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.image: QImage | None = None
        self._wave = WaveConfig()
        self._next: Config | None = None
        self._busy = False
        self._timer = QTimer(self, singleShot=True, interval=DEBOUNCE_MS)
        self._timer.timeout.connect(self._start)
        self._task = Task(self)
        self._task.done.connect(self._show)
        self._task.failed.connect(self._fail)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(480, 270)

    def sizeHint(self) -> QSize:
        return QSize(960, 540)

    def request(self, cfg: Config) -> None:
        """Show the config soon. Requests made in the meantime replace each other."""
        self._wave = cfg.wave
        self._next = cfg
        self._timer.start()
        self.update()

    def adopt(self, old: "Preview") -> None:
        """Show the same picture until the next one is ready."""
        self.image, self._wave = old.image, old._wave

    def stop(self) -> None:
        self._timer.stop()
        self._next = None
        self._task.wait()

    def _start(self) -> None:
        if self._busy or self._next is None:
            return
        # Always the base size: the widget scales it anyway.
        cfg = replace(self._next, video=Config().video)
        self._next = None
        self._busy = True
        self._task.start(lambda: render_frame(cfg))

    def _show(self, result: tuple[Image.Image, list]) -> None:
        frame, warnings = result
        size = (frame.width, frame.height, frame.width * 3)
        # copy() because QImage does not own the bytes.
        self.image = QImage(frame.tobytes(), *size, QImage.Format.Format_RGB888).copy()
        self.update()
        self.rendered.emit(warnings)
        self._finish()

    def _fail(self, error: Exception) -> None:
        self.failed.emit(error)
        self._finish()

    def _finish(self) -> None:
        self._busy = False
        if self._next is not None and not self._timer.isActive():
            self._start()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing
        )
        scale = min(self.width() / BASE_WIDTH, self.height() / BASE_HEIGHT)
        painter.translate(
            (self.width() - BASE_WIDTH * scale) / 2, (self.height() - BASE_HEIGHT * scale) / 2
        )
        painter.scale(scale, scale)
        frame = QRectF(0, 0, BASE_WIDTH, BASE_HEIGHT)
        painter.setClipRect(frame)
        painter.fillRect(frame, QColor("#202020"))
        if self.image is not None:
            painter.drawImage(frame, self.image)
        draw_sample_wave(painter, self._wave)


def draw_sample_wave(painter: QPainter, wave: WaveConfig) -> None:
    painter.setOpacity(wave.opacity / 100)
    painter.setPen(QPen(QColor(wave.color), 1))
    middle = wave.y + wave.height / 2
    tips = [QPointF(wave.x + x, middle + y) for x, y in enumerate(_sample(wave))]
    if wave.mode == "point":
        painter.drawPoints(tips)
    elif wave.mode == "p2p":
        painter.drawPolyline(tips)
    else:
        mirrored = wave.mode == "cline"
        starts = [QPointF(p.x(), 2 * middle - p.y() if mirrored else middle) for p in tips]
        painter.drawLines([QLineF(a, b) for a, b in zip(starts, tips, strict=True)])
    painter.setOpacity(0.8)
    font = painter.font()
    font.setPixelSize(26)
    painter.setFont(font)
    painter.setPen(QColor("white"))
    label = QRectF(wave.x, wave.y - 34, max(wave.width, 200), 32)
    painter.drawText(label, Qt.AlignmentFlag.AlignRight, tr("preview.sample"))


def _sample(wave: WaveConfig) -> list[float]:
    """Return offsets from the middle line that look like speech, the same on every call."""
    noise = random.Random(4)
    limit = wave.height / 2
    peak = limit * SAMPLE_PEAK * wave.gain / 100
    offsets = (
        abs(math.sin(x / 75) * math.sin(x / 270 + 1)) * noise.uniform(-peak, peak)
        for x in range(wave.width)
    )
    return [max(-limit, min(limit, offset)) for offset in offsets]
