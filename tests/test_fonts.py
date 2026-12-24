from pathlib import Path

import pytest
from PIL import ImageFont

FONTS = Path(__file__).parents[1] / "assets" / "fonts"


@pytest.mark.parametrize(
    "name, style", [("Inter-Regular.ttf", "Regular"), ("Inter-Bold.ttf", "Bold")]
)
def test_bundled_font_has_cyrillic(name, style):
    font = ImageFont.truetype(FONTS / name, 40)
    assert font.getname() == ("Inter", style)
    missing = bytes(font.getmask("\U0010ffff"))
    for char in "ҐґЄєІіЇїЖжЩщ":
        assert bytes(font.getmask(char)) != missing, char


def test_font_license_is_bundled():
    assert "SIL OPEN FONT LICENSE" in (FONTS / "OFL.txt").read_text(encoding="utf-8")
