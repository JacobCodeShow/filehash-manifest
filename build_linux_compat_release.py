#!/usr/bin/env python3

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DOCKER_IMAGE = "python:3.11-bullseye"
DEFAULT_OUTPUT_DIR = "release-ubuntu20.04"
DEFAULT_NETWORK_MODE = "host"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build a Linux AppImage inside a glibc 2.31-compatible container"
    )
    parser.add_argument(
        "--docker-image",
        default=DEFAULT_DOCKER_IMAGE,
        help="Container image used for the compatibility build",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory written by the inner build step",
    )
    parser.add_argument(
        "--tag",
        default="linux-x86_64",
        help="Platform tag passed to build_release.py",
    )
    parser.add_argument(
        "--version",
        help="Optional release version override",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip py_compile and unittest inside the container",
    )
    parser.add_argument(
        "--network",
        default=DEFAULT_NETWORK_MODE,
        help="Container network mode for the compatibility build",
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


def ensure_docker() -> str:
    docker_path = shutil.which("docker") or shutil.which("podman")
    if docker_path:
        return docker_path
    raise RuntimeError("Neither docker nor podman was found on PATH")


def host_user_flag() -> list[str]:
    if os.name != "posix":
        return []
    return ["--user", f"{os.getuid()}:{os.getgid()}"]


def shell_command(args: argparse.Namespace) -> str:
    commands: list[str] = [
        "export HOME=/tmp/filehash-manifest-home",
        'export PATH="$HOME/.local/bin:$PATH"',
        'mkdir -p "$HOME"',
        "python -m pip install -r requirements-build.txt",
    ]
    if not args.skip_tests:
        commands.extend(
            [
                "python -m py_compile filehash_manifest.py build_release.py install_appimagetool.py generate_release_notes.py validate_linux_release.py tests/test_filehash_manifest.py",
                "python -m unittest tests.test_filehash_manifest",
            ]
        )

    build_cmd = [
        "python",
        "build_release.py",
        "--appimage",
        "--output-dir",
        args.output_dir,
        "--tag",
        args.tag,
    ]
    if args.version:
        build_cmd.extend(["--version", args.version])

    commands.append(" ".join(build_cmd))
    return " && ".join(commands)


def main() -> int:
    args = parse_args()
    container_runtime = ensure_docker()

    command = [
        container_runtime,
        "run",
        "--rm",
        *host_user_flag(),
        "--network",
        args.network,
        "-v",
        f"{PROJECT_ROOT}:/workspace",
        "-w",
        "/workspace",
        args.docker_image,
        "bash",
        "-lc",
        shell_command(args),
    ]
    subprocess.run(command, check=True)
    print(f"Compatibility build completed with image: {args.docker_image}")
    print(f"Artifacts written to: {PROJECT_ROOT / args.output_dir}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)