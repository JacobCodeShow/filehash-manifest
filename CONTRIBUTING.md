# Contributing

## Scope

This project focuses on a cross-platform file hash manifest CLI and its release tooling.

Current priorities:

1. Core manifest correctness.
2. Cross-platform CLI behavior.
3. Windows standalone packaging.
4. Linux AppImage packaging and compatibility validation.
5. Release automation stability.

## Before You Start

Before opening a pull request:

1. Read [README.md](README.md).
2. Read [docs/design.md](docs/design.md) if the change affects behavior.
3. Read [docs/release-automation.md](docs/release-automation.md) if the change affects packaging or release flow.

## Local Development

Recommended local checks:

```bash
python3 -m py_compile filehash_manifest.py build_release.py generate_release_notes.py validate_linux_release.py tests/test_filehash_manifest.py
python3 -m unittest tests.test_filehash_manifest
```

If you are changing Linux release behavior, also validate the AppImage path when possible:

```bash
python3 validate_linux_release.py --appimagetool /path/to/appimagetool
```

## Contribution Rules

1. Keep changes focused.
2. Do not commit local build outputs.
3. Do not commit generated release bundles or AppImage files.
4. Update the relevant Markdown docs when behavior changes.
5. Keep the Linux compatibility baseline policy aligned with the workflow and release documentation.

## Pull Request Expectations

A good pull request should include:

1. What changed.
2. Why it changed.
3. What commands you used to validate it.
4. Any cross-platform or packaging risk that still remains.

## Issue Quality

When filing issues:

1. Include operating system and version.
2. Include the exact command used.
3. Include the expected result and actual result.
4. If the issue is packaging-related, include whether it came from source mode, Windows bundle, zip bundle, or AppImage.

## License

By contributing, you agree that your contributions will be distributed under the MIT License in [LICENSE](LICENSE).