"""Text layout: word wrap, automatic font size and block positions. Must not import Qt.

Coordinates are for the base 1920x1080 frame. The config must have passed `config.validate`.
"""

import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

from audiogram.config import BASE_HEIGHT, Config, ConfigWarning, TextBlock

# PyInstaller unpacks the data files into the folder that it names in sys._MEIPASS.
ASSETS_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).parents[2])) / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"


@dataclass(frozen=True)
class PlacedBlock:
    name: str  # field name in TextConfig: podcast, episode or hosts
    lines: tuple[str, ...]
    font: Path
    size: int
    line_height: int
    x: int
    y: int
    width: int  # of the widest line
    height: int


@dataclass(frozen=True)
class TextLayout:
    blocks: tuple[PlacedBlock, ...]
    warnings: tuple[ConfigWarning, ...]


@dataclass(frozen=True)
class _Fitted:
    size: int
    lines: tuple[str, ...]
    width: float
    fits: bool


@lru_cache(maxsize=256)
def load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    # Raqm depends on system libraries; the basic engine measures the same on every OS.
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)


def wrap(text: str, measure: Callable[[str], float], max_width: float) -> list[str]:
    """Wrap by words and keep manual line breaks. A word wider than the limit stays whole."""
    lines = []
    for paragraph in text.strip().splitlines():
        current = ""
        # Not str.split(): it would also break at non-breaking spaces.
        for word in re.split(r"[ \t]+", paragraph.strip(" \t")):
            candidate = f"{current} {word}" if current else word
            if current and measure(candidate) > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
    return lines


def layout_text(cfg: Config) -> TextLayout:
    """Place non-empty blocks in a column, vertically centred on the cover."""
    text = cfg.text
    warnings: list[ConfigWarning] = []
    column: list[tuple[str, Path, _Fitted, int, int]] = []  # ..., line height, gap after
    for name, block, max_lines, gap in (
        ("podcast", text.podcast, 1, text.gap_after_podcast),
        ("episode", text.episode, text.max_lines, text.gap_after_episode),
        ("hosts", text.hosts, 1, 0),
    ):
        if not block.text.strip():
            continue
        font, font_ok = _resolve_font(block)
        if not font_ok:
            warnings.append(ConfigWarning("font_unreadable", f"text.{name}.font", str(block.font)))
        fitted = _fit(block, font, text.min_size, max_lines, text.width)
        if not fitted.fits:
            warnings.append(ConfigWarning("text_overflow", f"text.{name}"))
        column.append((name, font, fitted, round(fitted.size * text.line_spacing), gap))

    heights = [len(fitted.lines) * line_height for _, _, fitted, line_height, _ in column]
    total = sum(heights) + sum(gap for *_, gap in column[:-1])
    top = round(cfg.cover.y + cfg.cover.size / 2 + text.offset_y - total / 2)
    if column and (top < 0 or top + total > BASE_HEIGHT):
        warnings.append(ConfigWarning("out_of_frame", "text"))

    blocks: list[PlacedBlock] = []
    y = top
    for (name, font, fitted, line_height, gap), height in zip(column, heights, strict=True):
        blocks.append(
            PlacedBlock(
                name=name,
                lines=fitted.lines,
                font=font,
                size=fitted.size,
                line_height=line_height,
                x=text.x,
                y=y,
                width=round(fitted.width),
                height=height,
            )
        )
        y += height + gap
    return TextLayout(tuple(blocks), tuple(warnings))


def _resolve_font(block: TextBlock) -> tuple[Path, bool]:
    """Return the font file and whether the user's choice could be used."""
    bundled = FONTS_DIR / ("Inter-Bold.ttf" if block.bold else "Inter-Regular.ttf")
    if block.font is None:
        return bundled, True
    try:
        load_font(block.font, block.size)
    except (OSError, ValueError):  # ValueError: a NUL character in the path
        return bundled, False
    return block.font, True


def _fit(block: TextBlock, font_path: Path, min_size: int, max_lines: int, width: int) -> _Fitted:
    """Use the largest size that fits; at the minimum size keep all the text even if it doesn't."""

    def attempt(size: int) -> _Fitted:
        measure = load_font(font_path, size).getlength
        lines = wrap(block.text, measure, width)
        widest = max(measure(line) for line in lines)
        return _Fitted(size, tuple(lines), widest, len(lines) <= max_lines and widest <= width)

    largest = attempt(block.size)
    if largest.fits or block.size <= min_size:
        return largest
    best = attempt(min_size)
    if not best.fits:
        return best
    # Binary search: trying every size is too slow for the live preview.
    too_big = block.size
    while too_big - best.size > 1:
        candidate = attempt((best.size + too_big) // 2)
        if candidate.fits:
            best = candidate
        else:
            too_big = candidate.size
    return best
