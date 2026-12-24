"""The acceptance scenario of the window, with real ffmpeg and replaced dialogs."""

import re
import subprocess
import sys
import threading
import time
from dataclasses import fields, is_dataclass, replace
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QCoreApplication, QPoint
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSlider, QSpinBox

from audiogram import i18n, runner
from audiogram.config import Config, get_value, load, validate, with_value
from audiogram.ffmpeg_locate import locate_ffmpeg
from audiogram.probe import probe_duration
from audiogram.ui import dialogs
from audiogram.ui.main_window import MainWindow
from audiogram.ui.render_panel import format_time

FFMPEG = locate_ffmpeg()
SOURCES = Path(i18n.__file__).parent


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def shown(monkeypatch) -> list:
    """Errors and messages shown to the user; every question is answered with yes."""
    items = []
    monkeypatch.setattr(dialogs, "show_error", lambda parent, error: items.append(error))
    monkeypatch.setattr(dialogs, "show_message", lambda parent, text: items.append(text))
    monkeypatch.setattr(dialogs, "confirm", lambda parent, text: True)
    return items


@pytest.fixture
def window(app, tmp_path, monkeypatch, shown):
    monkeypatch.setattr(runner, "renders_dir", lambda: tmp_path / "renders")
    window = MainWindow(tmp_path / "дані")
    window.show()
    yield window
    i18n.set_language("uk")
    # Shown by pytest when the test fails.
    print("status:", ascii(window.panel.status.text()), "progress:", window.panel.progress.value())
    window.close()
    print("log:", ascii(window.panel.log.toPlainText()[-3000:]))


def wait(condition, seconds: float = 20) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        QApplication.processEvents()
        time.sleep(0.01)


def edit(window, path, value) -> None:
    """Change a value the way an editor does it."""
    editor = window.tabs.editors[path]
    editor.set_value(value)
    editor.changed.emit(editor.value())


def choose(monkeypatch, path) -> None:
    monkeypatch.setattr(dialogs, "ask_open", lambda *args: path)
    monkeypatch.setattr(dialogs, "ask_save", lambda *args: path)


def fill(window, folder: Path, seconds: int, rate: int = 44100) -> None:
    folder.mkdir()
    audio, cover = folder / "Випуск 4.wav", folder / "обкладинка.png"
    source = f"sine=duration={seconds}:sample_rate={rate}"
    subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", source, audio], check=True)
    Image.new("RGB", (100, 100), "#336699").save(cover)
    edit(window, "files.audio", audio)
    edit(window, "files.cover", cover)
    edit(window, "text.episode.text", "Назва")
    edit(window, "video.preset", "ultrafast")


def paths(section=None, prefix=""):
    for item in fields(section or Config()):
        value = getattr(section or Config(), item.name)
        if is_dataclass(value):
            yield from paths(value, f"{prefix}{item.name}.")
        elif item.name != "schema_version":
            yield prefix + item.name


def test_every_field_has_an_editor_and_a_label(window):
    assert set(window.tabs.editors) == set(paths())
    for path in paths():
        assert i18n.field_label(path) != path
        assert window.tabs.editors[path].value() == get_value(Config(), path)


def test_every_code_has_a_text():
    source = "".join(p.read_text(encoding="utf-8") for p in SOURCES.glob("*.py"))
    warnings = set(re.findall(r'ConfigWarning\(\s*"(\w+)"', source))
    errors = set(re.findall(r'(?:ConfigError|RenderError)\(\s*"(\w+)"', source))
    errors |= set(re.findall(r'code = "(\w+)"', source))
    assert len(warnings) > 5 and len(errors) > 5
    assert i18n.EN.keys() == i18n.UK.keys()
    for key, text in i18n.UK.items():
        assert re.findall(r"{\w+}", text) == re.findall(r"{\w+}", i18n.EN[key]), key
    assert {f"warning.{code}" for code in warnings} <= i18n.UK.keys()
    assert {f"error.{code}" for code in errors} <= i18n.UK.keys()


def test_logic_does_not_import_qt():
    modules = [p.stem for p in SOURCES.glob("*.py") if p.stem != "__init__"]
    code = f"import sys, {', '.join(f'audiogram.{m}' for m in modules)}\n"
    code += "assert not [m for m in sys.modules if m.startswith('PySide6')]"
    subprocess.run([sys.executable, "-c", code], check=True)


def test_preview_follows_changes_and_shows_warnings(window):
    wait(lambda: window.preview.image is not None)
    assert "Обкладинка: файл не обрано" in window.warnings.text()
    edit(window, "background.mode", "color")
    edit(window, "background.color", "#FF0000")
    wait(lambda: window.preview.image.pixelColor(5, 5).name() == "#ff0000")
    edit(window, "text.hosts.text", "Ігор і Оля " * 30)
    wait(lambda: "текст не влазить" in window.warnings.text())


def test_sample_wave_uses_the_chosen_color(window):
    edit(window, "background.mode", "color")
    edit(window, "wave.color", "#FFCC00")
    wait(lambda: window.preview.image is not None)
    for mode in ("cline", "line", "p2p", "point"):
        edit(window, "wave.mode", mode)
        window.preview.resize(1920, 1080)
        image = window.preview.grab().toImage()
        colors = {image.pixelColor(x, y).name() for x in range(200, 400) for y in range(930, 970)}
        assert any(int(c[1:3], 16) > 150 and int(c[5:], 16) < 60 for c in colors), mode


def test_invalid_geometry_blocks_rendering(window, tmp_path, shown):
    fill(window, tmp_path / "Мій подкаст", seconds=1)
    edit(window, "cover.y", 900)
    assert "Обкладинка: виходить за межі кадру" in window.warnings.text()
    window.panel.create_button.click()
    assert shown == [i18n.tr("error.invalid_settings")]
    assert not window.panel.running


def test_create_video(window, tmp_path, shown, monkeypatch):
    folder = tmp_path / "Мій подкаст"
    window.panel.create_button.click()
    assert shown == [i18n.tr("error.audio_not_set")]
    fill(window, folder, seconds=3)
    wait(lambda: window.tabs.audio_info.text() == "Тривалість: 0:03")
    window.panel.create_button.click()
    assert window.panel.running and not window.panel.create_button.isEnabled()
    wait(lambda: not window.panel.running)
    assert len(shown) == 1
    assert probe_duration(FFMPEG, folder / "назва.mp4") == pytest.approx(3, abs=0.2)
    assert window.panel.open_button.isVisible()
    assert "libx264" in window.panel.log.toPlainText()
    window.panel.copy_button.click()
    command = QGuiApplication.clipboard().text()
    assert command and window.panel.log.toPlainText().startswith(command)


def test_test_render_opens_a_short_video(window, tmp_path, monkeypatch, shown):
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", opened.append)
    monkeypatch.setattr("tempfile.gettempdir", lambda: str(tmp_path))
    fill(window, tmp_path / "Мій подкаст", seconds=20)
    edit(window, "video.test_start", 2)
    window.panel.test_button.click()
    wait(lambda: not window.panel.running)
    assert shown == []
    (url,) = opened
    assert probe_duration(FFMPEG, Path(url.toLocalFile())) == pytest.approx(15, abs=0.2)
    assert window.cfg.files.output is None


def test_cancel(window, tmp_path, shown):
    folder = tmp_path / "Мій подкаст"
    fill(window, folder, seconds=600, rate=8000)
    window.panel.create_button.click()
    wait(lambda: window.panel.progress.value() > 0)
    window.panel.cancel_button.click()
    wait(lambda: not window.panel.running)
    assert shown == []
    assert window.panel.status.text() == "Рендер скасовано."
    assert {p.name for p in folder.iterdir()} == {"Випуск 4.wav", "обкладинка.png"}


def test_closing_stops_the_render_and_settings_are_restored(window, tmp_path, monkeypatch):
    folder = tmp_path / "Мій подкаст"
    fill(window, folder, seconds=600, rate=8000)
    edit(window, "wave.color", "#FFCC00")
    window.panel.create_button.click()
    wait(lambda: window.panel.progress.value() > 0)
    monkeypatch.setattr(dialogs, "confirm", lambda parent, text: False)
    assert not window.close()
    assert window.panel.running
    monkeypatch.setattr(dialogs, "confirm", lambda parent, text: True)
    assert window.close()
    assert not list(folder.glob("*.mp4"))
    again = MainWindow(tmp_path / "дані")
    assert again.cfg == window.cfg
    assert again.tabs.editors["wave.color"].value() == "#FFCC00"
    again.close()


def test_language_switch_keeps_the_settings_and_is_remembered(window, tmp_path):
    fill(window, tmp_path / "Мій подкаст", seconds=1)
    before = window.cfg
    (menu,) = [a.menu() for a in window.menuBar().actions() if a.text() == "Налаштування"]
    (languages,) = [a.menu() for a in menu.actions() if a.menu()]
    (english,) = [a for a in languages.actions() if a.text() == "English"]
    english.trigger()
    wait(lambda: window.panel.create_button.text() == "Create video")
    assert window.cfg == before
    assert window.tabs.editors["text.episode.text"].value() == "Назва"
    wait(lambda: window.tabs.audio_info.text() == "Duration: 0:01")
    wait(lambda: window.preview.image is not None)
    assert QCoreApplication.translate("QPlatformTheme", "&Yes") == "&Yes"
    window.panel.create_button.click()
    window.change_language("uk")
    assert window.panel.create_button.text() == "Create video"  # not during a render
    wait(lambda: not window.panel.running)
    window.close()

    again = MainWindow(tmp_path / "дані")
    assert again.panel.create_button.text() == "Create video"
    again.change_language("uk")
    assert again.panel.create_button.text() == "Створити відео"
    assert QCoreApplication.translate("QPlatformTheme", "&Yes") == "Т&ак"
    again.close()


def test_language_switch_keeps_the_result_and_the_view(window, tmp_path):
    fill(window, tmp_path / "Мій подкаст", seconds=1)
    window.panel.create_button.click()
    wait(lambda: not window.panel.running)
    window.panel.log_toggle.click()
    window.tabs.setCurrentIndex(4)
    wait(lambda: window.preview.image is not None)
    edit(window, "cover.y", 900)  # invalid, so the preview is not drawn again
    log, panel = window.panel.log.toPlainText(), window.panel
    window.change_language("uk")
    assert window.panel is panel  # the same language changes nothing
    window.change_language("en")
    QApplication.processEvents()
    assert window.panel is not panel
    assert window.panel.log.toPlainText() == log != ""
    assert window.panel.log.isVisible() and window.panel.open_button.isVisible()
    assert window.panel.copy_button.isEnabled()
    assert window.tabs.currentIndex() == 4
    assert window.preview.image is not None


def test_projects_and_presets(window, tmp_path, monkeypatch, shown):
    project, preset = tmp_path / "Проєкт.audiogram.json", tmp_path / "Стиль.preset.json"
    edit(window, "text.episode.text", "Перший")
    edit(window, "text.hosts.text", "Ведучі")
    edit(window, "wave.color", "#FFCC00")
    saved = window.cfg
    choose(monkeypatch, project)
    window.save_project()
    choose(monkeypatch, preset)
    window.save_preset()
    assert load(preset)[0].text.episode.text == ""

    window.set_config(with_value(Config(), "text.episode.text", "Другий"))
    window.open_preset()
    assert window.cfg == with_value(saved, "text.episode.text", "Другий")
    choose(monkeypatch, project)
    window.open_project()
    assert window.cfg == saved
    assert shown == []


def test_bad_project_is_reported_and_values_are_corrected(window, tmp_path, monkeypatch, shown):
    path = tmp_path / "p.audiogram.json"
    choose(monkeypatch, path)
    path.write_text("{", encoding="utf-8")
    window.open_project()
    assert i18n.error_text(shown.pop()) == i18n.tr("error.invalid_json")
    path.write_text('{"video": {"crf": 99, "fps": 7}, "wave": {"color": "x"}}', encoding="utf-8")
    window.open_project()
    assert "значення поза межами" in shown.pop()
    assert (window.cfg.video.crf, window.cfg.video.fps, window.cfg.wave.color) == (
        28,
        24,
        "#FFFFFF",
    )


def test_wheel_does_not_change_values(window):
    before = window.cfg
    for index, path in ((4, "wave.width"), (4, "wave.mode"), (5, "video.test_start")):
        window.tabs.setCurrentIndex(index)
        QApplication.processEvents()
        editor = window.tabs.editors[path].focusProxy()
        center = editor.rect().center()
        QTest.wheelEvent(window.windowHandle(), editor.mapTo(window, center), QPoint(0, -120))
        QApplication.processEvents()
        assert not editor.hasFocus()
    assert window.cfg == before


def test_late_preview_does_not_hide_invalid_settings(window):
    edit(window, "cover.y", 101)
    window.preview._start()
    edit(window, "cover.y", 900)
    rendered = []
    window.preview.rendered.connect(rendered.append)
    wait(lambda: rendered)
    assert "виходить за межі кадру" in window.warnings.text()


def test_title_keeps_non_breaking_spaces_and_line_breaks(window):
    cfg = with_value(Config(), "text.episode.text", "у\u00a02026\nроці")
    window.set_config(cfg)
    assert window.cfg == cfg


def test_slider_and_number_follow_each_other(window):
    editor = window.tabs.editors["background.darken"]
    slider, number = editor.findChild(QSlider), editor.findChild(QSpinBox)
    slider.setValue(70)
    assert (number.value(), window.cfg.background.darken) == (70, 70)
    number.setValue(20)
    assert (slider.value(), window.cfg.background.darken) == (20, 20)
    window.set_config(Config())
    assert (slider.value(), number.value()) == (45, 45)


def test_bigger_wave_moves_into_the_frame(window):
    edit(window, "wave.height", 280)
    edit(window, "wave.width", 1900)
    assert (window.cfg.wave.x, window.cfg.wave.y) == (20, 800)
    assert window.tabs.editors["wave.x"].value() == 20
    assert window.tabs.editors["wave.y"].value() == 800
    edit(window, "wave.y", 1000)
    assert window.tabs.editors["wave.y"].value() == window.cfg.wave.y == 800
    assert validate(window.cfg) == []


def test_huge_and_negative_numbers_are_clamped(window):
    cfg = with_value(Config(), "wave.width", 10**20)
    window.set_config(with_value(cfg, "video.test_start", -5))
    assert (window.cfg.wave.width, window.cfg.video.test_start) == (1920, 0)


def test_broken_ffmpeg_is_named_and_can_be_reset(window, tmp_path, monkeypatch):
    fill(window, tmp_path / "Мій подкаст", seconds=1)
    broken = tmp_path / "ffmpeg.exe"
    broken.write_text("not a program", encoding="utf-8")
    choose(monkeypatch, broken)
    window.choose_ffmpeg()
    wait(lambda: "ffmpeg не знайдено" in window.tabs.audio_info.text())
    window.use_bundled_ffmpeg()
    wait(lambda: window.tabs.audio_info.text() == "Тривалість: 0:01")


def test_slow_old_probe_does_not_replace_the_new_result(window, tmp_path, monkeypatch):
    release = threading.Event()

    def probe(ffmpeg, audio):
        if audio.name == "old.wav":
            release.wait(10)
            return 1
        return 2

    monkeypatch.setattr("audiogram.ui.main_window.probe_duration", probe)
    edit(window, "files.audio", tmp_path / "old.wav")
    edit(window, "files.audio", tmp_path / "new.wav")
    wait(lambda: window.tabs.audio_info.text() == "Тривалість: 0:02")
    edit(window, "files.audio", tmp_path / "old.wav")
    edit(window, "files.audio", tmp_path / "new.wav")
    release.set()
    wait(lambda: not window._probes)
    assert window.tabs.audio_info.text() == "Тривалість: 0:02"


def test_save_frame(window, tmp_path, monkeypatch, shown):
    choose(monkeypatch, tmp_path / "кадр.png")
    window.panel.frame_button.click()
    with Image.open(tmp_path / "кадр.png") as image:
        assert image.size == (1920, 1080)
    cover = tmp_path / "кадр.png"
    edit(window, "files.cover", cover)
    window.panel.frame_button.click()
    assert shown.pop().code == "output_is_source"


def test_broken_last_settings_do_not_stop_the_start(app, tmp_path, shown):
    (tmp_path / "last.audiogram.json").write_text("{", encoding="utf-8")
    window = MainWindow(tmp_path)
    assert window.cfg == replace(Config())
    assert window.panel.status.text() == i18n.tr("error.invalid_json")
    window.close()
    assert (tmp_path / "last.audiogram.json.bak").read_text(encoding="utf-8") == "{"


def test_format_time():
    assert [format_time(s) for s in (0, 59.6, 754, 5100)] == ["0:00", "1:00", "12:34", "1:25:00"]
