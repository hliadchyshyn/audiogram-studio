# Third-party notices

Audiogram Studio itself is distributed under the MIT License (see `LICENSE`).
The built applications also contain the components below. The full texts of the GPL and LGPL are in the `licenses` folder of the application (`packaging/licenses` in the repository).

## FFmpeg

- License: GNU General Public License, version 3 or later (`licenses/GPL-3.0.txt`).
- The application contains the unmodified executable from the `imageio-ffmpeg` package and runs it as a separate process. The build includes x264, x265 and other libraries; run the executable with `-version` to see its exact version and configuration.
- Source code: <https://ffmpeg.org/download.html>, <https://git.ffmpeg.org/ffmpeg.git>
- x264 source code: <https://code.videolan.org/videolan/x264>
- x265 source code: <https://bitbucket.org/multicoreware/x265_git>
- Origin of the executables: <https://github.com/imageio/imageio-binaries/tree/master/ffmpeg>

## Qt and PySide6

- License: GNU Lesser General Public License, version 3 (`licenses/LGPL-3.0.txt`).
- Qt and PySide6 (with Shiboken) are unmodified and dynamically linked. They are separate files in the application folder and can be replaced with other compatible builds.
- Qt source code: <https://download.qt.io/official_releases/qt/>
- PySide6 source code: <https://code.qt.io/cgit/pyside/pyside-setup.git/>

## Inter

- License: SIL Open Font License 1.1 (`assets/fonts/OFL.txt`).
- Source: <https://github.com/rsms/inter>

## Other components

| Component | License | Source code |
|---|---|---|
| Python | PSF License | <https://github.com/python/cpython> |
| Pillow | MIT-CMU | <https://github.com/python-pillow/Pillow> |
| imageio-ffmpeg | BSD 2-Clause | <https://github.com/imageio/imageio-ffmpeg> |
| PyInstaller bootloader | GPL 2.0 or later with an exception for built applications | <https://github.com/pyinstaller/pyinstaller> |
