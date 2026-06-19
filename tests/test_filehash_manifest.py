from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = PROJECT_ROOT / "filehash_manifest.py"


class ChecksumManifestCliTest(unittest.TestCase):
    def run_cli(self, *args: str, cwd: Optional[Path] = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["python3", str(SCRIPT_PATH), *args],
            cwd=cwd or PROJECT_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_no_arguments_prints_help(self) -> None:
        result = self.run_cli()

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("usage: filehash_manifest.py", result.stdout)
        self.assertIn("Generate and verify MD5 checksum manifests", result.stdout)

    def test_subcommand_without_arguments_prints_help(self) -> None:
        result = self.run_cli("generate")

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("usage: filehash_manifest.py generate", result.stdout)
        self.assertIn("--dir", result.stdout)

    def write_text(self, path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def assert_no_match_detail_line(self, output: str) -> None:
        self.assertFalse(any(line.startswith("MATCH:") for line in output.splitlines()), msg=output)

    def test_generate_manifest_contains_files_and_tree(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            input_dir = temp_root / "input"
            output_file = temp_root / "manifest.json"
            self.write_text(input_dir / "sub" / "file.txt", "hello\n")

            result = self.run_cli(
                "generate",
                "--dir",
                str(input_dir),
                "--output",
                str(output_file),
                "--format",
                "both",
                "--include-root-path",
            )

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            manifest = json.loads(output_file.read_text(encoding="utf-8"))
            self.assertIn("files", manifest)
            self.assertIn("tree", manifest)
            self.assertIn("sub/file.txt", manifest["files"])
            self.assertEqual(manifest["metadata"]["path_style"], "posix")

    def test_generate_shorthand_uses_default_output(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            input_dir = temp_root / "input"
            self.write_text(input_dir / "demo.txt", "demo\n")

            result = self.run_cli("--generate", str(input_dir), cwd=temp_root)

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            output_file = temp_root / "input.manifest.json"
            self.assertTrue(output_file.is_file())
            manifest = json.loads(output_file.read_text(encoding="utf-8"))
            self.assertIn("demo.txt", manifest["files"])

    def test_verify_manifest_reports_extra_without_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            input_dir = temp_root / "input"
            output_file = temp_root / "manifest.json"
            self.write_text(input_dir / "base.txt", "base\n")

            generate_result = self.run_cli(
                "generate",
                "--dir",
                str(input_dir),
                "--output",
                str(output_file),
                "--format",
                "tree",
                "--include-root-path",
            )
            self.assertEqual(generate_result.returncode, 0, msg=generate_result.stderr)

            self.write_text(input_dir / "extra.txt", "extra\n")
            verify_result = self.run_cli(
                "verify-manifest",
                "--dir",
                str(input_dir),
                "--manifest",
                str(output_file),
            )

            self.assertEqual(verify_result.returncode, 0, msg=verify_result.stdout)
            self.assertIn("EXTRA: extra.txt", verify_result.stdout)
            self.assert_no_match_detail_line(verify_result.stdout)
            self.assertIn("FINAL_STATUS: PASS", verify_result.stdout)

    def test_verify_manifest_fails_on_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            input_dir = temp_root / "input"
            output_file = temp_root / "manifest.json"
            target_file = input_dir / "file.txt"
            self.write_text(target_file, "before\n")

            generate_result = self.run_cli(
                "generate",
                "--dir",
                str(input_dir),
                "--output",
                str(output_file),
            )
            self.assertEqual(generate_result.returncode, 0, msg=generate_result.stderr)

            self.write_text(target_file, "after\n")
            verify_result = self.run_cli(
                "verify-manifest",
                "--dir",
                str(input_dir),
                "--manifest",
                str(output_file),
            )

            self.assertEqual(verify_result.returncode, 1)
            self.assertIn("MISMATCH: file.txt", verify_result.stdout)
            self.assert_no_match_detail_line(verify_result.stdout)
            self.assertIn("FINAL_STATUS: FAIL", verify_result.stdout)

    def test_verify_file_by_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            input_dir = temp_root / "input"
            output_file = temp_root / "manifest.json"
            target_file = input_dir / "sub" / "target.txt"
            self.write_text(target_file, "value\n")

            generate_result = self.run_cli(
                "generate",
                "--dir",
                str(input_dir),
                "--output",
                str(output_file),
                "--include-root-path",
            )
            self.assertEqual(generate_result.returncode, 0, msg=generate_result.stderr)

            verify_result = self.run_cli(
                "verify-file",
                "--file",
                str(target_file),
                "--manifest",
                str(output_file),
            )

            self.assertEqual(verify_result.returncode, 0, msg=verify_result.stdout)
            self.assertIn("MATCH:", verify_result.stdout)

    def test_verify_file_by_manifest_requires_root_context(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            input_dir = temp_root / "input"
            output_file = temp_root / "manifest.json"
            target_file = input_dir / "sub" / "target.txt"
            self.write_text(target_file, "value\n")

            generate_result = self.run_cli(
                "generate",
                "--dir",
                str(input_dir),
                "--output",
                str(output_file),
            )
            self.assertEqual(generate_result.returncode, 0, msg=generate_result.stderr)

            verify_result = self.run_cli(
                "verify-file",
                "--file",
                str(target_file),
                "--manifest",
                str(output_file),
            )

            self.assertEqual(verify_result.returncode, 1)
            self.assertIn("provide --root-dir or generate manifest with --include-root-path", verify_result.stderr)

    @unittest.skipUnless(os.name == "posix", "permission-based scan error test requires POSIX permissions")
    def test_generate_does_not_write_partial_manifest_on_scan_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            input_dir = temp_root / "input"
            output_file = temp_root / "manifest.json"
            locked_file = input_dir / "locked.txt"
            self.write_text(locked_file, "secret\n")
            locked_file.chmod(0)

            try:
                result = self.run_cli(
                    "generate",
                    "--dir",
                    str(input_dir),
                    "--output",
                    str(output_file),
                )
            finally:
                locked_file.chmod(0o600)

            self.assertEqual(result.returncode, 1)
            self.assertIn("ERROR:", result.stdout)
            self.assertFalse(output_file.exists())


if __name__ == "__main__":
    unittest.main()