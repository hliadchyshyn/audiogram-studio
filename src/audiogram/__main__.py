"""Command-line entry point: ``python -m audiogram``."""

import argparse
import sys
from collections.abc import Iterable, Sequence
from importlib.metadata import version
from pathlib import Path

from PIL import Image

from audiogram.config import ConfigError, ConfigWarning, load, validate
from audiogram.frame import render_frame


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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        # The GUI replaces this in stage 4.
        parser.print_help()
        return 0
    try:
        return _frame(args.project, args.output)
    # Pillow raises DecompressionBombError when a line of text is absurdly long.
    except (OSError, ConfigError, Image.DecompressionBombError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def _frame(project: Path, output: Path) -> int:
    cfg, warnings = load(project)
    _report("warning", warnings)
    if problems := validate(cfg):
        _report("error", problems)
        return 1
    image, warnings = render_frame(cfg)
    _report("warning", warnings)
    image.save(output, format="PNG")
    return 0


def _report(level: str, warnings: Iterable[ConfigWarning]) -> None:
    for warning in warnings:
        print(f"{level}: {warning.code}: {warning.field} {warning.detail}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
