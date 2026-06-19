#!/usr/bin/env python3

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

import build_release


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = "release-ubuntu20.04"
DEFAULT_UBUNTU_VERSIONS = ["20.04", "22.04", "24.04"]
DEFAULT_NETWORK_MODE = "host"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate an AppImage inside Ubuntu runtime containers"
    )
    parser.add_argument(
        "--appimage",
        help="Explicit AppImage path; defaults to the compatibility build output for the current version",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_OUTPUT_DIR,
        help="Directory used to resolve the default AppImage path",
    )
    parser.add_argument(
        "--tag",
        default="linux-x86_64",
        help="Platform tag used to resolve the default AppImage path",
    )
    parser.add_argument(
        "--version",
        help="Optional release version override when resolving the default AppImage path",
    )
    parser.add_argument(
        "--ubuntu",
        action="append",
        default=[],
        help="Ubuntu container version to validate, for example 20.04; may be used multiple times",
    )
    parser.add_argument(
        "--network",
        default=DEFAULT_NETWORK_MODE,
        help="Container network mode used for runtime validation",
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


def ensure_linux() -> None:
    if sys.platform != "linux":
        raise RuntimeError("validate_ubuntu_appimage.py can only run on Linux")


def ensure_container_runtime() -> str:
    runtime = shutil.which("docker") or shutil.which("podman")
    if runtime:
        return runtime
    raise RuntimeError("Neither docker nor podman was found on PATH")


def default_appimage_path(output_dir: Path, version: str, tag: str) -> Path:
    release_name = build_release.release_name(version, tag)
    return (output_dir / f"{release_name}.AppImage").resolve()


def validate_appimage_in_ubuntu(runtime: str, appimage_path: Path, ubuntu_version: str, network: str) -> None:
    command = [
        runtime,
        "run",
        "--rm",
        "--network",
        network,
        "-v",
        f"{appimage_path.parent}:/artifacts",
        "-w",
        "/artifacts",
        f"ubuntu:{ubuntu_version}",
        "bash",
        "-lc",
        f"chmod +x ./{appimage_path.name} && APPIMAGE_EXTRACT_AND_RUN=1 ./{appimage_path.name} --help",
    ]
    subprocess.run(command, check=True)


def main() -> int:
    args = parse_args()
    ensure_linux()
    runtime = ensure_container_runtime()

    version = args.version or build_release.read_default_version()
    output_dir = Path(args.output_dir).expanduser().resolve()
    appimage_path = Path(args.appimage).expanduser().resolve() if args.appimage else default_appimage_path(output_dir, version, args.tag)

    if not appimage_path.is_file():
        raise RuntimeError(f"AppImage not found: {appimage_path}")

    ubuntu_versions = args.ubuntu or list(DEFAULT_UBUNTU_VERSIONS)
    for ubuntu_version in ubuntu_versions:
        validate_appimage_in_ubuntu(runtime, appimage_path, ubuntu_version, args.network)
        print(f"Validated AppImage in ubuntu:{ubuntu_version}")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)