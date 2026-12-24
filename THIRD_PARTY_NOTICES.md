# Third-party notices

Audiogram Studio itself is distributed under the MIT License (see `LICENSE`).
The built applications also contain the components below. The full texts of the GPL and LGPL are in the `licenses` folder of the application (`packaging/licenses` in the repository).

## FFmpeg

- License: GNU General Public License, version 3 or later (`licenses/GPL-3.0.txt`).
- The application contains the unmodified executable from the `imageio-ffmpeg` package and runs it as a separate process. The build includes x264, x265 and other libraries; run the executable with `-version` to see its exact configuration.

| Application | FFmpeg | Built by | Source code |
|---|---|---|---|
| Windows x64 | 9.0.2 (essentials) | gyan.dev, library versions: <https://github.com/GyanD/codexffmpeg/releases/tag/9.0.2> | <https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz> |
| macOS x64 | 9.0.2 (tessus) | <https://evermeet.cx/ffmpeg/> | <https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz> |
| macOS arm64 | 9.0 | see the origin of the executables below | <https://ffmpeg.org/releases/ffmpeg-9.0.tar.xz> |

- FFmpeg repository: <https://git.ffmpeg.org/ffmpeg.git>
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

The license texts of Python, Pillow (with the libraries inside it) and imageio-ffmpeg are in the application: `licenses/python`, `pillow-*.dist-info` and `imageio_ffmpeg-*.dist-info`.

| Component | License | Source code |
|---|---|---|
| Python | PSF License | <https://github.com/python/cpython> |
| OpenSSL (part of Python) | Apache License 2.0 (`licenses/Apache-2.0.txt`) | <https://openssl-library.org/source/> |
| Pillow | MIT-CMU | <https://github.com/python-pillow/Pillow> |
| imageio-ffmpeg | BSD 2-Clause | <https://github.com/imageio/imageio-ffmpeg> |
| PyInstaller bootloader | GPL 2.0 or later with an exception for built applications | <https://github.com/pyinstaller/pyinstaller> |
