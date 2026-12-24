"""Check a built application: `python packaging/smoke_test.py <executable>`.

Renders a short video and starts the window, with nothing useful in PATH.
"""

import json
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

START_TIMEOUT = 40  # seconds, the first start of an application may be slow


def main(app: Path) -> None:
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary) / "Мій подкаст"
        folder.mkdir()
        environment = {
            **os.environ,
            # Without Python and ffmpeg of this computer.
            "PATH": os.environ["SYSTEMROOT"] if sys.platform == "win32" else "/usr/bin:/bin",
            "LOCALAPPDATA": temporary,
            "HOME": temporary,
            "QT_QPA_PLATFORM": "offscreen",
        }
        with wave.open(str(folder / "Випуск.wav"), "wb") as audio:
            audio.setparams((1, 2, 44100, 0, "NONE", ""))
            audio.writeframes(b"\x00\x20\x00\xe0" * 44100)  # 2 seconds
        project = folder / "p.audiogram.json"
        data = {"files": {"audio": "Випуск.wav"}, "text": {"episode": {"text": "Назва"}}}
        project.write_text(json.dumps(data), encoding="utf-8")

        subprocess.run([app, "render", project], env=environment, check=True, timeout=120)
        video = folder / "назва.mp4"
        assert b"ftyp" in video.read_bytes()[:16]
        print("render: ok,", video.stat().st_size, "bytes")

        # A windowed build shows an error dialog and stays alive when it cannot start,
        # so only a clean exit requested by the variable proves that the window works.
        environment["AUDIOGRAM_SMOKE_TEST"] = "1"
        subprocess.run([app], env=environment, check=True, timeout=START_TIMEOUT)
        print("window: ok")


if __name__ == "__main__":
    main(Path(sys.argv[1]).absolute())
