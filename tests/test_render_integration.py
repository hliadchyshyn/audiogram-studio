"""Tests that run the real ffmpeg."""

import json
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image

from audiogram import ffmpeg_locate, runner
from audiogram.__main__ import main
from audiogram.config import Config, FilesConfig
from audiogram.errors import RenderError
from audiogram.ffmpeg_locate import locate_ffmpeg
from audiogram.probe import probe_duration
from audiogram.runner import RenderJob, prepare

FFMPEG = locate_ffmpeg()


def ffmpeg(*args) -> None:
    subprocess.run([FFMPEG, "-y", "-v", "error", *map(str, args)], check=True)


@pytest.fixture(autouse=True)
def renders(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "журнали рендерів"
    monkeypatch.setattr(runner, "renders_dir", lambda: folder)
    return folder


@pytest.fixture
def folder(tmp_path) -> Path:
    path = tmp_path / "Мій подкаст, п\u2019ятий"
    path.mkdir()
    return path


def make(folder: Path, seconds: int = 5, rate: int = 44100) -> Config:
    audio = folder / "Випуск 4.wav"
    ffmpeg("-f", "lavfi", "-i", f"sine=duration={seconds}:sample_rate={rate}", audio)
    cfg = Config()
    return replace(
        cfg,
        files=FilesConfig(audio=audio, output=folder / "Моє відео.mp4"),
        background=replace(cfg.background, mode="color", color="#000000"),
        video=replace(cfg.video, preset="ultrafast"),
    )


def names(folder: Path) -> set[str]:
    return {path.name for path in folder.iterdir()}


def test_render_makes_a_video_with_a_wave(folder, renders):
    cfg = make(folder)
    cfg = replace(cfg, wave=replace(cfg.wave, color="#FFCC00", opacity=50))
    progress = []
    plan = prepare(cfg, FFMPEG)
    assert RenderJob(plan).run(progress.append) == cfg.files.output
    assert names(folder) == {"Випуск 4.wav", "Моє відео.mp4"}
    assert probe_duration(FFMPEG, cfg.files.output) == pytest.approx(5, abs=0.2)
    assert progress == sorted(progress)
    assert progress[-1] == pytest.approx(1, abs=0.05)
    log = plan.log.read_text(encoding="utf-8")
    assert "Випуск 4.wav" in log.splitlines()[0]
    assert "libx264" in log.split("\n\n", 1)[1]

    picture = folder / "frame.png"
    ffmpeg("-ss", "2", "-i", cfg.files.output, "-frames:v", "1", picture)
    with Image.open(picture) as image:
        assert image.size == (1920, 1080)
        colors = [image.convert("RGB").getpixel((x, 950)) for x in range(940, 980)]
        assert max(colors) == pytest.approx((127, 102, 0), abs=12)
        wave = image.convert("L").point(lambda v: 255 if v > 50 else 0).getbbox()
    assert wave[0] >= 98 and wave[2] <= 1822 and wave[2] - wave[0] > 1500
    assert wave[1] >= 878 and wave[3] <= 1022


def test_wave_fills_its_width_for_low_sample_rate_and_high_fps(folder):
    cfg = make(folder, seconds=2, rate=8000)
    cfg = replace(cfg, video=replace(cfg.video, fps=30))
    RenderJob(prepare(cfg, FFMPEG)).run()
    picture = folder / "frame.png"
    ffmpeg("-ss", "1", "-i", cfg.files.output, "-frames:v", "1", picture)
    with Image.open(picture) as image:
        wave = image.convert("L").point(lambda v: 255 if v > 128 else 0).getbbox()
    assert wave[0] <= 110 and wave[2] >= 1810


def test_gain_makes_the_wave_taller(folder):
    heights = []
    for gain in (100, 400, 1000):
        cfg = make(folder, seconds=2)
        cfg = replace(cfg, wave=replace(cfg.wave, gain=gain))
        RenderJob(prepare(cfg, FFMPEG)).run()
        picture = folder / "frame.png"
        ffmpeg("-ss", "1", "-i", cfg.files.output, "-frames:v", "1", picture)
        with Image.open(picture) as image:
            box = image.convert("L").point(lambda v: 255 if v > 128 else 0).getbbox()
        heights.append(box[3] - box[1])
    # The sine has 1/8 of the full volume, the wave is 140 pixels high.
    assert heights == pytest.approx([17, 70, 140], abs=4)


def test_fragment(folder):
    cfg = make(folder)
    plan = prepare(cfg, FFMPEG, start=3.5, duration=1)
    assert plan.seconds == 1
    RenderJob(plan).run()
    assert probe_duration(FFMPEG, cfg.files.output) == pytest.approx(1, abs=0.2)
    assert prepare(cfg, FFMPEG, start=4, duration=15).seconds == pytest.approx(1, abs=0.1)
    for empty in ({"start": 60}, {"duration": 0}):
        with pytest.raises(RenderError, match="empty_fragment"):
            prepare(cfg, FFMPEG, **empty)


def test_cancel_removes_the_part_file_and_keeps_the_old_video(folder):
    cfg = make(folder, seconds=600, rate=8000)
    cfg.files.output.write_bytes(b"old")
    job = RenderJob(prepare(cfg, FFMPEG))
    seen = []

    def cancel(fraction):
        seen.append(job.plan.part.exists())
        job.cancel()

    with pytest.raises(RenderError, match="cancelled"):
        job.run(cancel)
    assert seen[0]
    assert names(folder) == {"Випуск 4.wav", "Моє відео.mp4"}
    assert cfg.files.output.read_bytes() == b"old"


def test_cancel_before_start(folder):
    job = RenderJob(prepare(make(folder), FFMPEG))
    job.cancel()
    with pytest.raises(RenderError, match="cancelled"):
        job.run()
    assert names(folder) == {"Випуск 4.wav"}


def test_interrupt_removes_the_part_file(folder):
    def interrupt(fraction):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        RenderJob(prepare(make(folder, seconds=600, rate=8000), FFMPEG)).run(interrupt)
    assert names(folder) == {"Випуск 4.wav"}


def test_ffmpeg_failure_is_reported_with_the_log(folder):
    cfg = make(folder)
    plan = prepare(cfg, FFMPEG)
    cfg.files.audio.unlink()
    with pytest.raises(RenderError, match="No such file") as error:
        RenderJob(plan).run()
    assert error.value.code == "ffmpeg_failed"
    assert names(folder) == set()


def test_full_disk_has_its_own_code(tmp_path):
    log = tmp_path / "x.log"
    log.write_text("av_interleaved_write_frame(): No space left on device", encoding="utf-8")
    assert runner._failure(log).code == "disk_full"


def test_finished_video_is_kept_when_the_output_is_locked(folder, monkeypatch):
    plan = prepare(make(folder), FFMPEG, duration=1)

    def locked(self, target):
        raise PermissionError("in use")

    (folder / "Моє відео (2).mp4").write_bytes(b"other")
    monkeypatch.setattr(Path, "replace", locked)
    with pytest.raises(RenderError) as error:
        RenderJob(plan).run()
    kept = folder / "Моє відео (3).mp4"
    assert (error.value.code, error.value.detail) == ("output_locked", str(kept))
    assert not plan.part.exists()
    assert probe_duration(FFMPEG, kept) == pytest.approx(1, abs=0.2)


def test_output_must_not_replace_a_source_or_a_folder(folder):
    cfg = make(folder)
    for output, code in ((cfg.files.audio, "output_is_source"), (folder, "output_is_folder")):
        with pytest.raises(RenderError, match=code):
            prepare(replace(cfg, files=replace(cfg.files, output=output)), FFMPEG)


def test_probe_rejects_files_without_audio(folder):
    text, picture = folder / "text.wav", folder / "picture.png"
    text.write_text("not audio", encoding="utf-8")
    Image.new("RGB", (8, 8)).save(picture)
    for path in (text, picture, folder / "немає.wav"):
        with pytest.raises(RenderError, match="audio_unreadable"):
            probe_duration(FFMPEG, path)


def test_locate_order(tmp_path, monkeypatch):
    def missing():
        raise RuntimeError

    assert locate_ffmpeg(FFMPEG) == FFMPEG
    with pytest.raises(RenderError, match="ffmpeg_not_found"):
        locate_ffmpeg(tmp_path / "ffmpeg")
    monkeypatch.setattr(ffmpeg_locate.imageio_ffmpeg, "get_ffmpeg_exe", missing)
    monkeypatch.setattr(shutil, "which", lambda name: "/bin/ffmpeg")
    assert locate_ffmpeg() == Path("/bin/ffmpeg")
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(RenderError, match="ffmpeg_not_found"):
        locate_ffmpeg()


@pytest.fixture
def project(folder) -> Path:
    make(folder, seconds=2)
    path = folder / "проєкт.json"
    data = {
        "files": {"audio": "Випуск 4.wav"},
        "text": {"episode": {"text": "Назва"}},
        "background": {"mode": "color"},
        "video": {"preset": "ultrafast"},
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_cli_render(project, folder):
    assert main(["render", str(project)]) == 0
    assert probe_duration(FFMPEG, folder / "назва.mp4") == pytest.approx(2, abs=0.2)
    fragment = folder / "тест.mp4"
    assert main(["render", str(project), "-o", str(fragment), "--start", "1"]) == 0
    assert probe_duration(FFMPEG, fragment) == pytest.approx(1, abs=0.2)
    for bad in ("nan", "-1", "x"):
        with pytest.raises(SystemExit):
            main(["render", str(project), "--start", bad])


@pytest.mark.parametrize("command", ["frame", "render"])
def test_cli_does_not_overwrite_the_project_or_the_audio(project, folder, command, capsys):
    for source in (project, folder / "Випуск 4.wav"):
        before = source.read_bytes()
        assert main([command, str(project), "-o", str(source)]) == 1
        assert "output_is_source" in capsys.readouterr().err
        assert source.read_bytes() == before


def test_printed_command_can_be_pasted_into_a_terminal(project, folder, capsys):
    assert main(["print-cmd", str(project)]) == 0
    assert not (folder / "назва.part.mp4").exists()
    command = capsys.readouterr().out.strip()
    windows = ["powershell", "-NoProfile", "-Command"]
    shell = windows if sys.platform == "win32" else ["sh", "-c"]
    subprocess.run([*shell, command], check=True, capture_output=True)
    assert probe_duration(FFMPEG, folder / "назва.part.mp4") == pytest.approx(2, abs=0.2)
