import shutil
from dataclasses import replace

import pytest

from audiogram.config import BASE_HEIGHT, Config
from audiogram.layout import FONTS_DIR, layout_text, load_font, wrap

PODCAST = "Доріжка і Швидкість"
EPISODE = "#4 Про те, яким був 2026 рік у світі легкої атлетики"
HOSTS = "Ігор і Оля"


def make(podcast=PODCAST, episode=EPISODE, hosts=HOSTS, **text_changes) -> Config:
    text = Config().text
    text = replace(
        text,
        podcast=replace(text.podcast, text=podcast),
        episode=replace(text.episode, text=episode),
        hosts=replace(text.hosts, text=hosts),
    )
    return replace(Config(), text=replace(text, **text_changes))


def block(layout, name):
    return next(b for b in layout.blocks if b.name == name)


def codes(layout):
    return [(w.code, w.field) for w in layout.warnings]


def test_wrap_by_words():
    assert wrap("aa bb  cc dd", len, 5) == ["aa bb", "cc dd"]


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_wrap_keeps_manual_breaks(newline):
    text = newline.join(["aa", "bb cc dd", "", "ee", ""])
    assert wrap(text, len, 5) == ["aa", "bb cc", "dd", "", "ee"]


def test_wrap_keeps_long_words_and_non_breaking_spaces_whole():
    assert wrap("a bbbbbbbb c", len, 5) == ["a", "bbbbbbbb", "c"]
    assert wrap("aaa bb\u00a0cc", len, 6) == ["aaa", "bb\u00a0cc"]


def test_example_fits_at_full_size_without_overlaps():
    cfg = make()
    layout = layout_text(cfg)
    assert codes(layout) == []
    assert [b.name for b in layout.blocks] == ["podcast", "episode", "hosts"]
    episode = block(layout, "episode")
    assert episode.size == cfg.text.episode.size
    assert 1 < len(episode.lines) <= cfg.text.max_lines
    assert " ".join(episode.lines) == EPISODE
    for upper, lower in zip(layout.blocks, layout.blocks[1:], strict=False):
        assert upper.y + upper.height < lower.y
    for placed in layout.blocks:
        font = load_font(placed.font, placed.size)
        assert all(font.getlength(line) <= cfg.text.width for line in placed.lines)


def test_column_is_centred_on_cover_and_can_be_shifted():
    layout = layout_text(make())
    bottom = layout.blocks[-1].y + layout.blocks[-1].height
    assert (layout.blocks[0].y + bottom) / 2 == pytest.approx(450, abs=1)
    shifted = layout_text(make(offset_y=50))
    assert [b.y - 50 for b in shifted.blocks] == [b.y for b in layout.blocks]


def test_long_title_shrinks_only_as_much_as_needed():
    cfg = make(episode=EPISODE + " та що на нас чекає далі у новому сезоні")
    layout = layout_text(cfg)
    episode = block(layout, "episode")
    assert codes(layout) == []
    assert cfg.text.min_size <= episode.size < cfg.text.episode.size
    assert len(episode.lines) <= cfg.text.max_lines
    bigger = load_font(episode.font, episode.size + 1).getlength
    assert len(wrap(cfg.text.episode.text, bigger, cfg.text.width)) > cfg.text.max_lines


def test_overflow_warns_and_keeps_all_text():
    text = " ".join([EPISODE] * 8)
    layout = layout_text(make(episode=text))
    episode = block(layout, "episode")
    assert ("text_overflow", "text.episode") in codes(layout)
    assert episode.size == Config().text.min_size
    assert " ".join(episode.lines) == text


def test_word_wider_than_column_warns():
    assert codes(layout_text(make(episode="щ" * 80))) == [("text_overflow", "text.episode")]


def test_single_line_field_shrinks_then_warns():
    assert (
        block(
            layout_text(make(hosts="Ігор, Оля та гості " * 2 + "сьогодні в студії")), "hosts"
        ).size
        < 44
    )
    assert codes(layout_text(make(hosts=HOSTS * 20))) == [("text_overflow", "text.hosts")]


def test_size_below_minimum_is_respected():
    cfg = make(podcast=" ", hosts="")
    small = replace(cfg.text, episode=replace(cfg.text.episode, size=20))
    layout = layout_text(replace(cfg, text=small))
    assert layout.blocks[0].size == 20


def test_empty_blocks_are_skipped_and_the_rest_moves():
    layout = layout_text(make(podcast="", hosts="  \n"))
    (only,) = layout.blocks
    assert only.name == "episode"
    assert only.y + only.height / 2 == pytest.approx(450, abs=1)
    assert layout_text(Config()).blocks == ()
    assert layout_text(Config()).warnings == ()


def test_gap_is_used_only_between_visible_blocks():
    podcast, hosts = layout_text(make(episode="", gap_after_podcast=70)).blocks
    assert hosts.y - (podcast.y + podcast.height) == 70


def test_line_spacing_sets_line_height():
    episode = block(layout_text(make(line_spacing=1.5)), "episode")
    assert episode.line_height == round(episode.size * 1.5)
    assert episode.height == episode.line_height * len(episode.lines)


def test_column_outside_frame_warns():
    layout = layout_text(make(offset_y=BASE_HEIGHT))
    assert codes(layout) == [("out_of_frame", "text")]


def test_custom_font_with_cyrillic_path(tmp_path):
    custom = tmp_path / "Мої шрифти" / "Мій шрифт.ttf"
    custom.parent.mkdir()
    shutil.copy(FONTS_DIR / "Inter-Bold.ttf", custom)
    cfg = make()
    text = replace(cfg.text, hosts=replace(cfg.text.hosts, font=custom))
    layout = layout_text(replace(cfg, text=text))
    assert block(layout, "hosts").font == custom
    assert codes(layout) == []


@pytest.mark.parametrize("name", ["немає.ttf", "a\0b.ttf"])
def test_unreadable_font_falls_back_to_inter_with_warning(tmp_path, name):
    cfg = make()
    text = replace(cfg.text, hosts=replace(cfg.text.hosts, font=tmp_path / name))
    layout = layout_text(replace(cfg, text=text))
    assert block(layout, "hosts").font == FONTS_DIR / "Inter-Regular.ttf"
    assert codes(layout) == [("font_unreadable", "text.hosts.font")]
