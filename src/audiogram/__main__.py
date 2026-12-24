"""Command-line entry point: ``python -m audiogram``."""

import argparse
import math
import sys
from collections.abc import Iterable, Sequence
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

from PIL import Image

from audiogram.config import Config, ConfigWarning, load, validate
from audiogram.errors import AudiogramError
from audiogram.ffmpeg_cmd import format_command
from audiogram.ffmpeg_locate import locate_ffmpeg
from audiogram.frame import render_frame
from audiogram.runner import RenderJob, check_output, prepare


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audiogram",
        description="Turn podcast audio into a video with a cover and an animated waveform.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('audiogram-studio')}"
    )
    commands = parser.add_subparsers(dest="command")
    frame = commands.add_parser("frame", help="render the static frame to a PNG file")
    frame.add_argument("project", type=Path, help="project file (*.audiogram.json)")
    frame.add_argument("-o", "--output", type=Path, required=True, help="PNG file to write")
    render = commands.add_parser("render", help="render the video")
    render.add_argument("project", type=Path, help="project file (*.audiogram.json)")
    render.add_argument("-o", "--output", type=Path, help="MP4 file to write")
    render.add_argument("--start", type=_seconds, help="start of the fragment, seconds")
    render.add_argument("--duration", type=_seconds, help="length of the fragment, seconds")
    print_cmd = commands.add_parser("print-cmd", help="show the ffmpeg command, do not run it")
    print_cmd.add_argument("project", type=Path, help="project file (*.audiogram.json)")
    return parser


def _seconds(text: str) -> float:
    value = float(text)
    if not (math.isfinite(value) and value >= 0):
        raise ValueError(text)
    return round(value, 3)  # ffmpeg does not accept numbers like 1e-05


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command is None:
        # Imported here so that the other commands do not need Qt.
        from audiogram.ui.main_window import run

        return run()
    try:
        cfg = _load_valid(args.project)
        if cfg is None:
            return 1
        if getattr(args, "output", None) is not None:
            check_output(cfg, args.output, args.project)
        if args.command == "frame":
            return _frame(cfg, args.output)
        if args.command == "print-cmd":
            return _print_cmd(cfg)
        return _render(cfg, args.output, args.start, args.duration)
    # Pillow raises DecompressionBombError when a line of text is absurdly long.
    except (OSError, AudiogramError, Image.DecompressionBombError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("cancelled", file=sys.stderr)
        return 130


def _load_valid(project: Path) -> Config | None:
    cfg, warnings = load(project)
    _report("warning", warnings)
    problems = validate(cfg)
    _report("error", problems)
    return None if problems else cfg


def _frame(cfg: Config, output: Path) -> int:
    image, warnings = render_frame(cfg)
    _report("warning", warnings)
    image.save(output, format="PNG")
    return 0


def _print_cmd(cfg: Config) -> int:
    plan = prepare(cfg, locate_ffmpeg())
    _report("warning", plan.warnings)
    # A redirected Windows console may use a code page without Cyrillic.
    sys.stdout.reconfigure(encoding="utf-8")
    print(format_command(plan.cmd))
    return 0


def _render(cfg: Config, output: Path | None, start: float | None, duration: float | None) -> int:
    if output is not None:
        cfg = replace(cfg, files=replace(cfg.files, output=output.absolute()))
    plan = prepare(cfg, locate_ffmpeg(), start, duration)
    _report("warning", plan.warnings)
    RenderJob(plan).run(lambda done: print(f"\r{done:4.0%}", end="", file=sys.stderr, flush=True))
    print(f"\r{plan.output}", file=sys.stderr)
    return 0


def _report(level: str, warnings: Iterable[ConfigWarning]) -> None:
    for warning in warnings:
        print(f"{level}: {warning.code}: {warning.field} {warning.detail}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
