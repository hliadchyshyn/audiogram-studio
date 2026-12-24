"""Prepare and run a render: progress, cancelling and the log. Must not import Qt."""

import itertools
import os
import subprocess
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from audiogram.config import Config, ConfigWarning
from audiogram.errors import RenderError
from audiogram.ffmpeg_cmd import build_render_cmd, format_command, output_path, part_path
from audiogram.frame import render_frame
from audiogram.probe import NO_WINDOW, probe_duration

LOG_TAIL = 1500  # characters of the log to show in an error


@dataclass(frozen=True)
class RenderPlan:
    cmd: list[str]
    output: Path
    part: Path
    log: Path
    seconds: float  # length of the resulting video
    warnings: tuple[ConfigWarning, ...]


def renders_dir() -> Path:
    """Return the folder with logs and frames of all renders."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Logs"
    else:
        base = Path.home() / ".local" / "state"
    return base / "AudiogramStudio" / "renders"


def prepare(
    cfg: Config, ffmpeg: Path, start: float | None = None, duration: float | None = None
) -> RenderPlan:
    """Check the files, draw the frame and build the command.

    The frame is kept next to the log, so the logged command can be run again by hand.
    The config must have passed `config.validate`.
    """
    audio = cfg.files.audio
    if audio is None:
        raise RenderError("audio_not_set")
    output = output_path(cfg)
    for target in (output, part_path(output)):
        check_output(cfg, target)
    seconds = probe_duration(ffmpeg, audio) - (start or 0)
    if duration is not None:
        seconds = min(seconds, duration)
    if seconds <= 0:
        raise RenderError("empty_fragment")

    folder = renders_dir()
    folder.mkdir(parents=True, exist_ok=True)
    name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")
    frame_png = folder / f"{name}.png"
    image, warnings = render_frame(cfg)
    image.save(frame_png)
    return RenderPlan(
        cmd=build_render_cmd(cfg, frame_png, ffmpeg, start, duration),
        output=output,
        part=part_path(output),
        log=folder / f"{name}.log",
        seconds=seconds,
        warnings=tuple(warnings),
    )


def check_output(cfg: Config, output: Path, project: Path | None = None) -> None:
    """Refuse an output that is a folder or would destroy a source file."""
    if output.is_dir():
        raise RenderError("output_is_folder", str(output))
    blocks = (cfg.text.podcast, cfg.text.episode, cfg.text.hosts)
    pictures = (cfg.files.cover, cfg.background.image)
    sources = (project, cfg.files.audio, *pictures, *(block.font for block in blocks))
    if output.exists() and any(s and s.exists() and s.samefile(output) for s in sources):
        raise RenderError("output_is_source", str(output))


class RenderJob:
    """One ffmpeg run. `cancel` may be called from another thread."""

    def __init__(self, plan: RenderPlan) -> None:
        self.plan = plan
        self._cancelled = threading.Event()
        self._process: subprocess.Popen[str] | None = None

    def cancel(self) -> None:
        self._cancelled.set()
        if self._process is not None:
            self._process.kill()

    def run(self, on_progress: Callable[[float], None] = lambda fraction: None) -> Path:
        """Render and return the finished file. `on_progress` receives a fraction from 0 to 1."""
        plan = self.plan
        complete = False
        try:
            exit_code = self._encode(on_progress)
            if self._cancelled.is_set():
                raise RenderError("cancelled")
            if exit_code != 0:
                raise _failure(plan.log)
            complete = True
        finally:
            if not complete:
                plan.part.unlink(missing_ok=True)
        try:
            plan.part.replace(plan.output)
        except OSError as error:
            # Usually the old video is open in a player. The new one is complete, so keep it.
            raise RenderError("output_locked", str(_keep(plan))) from error
        return plan.output

    def _encode(self, on_progress: Callable[[float], None]) -> int:
        with self.plan.log.open("w", encoding="utf-8") as log:
            log.write(format_command(self.plan.cmd) + "\n\n")
            log.flush()
            with subprocess.Popen(
                self.plan.cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=log,
                encoding="utf-8",
                errors="replace",
                creationflags=NO_WINDOW,
            ) as process:
                self._process = process
                try:
                    if self._cancelled.is_set():  # cancelled before the process was stored
                        process.kill()
                    for line in process.stdout:
                        key, _, value = line.strip().partition("=")
                        if key == "out_time_us" and value.isdigit():  # "N/A" at the very start
                            on_progress(min(int(value) / 1_000_000 / self.plan.seconds, 1.0))
                except BaseException:  # including Ctrl+C: never leave ffmpeg running
                    process.kill()
                    raise
            return process.returncode


def _keep(plan: RenderPlan) -> Path:
    """Move a finished video to a free name, where the next render will not overwrite it."""
    names = (plan.output.with_name(f"{plan.output.stem} ({n}).mp4") for n in itertools.count(2))
    free = next(name for name in names if not name.exists())
    try:
        return plan.part.rename(free)
    except OSError:
        return plan.part


def _failure(log: Path) -> RenderError:
    text = log.read_text(encoding="utf-8", errors="replace")
    code = "disk_full" if "No space left on device" in text else "ffmpeg_failed"
    return RenderError(code, text[-LOG_TAIL:].strip())
