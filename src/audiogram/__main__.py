"""Command-line entry point: ``python -m audiogram``."""

import argparse
from collections.abc import Sequence
from importlib.metadata import version


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audiogram",
        description="Turn podcast audio into a video with a cover and an animated waveform.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('audiogram-studio')}"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    # The GUI replaces this in stage 4 (SPEC.md, section 9).
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
