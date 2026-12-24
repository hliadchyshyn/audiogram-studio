# PyInstaller build: `uv run --group build pyinstaller packaging/audiogram.spec`
# The result is dist/AudiogramStudio (a folder), on macOS also dist/AudiogramStudio.app.
import sys
import sysconfig
from importlib.metadata import version
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

NAME = "AudiogramStudio"
ROOT = Path(SPECPATH).parent
ICON = str(ROOT / "assets" / "icon.png")  # Pillow converts it to the format of the system

python_folders = (Path(sys.base_prefix), Path(sysconfig.get_path("stdlib")))
python_license = next(p for f in python_folders if (p := f / "LICENSE.txt").exists())

analysis = Analysis(
    [str(ROOT / "src" / "audiogram" / "__main__.py")],
    # The ffmpeg executable is collected by the imageio_ffmpeg hook of PyInstaller.
    datas=[
        (str(ROOT / "assets" / "fonts"), "assets/fonts"),
        (ICON, "assets"),
        (str(ROOT / "LICENSE"), "."),
        (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
        (str(ROOT / "packaging" / "licenses"), "licenses"),
        (str(python_license), "licenses/python"),
        # The metadata of these packages contains their license texts.
        *copy_metadata("audiogram-studio"),
        *copy_metadata("imageio-ffmpeg"),
        *copy_metadata("pillow"),
    ],
)


def without_gpl_qt(entries):
    """Drop the Qt Virtual Keyboard: it is not used, and its license is the GPL, not the LGPL."""
    return [entry for entry in entries if "virtualkeyboard" not in entry[0].lower()]


analysis.binaries = without_gpl_qt(analysis.binaries)
analysis.datas = without_gpl_qt(analysis.datas)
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
