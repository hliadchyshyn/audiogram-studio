from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from audiogram.__main__ import main
from audiogram.config import BASE_HEIGHT, BASE_WIDTH, Config, load
from audiogram.frame import render_frame
from audiogram.layout import layout_text

DEMO = Path(__file__).parents[1] / "examples" / "demo.audiogram.json"
RED, GREEN, BLUE = (255, 0, 0), (0, 255, 0), (0, 0, 255)


@pytest.fixture
def demo() -> Config:
    cfg, warnings = load(DEMO)
    assert warnings == []
    return cfg


@pytest.fixture
def wide_cover(tmp_path) -> Path:
    """300x100 picture: red, green and blue squares side by side."""
    path = tmp_path / "Моя обкладинка.png"
    picture = Image.new("RGB", (300, 100), GREEN)
    picture.paste(RED, (0, 0, 100, 100))
    picture.paste(BLUE, (200, 0, 300, 100))
    picture.save(path)
    return path


def with_cover(path: Path | None, *, background=None, **cover) -> Config:
    cfg = Config()
    return replace(
        cfg,
        files=replace(cfg.files, cover=path),
        cover=replace(cfg.cover, **cover),
        background=replace(cfg.background, **(background or {"mode": "color"})),
    )


def codes(warnings):
    return [(w.code, w.field) for w in warnings]


def test_cli_renders_demo(tmp_path, capsys):
    output = tmp_path / "Мій кадр" / "кадр 1.png"
    output.parent.mkdir()
    assert main(["frame", str(DEMO), "-o", str(output)]) == 0
    assert capsys.readouterr().err == ""
    with Image.open(output) as image:
        assert (image.format, image.size) == ("PNG", (1920, 1080))


def test_cli_reports_bad_project(tmp_path, capsys):
    output = tmp_path / "frame.png"
    project = tmp_path / "p.json"
    assert main(["frame", str(project), "-o", str(output)]) == 1
    project.write_text("{", encoding="utf-8")
    assert main(["frame", str(project), "-o", str(output)]) == 1
    project.write_text('{"cover": {"size": 0}}', encoding="utf-8")
    assert main(["frame", str(project), "-o", str(output)]) == 1
    assert "out_of_range: cover.size" in capsys.readouterr().err
    assert not output.exists()


def test_cli_reports_text_too_long_to_draw(tmp_path, capsys, monkeypatch):
    def too_long(cfg):
        raise Image.DecompressionBombError("too many pixels")

    monkeypatch.setattr("audiogram.__main__.render_frame", too_long)
    assert main(["frame", str(DEMO), "-o", str(tmp_path / "frame.png")]) == 1
    assert "too many pixels" in capsys.readouterr().err


def test_demo_text_boxes_do_not_overlap_or_leave_the_frame(demo):
    blocks = layout_text(demo).blocks
    assert len(blocks) == 3
    for upper, lower in pairwise(blocks):
        assert upper.y + upper.height <= lower.y
    for block in blocks:
        assert block.x >= demo.cover.x + demo.cover.size
        assert block.x + block.width <= BASE_WIDTH
        assert 0 <= block.y and block.y + block.height <= min(BASE_HEIGHT, demo.wave.y)


def test_text_pixels_stay_inside_their_boxes(demo):
    empty, _ = render_frame(replace(demo, text=Config().text))
    drawn, _ = render_frame(demo)
    ink = ImageChops.difference(empty, drawn).convert("L").point(lambda v: 255 if v > 8 else 0)
    for block in layout_text(demo).blocks:
        # Glyphs may stick out of their advance width by a few pixels.
        box = (block.x - 6, block.y, block.x + block.width + 6, block.y + block.height)
        assert ink.crop(box).getbbox() is not None
        ink.paste(0, box)
    assert ink.getbbox() is None


def test_text_color_and_opacity():
    cfg = with_cover(None, background={"mode": "color", "color": "#000000"})
    episode = replace(cfg.text.episode, text="█", color="#FF0000", opacity=50)
    image, _ = render_frame(replace(cfg, text=replace(cfg.text, episode=episode)))
    assert image.getextrema() == ((0, 128), (0, 0), (0, 0))


def test_lower_resolution_scales_the_same_picture(demo):
    full, _ = render_frame(demo)
    small, _ = render_frame(replace(demo, video=replace(demo.video, resolution="1280x720")))
    assert small.size == (1280, 720)
    difference = ImageChops.difference(full.resize(small.size, Image.Resampling.LANCZOS), small)
    assert difference.getbbox() is None


def test_cover_crop_and_pad(wide_cover):
    background = {"mode": "color", "color": "#FFFFFF"}
    cropped, _ = render_frame(with_cover(wide_cover, background=background))
    assert {cropped.getpixel(p) for p in [(110, 110), (450, 450), (790, 790)]} == {GREEN}
    padded, _ = render_frame(with_cover(wide_cover, background=background, fit="pad"))
    assert padded.getpixel((110, 450)) == RED
    assert padded.getpixel((790, 450)) == BLUE
    assert padded.getpixel((450, 110)) == (255, 255, 255)


def test_rounded_corners_and_shadow(wide_cover):
    background = {"mode": "color", "color": "#FFFFFF"}
    plain, _ = render_frame(with_cover(wide_cover, background=background))
    rounded, _ = render_frame(with_cover(wide_cover, background=background, corner_radius=80))
    assert plain.getpixel((110, 110)) == GREEN
    assert rounded.getpixel((110, 110)) == (255, 255, 255)
    assert rounded.getpixel((450, 450)) == GREEN
    shadowed, _ = render_frame(with_cover(wide_cover, background=background, shadow=True))
    assert shadowed.getpixel((450, 810))[0] < 200
    assert shadowed.getpixel((1500, 500)) == (255, 255, 255)


def test_background_modes(wide_cover):
    blurred, _ = render_frame(
        with_cover(wide_cover, background={"mode": "blur", "blur_radius": 0, "darken": 40})
    )
    assert blurred.getpixel((960, 1000)) == (0, 153, 0)
    picture, _ = render_frame(
        with_cover(None, background={"mode": "image", "image": wide_cover, "darken": 40})
    )
    assert picture.getpixel((960, 1000)) == (0, 153, 0)


def test_transparent_cover_is_filled_with_background_color(tmp_path):
    path = tmp_path / "cover.png"
    Image.new("RGBA", (10, 10), (255, 0, 0, 0)).save(path)
    image, _ = render_frame(with_cover(path, background={"mode": "blur", "color": "#0000FF"}))
    assert image.getpixel((450, 450)) == BLUE


def test_16_bit_gray_cover_keeps_its_brightness(tmp_path):
    path = tmp_path / "cover.png"
    Image.new("I;16", (10, 10), 32768).save(path)
    image, warnings = render_frame(with_cover(path))
    assert codes(warnings) == []
    assert image.getpixel((450, 450)) == (128, 128, 128)


def test_missing_and_broken_pictures_are_reported(tmp_path):
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"\x89PNG\r\n\x1a\n not a picture")
    image, warnings = render_frame(with_cover(None, background={"mode": "blur"}))
    assert codes(warnings) == [("image_not_set", "files.cover")]
    assert image.getpixel((0, 0)) == (32, 32, 32)
    for path in (broken, tmp_path / "немає.png", tmp_path):
        _, warnings = render_frame(with_cover(path, background={"mode": "image", "image": path}))
        assert codes(warnings) == [
            ("image_unreadable", "files.cover"),
            ("image_unreadable", "background.image"),
        ]
