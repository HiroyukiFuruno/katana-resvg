import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from local_release_verify import stage


class ReleaseVerification(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "requires the Windows build entry point")
    def test_failed_cargo_build_only_removes_its_own_targets(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            sibling = root / "other-build"
            sibling.mkdir()
            sentinel = sibling / "data"
            sentinel.write_bytes(b"keep")
            env = dict(os.environ, CARGO_TARGET_DIR=str(sibling),
                       CARGO_ENCODED_RUSTFLAGS="--invalid-release-verification-flag")
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("local_release_verify.py")), str(root)],
                capture_output=True, text=True, env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("invalid-release-verification-flag", result.stderr)
            report, = root.glob("run-*/targets.json")
            info = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(info["status"], "incomplete")
            self.assertEqual(set(info["targets"]), {"main", "thumbnailer"})
            for target in info["targets"].values():
                self.assertFalse(Path(target["path"]).parent.exists())
            self.assertFalse((report.parent / "artifacts").exists())
            self.assertEqual(sentinel.read_bytes(), b"keep")

    def test_repeat_isolated_from_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            existing = root / "existing"
            existing.mkdir()
            (existing / "data").write_bytes(b"keep")
            env = dict(os.environ, CARGO_TARGET_DIR=str(existing), CARGO_BUILD_BUILD_DIR=str(existing))
            paths = set()
            for _ in range(2):
                run = subprocess.check_output(
                    [sys.executable, str(Path(__file__).with_name("local_release_verify.py")),
                     str(root / "reports"), "--metadata-only"],
                    text=True, env=env,
                )
                record = json.loads((Path(run.strip()) / "targets.json").read_text())
                self.assertEqual(record["status"], "metadata-only")
                self.assertEqual(set(record["targets"]), {"main", "thumbnailer"})
                for info in record["targets"].values():
                    target = Path(info["path"])
                    self.assertFalse(target.parent.exists())
                    self.assertNotEqual(target, existing)
                    paths.add(target)
            self.assertEqual(len(paths), 4)
            self.assertEqual(list(existing.iterdir()), [existing / "data"])
            self.assertEqual((existing / "data").read_bytes(), b"keep")

    def test_failed_and_interrupted_staging_is_not_published(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input"
            source.write_bytes(b"payload")

            def interrupted():
                yield source
                raise KeyboardInterrupt

            with self.assertRaises(KeyboardInterrupt):
                stage(interrupted(), root)
            with self.assertRaises(ValueError):
                stage([source, root / "missing"], root)
            self.assertEqual(list(root.iterdir()), [source])
            stage([source], root)
            self.assertEqual((root / "artifacts/input").read_bytes(), b"payload")
