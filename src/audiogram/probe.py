"""Read the audio duration from the output of `ffmpeg -i`."""

import re
import subprocess
from pathlib import Path

from audiogram.errors import RenderError

# Keeps a console window from flashing when the windowed app starts ffmpeg. Zero outside Windows.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def probe_duration(ffmpeg: Path, audio: Path) -> float:
    """Return the duration in seconds."""
    result = subprocess.run(
        [str(ffmpeg), "-hide_banner", "-i", str(audio)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        creationflags=NO_WINDOW,
    )
    # ffmpeg always exits with an error here, because no output file is given.
    info = result.stderr
    duration = re.search(r"^\s*Duration: (\d+):(\d\d):(\d\d(?:\.\d+)?)", info, re.MULTILINE)
    if duration is None or not re.search(r"^\s*Stream #.*: Audio:", info, re.MULTILINE):
        raise RenderError("audio_unreadable", info.strip()[-1000:])
    hours, minutes, seconds = duration.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
