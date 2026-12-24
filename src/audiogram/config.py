"""Project settings: model, validation and JSON storage. Must not import Qt.

All geometry is stored for the base 1920x1080 frame, whatever the output resolution is.
"""

import json
import math
import re
import sys
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field, fields, is_dataclass, replace
from operator import attrgetter
from pathlib import Path
from typing import Any, get_type_hints

from audiogram.errors import AudiogramError

SCHEMA_VERSION = 1
BASE_WIDTH = 1920
BASE_HEIGHT = 1080


@dataclass(frozen=True)
class ConfigWarning:
    """A problem to show to the user. The UI turns `code` into a translated message."""

    code: str
    field: str
    detail: str = ""


class ConfigError(AudiogramError):
    """The project file cannot be used at all."""


def _num(default: float, low: float, high: float) -> Any:
    return field(default=default, metadata={"range": (low, high)})


def _choice(default: Any, *choices: Any) -> Any:
    return field(default=default, metadata={"choices": choices})


def _color(default: str) -> Any:
    return field(default=default, metadata={"color": True})


@dataclass(frozen=True)
class FilesConfig:
    audio: Path | None = None
    cover: Path | None = None
    output: Path | None = None


@dataclass(frozen=True)
class TextBlock:
    text: str = ""
    font: Path | None = None  # None means the bundled Inter
    size: int = _num(44, 10, 300)
    bold: bool = False
    color: str = _color("#FFFFFF")
    opacity: int = _num(100, 0, 100)


@dataclass(frozen=True)
class TextConfig:
    podcast: TextBlock = field(default_factory=lambda: TextBlock(size=44, opacity=80))
    episode: TextBlock = field(default_factory=lambda: TextBlock(size=76, bold=True))
    hosts: TextBlock = field(default_factory=lambda: TextBlock(size=44, opacity=80))
    x: int = _num(880, 0, BASE_WIDTH)
    width: int = _num(940, 1, BASE_WIDTH)
    offset_y: int = _num(0, -BASE_HEIGHT, BASE_HEIGHT)
    max_lines: int = _num(4, 1, 20)
    min_size: int = _num(40, 10, 300)
    line_spacing: float = _num(1.2, 0.8, 3.0)
    gap_after_podcast: int = _num(32, 0, 500)
    gap_after_episode: int = _num(32, 0, 500)


@dataclass(frozen=True)
class BackgroundConfig:
    mode: str = _choice("blur", "blur", "color", "image")
    blur_radius: int = _num(60, 0, 200)
    darken: int = _num(45, 0, 100)
    color: str = _color("#202020")
    image: Path | None = None


@dataclass(frozen=True)
class CoverConfig:
    fit: str = _choice("crop", "crop", "pad")
    size: int = _num(700, 1, BASE_HEIGHT)
    x: int = _num(100, 0, BASE_WIDTH)
    y: int = _num(100, 0, BASE_HEIGHT)
    corner_radius: int = _num(0, 0, BASE_HEIGHT // 2)
    shadow: bool = False


@dataclass(frozen=True)
class WaveConfig:
    mode: str = _choice("cline", "line", "p2p", "cline", "point")
    color: str = _color("#FFFFFF")
    opacity: int = _num(100, 10, 100)
    gain: int = _num(100, 100, 1000)  # percent, for the picture only, not for the sound
    width: int = _num(1720, 1, BASE_WIDTH)
    height: int = _num(140, 1, BASE_HEIGHT)
    x: int = _num(100, 0, BASE_WIDTH)
    y: int = _num(880, 0, BASE_HEIGHT)
    mono: bool = True


@dataclass(frozen=True)
class VideoConfig:
    resolution: str = _choice("1920x1080", "1920x1080", "1280x720")
    fps: int = _choice(25, 24, 25, 30)
    preset: str = _choice(
        "veryfast", "ultrafast", "superfast", "veryfast", "faster", "fast", "medium"
    )
    crf: int = _num(20, 16, 28)
    audio_kbps: int = _choice(256, 128, 192, 256, 320)
    test_start: int = _num(60, 0, math.inf)  # seconds


@dataclass(frozen=True)
class Config:
    schema_version: int = SCHEMA_VERSION
    files: FilesConfig = field(default_factory=FilesConfig)
    text: TextConfig = field(default_factory=TextConfig)
    background: BackgroundConfig = field(default_factory=BackgroundConfig)
    cover: CoverConfig = field(default_factory=CoverConfig)
    wave: WaveConfig = field(default_factory=WaveConfig)
    video: VideoConfig = field(default_factory=VideoConfig)


def load(path: Path) -> tuple[Config, list[ConfigWarning]]:
    """Read a project file. Unknown or mistyped fields are skipped with a warning.
    Relative paths are resolved against the folder of the project file.

    Raises OSError if the file cannot be read and ConfigError if it is not a usable project.
    Values are not range-checked here: call `validate` on the result.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, RecursionError) as error:
        raise ConfigError("invalid_json", str(error)) from error
    if not isinstance(data, dict):
        raise ConfigError("invalid_json", "the top level must be an object")
    version = data.get("schema_version", SCHEMA_VERSION)
    if type(version) is not int or version != SCHEMA_VERSION:
        raise ConfigError("unsupported_schema", repr(version))
    return _merge(Config(), data, path.absolute().parent)


def save(cfg: Config, path: Path) -> None:
    """Write the project through a temporary file, so a failure keeps the old one intact."""
    content = json.dumps(asdict(cfg), ensure_ascii=False, indent=2, default=str)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(content + "\n", encoding="utf-8")
    temporary.replace(path)


def field_info(path: str) -> tuple[Any, dict[str, Any]]:
    """Return the type and the metadata (range, choices, color) of a field like `wave.color`."""
    owner: Any = Config
    *sections, name = path.split(".")
    for section in sections:
        owner = get_type_hints(owner)[section]
    metadata = next(item.metadata for item in fields(owner) if item.name == name)
    return get_type_hints(owner)[name], dict(metadata)


def get_value(cfg: Config, path: str) -> Any:
    return attrgetter(path)(cfg)


def with_value(section: Any, path: str, value: Any) -> Any:
    """Return a copy with the field at `path` (like `text.episode.size`) replaced."""
    name, _, rest = path.partition(".")
    if rest:
        value = with_value(getattr(section, name), rest, value)
    return replace(section, **{name: value})


def without_episode(cfg: Config) -> Config:
    """Return the style preset: everything except the input and output files and the title."""
    return with_value(replace(cfg, files=FilesConfig()), "text.episode.text", "")


def apply_preset(preset: Config, current: Config) -> Config:
    """Take the style from the preset and keep the files and the title of the current episode."""
    styled = replace(preset, files=current.files)
    return with_value(styled, "text.episode.text", current.text.episode.text)


def keep_wave_in_frame(cfg: Config) -> Config:
    """Move the wave left and up as far as its size requires."""
    wave = cfg.wave
    x = max(0, min(wave.x, BASE_WIDTH - wave.width))
    y = max(0, min(wave.y, BASE_HEIGHT - wave.height))
    return replace(cfg, wave=replace(wave, x=x, y=y))


def validate(cfg: Config) -> list[ConfigWarning]:
    """Check values and geometry. Layout and rendering expect a config without these warnings."""
    warnings = list(_check_values(cfg, ""))
    boxes = {
        "cover": (cfg.cover.x + cfg.cover.size, cfg.cover.y + cfg.cover.size),
        "wave": (cfg.wave.x + cfg.wave.width, cfg.wave.y + cfg.wave.height),
        "text": (cfg.text.x + cfg.text.width, 0),
    }
    outside = [
        ConfigWarning("out_of_frame", name)
        for name, (right, bottom) in boxes.items()
        if right > BASE_WIDTH or bottom > BASE_HEIGHT
    ]
    return warnings + outside


def _check_values(section: Any, prefix: str) -> Iterator[ConfigWarning]:
    for item in fields(section):
        value = getattr(section, item.name)
        name = prefix + item.name
        if is_dataclass(value):
            yield from _check_values(value, name + ".")
        elif "range" in item.metadata:
            low, high = item.metadata["range"]
            if not low <= value <= high:
                yield ConfigWarning("out_of_range", name, f"{value} ({low}..{high})")
        elif "choices" in item.metadata:
            if value not in item.metadata["choices"]:
                yield ConfigWarning("invalid_choice", name, str(value))
        elif "color" in item.metadata and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
            yield ConfigWarning("invalid_color", name, value)


def _merge(
    default: Any, data: dict[str, Any], folder: Path, prefix: str = ""
) -> tuple[Any, list[ConfigWarning]]:
    """Return a copy of `default` with the usable values from `data`."""
    hints = get_type_hints(type(default))
    changes: dict[str, Any] = {}
    warnings: list[ConfigWarning] = []
    for key, value in data.items():
        name = prefix + key
        if key not in hints:
            warnings.append(ConfigWarning("unknown_field", name))
        elif is_dataclass(hints[key]) and isinstance(value, dict):
            changes[key], nested = _merge(getattr(default, key), value, folder, name + ".")
            warnings.extend(nested)
        elif _has_type(value, hints[key]):
            is_path = hints[key] == Path | None
            changes[key] = (folder / value if value else None) if is_path else value
        else:
            warnings.append(ConfigWarning("invalid_type", name, repr(value)))
    return replace(default, **changes), warnings


def _has_type(value: Any, expected: Any) -> bool:
    if isinstance(value, str) and re.search("[\0\ud800-\udfff]", value):
        return False  # NUL is not allowed in paths, a lone surrogate cannot be saved as UTF-8
    if expected == Path | None:
        return value is None or isinstance(value, str)
    if expected is float:
        return type(value) in (int, float) and abs(value) <= sys.float_info.max
    return type(value) is expected  # exact, because bool is a subclass of int
