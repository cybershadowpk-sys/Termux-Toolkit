import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import anim  # noqa: E402
from core import settings  # noqa: E402
from modules.system import live  # noqa: E402
from modules.system import processes  # noqa: E402


class AnimTests(unittest.TestCase):
    def test_sparkline_length_and_chars(self):
        line = anim.sparkline([0, 50, 100, None])
        self.assertEqual(len(line), 4)
        self.assertEqual(line[-2], anim.SPARK[-1])

    def test_sparkline_fixed_scale(self):
        self.assertEqual(anim.sparkline([0], top=100), anim.SPARK[0])
        self.assertEqual(anim.sparkline([]), "")


class SettingsTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings.load(tmp)
            self.assertTrue(cfg["animations"])
            cfg["animations"] = False
            cfg["refresh_seconds"] = 2.5
            settings.save(tmp, cfg)
            again = settings.load(tmp)
            self.assertFalse(again["animations"])
            self.assertEqual(again["refresh_seconds"], 2.5)

    def test_bad_file_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = settings.settings_path(tmp)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{ broken", encoding="utf-8")
            self.assertEqual(settings.load(tmp), settings.DEFAULTS)


class ProcessTests(unittest.TestCase):
    def test_parse_status(self):
        text = "Name:\tpython3\nState:\tS (sleeping)\nVmRSS:\t   2048 kB\n"
        item = processes.parse_status(text)
        self.assertEqual(item["name"], "python3")
        self.assertEqual(item["state"], "S")
        self.assertEqual(item["rss"], 2048 * 1024)
        self.assertIsNone(processes.parse_status(""))

    def test_read_processes_returns_structure(self):
        snap = processes.read_processes(limit=3)
        if snap is not None:
            self.assertLessEqual(len(snap["top"]), 3)


class LiveTests(unittest.TestCase):
    def test_cpu_percent(self):
        self.assertEqual(live.cpu_percent({"CPU cores": "4", "Load average": "2.00 1 1"}), 50.0)
        self.assertIsNone(live.cpu_percent({}))

    def test_live_runs_limited_frames(self):
        live.run(ROOT, interval=0, max_frames=2)


if __name__ == "__main__":
    unittest.main()
