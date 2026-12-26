import os
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.system import cleaner  # noqa: E402


class CleanerTests(unittest.TestCase):
    def test_dir_size_counts_bytes_and_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "sub"))
            Path(tmp, "a.bin").write_bytes(b"x" * 300)
            Path(tmp, "sub", "b.bin").write_bytes(b"y" * 200)
            total, files = cleaner.dir_size(tmp)
            self.assertEqual(total, 500)
            self.assertEqual(files, 2)

    def test_missing_folder_is_reported_not_crashed(self):
        self.assertEqual(cleaner.dir_size("/definitely/not/here"), (None, 0))

    def test_scan_returns_rows_for_each_location(self):
        rows = cleaner.scan()
        self.assertEqual(len(rows), len(cleaner.cache_locations()))
        for row in rows:
            self.assertIn("label", row)
            self.assertIn("size", row)


if __name__ == "__main__":
    unittest.main()
