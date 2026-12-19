"""変更ファイル行数ゲートと201行の負例を検査する。"""
import tempfile
import unittest
from pathlib import Path

from check_file_length import check


class FileLengthTests(unittest.TestCase):
    def test_two_hundred_lines_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ok.rs"
            path.write_text("x\n" * 200, encoding="utf-8")
            self.assertEqual(check([path]), [])

    def test_two_hundred_one_lines_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "too-long.rs"
            path.write_text("x\n" * 201, encoding="utf-8")
            self.assertEqual(check([path]), [f"{path}: 201 > 200"])


if __name__ == "__main__":
    unittest.main()
