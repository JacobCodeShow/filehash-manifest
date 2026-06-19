# Filehash Manifest Tool Design

## 1. Requirement Description

The tool targets Windows and mainstream Linux distributions such as Ubuntu, Fedora, and Debian. The first version provides these capabilities:

1. Traverse all files under a specified directory.
2. Compute the MD5 checksum for each file.
3. Save the result as JSON while preserving directory hierarchy.
4. Include file paths in the manifest so the directory can be verified later.
5. Verify a single file with an explicitly provided checksum.
6. Verify a single file by reading the expected checksum from an existing manifest.
7. During directory verification, treat missing files, checksum mismatches, and read errors as failures.
8. During directory verification, report extra files without failing, letting the user decide whether to update the manifest.
9. The first version is CLI only. TUI is postponed.

## 2. Solution Analysis

Python 3 is preferred over shell for the first version.

Reasons:

1. Better cross-platform behavior for Windows and Linux.
2. No third-party dependency is required for the first version.
3. Standard library modules are enough for path handling, JSON, hashing, and argument parsing.
4. It is easier to extend later with new algorithms, better reporting, or a simple TUI.

Distribution strategy:

1. Source mode: run `filehash_manifest.py` directly with Python 3.9+.
2. Release mode: build a standalone executable bundle with PyInstaller so end users do not need Python installed.
3. The build entry point is `build_release.py`.
4. Linux AppImage packaging can bootstrap `appimagetool` through `install_appimagetool.py` when needed.
5. Ubuntu 20.04-compatible Linux packaging should use `build_linux_compat_release.py` instead of the host-native AppImage build path.

Runtime assumptions:

1. The implementation is standard-library only.
2. The codebase is kept compatible with Python 3.9+.
3. On Linux the recommended launcher is `python3`.
4. On Windows the recommended launcher is `py -3` or `python` depending on the local installation.

## 3. Scope

Included:

1. Generate a checksum manifest from a directory.
2. Verify a directory against a manifest.
3. Verify a single file.
4. Support both a tree view and a flat index in the manifest.
5. Print command-specific help when the top-level command or a subcommand is invoked without enough arguments.
6. Support first-argument compatibility aliases: `--generate`, `--verify-manifest`, and `--verify-file`.
7. Provide a packaging entry point for building standalone release bundles on the current platform.
8. Provide a helper script for downloading `appimagetool` on Linux packaging hosts.

Not included:

1. Full-screen TUI.
2. Multi-process acceleration.
3. Incremental manifest updates.
4. Algorithms other than MD5.
5. Automatic manifest rewrite when extra files are found.
6. A built-in TUI runtime.
7. Cross-compiling Windows binaries from Linux or Linux binaries from Windows in a single local build step.

## 4. CLI Design

The tool is implemented as `filehash_manifest.py` with three subcommands:

1. `generate`
2. `verify-manifest`
3. `verify-file`

The CLI also accepts compatibility aliases when they appear as the first token:

1. `--generate`
2. `--verify-manifest`
3. `--verify-file`

### 4.1 Generate

Generate a manifest from a directory.

Arguments:

1. `--dir`: target directory.
2. `--output`: optional manifest output path. If omitted, use `<dir>.manifest.json` in the current directory.
3. `--format`: `both`, `tree`, or `flat`.
4. `--include-root-path`: keep the original root path in metadata.
5. `--exclude`: repeatable glob pattern.

If the `generate` command is invoked without additional arguments, it prints its own help text instead of failing with a parser error.

Operational notes:

1. If `--output` is omitted, the output path defaults to `<dir>.manifest.json` in the current working directory.
2. If the command is called as `--generate <dir>`, the first positional-looking argument is normalized to `--dir <dir>`.
3. If scan errors occur, the command fails and does not write a partial manifest file.

### 4.2 Verify Manifest

Verify a directory against a manifest.

Arguments:

1. `--dir`: target directory.
2. `--manifest`: existing manifest path.
3. `--exclude`: repeatable glob pattern.

If the `verify-manifest` command is invoked without additional arguments, it prints its own help text.

Result types:

1. `MATCH`
2. `MISMATCH`
3. `MISSING`
4. `EXTRA`
5. `ERROR`

Exit rule:

1. `MISMATCH`, `MISSING`, and `ERROR` cause a non-zero exit code.
2. `EXTRA` is reported but does not fail the command.

### 4.3 Verify File

Verify a single file using one of two modes:

1. `--file` with `--checksum`
2. `--file` with `--manifest`

If the `verify-file` command is invoked without additional arguments, it prints its own help text.

When verifying a file by manifest, entry lookup follows this order:

1. Relative path from `--root-dir` if provided.
2. Relative path from `metadata.root_path` if available.

If neither source is available, the command fails and asks the user to provide `--root-dir` or regenerate the manifest with `--include-root-path`.

The current implementation deliberately does not guess by basename alone. This keeps single-file verification strict and avoids false positives when different directories contain files with the same name.

## 5. Manifest Design

The manifest contains metadata and file data.

Internal verification always uses a flat relative-path index. A tree representation may be generated in addition for display.

Suggested structure:

```json
{
  "metadata": {
    "schema_version": "1.0",
    "tool_name": "filehash-manifest",
    "tool_version": "0.1.0",
    "algorithm": "md5",
    "generated_at": "2026-06-19T00:00:00Z",
    "path_style": "posix",
    "root_path": "/optional/source/path"
  },
  "files": {
    "dir/a.txt": {
      "checksum": "...",
      "size": 123
    }
  },
  "tree": {
    "dir": {
      "a.txt": {
        "checksum": "...",
        "size": 123
      }
    }
  }
}
```

Design principles:

1. Use relative paths as the primary key.
2. Persist manifest paths in `/` form.
3. Always keep `files` as the verification source of truth.
4. Use the tree only as a display-oriented view.
5. Treat `tree` as optional display data; do not depend on it for verification.

Metadata fields used by the current implementation:

1. `schema_version`
2. `tool_name`
3. `tool_version`
4. `algorithm`
5. `generated_at`
6. `path_style`
7. `root_path` when `--include-root-path` is enabled

## 6. Path Strategy

1. Use `pathlib` for runtime path handling.
2. Normalize manifest paths to relative POSIX-style strings.
3. Do not follow symbolic links by default.
4. Use the manifest `files` keys as the canonical path mapping across platforms.

This means a manifest generated on one operating system can still be consumed on another as long as the relative directory structure is preserved.

## 7. Checksum Strategy

1. Use `hashlib.md5`.
2. Read files in chunks to support large files.
3. Record read failures as `ERROR` items.
4. If scan errors occur during generation, do not write a partial manifest file.

The current chunk size is 1 MiB.

## 8. Verification Rules

During directory verification:

1. `MATCH`: file exists and checksum matches.
2. `MISMATCH`: file exists and checksum does not match. Fails.
3. `MISSING`: file is absent. Fails.
4. `EXTRA`: file exists on disk but not in manifest. Report only.
5. `ERROR`: file cannot be read or processed. Fails.

The command succeeds only when there are no `MISMATCH`, `MISSING`, or `ERROR` items.

Output behavior:

1. Per-file `MATCH` lines are not printed during directory verification.
2. `MATCH` remains visible in the summary counts.
3. Per-file output is reserved for `MISMATCH`, `MISSING`, `EXTRA`, and `ERROR`.
4. Single-file verification still prints `MATCH` or `MISMATCH` directly.

Exit code behavior:

1. `0` when only `MATCH` and optional `EXTRA` entries exist.
2. `1` when any `MISMATCH`, `MISSING`, or `ERROR` entry exists.

## 9. Validation Plan

The first implementation should be validated with these cases:

1. Nested directory generation.
2. Non-ASCII file names.
3. Empty files.
4. Large files.
5. Modified files reported as `MISMATCH`.
6. Deleted files reported as `MISSING`.
7. New files reported as `EXTRA` without failing the command.
8. Explicit checksum verification for a single file.
9. Manifest-based verification for a single file.
10. Manifest-based single-file verification fails without path context when `root_path` metadata is absent.
11. Generation with unreadable files fails without writing a partial manifest.
12. Invoking the top-level CLI with no arguments prints the top-level help text.
13. Invoking a subcommand with no arguments prints that subcommand's help text.
14. Compatibility alias invocation, such as `--generate <dir>`, behaves the same as the canonical subcommand form.
15. The packaging entry point prints help and fails cleanly when PyInstaller is not installed.

## 10. Packaging Strategy

The project supports a release-bundle workflow for end-user distribution.

Build-time inputs:

1. `build_release.py`
2. `install_appimagetool.py`
3. `requirements-build.txt`
4. `filehash_manifest.py`

Build-time behavior:

1. Detect the current platform and architecture.
2. Build a one-file executable with PyInstaller.
3. Collect the executable, `README.md`, `docs/design.md`, `RUN.txt`, and `build-info.json` into a release directory.
4. Emit a `.zip` archive for distribution.
5. On Linux AppImage builds, resolve a local `appimagetool`; if none is found, download one automatically.

Release output layout:

1. `release/filehash-manifest-<platform-tag>/`
2. `release/filehash-manifest-<platform-tag>.zip`

Compatibility note:

1. Windows builds should be produced on Windows.
2. Linux builds should be produced on a representative low-glibc baseline system to maximize runtime compatibility across distributions.
3. The project does not claim that one Linux binary is universally portable across every glibc variant.

Current practical baseline:

1. Use a build environment with `glibc 2.31` when targeting Ubuntu 20.04-compatible AppImage output.
2. The repository provides `build_linux_compat_release.py`, which currently uses `python:3.11-bullseye` to supply that baseline.

## 11. Current Limitations

1. The current implementation only supports MD5.
2. Symbolic links are skipped rather than resolved.
3. The manifest generator performs a full scan each time.
4. There is no built-in interactive update flow for accepting `EXTRA` files into a new manifest.
5. The current release is CLI-only and intentionally does not include TUI behavior.
6. Standalone release artifacts still need to be built separately for each target platform.

## 12. Future Extensions

Possible follow-up work:

1. Add SHA256 support.
2. Add incremental manifest update.
3. Add a simple progress bar.
4. Add a lightweight TUI.
5. Export structured verification reports.
6. Add an interactive confirmation flow for regenerating or updating the manifest when `EXTRA` files are detected.
7. Add CI-based automated multi-platform release builds.

## License

This project is prepared for public release under the MIT License defined in [LICENSE](../LICENSE).