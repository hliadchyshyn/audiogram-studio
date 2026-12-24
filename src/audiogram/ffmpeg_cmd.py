"""Build the ffmpeg command line. Pure functions, nothing is executed here."""

import re
import shlex
import sys
import unicodedata
from pathlib import Path

from audiogram.config import BASE_HEIGHT, BASE_WIDTH, Config
from audiogram.errors import RenderError

MAX_NAME_LENGTH = 100
WAVE_SAMPLE_RATE = 44100  # approximate, the exact rate depends on the wave width


def output_path(cfg: Config) -> Path:
    """Return the chosen output file or `<audio folder>/<slug of the episode title>.mp4`."""
    if cfg.files.output is not None:
        return cfg.files.output
    if cfg.files.audio is None:
        raise RenderError("audio_not_set")
    title = unicodedata.normalize("NFC", cfg.text.episode.text).lower()
    slug = "-".join(re.findall(r"\w+", title))[:MAX_NAME_LENGTH].rstrip("-")
    return cfg.files.audio.with_name(f"{slug or cfg.files.audio.stem}.mp4")


def part_path(output: Path) -> Path:
    return output.with_name(f"{output.stem}.part.mp4")


def build_render_cmd(
    cfg: Config,
    frame_png: Path,
    ffmpeg_path: Path,
    start: float | None = None,
    duration: float | None = None,
) -> list[str]:
    """Return the argument list. `start` and `duration` (seconds) select a part of the audio."""
    if cfg.files.audio is None:
        raise RenderError("audio_not_set")
    video = cfg.video
    return [
        *(str(ffmpeg_path), "-y", "-hide_banner", "-nostats", "-progress", "pipe:1"),
        *("-framerate", str(video.fps), "-i", str(frame_png)),
        *(() if start is None else ("-ss", str(start))),
        *(() if duration is None else ("-t", str(duration))),
        *("-i", str(cfg.files.audio)),
        *("-filter_complex", _filter_graph(cfg)),
        *("-map", "[v]", "-map", "1:a"),
        *("-c:v", "libx264", "-preset", video.preset, "-crf", str(video.crf)),
        *("-c:a", "aac", "-b:a", f"{video.audio_kbps}k"),
        *("-shortest", "-movflags", "+faststart", "-f", "mp4", str(part_path(output_path(cfg)))),
    ]


def _filter_graph(cfg: Config) -> str:
    wave = cfg.wave
    frame_width, frame_height = map(int, cfg.video.resolution.split("x"))
    width = max(1, round(wave.width * frame_width / BASE_WIDTH))
    height = max(1, round(wave.height * frame_height / BASE_HEIGHT))
    x = round(wave.x * frame_width / BASE_WIDTH)
    y = round(wave.y * frame_height / BASE_HEIGHT)
    mono = "aformat=channel_layouts=mono," if wave.mono else ""
    # showwaves draws whole samples per column, so any other rate leaves the wave short.
    columns = width * cfg.video.fps
    rate = columns * max(1, round(WAVE_SAMPLE_RATE / columns))
    # draw=full: the default mode mixes overlapping samples and distorts the color and opacity.
    gain = f"volume={wave.gain / 100}," if wave.gain != 100 else ""
    color = f"0x{wave.color.removeprefix('#')}@{wave.opacity / 100}"
    return (
        f"[1:a]{mono}aresample={rate},{gain}showwaves=s={width}x{height}:mode={wave.mode}"
        f":rate={cfg.video.fps}:colors={color}:draw=full[w];"
        # The loop filter decodes the picture once. With the input option `-loop 1` a slow computer
        # falls behind the audio, and ffmpeg fills gigabytes of memory with waiting wave frames.
        "[0:v]loop=loop=-1:size=1[bg];"
        f"[bg][w]overlay={x}:{y}:shortest=1,format=yuv420p[v]"
    )


def format_command(cmd: list[str], platform: str = sys.platform) -> str:
    """Return the command as text to paste into PowerShell on Windows or a POSIX shell."""
    if platform != "win32":
        return shlex.join(cmd)
    return "& " + " ".join(map(_quote_powershell, cmd))


def _quote_powershell(argument: str) -> str:
    if re.fullmatch(r"[\w:./\\+-]+", argument, re.ASCII):
        return argument
    # PowerShell treats typographic apostrophes as quotes too; doubling escapes any of them.
    return "'" + re.sub("(['\u2018\u2019\u201a\u201b])", r"\1\1", argument) + "'"
