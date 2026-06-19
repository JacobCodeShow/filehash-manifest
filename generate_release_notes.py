#!/usr/bin/env python3

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parent
VERSION_FILE = PROJECT_ROOT / "VERSION"
DEFAULT_PLATFORMS = ["windows-x86_64", "linux-x86_64"]


def read_default_version() -> str:
    if VERSION_FILE.is_file():
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    return "0.1.0"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate release notes for filehash-manifest")
    parser.add_argument("--version", help="Release version, for example 0.1.0 or v0.1.0")
    parser.add_argument(
        "--platform",
        action="append",
        default=[],
        help="Published platform artifact tag; may be used multiple times",
    )
    parser.add_argument("--output", help="Write release notes to this file instead of stdout")
    return parser


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = build_parser()
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        parser.print_help()
        print()
    return parser.parse_args(argv)


def render_release_notes(version: str, platforms: list[str]) -> str:
    rendered_platforms = platforms or list(DEFAULT_PLATFORMS)
    lines = [
        f"# filehash-manifest {version}",
        "",
        "## Highlights",
        "",
        "1. Windows release provides a no-install standalone executable.",
        "2. Linux release provides both a zip bundle and an AppImage artifact.",
        "3. End users do not need Python installed when using published release artifacts.",
        "",
        "## Published Artifacts",
        "",
    ]
    lines.extend(f"1. {platform_tag}" for platform_tag in rendered_platforms)
    lines.extend(
        [
            "",
            "## Notes",
            "",
            "1. Only MD5 is currently supported.",
            "2. Symbolic links are skipped.",
            "3. EXTRA files are reported but do not fail directory verification.",
            "4. Single-file manifest verification may require --root-dir if root_path metadata is absent.",
            "5. Linux runtime compatibility still depends on the builder baseline, including the AppImage path.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    version = args.version or read_default_version()
    content = render_release_notes(version, args.platform)

    if args.output:
        output_path = Path(args.output).expanduser()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content + "\n", encoding="utf-8")
        print(f"Release notes written to: {output_path}")
    else:
        print(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())