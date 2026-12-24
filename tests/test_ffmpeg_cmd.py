from dataclasses import replace
from pathlib import Path

import pytest

from audiogram.config import Config, FilesConfig, TextBlock
from audiogram.errors import RenderError
from audiogram.ffmpeg_cmd import build_render_cmd, format_command, output_path

FRAME, FFMPEG = Path("frame.png"), Path("ffmpeg")


def make(**sections) -> Config:
    files = FilesConfig(audio=Path("audio.wav"), output=Path("out.mp4"))
    cfg = replace(Config(), files=files)
    return replace(cfg, **{k: replace(getattr(cfg, k), **v) for k, v in sections.items()})


def filter_graph(cfg):
    cmd = build_render_cmd(cfg, FRAME, FFMPEG)
    return cmd[cmd.index("-filter_complex") + 1]


def test_default_command_matches_the_reference():
    graph = (
        "[1:a]aformat=channel_layouts=mono,aresample=43000,"
        "showwaves=s=1720x140:mode=cline:rate=25:colors=0xFFFFFF@1.0:draw=full[w];"
        "[0:v]loop=loop=-1:size=1[bg];"
        "[bg][w]overlay=100:880:shortest=1,format=yuv420p[v]"
    )
    expected = (
        "ffmpeg -y -hide_banner -nostats -progress pipe:1 "
        "-framerate 25 -i frame.png -i audio.wav "
        f"-filter_complex {graph} -map [v] -map 1:a "
        "-c:v libx264 -preset veryfast -crf 20 -c:a aac -b:a 256k "
        "-shortest -movflags +faststart -f mp4 out.part.mp4"
    )
    assert build_render_cmd(make(), FRAME, FFMPEG) == expected.split(" ")


def test_fragment_options_apply_to_the_audio_input():
    cmd = build_render_cmd(make(), FRAME, FFMPEG, start=0, duration=15)
    audio = cmd.index("audio.wav")
    assert cmd[audio - 5 : audio] == ["-ss", "0", "-t", "15", "-i"]


def test_settings_reach_the_command():
    cfg = make(
        wave={"color": "#FFCC00", "opacity": 55, "mode": "p2p", "mono": False},
        video={"fps": 30, "preset": "medium", "crf": 18, "audio_kbps": 128},
    )
    cmd = " ".join(build_render_cmd(cfg, FRAME, FFMPEG))
    for part in ("-framerate 30", "-preset medium", "-crf 18", "-b:a 128k"):
        assert part in cmd
    assert (
        "[1:a]aresample=51600,showwaves=s=1720x140:mode=p2p:rate=30:colors=0xFFCC00@0.55:draw=full[w]"
        in cmd
    )


def test_gain_applies_to_the_wave_only():
    cmd = build_render_cmd(make(wave={"gain": 350}), FRAME, FFMPEG)
    assert "aresample=43000,volume=3.5,showwaves=" in cmd[cmd.index("-filter_complex") + 1]
    assert cmd[cmd.index("[v]") + 1 : cmd.index("[v]") + 3] == ["-map", "1:a"]


def test_geometry_scales_with_resolution():
    graph = filter_graph(make(video={"resolution": "1280x720"}))
    assert "s=1147x93:" in graph
    assert "overlay=67:587:" in graph


@pytest.mark.parametrize(
    "title, name",
    [
        ("#4 Про те, яким був\n2026 рік", "4-про-те-яким-був-2026-рік.mp4"),
        ("  ?! ", "Випуск 4.mp4"),
        ("a/b\\c:d", "a-b-c-d.mp4"),
        ("щ" * 300, "щ" * 100 + ".mp4"),
    ],
)
def test_default_output_name(title, name):
    folder = Path("Мій подкаст")
    cfg = replace(
        make(text={"episode": TextBlock(text=title)}),
        files=FilesConfig(audio=folder / "Випуск 4.wav"),
    )
    assert output_path(cfg) == folder / name


def test_audio_is_required():
    with pytest.raises(RenderError, match="audio_not_set"):
        output_path(Config())
    with pytest.raises(RenderError, match="audio_not_set"):
        build_render_cmd(Config(), FRAME, FFMPEG)


def test_format_command_quotes_for_the_shell():
    cmd = ["C:\\a b\\ffmpeg.exe", "-map", "[v]", "п\u2019ять $x.wav", "it's"]
    assert format_command(cmd, "win32") == (
        "& 'C:\\a b\\ffmpeg.exe' -map '[v]' 'п\u2019\u2019ять $x.wav' 'it''s'"
    )
    assert format_command(["a b", "[v]"], "darwin") == "'a b' '[v]'"
