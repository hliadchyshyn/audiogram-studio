"""Render the static video frame with Pillow. Must not import Qt.

Everything is drawn at the base 1920x1080 size and then scaled to the output resolution.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from audiogram.config import BASE_HEIGHT, BASE_WIDTH, Config, ConfigWarning
from audiogram.layout import PlacedBlock, layout_text, load_font

BASE_SIZE = (BASE_WIDTH, BASE_HEIGHT)
SHADOW_OFFSET_Y = 12
SHADOW_BLUR = 24
SHADOW_OPACITY = 0.5
MASK_SCALE = 4  # supersampling for smooth rounded corners


def render_frame(cfg: Config) -> tuple[Image.Image, list[ConfigWarning]]:
    """Draw background, cover and text. The config must have passed `config.validate`.

    A missing or unreadable picture is left out and reported in the warnings.
    """
    warnings: list[ConfigWarning] = []
    cover = _open_image(cfg.files.cover, "files.cover", cfg.background.color, warnings)
    frame = _background(cfg, cover, warnings)
    if cover is not None:
        _draw_cover(frame, cover, cfg)
    layout = layout_text(cfg)
    for placed in layout.blocks:
        block = getattr(cfg.text, placed.name)
        _draw_text(frame, placed, block.color, block.opacity)
    width, height = map(int, cfg.video.resolution.split("x"))
    if frame.size != (width, height):
        frame = frame.resize((width, height), Image.Resampling.LANCZOS)
    return frame, [*warnings, *layout.warnings]


def _open_image(
    path: Path | None, field: str, matte: str, warnings: list[ConfigWarning]
) -> Image.Image | None:
    """Load a picture as RGB, with transparent areas filled with the matte color."""
    if path is None:
        warnings.append(ConfigWarning("image_not_set", field))
        return None
    try:
        with Image.open(path) as source:
            picture = ImageOps.exif_transpose(source)
            if picture.mode.startswith("I;16"):
                # convert() would clip 16-bit gray to white instead of scaling it.
                picture = picture.point(lambda value: value / 256).convert("L")
            picture = picture.convert("RGBA")
    # Pillow reports broken files with all of these.
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        warnings.append(ConfigWarning("image_unreadable", field, str(error)))
        return None
    flat = Image.new("RGB", picture.size, matte)
    flat.paste(picture, mask=picture)
    return flat


def _background(
    cfg: Config, cover: Image.Image | None, warnings: list[ConfigWarning]
) -> Image.Image:
    background = cfg.background
    if background.mode == "blur" and cover is not None:
        filled = ImageOps.fit(cover, BASE_SIZE, Image.Resampling.LANCZOS)
        blurred = filled.filter(ImageFilter.GaussianBlur(background.blur_radius))
        return _darken(blurred, background.darken)
    if background.mode == "image":
        picture = _open_image(background.image, "background.image", background.color, warnings)
        if picture is not None:
            filled = ImageOps.fit(picture, BASE_SIZE, Image.Resampling.LANCZOS)
            return _darken(filled, background.darken)
    return Image.new("RGB", BASE_SIZE, background.color)


def _darken(picture: Image.Image, percent: int) -> Image.Image:
    return Image.blend(picture, Image.new("RGB", picture.size), percent / 100)


def _draw_cover(frame: Image.Image, cover: Image.Image, cfg: Config) -> None:
    size = (cfg.cover.size, cfg.cover.size)
    position = (cfg.cover.x, cfg.cover.y)
    if cfg.cover.fit == "crop":
        square = ImageOps.fit(cover, size, Image.Resampling.LANCZOS)
    else:
        square = ImageOps.pad(cover, size, Image.Resampling.LANCZOS, color=cfg.background.color)
    mask = _rounded_mask(cfg.cover.size, cfg.cover.corner_radius)
    if cfg.cover.shadow:
        shadow = Image.new("L", frame.size)
        shadow.paste(mask, (cfg.cover.x, cfg.cover.y + SHADOW_OFFSET_Y))
        shadow = shadow.filter(ImageFilter.GaussianBlur(SHADOW_BLUR))
        frame.paste("black", mask=shadow.point(lambda value: round(value * SHADOW_OPACITY)))
    frame.paste(square, position, mask)


def _rounded_mask(size: int, radius: int) -> Image.Image:
    if radius == 0:
        return Image.new("L", (size, size), 255)
    big = size * MASK_SCALE
    mask = Image.new("L", (big, big))
    corner = min(radius, size // 2) * MASK_SCALE
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), corner, fill=255)
    return mask.resize((size, size), Image.Resampling.LANCZOS)


def _draw_text(frame: Image.Image, placed: PlacedBlock, color: str, opacity: int) -> None:
    font = load_font(placed.font, placed.size)
    ascent, descent = font.getmetrics()
    baseline = placed.y + (placed.line_height - ascent - descent) / 2 + ascent
    mask = Image.new("L", frame.size)
    draw = ImageDraw.Draw(mask)
    for number, line in enumerate(placed.lines):
        y = round(baseline + number * placed.line_height)
        draw.text((placed.x, y), line, fill=255, font=font, anchor="ls")
    frame.paste(color, mask=mask.point(lambda value: round(value * opacity / 100)))
