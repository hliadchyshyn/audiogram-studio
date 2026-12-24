"""Background work. Results arrive as signals in the thread of the task object."""

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from audiogram.config import Config
from audiogram.ffmpeg_locate import locate_ffmpeg
from audiogram.runner import RenderJob, prepare


class Task(QObject):
    """Runs one function at a time in a thread."""

    done = Signal(object)
    failed = Signal(object)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._thread: threading.Thread | None = None

    def start(self, function: Callable[[], Any]) -> None:
        self._thread = threading.Thread(target=self._run, args=(function,), daemon=True)
        self._thread.start()

    def wait(self) -> None:
        if self._thread is not None:
            self._thread.join()

    def _run(self, function: Callable[[], Any]) -> None:
        try:
            result = function()
        except Exception as error:  # shown to the user, otherwise the window would wait forever
            self.failed.emit(error)
        else:
            self.done.emit(result)


class RenderTask(Task):
    prepared = Signal(object)  # RenderPlan
    progress = Signal(float)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._cancelled = threading.Event()
        self._job: RenderJob | None = None

    def render(
        self, cfg: Config, ffmpeg: Path | None, start: float | None, duration: float | None
    ) -> None:
        def work() -> Path:
            plan = prepare(cfg, locate_ffmpeg(ffmpeg), start, duration)
            self.prepared.emit(plan)
            self._job = RenderJob(plan)
            if self._cancelled.is_set():  # cancelled before the job was stored
                self._job.cancel()
            return self._job.run(self.progress.emit)

        self.start(work)

    def cancel(self) -> None:
        self._cancelled.set()
        if self._job is not None:
            self._job.cancel()
