# PyInstaller build: `uv run --group build pyinstaller packaging/audiogram.spec`
# The result is dist/AudiogramStudio (a folder), on macOS also dist/AudiogramStudio.app.
import sys
from importlib.metadata import version
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

NAME = "AudiogramStudio"
ROOT = Path(SPECPATH).parent
ICON = str(ROOT / "assets" / "icon.png")  # Pillow converts it to the format of the system

analysis = Analysis(
    [str(ROOT / "src" / "audiogram" / "__main__.py")],
    # The ffmpeg executable is collected by the imageio_ffmpeg hook of PyInstaller.
    datas=[
        (str(ROOT / "assets" / "fonts"), "assets/fonts"),
        (str(ROOT / "LICENSE"), "."),
        (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
        (str(ROOT / "packaging" / "licenses"), "licenses"),
        *copy_metadata("audiogram-studio"),
    ],
)
exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name=NAME,
    icon=ICON,
    console=False,
)
folder = COLLECT(exe, analysis.binaries, analysis.datas, name=NAME)
if sys.platform == "darwin":
    app = BUNDLE(
        folder,
        name=f"{NAME}.app",
        icon=ICON,
        bundle_identifier="io.github.hliadchyshyn.audiogram-studio",
        version=version("audiogram-studio"),
    )
