#!/usr/bin/env python3

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

import build_release


PROJECT_ROOT = Path(__file__).resolve().parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build and locally validate the Linux zip/AppImage release artifacts for filehash-manifest"
    )
    parser.add_argument("--output-dir", default="release-validation", help="Validation build output directory")
    parser.add_argument("--tag", help="Override the auto-detected platform tag")
    parser.add_argument("--version", help="Override the release version")
    parser.add_argument("--appimagetool", help="Path to appimagetool or appimagetool.AppImage")
    parser.add_argument("--keep-artifacts", action="store_true", help="Keep generated validation artifacts")
    return parser


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = build_parser()
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        parser.print_help()
        print()
    return parser.parse_args(argv)


def ensure_linux() -> None:
    if sys.platform != "linux":
        raise RuntimeError("validate_linux_release.py can only run on Linux")


def run_command(command: list[str], env: Optional[dict[str, str]] = None) -> None:
    subprocess.run(command, check=True, cwd=PROJECT_ROOT, env=env)


def validate_binary_help(binary_path: Path) -> None:
    subprocess.run([str(binary_path), "--help"], check=True, cwd=binary_path.parent)


def validate_appimage_help(appimage_path: Path) -> None:
    env = os.environ.copy()
    env.setdefault("APPIMAGE_EXTRACT_AND_RUN", "1")
    subprocess.run([str(appimage_path), "--help"], check=True, env=env)


def main() -> int:
    args = parse_args()
    ensure_linux()

    tag = args.tag or build_release.detect_platform_tag()
    version = args.version or build_release.read_default_version()
    output_dir = Path(args.output_dir).expanduser().resolve()

    command = [sys.executable, "build_release.py", "--output-dir", str(output_dir), "--tag", tag, "--version", version, "--appimage"]
    if args.appimagetool:
        command.extend(["--appimagetool", args.appimagetool])

    run_command(command)

    release_name = build_release.release_name(version, tag)
    bundle_dir = (output_dir / release_name).resolve()
    binary_path = (bundle_dir / build_release.binary_file_name()).resolve()
    archive_path = (output_dir / f"{release_name}.zip").resolve()
    appimage_path = (output_dir / f"{release_name}.AppImage").resolve()

    if not bundle_dir.is_dir():
        raise RuntimeError(f"Bundle directory not found: {bundle_dir}")
    if not binary_path.is_file():
        raise RuntimeError(f"Bundled binary not found: {binary_path}")
    if not archive_path.is_file():
        raise RuntimeError(f"Zip archive not found: {archive_path}")
    if not appimage_path.is_file():
        raise RuntimeError(f"AppImage not found: {appimage_path}")

    validate_binary_help(binary_path)
    validate_appimage_help(appimage_path)

    print(f"Validated bundle: {bundle_dir}")
    print(f"Validated zip: {archive_path}")
    print(f"Validated AppImage: {appimage_path}")

    if not args.keep_artifacts:
        build_release.clean_path(output_dir)

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)