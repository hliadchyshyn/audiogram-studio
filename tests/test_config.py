import json
from dataclasses import replace
from pathlib import Path

import pytest

from audiogram.config import (
    Config,
    ConfigError,
    ConfigWarning,
    FilesConfig,
    TextBlock,
    apply_preset,
    field_info,
    get_value,
    keep_wave_in_frame,
    load,
    save,
    validate,
    with_value,
    without_episode,
)


def write(path: Path, data) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def with_section(section: str, **changes) -> Config:
    return replace(Config(), **{section: replace(getattr(Config(), section), **changes)})


def test_round_trip_with_spaces_and_cyrillic(tmp_path):
    folder = tmp_path / "Мій подкаст"
    folder.mkdir()
    cfg = replace(
        with_section("text", episode=TextBlock(text="#4 Про те\nяким був рік", size=80)),
        files=FilesConfig(audio=folder / "Випуск 4.wav"),
    )
    path = folder / "Випуск 4.audiogram.json"
    save(cfg, path)
    assert load(path) == (cfg, [])
    assert "яким був рік" in path.read_text(encoding="utf-8")
    assert list(folder.iterdir()) == [path]


def test_failed_save_keeps_the_old_project(tmp_path, monkeypatch):
    path = tmp_path / "p.json"
    save(Config(), path)
    before = path.read_bytes()

    real_write = Path.write_text

    def disk_full(self, *args, **kwargs):
        real_write(self, "{", encoding="utf-8")
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", disk_full)
    with pytest.raises(OSError):
        save(with_section("video", crf=28), path)
    assert path.read_bytes() == before


def test_relative_paths_are_resolved_against_the_project_folder(tmp_path):
    data = {"files": {"cover": "обкладинка.png", "audio": ""}}
    cfg, _ = load(write(tmp_path / "p.json", data))
    assert cfg.files == FilesConfig(cover=tmp_path / "обкладинка.png")


def test_missing_fields_use_defaults_of_that_block(tmp_path):
    cfg, warnings = load(write(tmp_path / "p.json", {"text": {"episode": {"text": "Назва"}}}))
    assert warnings == []
    assert cfg.text.episode == replace(Config().text.episode, text="Назва")
    assert cfg.wave == Config().wave


def test_unknown_and_mistyped_fields_are_skipped_with_warnings(tmp_path):
    data = {
        "future": 1,
        "wave": {"color": 5, "glow": True, "height": 200, "mono": 1},
        "video": "HD",
        "cover": {"size": True},
        "text": {"line_spacing": 2, "x": 1.5},
    }
    cfg, warnings = load(write(tmp_path / "p.json", data))
    assert {(w.code, w.field) for w in warnings} == {
        ("unknown_field", "future"),
        ("unknown_field", "wave.glow"),
        ("invalid_type", "wave.color"),
        ("invalid_type", "wave.mono"),
        ("invalid_type", "video"),
        ("invalid_type", "cover.size"),
        ("invalid_type", "text.x"),
    }
    assert cfg.wave == replace(Config().wave, height=200)
    assert cfg.text.line_spacing == 2


@pytest.mark.parametrize("number", ["NaN", "Infinity", "1e999", "1" + "0" * 400])
def test_non_finite_number_is_rejected(tmp_path, number):
    path = tmp_path / "p.json"
    path.write_text(f'{{"text": {{"line_spacing": {number}}}}}', encoding="utf-8")
    cfg, warnings = load(path)
    assert cfg == Config()
    assert [w.code for w in warnings] == ["invalid_type"]


@pytest.mark.parametrize("text", ["a\ud800b", "a\0b"])
def test_unusable_characters_are_rejected(tmp_path, text):
    data = {"text": {"episode": {"text": text}}}
    cfg, warnings = load(write(tmp_path / "p.json", data))
    assert [(w.code, w.field) for w in warnings] == [("invalid_type", "text.episode.text")]
    save(cfg, tmp_path / "p.json")


def test_file_with_bom_is_read(tmp_path):
    path = tmp_path / "p.json"
    path.write_text("{}", encoding="utf-8-sig")
    assert load(path) == (Config(), [])


@pytest.mark.parametrize(
    "content, code",
    [
        (b"{", "invalid_json"),
        (b"[]", "invalid_json"),
        (b"\xff\xfe\x00", "invalid_json"),
        (b'{"schema_version": 2}', "unsupported_schema"),
        (b'{"schema_version": "1"}', "unsupported_schema"),
    ],
)
def test_unusable_file_raises(tmp_path, content, code):
    path = tmp_path / "p.json"
    path.write_bytes(content)
    with pytest.raises(ConfigError) as error:
        load(path)
    assert error.value.code == code


def test_fields_are_accessible_by_path():
    cfg = with_value(Config(), "text.episode.size", 50)
    assert get_value(cfg, "text.episode.size") == 50
    assert cfg == with_section("text", episode=replace(Config().text.episode, size=50))
    assert field_info("text.episode.size") == (int, {"range": (10, 300)})
    assert field_info("files.audio") == (Path | None, {})


def test_preset_changes_the_style_but_not_the_episode(tmp_path):
    files = FilesConfig(audio=Path("a.wav"), cover=Path("c.png"), output=Path("o.mp4"))
    old = replace(with_section("wave", color="#FFCC00"), files=files)
    old = with_value(with_value(old, "text.episode.text", "Стара"), "text.hosts.text", "Ведучі")
    preset = without_episode(old)
    assert preset.files == FilesConfig()
    assert preset.text.episode.text == ""
    current = with_value(Config(), "text.episode.text", "Нова")
    current = replace(current, files=FilesConfig(audio=Path("b.wav")))
    result = apply_preset(preset, current)
    assert (result.wave.color, result.text.hosts.text) == ("#FFCC00", "Ведучі")
    assert (result.files, result.text.episode.text) == (current.files, "Нова")


def test_wave_is_moved_into_the_frame_only_as_far_as_needed():
    assert keep_wave_in_frame(Config()) == Config()
    moved = keep_wave_in_frame(with_section("wave", width=1900, height=300)).wave
    assert (moved.x, moved.y) == (20, 780)
    assert (moved.width, moved.height) == (1900, 300)


def test_defaults_are_valid():
    assert validate(Config()) == []


@pytest.mark.parametrize(
    "section, changes, code, field",
    [
        ("video", {"crf": 40}, "out_of_range", "video.crf"),
        ("video", {"fps": 60}, "invalid_choice", "video.fps"),
        ("wave", {"color": "yellow"}, "invalid_color", "wave.color"),
        ("wave", {"x": 300}, "out_of_frame", "wave"),
        ("cover", {"y": 500}, "out_of_frame", "cover"),
        ("text", {"width": 1200}, "out_of_frame", "text"),
        ("text", {"episode": TextBlock(size=0)}, "out_of_range", "text.episode.size"),
    ],
)
def test_validate_reports_bad_values(section, changes, code, field):
    warnings = validate(with_section(section, **changes))
    assert [(w.code, w.field) for w in warnings] == [(code, field)]
    assert all(isinstance(w, ConfigWarning) for w in warnings)
