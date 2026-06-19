# Checksum Manifest Automated Release Plan

## 1. Goal

This document defines an automated release plan for `filehash-manifest` so end users can obtain ready-to-run binaries without installing Python.

The repository already has a local packaging entry point through `build_release.py`. Release automation should reuse that path instead of creating a second packaging implementation.

## 2. Scope

Included:

1. Automated build triggers.
2. Per-platform packaging strategy.
3. Artifact naming rules.
4. Validation before publishing.
5. Release publication flow.
6. Failure handling rules.

Not included:

1. Code signing.
2. macOS notarization.
3. Cross-compiling all target binaries from one host.
4. Automatic manifest update logic.

## 3. Current Baseline

Current repository assets relevant to release automation:

1. `filehash_manifest.py`: application entry point.
2. `build_release.py`: local packaging script.
3. `validate_linux_release.py`: local Linux AppImage validation script.
4. `generate_release_notes.py`: release notes generator.
5. `requirements-build.txt`: build dependency list.
6. `VERSION`: default version source.
7. `README.md`: usage instructions.
8. `docs/design.md`: design description.

Current local packaging behavior:

1. Build a one-file executable with PyInstaller.
2. Create a release bundle directory.
3. Copy the binary, `README.md`, `docs/design.md`, `RUN.txt`, and `build-info.json` into the bundle.
4. Create a zip archive from that bundle.
5. On Linux, optionally build an `.AppImage` artifact.
6. Embed the release version into artifact names and metadata.

## 4. Release Targets

Recommended initial targets:

1. `windows-x86_64`
2. `linux-x86_64`

Expected release form by platform:

1. Windows: no-install single-file `.exe` inside the bundle and zip.
2. Linux: bundle zip plus standalone `.AppImage`.

Linux compatibility policy:

1. Build the Linux artifact on the oldest supported Ubuntu baseline.
2. Validate the resulting `.AppImage` on several recent Ubuntu versions.
3. Do not assume that a build on the newest Ubuntu runner is sufficient evidence of compatibility for older releases.

Optional later targets:

1. `linux-arm64`
2. `macos-arm64`
3. `macos-x86_64`

## 5. Trigger Strategy

Recommended CI/CD triggers:

1. Pull request build validation.
2. Manual dispatch build.
3. Tag-triggered official release.

Recommended policy:

1. Pull requests build and validate artifacts, but do not publish them.
2. Manual dispatch supports dry-run and troubleshooting.
3. Semantic version tags publish official release assets.
4. Release notes are generated from repository scripts rather than handwritten in the workflow body.
5. Manual dispatch may override the Linux build baseline runner for comparison builds.

## 6. Pipeline Stages

### 6.1 Validate Source

Run before packaging:

1. `python -m py_compile filehash_manifest.py build_release.py`
2. `python -m unittest tests.test_filehash_manifest`
3. `python generate_release_notes.py --version <version>`

### 6.2 Install Build Dependencies

Run:

1. `python -m pip install -r requirements-build.txt`

### 6.3 Build Release Bundle

Run:

1. `python build_release.py`
2. On Linux release jobs, `python build_release.py --appimage --appimagetool <path>`
3. Generate release notes with `python generate_release_notes.py --version <version> --platform <platform> ... --output <file>`

Expected outputs:

1. `release/filehash-manifest-<platform-tag>/`
2. `release/filehash-manifest-<platform-tag>.zip`
3. `release/filehash-manifest-<platform-tag>.AppImage` on Linux when AppImage packaging is enabled

### 6.4 Validate Artifacts

Recommended checks:

1. Verify the expected zip exists.
2. Verify the expected bundle directory exists.
3. Verify the packaged binary exists.
4. Run the packaged binary with `--help`.
5. Inspect `build-info.json` for expected metadata.

### 6.5 Publish Release

For official tag builds:

1. Upload zip files to the release page.
2. Optionally upload unpacked bundles as CI artifacts.
3. Publish release notes with supported platform list and limitations.

## 7. Artifact Naming

Bundle directory:

1. `filehash-manifest-<platform-tag>/`

Archive:

1. `filehash-manifest-<platform-tag>.zip`

Examples:

1. `filehash-manifest-windows-x86_64.zip`
2. `filehash-manifest-linux-x86_64.zip`

## 8. Recommended CI Matrix

Minimal first-stage matrix:

1. `windows-latest` with Python 3.11
2. `ubuntu-20.04` with Python 3.11 for Linux artifact generation

Recommended artifact policy:

1. Windows job uploads zip artifacts containing the `.exe`.
2. Linux job uploads both the zip artifact and the `.AppImage`.

Recommended Linux compatibility validation matrix:

1. `ubuntu-20.04`
2. `ubuntu-22.04`
3. `ubuntu-24.04`

Recommended default policy:

1. Use `ubuntu-20.04` as the default Linux build baseline.
2. Only override the baseline manually when validating a newer builder environment on purpose.

Suggested matrix fields:

1. `os`
2. `python-version`
3. `platform-tag`
4. `release-version`

## 9. Reference Workflow Shape

The repository does not yet contain a committed CI workflow. A practical workflow should follow this order:

1. Checkout source.
2. Set up Python.
3. Install build dependencies.
4. Run syntax and unittest validation.
5. Run `python build_release.py --tag <platform-tag>`.
6. Verify artifacts.
7. Upload artifacts.
8. On tag builds, publish release assets.

The repository now includes a GitHub Actions implementation at `.github/workflows/release.yml` that follows this shape.

That workflow is expected to:

1. Resolve the release version from the Git tag or manual input.
2. Pass that version into `build_release.py`.
3. Generate release notes through `generate_release_notes.py`.
4. Publish both Windows and Linux artifacts, including the Linux `.AppImage`.
5. Validate exact artifact names before upload and before publish.
6. Validate the Linux `.AppImage` across multiple Ubuntu runner versions instead of only the latest one.

If the repository is hosted on GitHub, GitHub Actions is the most direct implementation. If it is hosted elsewhere, the same stages can be translated into GitLab CI, Jenkins, or another runner-based system.

## 10. Release Notes Policy

Every official release should include:

1. Version number.
2. Published platform artifacts.
3. Current limitations.
4. Whether Python is required for end users.

Recommended limitations to repeat in release notes:

1. Only MD5 is currently supported.
2. Symbolic links are skipped.
3. `EXTRA` files do not fail directory verification.
4. Single-file verification may require `--root-dir` if `root_path` is absent in the manifest.
5. Linux runtime compatibility still depends on the builder baseline even when an `.AppImage` is produced.
6. Ubuntu 20.04 / 22.04 / 24.04 validation is a strong smoke signal, but not a substitute for every downstream distribution-specific test.

## 11. Failure Handling

If validation fails:

1. Stop the release job.
2. Do not attempt packaging or publishing.

If one platform build fails:

1. Mark the overall release as failed.
2. Do not silently publish only a subset unless partial release is an explicit policy.

If publishing fails after successful builds:

1. Keep generated zip files as CI artifacts.
2. Retry only the publish stage if the platform supports staged retries.

If AppImage creation fails while the Linux zip succeeds:

1. Treat the Linux release job as failed.
2. Do not publish an incomplete Linux release.

## 12. Implementation Order

Recommended rollout order:

1. Commit this release automation plan.
2. Add CI workflow for build validation on pull requests.
3. Add tag-triggered release publishing.
4. Add version injection and generated release notes.
5. Add local Linux AppImage validation script.
6. Add signing or notarization later only if required.

## 13. Success Criteria

This plan is considered implemented when:

1. A version tag automatically produces Windows and Linux release zip files.
2. The Linux build also produces an `.AppImage`.
3. Each artifact contains the expected binary and bundled documents.
4. The packaged executable prints `--help` successfully on its target platform.
5. Failed builds do not produce silent partial releases.

Current status:

1. Local Linux packaging and AppImage validation have been executed successfully.
2. The repository now contains an actual GitHub Actions workflow implementation.
3. The workflow has been updated to use Ubuntu 20.04 as the Linux build baseline and Ubuntu 20.04 / 22.04 / 24.04 as compatibility smoke-test targets.
4. The remaining unverified path is the hosted Windows runner execution and tag-driven publish on the target forge.

## 14. Next Step

The next engineering step after approving this plan is to commit an actual CI workflow file that automates:

1. test
2. package
3. artifact upload
4. release publish

## License

The release automation described here is intended to publish the project under the MIT License defined in [LICENSE](../LICENSE).