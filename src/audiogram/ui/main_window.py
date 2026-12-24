"""The main window: connects the settings, the preview and the render panel."""

import os
import sys
from contextlib import suppress
from functools import partial
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QSettings, QStandardPaths, Qt, QTimer, QTranslator
from PySide6.QtGui import QActionGroup, QCloseEvent, QIcon
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QSplitter, QVBoxLayout, QWidget

from audiogram.config import (
    Config,
    ConfigError,
    apply_preset,
    get_value,
    keep_wave_in_frame,
    load,
    save,
    validate,
    with_value,
    without_episode,
)
from audiogram.errors import AudiogramError
from audiogram.ffmpeg_cmd import output_path
from audiogram.ffmpeg_locate import locate_ffmpeg
from audiogram.frame import render_frame
from audiogram.i18n import LANGUAGES, error_text, language, set_language, tr, warnings_text
from audiogram.layout import ASSETS_DIR
from audiogram.probe import probe_duration
from audiogram.runner import check_output
from audiogram.ui import dialogs
from audiogram.ui.preview import Preview
from audiogram.ui.render_panel import RenderPanel, format_time
from audiogram.ui.tabs import SettingsTabs
from audiogram.ui.tasks import Task

PROJECT_SUFFIX = ".audiogram.json"
PRESET_SUFFIX = ".preset.json"


class MainWindow(QMainWindow):
    def __init__(self, data_dir: Path) -> None:
        super().__init__()
        self._last = data_dir / "last.audiogram.json"
        self._settings = QSettings(str(data_dir / "settings.ini"), QSettings.Format.IniFormat)
        self._probes: list[Task] = []
        self._latest_probe: Task | None = None
        self.cfg = Config()
        self._translator = QTranslator(self)
        self._apply_language(str(self._settings.value("language", "uk")))
        self._build()
        self.resize(1360, 800)
        self._restore()

    def _build(self) -> None:
        """Create the content. Called again when the language changes."""
        self.tabs = SettingsTabs()
        self.preview = Preview()
        self.panel = RenderPanel()
        self.warnings = QLabel(wordWrap=True)
        self.setWindowTitle(tr("app.title"))
        right = QWidget()
        layout = QVBoxLayout(right)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.preview, 1)
        layout.addWidget(self.warnings)
        splitter = QSplitter(Qt.Orientation.Horizontal, childrenCollapsible=False)
        self.tabs.setMinimumWidth(430)
        splitter.addWidget(self.tabs)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(splitter, 1)
        layout.addWidget(self.panel)
        self.setCentralWidget(central)
        self._build_menu()
        self._connect()

    def _build_menu(self) -> None:
        self.menuBar().clear()
        menu = self.menuBar().addMenu(tr("menu.file"))
        menu.addAction(tr("menu.open_project"), "Ctrl+O", self.open_project)
        menu.addAction(tr("menu.save_project"), "Ctrl+S", self.save_project)
        menu.addSeparator()
        menu.addAction(tr("menu.open_preset"), self.open_preset)
        menu.addAction(tr("menu.save_preset"), self.save_preset)
        menu.addSeparator()
        menu.addAction(tr("menu.quit"), "Ctrl+Q", self.close)
        menu = self.menuBar().addMenu(tr("menu.settings"))
        menu.addAction(tr("menu.choose_ffmpeg"), self.choose_ffmpeg)
        menu.addAction(tr("menu.bundled_ffmpeg"), self.use_bundled_ffmpeg)
        menu.addSeparator()
        languages = menu.addMenu(tr("menu.language"))
        group = QActionGroup(languages)  # exactly one language is checked
        for code, name in LANGUAGES.items():
            action = languages.addAction(name)
            action.setCheckable(True)
            group.addAction(action)
            action.setChecked(code == language())
            # Later, because changing the language deletes this menu.
            change = partial(self.change_language, code)
            action.triggered.connect(lambda _, change=change: QTimer.singleShot(0, change))
        menu.aboutToShow.connect(lambda: languages.setEnabled(not self.panel.running))

    def _connect(self) -> None:
        self.tabs.changed.connect(self._on_changed)
        self.preview.rendered.connect(lambda found: self._show_warnings(warnings_text(found)))
        self.preview.failed.connect(lambda error: self._show_warnings(error_text(error)))
        self.panel.create_requested.connect(self.create_video)
        self.panel.test_requested.connect(self.test_render)
        self.panel.save_frame_requested.connect(self.save_frame)

    # Language

    def change_language(self, code: str) -> None:
        # Rebuilding the window would lose a running render.
        if code == language() or self.panel.running:
            return
        self._settings.setValue("language", code)
        self._apply_language(code)
        self.preview.stop()
        tabs, preview, panel = self.tabs, self.preview, self.panel
        self._build()
        self.tabs.setCurrentIndex(tabs.currentIndex())
        self.preview.adopt(preview)
        self.panel.adopt(panel)
        self.set_config(self.cfg)

    def _apply_language(self, code: str) -> None:
        set_language(code)
        # Standard buttons such as Yes and No. Qt itself is in English.
        QApplication.removeTranslator(self._translator)
        folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        if language() != "en" and self._translator.load(f"qtbase_{language()}", folder):
            QApplication.installTranslator(self._translator)

    # Settings

    def set_config(self, cfg: Config) -> None:
        self.cfg = self.tabs.set_config(cfg)
        self._refresh()
        self._probe_audio()

    def _on_changed(self, path: str, value: object) -> None:
        self.cfg = with_value(self.cfg, path, value)
        if path.startswith("wave."):
            self.cfg = keep_wave_in_frame(self.cfg)
            for position in ("wave.x", "wave.y"):
                if self.tabs.editors[position].value() != get_value(self.cfg, position):
                    self.tabs.editors[position].set_value(get_value(self.cfg, position))
        self._refresh()
        if path == "files.audio":
            self._probe_audio()

    def _refresh(self) -> None:
        has_audio = self.cfg.files.audio is not None
        default = output_path(self.cfg).name if has_audio else tr("editor.not_set")
        self.tabs.set_default_output(default)
        if problems := validate(self.cfg):
            self.warnings.setText(warnings_text(problems))
        else:
            self.preview.request(self.cfg)

    def _show_warnings(self, text: str) -> None:
        """Show what the preview reports, unless newer settings are invalid."""
        if not validate(self.cfg):
            self.warnings.setText(text)

    def _restore(self) -> None:
        cfg = Config()
        try:
            cfg, warnings = load(self._last)
            self.panel.show_status(warnings_text(warnings))
        except FileNotFoundError:
            pass  # the first start
        except (OSError, ConfigError) as error:
            self.panel.show_status(error_text(error))
            with suppress(OSError):  # keep the old settings, closing the window writes new ones
                self._last.replace(self._last.with_name(self._last.name + ".bak"))
        self.set_config(cfg)

    def _remember(self) -> None:
        try:
            self._last.parent.mkdir(parents=True, exist_ok=True)
            save(self.cfg, self._last)
        except OSError as error:
            self.panel.show_status(error_text(error))

    # Audio duration

    def _probe_audio(self) -> None:
        self._latest_probe = None
        self.tabs.audio_info.clear()
        audio, ffmpeg = self.cfg.files.audio, self._ffmpeg()
        if audio is None:
            return
        task = Task(self)
        self._probes.append(task)
        self._latest_probe = task

        def show(text: str) -> None:
            self._probes.remove(task)
            task.deleteLater()
            if task is self._latest_probe:  # another file or ffmpeg may be chosen by now
                self.tabs.audio_info.setText(text)

        task.done.connect(lambda seconds: show(tr("audio.duration", duration=format_time(seconds))))
        task.failed.connect(lambda error: show(error_text(error)))
        task.start(lambda: probe_duration(locate_ffmpeg(ffmpeg), audio))

    def _ffmpeg(self) -> Path | None:
        path = self._settings.value("ffmpeg")
        return Path(path) if path else None

    def choose_ffmpeg(self) -> None:
        if path := dialogs.ask_open(self, tr("filter.any")):
            self._settings.setValue("ffmpeg", str(path))
            self._probe_audio()

    def use_bundled_ffmpeg(self) -> None:
        self._settings.remove("ffmpeg")
        self._probe_audio()

    # Projects and presets

    def open_project(self) -> None:
        if path := dialogs.ask_open(self, tr("filter.project")):
            self._load(path, lambda cfg: cfg)

    def open_preset(self) -> None:
        if path := dialogs.ask_open(self, tr("filter.preset")):
            self._load(path, lambda preset: apply_preset(preset, self.cfg))

    def save_project(self) -> None:
        if path := dialogs.ask_save(self, tr("filter.project"), PROJECT_SUFFIX):
            self._save(self.cfg, path)

    def save_preset(self) -> None:
        if path := dialogs.ask_save(self, tr("filter.preset"), PRESET_SUFFIX):
            self._save(without_episode(self.cfg), path)

    def _load(self, path: Path, change) -> None:
        try:
            cfg, warnings = load(path)
        except (OSError, AudiogramError) as error:
            dialogs.show_error(self, error)
            return
        warnings += validate(cfg)
        self.set_config(change(cfg))
        if warnings:
            dialogs.show_message(self, warnings_text(warnings))

    def _save(self, cfg: Config, path: Path) -> None:
        try:
            save(cfg, path)
        except OSError as error:
            dialogs.show_error(self, error)

    # Rendering

    def create_video(self) -> None:
        if not self._ready():
            return
        output = output_path(self.cfg)
        if output.is_file() and not dialogs.confirm(self, tr("ask.overwrite", path=output)):
            return
        self.panel.start(self.cfg, self._ffmpeg())

    def test_render(self) -> None:
        if self._ready():
            self.panel.start_test(self.cfg, self._ffmpeg())

    def _ready(self) -> bool:
        self._remember()
        if self.cfg.files.audio is None:
            dialogs.show_message(self, tr("error.audio_not_set"))
            return False
        return self._valid()

    def _valid(self) -> bool:
        if validate(self.cfg):
            dialogs.show_message(self, tr("error.invalid_settings"))
            return False
        return True

    def save_frame(self) -> None:
        if not self._valid():
            return
        path = dialogs.ask_save(self, tr("filter.png"), ".png")
        if path is None:
            return
        try:
            check_output(self.cfg, path)
            render_frame(self.cfg)[0].save(path, format="PNG")
        except (OSError, AudiogramError) as error:
            dialogs.show_error(self, error)
        else:
            self.panel.show_status(tr("render.frame_saved", path=path))

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.panel.running and not dialogs.confirm(self, tr("ask.quit")):
            event.ignore()
            return
        self.panel.stop()
        self.preview.stop()
        for task in self._probes:
            task.wait()
        self._remember()
        QApplication.removeTranslator(self._translator)
        event.accept()


def run() -> int:
    app = QApplication(sys.argv[:1])
    app.setApplicationName("AudiogramStudio")
    app.setWindowIcon(QIcon(str(ASSETS_DIR / "icon.png")))
    location = QStandardPaths.StandardLocation.AppConfigLocation
    window = MainWindow(Path(QStandardPaths.writableLocation(location)))
    window.show()
    if "AUDIOGRAM_SMOKE_TEST" in os.environ:  # set by packaging/smoke_test.py
        # exit() instead of quit(): it does not close the window, which would save the settings.
        QTimer.singleShot(2000, lambda: app.exit(0))
    return app.exec()
