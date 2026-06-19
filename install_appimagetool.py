#!/usr/bin/env python3

from __future__ import annotations

import argparse
import platform
import shutil
import stat
import sys
import urllib.request
from pathlib import Path
from typing import Optional


DEFAULT_RELEASE_BASE = "https://github.com/AppImage/AppImageKit/releases/download/continuous"


def detect_appimagetool_arch() -> str:
    machine = platform.machine().lower()
    if machine in {"x86_64", "amd64"}:
        return "x86_64"
    if machine in {"aarch64", "arm64"}:
        return "aarch64"
    raise RuntimeError(f"Unsupported architecture for appimagetool download: {platform.machine()}")


def default_download_url() -> str:
    arch = detect_appimagetool_arch()
    return f"{DEFAULT_RELEASE_BASE}/appimagetool-{arch}.AppImage"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Install appimagetool locally for AppImage packaging")
    parser.add_argument(
        "--output-dir",
        default=".tools",
        help="Directory where appimagetool will be stored",
    )
    parser.add_argument(
        "--output-name",
        help="Optional output file name; defaults to the name from the download URL",
    )
    parser.add_argument(
        "--url",
        help="Override the appimagetool download URL",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing appimagetool file",
    )
    return parser


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = build_parser()
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        parser.print_help()
        print()
    return parser.parse_args(argv)


def make_executable(path: Path) -> None:
    current_mode = path.stat().st_mode
    path.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def download_file(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url) as response, destination.open("wb") as output_handle:
        shutil.copyfileobj(response, output_handle)


def install_appimagetool(output_dir: Path, url: Optional[str] = None, output_name: Optional[str] = None, force: bool = False) -> Path:
    resolved_url = url or default_download_url()
    file_name = output_name or Path(resolved_url).name
    destination = output_dir.expanduser().resolve() / file_name

    if destination.exists() and not force:
        return destination

    download_file(resolved_url, destination)
    make_executable(destination)
    return destination


def main() -> int:
    args = parse_args()
    target_path = install_appimagetool(
        output_dir=Path(args.output_dir),
        url=args.url,
        output_name=args.output_name,
        force=args.force,
    )
    print(f"Installed appimagetool: {target_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:  # noqa: BLE001
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)