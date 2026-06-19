#!/usr/bin/env python3

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from zipfile import ZIP_DEFLATED, ZipFile


APP_NAME = "filehash-manifest"
PROJECT_ROOT = Path(__file__).resolve().parent
ENTRY_SCRIPT = PROJECT_ROOT / "filehash_manifest.py"
README_FILE = PROJECT_ROOT / "README.md"
DESIGN_FILE = PROJECT_ROOT / "docs" / "design.md"
ICON_SVG = """<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"256\" height=\"256\" viewBox=\"0 0 256 256\">\n  <rect width=\"256\" height=\"256\" rx=\"32\" fill=\"#111827\"/>\n  <path d=\"M52 74h152v24H52zm0 42h152v24H52zm0 42h96v24H52z\" fill=\"#f9fafb\"/>\n  <path d=\"M168 152l18 18 34-44\" fill=\"none\" stroke=\"#10b981\" stroke-width=\"16\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>\n</svg>\n"""
VERSION_FILE = PROJECT_ROOT / "VERSION"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def detect_platform_tag() -> str:
    system_map = {
        "Windows": "windows",
        "Linux": "linux",
        "Darwin": "macos",
    }
    machine_map = {
        "AMD64": "x86_64",
        "x86_64": "x86_64",
        "arm64": "arm64",
        "aarch64": "arm64",
    }

    system_name = system_map.get(platform.system(), platform.system().lower())
    machine_name = machine_map.get(platform.machine(), platform.machine().lower())
    return f"{system_name}-{machine_name}"


def binary_file_name() -> str:
    return f"{APP_NAME}.exe" if platform.system() == "Windows" else APP_NAME


def pyinstaller_available() -> bool:
    return importlib.util.find_spec("PyInstaller") is not None


def read_default_version() -> str:
    if VERSION_FILE.is_file():
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    return TOOL_FALLBACK_VERSION


TOOL_FALLBACK_VERSION = "0.1.0"


def release_name(version: str, tag: str) -> str:
    return f"{APP_NAME}-{version}-{tag}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build a standalone release bundle for filehash-manifest"
    )
    parser.add_argument(
        "--output-dir",
        default="release",
        help="Directory where release bundles and archives are written",
    )
    parser.add_argument(
        "--tag",
        help="Override the auto-detected platform tag, for example windows-x86_64",
    )
    parser.add_argument(
        "--keep-build-dirs",
        action="store_true",
        help="Keep intermediate PyInstaller build directories",
    )
    parser.add_argument(
        "--version",
        help="Release version to embed in artifact names and metadata",
    )
    parser.add_argument(
        "--appimage",
        action="store_true",
        help="On Linux, also build an AppImage artifact",
    )
    parser.add_argument(
        "--appimagetool",
        help="Path to appimagetool or appimagetool.AppImage when --appimage is enabled",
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


def ensure_pyinstaller() -> None:
    if pyinstaller_available():
        return
    raise RuntimeError(
        "PyInstaller is not installed. Run 'python -m pip install -r requirements-build.txt' first."
    )


def resolve_appimagetool(explicit_path: Optional[str]) -> Path:
    if explicit_path:
        appimagetool = Path(explicit_path).expanduser().resolve()
        if appimagetool.exists():
            return appimagetool
        raise RuntimeError(f"appimagetool was not found at: {appimagetool}")

    env_value = os.environ.get("APPIMAGETOOL")
    if env_value:
        appimagetool = Path(env_value).expanduser().resolve()
        if appimagetool.exists():
            return appimagetool

    discovered = shutil.which("appimagetool")
    if discovered:
        return Path(discovered).resolve()

    raise RuntimeError(
        "appimagetool is required for --appimage. Provide --appimagetool, set APPIMAGETOOL, or install appimagetool on PATH."
    )
def prepare_paths(output_dir: Path, tag: str, version: str) -> dict[str, Path]:
    release_root = output_dir.resolve()
    base_name = release_name(version, tag)
    bundle_dir = release_root / base_name
    archive_path = release_root / f"{base_name}.zip"
    build_root = PROJECT_ROOT / ".build" / tag
    dist_dir = build_root / "dist"
    work_dir = build_root / "work"
    spec_dir = build_root / "spec"
    appdir = build_root / "AppDir"
    appimage_path = release_root / f"{base_name}.AppImage"
    return {
        "release_root": release_root,
        "bundle_dir": bundle_dir,
        "archive_path": archive_path,
        "build_root": build_root,
        "dist_dir": dist_dir,
        "work_dir": work_dir,
        "spec_dir": spec_dir,
        "appdir": appdir,
        "appimage_path": appimage_path,
    }


def clean_path(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def run_pyinstaller(paths: dict[str, Path]) -> Path:
    dist_dir = paths["dist_dir"]
    work_dir = paths["work_dir"]
    spec_dir = paths["spec_dir"]

    dist_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    spec_dir.mkdir(parents=True, exist_ok=True)

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        APP_NAME,
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        str(ENTRY_SCRIPT),
    ]
    subprocess.run(command, check=True)

    binary_path = dist_dir / binary_file_name()
    if not binary_path.exists():
        raise RuntimeError(f"Expected binary was not produced: {binary_path}")
    return binary_path


def write_bundle_files(bundle_dir: Path, binary_path: Path, tag: str, version: str) -> None:
    clean_path(bundle_dir)
    bundle_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(binary_path, bundle_dir / binary_path.name)
    shutil.copy2(README_FILE, bundle_dir / "README.md")

    docs_dir = bundle_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(DESIGN_FILE, docs_dir / "design.md")

    quickstart = bundle_dir / "RUN.txt"
    quickstart.write_text(
        "filehash-manifest release bundle\n\n"
        "1. Run the bundled executable directly.\n"
        "2. Use '--help' to inspect the supported commands.\n"
        "3. Example: ./filehash-manifest --help (Linux/macOS) or filehash-manifest.exe --help (Windows).\n"
        "4. For manifest generation, consider '--include-root-path' to improve single-file verification later.\n",
        encoding="utf-8",
    )

    metadata = {
        "app_name": APP_NAME,
        "version": version,
        "platform_tag": tag,
        "binary_name": binary_path.name,
        "built_at": utc_now(),
        "builder_python": platform.python_version(),
        "builder_system": platform.system(),
        "builder_machine": platform.machine(),
        "entry_script": ENTRY_SCRIPT.name,
    }
    (bundle_dir / "build-info.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_appimage_icon(appdir: Path) -> None:
    icon_path = appdir / f"{APP_NAME}.svg"
    icon_path.write_text(ICON_SVG, encoding="utf-8")
    shutil.copy2(icon_path, appdir / ".DirIcon")


def write_appimage_desktop_file(appdir: Path) -> None:
    desktop_file = appdir / f"{APP_NAME}.desktop"
    desktop_file.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=Generate and verify MD5 checksum manifests\n"
        f"Exec={APP_NAME}\n"
        f"Icon={APP_NAME}\n"
        "Categories=Utility;Development;\n"
        "Terminal=true\n",
        encoding="utf-8",
    )


def write_apprun(appdir: Path) -> None:
    apprun = appdir / "AppRun"
    apprun.write_text(
        "#!/bin/sh\n"
        'HERE="$(dirname "$(readlink -f "$0")")"\n'
        f'exec "$HERE/usr/bin/{APP_NAME}" "$@"\n',
        encoding="utf-8",
    )
    apprun.chmod(0o755)


def create_appdir(paths: dict[str, Path], binary_path: Path, tag: str, version: str) -> Path:
    appdir = paths["appdir"]
    clean_path(appdir)
    (appdir / "usr" / "bin").mkdir(parents=True, exist_ok=True)
    (appdir / "usr" / "share" / APP_NAME / "docs").mkdir(parents=True, exist_ok=True)

    shutil.copy2(binary_path, appdir / "usr" / "bin" / APP_NAME)
    shutil.copy2(README_FILE, appdir / "usr" / "share" / APP_NAME / "README.md")
    shutil.copy2(DESIGN_FILE, appdir / "usr" / "share" / APP_NAME / "docs" / "design.md")

    write_appimage_icon(appdir)
    write_appimage_desktop_file(appdir)
    write_apprun(appdir)

    metadata = {
        "app_name": APP_NAME,
        "version": version,
        "platform_tag": tag,
        "artifact_type": "appimage",
        "binary_name": APP_NAME,
        "built_at": utc_now(),
        "builder_python": platform.python_version(),
        "builder_system": platform.system(),
        "builder_machine": platform.machine(),
    }
    (appdir / "usr" / "share" / APP_NAME / "build-info.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return appdir


def build_appimage(paths: dict[str, Path], binary_path: Path, tag: str, version: str, appimagetool: Path) -> Path:
    if platform.system() != "Linux":
        raise RuntimeError("AppImage can only be built on Linux")

    appdir = create_appdir(paths, binary_path, tag, version)
    appimage_path = paths["appimage_path"]
    clean_path(appimage_path)

    env = os.environ.copy()
    if appimagetool.suffix == ".AppImage":
        env.setdefault("APPIMAGE_EXTRACT_AND_RUN", "1")

    subprocess.run([str(appimagetool), str(appdir), str(appimage_path)], check=True, env=env)

    if not appimage_path.exists():
        raise RuntimeError(f"Expected AppImage was not produced: {appimage_path}")
    return appimage_path


def create_archive(bundle_dir: Path, archive_path: Path) -> None:
    clean_path(archive_path)
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
        for file_path in sorted(bundle_dir.rglob("*")):
            if file_path.is_dir():
                continue
            archive.write(file_path, bundle_dir.name + "/" + str(file_path.relative_to(bundle_dir)).replace("\\", "/"))


def main() -> int:
    args = parse_args()
    ensure_pyinstaller()

    tag = args.tag or detect_platform_tag()
    version = args.version or read_default_version()
    paths = prepare_paths(Path(args.output_dir), tag, version)

    paths["release_root"].mkdir(parents=True, exist_ok=True)
    binary_path = run_pyinstaller(paths)
    write_bundle_files(paths["bundle_dir"], binary_path, tag, version)
    create_archive(paths["bundle_dir"], paths["archive_path"])

    appimage_path = None
    if args.appimage:
        appimagetool = resolve_appimagetool(args.appimagetool)
        appimage_path = build_appimage(paths, binary_path, tag, version, appimagetool)

    if not args.keep_build_dirs:
        clean_path(paths["build_root"])

    print(f"Built binary: {paths['bundle_dir'] / binary_path.name}")
    print(f"Release bundle: {paths['bundle_dir']}")
    print(f"Release archive: {paths['archive_path']}")
    if appimage_path is not None:
        print(f"AppImage: {appimage_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)