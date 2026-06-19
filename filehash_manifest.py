#!/usr/bin/env python3

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import fnmatch
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


SCHEMA_VERSION = "1.0"
TOOL_NAME = "filehash-manifest"
TOOL_VERSION = "0.1.0"
ALGORITHM = "md5"
CHUNK_SIZE = 1024 * 1024
MAX_HASH_WORKERS = 8


@dataclass
class FileRecord:
    checksum: str
    size: int


@dataclass
class VerificationItem:
    status: str
    path: str
    detail: str = ""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_rel_path(path: Path) -> str:
    return path.as_posix()


def should_exclude(rel_path: Path, patterns: list[str]) -> bool:
    rel_string = rel_path.as_posix()
    return any(fnmatch.fnmatch(rel_string, pattern) for pattern in patterns)


def iter_files(root_dir: Path, patterns: list[str]) -> list[Path]:
    files: list[Path] = []
    for path in root_dir.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        rel_path = path.relative_to(root_dir)
        if should_exclude(rel_path, patterns):
            continue
        files.append(path)
    files.sort(key=lambda item: item.relative_to(root_dir).as_posix())
    return files


def compute_md5(file_path: Path) -> str:
    digest = hashlib.md5()
    with file_path.open("rb") as handle:
        while chunk := handle.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def recommended_hash_workers(file_count: int) -> int:
    if file_count <= 1:
        return 1

    cpu_count = os.cpu_count() or 1
    if cpu_count <= 1:
        return 1

    return min(file_count, cpu_count, MAX_HASH_WORKERS)


def build_file_record(root_dir: Path, file_path: Path) -> tuple[str, FileRecord]:
    rel_path = normalize_rel_path(file_path.relative_to(root_dir))
    checksum = compute_md5(file_path)
    size = file_path.stat().st_size
    return rel_path, FileRecord(checksum=checksum, size=size)


def build_file_index(root_dir: Path, patterns: list[str]) -> tuple[dict[str, FileRecord], list[VerificationItem]]:
    records: dict[str, FileRecord] = {}
    errors: list[VerificationItem] = []
    file_paths = iter_files(root_dir, patterns)
    workers = recommended_hash_workers(len(file_paths))

    if workers == 1:
        for file_path in file_paths:
            rel_path = normalize_rel_path(file_path.relative_to(root_dir))
            try:
                record_path, record = build_file_record(root_dir, file_path)
                records[record_path] = record
            except OSError as error:
                errors.append(VerificationItem(status="ERROR", path=rel_path, detail=str(error)))
        return records, errors

    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_map = {
            executor.submit(build_file_record, root_dir, file_path): file_path
            for file_path in file_paths
        }
        for future, file_path in future_map.items():
            rel_path = normalize_rel_path(file_path.relative_to(root_dir))
            try:
                record_path, record = future.result()
                records[record_path] = record
            except OSError as error:
                errors.append(VerificationItem(status="ERROR", path=rel_path, detail=str(error)))
    return records, errors


def build_tree(records: dict[str, FileRecord]) -> dict[str, Any]:
    tree: dict[str, Any] = {}
    for rel_path, record in records.items():
        parts = rel_path.split("/")
        cursor = tree
        for part in parts[:-1]:
            cursor = cursor.setdefault(part, {})
        cursor[parts[-1]] = {"checksum": record.checksum, "size": record.size}
    return tree


def make_manifest(
    root_dir: Path,
    records: dict[str, FileRecord],
    output_format: str,
    include_root_path: bool,
) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "tool_name": TOOL_NAME,
        "tool_version": TOOL_VERSION,
        "algorithm": ALGORITHM,
        "generated_at": utc_now(),
        "path_style": "posix",
    }
    if include_root_path:
        metadata["root_path"] = str(root_dir.resolve())

    manifest: dict[str, Any] = {
        "metadata": metadata,
        "files": {
            rel_path: {"checksum": record.checksum, "size": record.size}
            for rel_path, record in records.items()
        },
    }
    if output_format in {"both", "tree"}:
        manifest["tree"] = build_tree(records)
    return manifest


def load_manifest(manifest_path: Path) -> dict[str, Any]:
    with manifest_path.open("r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    if not isinstance(manifest, dict):
        raise ValueError("Manifest root must be a JSON object")
    files = manifest.get("files")
    if not isinstance(files, dict):
        raise ValueError("Manifest must contain a 'files' object for verification")
    return manifest


def verify_directory(root_dir: Path, manifest: dict[str, Any], patterns: list[str]) -> list[VerificationItem]:
    manifest_files = manifest["files"]
    actual_records, errors = build_file_index(root_dir, patterns)
    results: list[VerificationItem] = list(errors)

    manifest_paths = set(manifest_files.keys())
    actual_paths = set(actual_records.keys())

    for rel_path in sorted(manifest_paths):
        if rel_path not in actual_records:
            results.append(VerificationItem(status="MISSING", path=rel_path))
            continue
        expected_checksum = manifest_files[rel_path].get("checksum")
        actual_checksum = actual_records[rel_path].checksum
        if expected_checksum != actual_checksum:
            results.append(
                VerificationItem(
                    status="MISMATCH",
                    path=rel_path,
                    detail=f"expected={expected_checksum} actual={actual_checksum}",
                )
            )
        else:
            results.append(VerificationItem(status="MATCH", path=rel_path))

    for rel_path in sorted(actual_paths - manifest_paths):
        results.append(VerificationItem(status="EXTRA", path=rel_path))

    return results


def summarize_results(results: list[VerificationItem]) -> dict[str, int]:
    summary = {"MATCH": 0, "MISMATCH": 0, "MISSING": 0, "EXTRA": 0, "ERROR": 0}
    for item in results:
        summary[item.status] = summary.get(item.status, 0) + 1
    return summary


def verification_exit_code(results: list[VerificationItem]) -> int:
    for item in results:
        if item.status in {"MISMATCH", "MISSING", "ERROR"}:
            return 1
    return 0


def print_results(results: list[VerificationItem]) -> None:
    for item in results:
        if item.status == "MATCH":
            continue
        suffix = f" - {item.detail}" if item.detail else ""
        print(f"{item.status}: {item.path}{suffix}")
    summary = summarize_results(results)
    print("SUMMARY:")
    for key in ["MATCH", "MISMATCH", "MISSING", "EXTRA", "ERROR"]:
        print(f"  {key}: {summary.get(key, 0)}")
    print(f"  FINAL_STATUS: {'PASS' if verification_exit_code(results) == 0 else 'FAIL'}")


def verify_single_file_by_checksum(file_path: Path, checksum: str) -> int:
    actual_checksum = compute_md5(file_path)
    if actual_checksum == checksum:
        print(f"MATCH: {file_path} checksum matches")
        return 0
    print(f"MISMATCH: {file_path} expected={checksum} actual={actual_checksum}")
    return 1


def resolve_manifest_rel_path(file_path: Path, manifest: dict[str, Any], root_dir: Optional[Path]) -> str:
    manifest_files = manifest["files"]
    metadata = manifest.get("metadata", {})

    candidate_roots: list[Path] = []
    if root_dir is not None:
        candidate_roots.append(root_dir.resolve())

    manifest_root = metadata.get("root_path")
    if isinstance(manifest_root, str) and manifest_root:
        candidate_roots.append(Path(manifest_root).expanduser().resolve())

    for candidate_root in candidate_roots:
        try:
            rel_path = normalize_rel_path(file_path.resolve().relative_to(candidate_root))
        except ValueError:
            continue
        if rel_path in manifest_files:
            return rel_path

    raise ValueError("File not found in manifest; provide --root-dir or generate manifest with --include-root-path")


def verify_single_file_by_manifest(file_path: Path, manifest_path: Path, root_dir: Optional[Path]) -> int:
    manifest = load_manifest(manifest_path)
    manifest_files = manifest["files"]

    rel_path = resolve_manifest_rel_path(file_path, manifest, root_dir)

    record = manifest_files.get(rel_path)
    if record is None:
        print(f"ERROR: {rel_path} not found in manifest")
        return 1
    return verify_single_file_by_checksum(file_path, record["checksum"])


def normalize_cli_argv(argv: list[str]) -> list[str]:
    if not argv:
        return argv

    alias_map = {
        "--generate": "generate",
        "--verify-manifest": "verify-manifest",
        "--verify-file": "verify-file",
    }

    normalized = list(argv)
    if normalized[0] in alias_map:
        normalized[0] = alias_map[normalized[0]]

    if normalized[0] == "generate" and len(normalized) >= 2:
        has_dir_flag = any(item == "--dir" for item in normalized[1:])
        if not has_dir_flag and not normalized[1].startswith("-"):
            normalized = [normalized[0], "--dir", normalized[1], *normalized[2:]]

    return normalized


def default_manifest_output(root_dir: Path) -> Path:
    file_name = f"{root_dir.name}.manifest.json" if root_dir.name else "manifest.json"
    return Path.cwd() / file_name


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate and verify MD5 checksum manifests")
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate_parser = subparsers.add_parser("generate", help="Generate a manifest from a directory")
    generate_parser.add_argument("--dir", required=True, help="Directory to scan")
    generate_parser.add_argument("--output", help="Output manifest path; defaults to <dir>.manifest.json in the current directory")
    generate_parser.add_argument(
        "--format",
        choices=["both", "flat", "tree"],
        default="both",
        help="Manifest view format",
    )
    generate_parser.add_argument(
        "--include-root-path",
        action="store_true",
        help="Store the original root path in metadata",
    )
    generate_parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Glob pattern to exclude; may be used multiple times",
    )

    verify_manifest_parser = subparsers.add_parser(
        "verify-manifest", help="Verify a directory against a manifest"
    )
    verify_manifest_parser.add_argument("--dir", required=True, help="Directory to verify")
    verify_manifest_parser.add_argument("--manifest", required=True, help="Manifest path")
    verify_manifest_parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Glob pattern to exclude; may be used multiple times",
    )

    verify_file_parser = subparsers.add_parser("verify-file", help="Verify a single file")
    verify_file_parser.add_argument("--file", required=True, help="File to verify")
    verify_source = verify_file_parser.add_mutually_exclusive_group(required=True)
    verify_source.add_argument("--checksum", help="Expected checksum")
    verify_source.add_argument("--manifest", help="Manifest containing the expected checksum")
    verify_file_parser.add_argument(
        "--root-dir",
        help="Root directory used to resolve the file's relative path inside the manifest",
    )

    command_parsers = {
        "generate": generate_parser,
        "verify-manifest": verify_manifest_parser,
        "verify-file": verify_file_parser,
    }

    if argv is None:
        argv = sys.argv[1:]
    argv = normalize_cli_argv(argv)
    if not argv:
        parser.print_help()
        raise SystemExit(0)
    if argv[0] in command_parsers and len(argv) == 1:
        command_parsers[argv[0]].print_help()
        raise SystemExit(0)
    return parser.parse_args(argv)


def run_generate(args: argparse.Namespace) -> int:
    root_dir = Path(args.dir).expanduser().resolve()
    if not root_dir.is_dir():
        print(f"ERROR: {root_dir} is not a directory", file=sys.stderr)
        return 1

    records, errors = build_file_index(root_dir, args.exclude)
    output_path = Path(args.output).expanduser() if args.output else default_manifest_output(root_dir)
    if errors:
        print_results(errors)
        print(f"ERROR: manifest was not written because scan errors occurred: {output_path}", file=sys.stderr)
        return 1

    manifest = make_manifest(root_dir, records, args.format, args.include_root_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    print(f"Generated manifest: {output_path}")
    print(f"Scanned files: {len(records)}")
    return 0


def run_verify_manifest(args: argparse.Namespace) -> int:
    root_dir = Path(args.dir).expanduser().resolve()
    if not root_dir.is_dir():
        print(f"ERROR: {root_dir} is not a directory", file=sys.stderr)
        return 1

    manifest = load_manifest(Path(args.manifest).expanduser())
    results = verify_directory(root_dir, manifest, args.exclude)
    print_results(results)
    return verification_exit_code(results)


def run_verify_file(args: argparse.Namespace) -> int:
    file_path = Path(args.file).expanduser().resolve()
    if not file_path.is_file():
        print(f"ERROR: {file_path} is not a file", file=sys.stderr)
        return 1

    try:
        if args.checksum is not None:
            return verify_single_file_by_checksum(file_path, args.checksum)
        root_dir = Path(args.root_dir).expanduser().resolve() if args.root_dir else None
        return verify_single_file_by_manifest(file_path, Path(args.manifest).expanduser(), root_dir)
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


def main() -> int:
    args = parse_args()
    try:
        if args.command == "generate":
            return run_generate(args)
        if args.command == "verify-manifest":
            return run_verify_manifest(args)
        if args.command == "verify-file":
            return run_verify_file(args)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"ERROR: unknown command {args.command}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())