"""Find the ffmpeg executable: user setting, then imageio-ffmpeg, then PATH."""

import shutil
from pathlib import Path

import imageio_ffmpeg

from audiogram.errors import RenderError


def locate_ffmpeg(custom: Path | None = None) -> Path:
    if custom is not None:
        # An explicit choice that does not work is an error, not a reason to use another ffmpeg.
        if not custom.is_file():
            raise RenderError("ffmpeg_not_found", str(custom))
        return custom
    try:
        return Path(imageio_ffmpeg.get_ffmpeg_exe())
    except RuntimeError as error:
        if found := shutil.which("ffmpeg"):
            return Path(found)
        raise RenderError("ffmpeg_not_found") from error
