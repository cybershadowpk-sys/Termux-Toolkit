import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import collectors as col  # noqa: E402
from core import health  # noqa: E402
from core import ui  # noqa: E402
from modules.system import sysinfo  # noqa: E402


class CollectorTests(unittest.TestCase):
    def test_human_bytes(self):
        self.assertEqual(col.human_bytes(0), "0 B")
        self.assertEqual(col.human_bytes(1536), "1.5 KB")
        self.assertEqual(col.human_bytes(1024 ** 3), "1.0 GB")
        self.assertIsNone(col.human_bytes(None))

    def test_format_uptime(self):
        self.assertEqual(col.format_uptime(90061), "1d 1h 1m")
        self.assertIsNone(col.format_uptime(None))

    def test_parse_meminfo(self):
        mem = col.parse_meminfo("MemTotal:       4000000 kB\nMemAvailable:   1000000 kB\n")
        self.assertEqual(mem["used"], 3000000 * 1024)
        self.assertEqual(mem["percent"], 75.0)
        self.assertIsNone(col.parse_meminfo(""))

    def test_parse_cpu_model(self):
        self.assertEqual(col.parse_cpu_model("Hardware\t: Snapdragon 8\n"), "Snapdragon 8")
        self.assertIsNone(col.parse_cpu_model(None))

    def test_parse_freq(self):
        self.assertEqual(col.parse_freq_values(["1800000\n", None, "bad", "2400000"]),
                         [1800000, 2400000])

    def test_parse_thermal_units(self):
        readings = col.parse_thermal([("cpu-thermal", "45000"), ("bat", "38"), ("x", "junk")])
        self.assertEqual(readings, [("cpu-thermal", 45.0), ("bat", 38.0)])

    def test_parse_net_dev(self):
        text = ("Inter-|   Receive\n face |bytes\n"
                "    lo: 100 0 0 0 0 0 0 0 100 0 0 0 0 0 0 0\n"
                " wlan0: 2000 1 0 0 0 0 0 0 3000 2 0 0 0 0 0 0\n")
        self.assertEqual(col.parse_net_dev(text), {"wlan0": (2000, 3000)})

    def test_parse_uptime(self):
        self.assertEqual(col.parse_uptime("12345.67 9000.1\n"), 12345.67)
        self.assertIsNone(col.parse_uptime(""))

    def test_parse_battery_json(self):
        info = col.parse_battery_json('{"percentage": 80, "status": "DISCHARGING", "temperature": 30.5}')
        self.assertEqual(info["percentage"], 80)
        self.assertIsNone(col.parse_battery_json("not json"))

    def test_scan_home_counts_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "projects"))
            with open(os.path.join(tmp, "projects", "a.bin"), "wb") as fh:
                fh.write(b"x" * 1000)
            with open(os.path.join(tmp, "note.txt"), "wb") as fh:
                fh.write(b"y" * 200)
            result = col.scan_home(tmp)
            self.assertEqual(result["total_bytes"], 1200)
            self.assertFalse(result["partial"])
            self.assertEqual(result["top"][0], ("projects", 1000))

    def test_collect_all_has_all_keys(self):
        data = col.collect_all()
        for key in ("device", "cpu", "cpu_freq", "thermal", "memory", "storage", "network",
                    "software", "uptime_seconds", "battery", "collected_at"):
            self.assertIn(key, data)


class HealthTests(unittest.TestCase):
    def base(self, **overrides):
        data = {
            "storage": {"percent": 50.0},
            "memory": {"percent": 50.0},
            "cpu": {"CPU cores": "8", "Load average": "1.00 0.9 0.8"},
            "thermal": {"max_c": 35.0},
            "battery": {"percentage": 80, "status": "DISCHARGING", "temperature": 30},
            "network": {"interfaces": [{"name": "wlan0", "state": "up"}]},
        }
        data.update(overrides)
        return data

    def test_healthy_device_gets_high_grade(self):
        report = health.analyze(self.base())
        self.assertEqual(report["score"], 100)
        self.assertEqual(report["grade"], "A")

    def test_critical_storage_lowers_score(self):
        report = health.analyze(self.base(storage={"percent": 95.0}))
        self.assertLess(report["score"], 80)
        levels = [f["level"] for f in report["findings"]]
        self.assertIn("critical", levels)

    def test_missing_data_does_not_crash(self):
        report = health.analyze({})
        self.assertIn(report["grade"], "ABCDF")
        self.assertTrue(report["findings"])

    def test_hot_device_warning(self):
        report = health.analyze(self.base(thermal={"max_c": 58.0}))
        self.assertTrue(any(f["level"] == "critical" for f in report["findings"]))


class RenderTests(unittest.TestCase):
    def test_rows_handle_all_missing_values(self):
        empty = {"device": {}, "cpu": {}, "memory": None, "storage": None, "network": None,
                 "software": {}, "uptime_seconds": None, "battery": None, "collected_at": "now"}
        titles = [title for title, _ in sysinfo.build_rows(empty)]
        self.assertIn("BATTERY", titles)
        self.assertIn("NETWORK", titles)
        self.assertEqual(ui.display(None), ui.NA_TEXT)

    def test_bar_bounds(self):
        self.assertIn("100.0%", ui.bar(150))
        self.assertIn("0.0%", ui.bar(-5))

    def test_save_report_writes_file(self):
        data = col.collect_all()
        with tempfile.TemporaryDirectory() as tmp:
            path = sysinfo.save_report(data, tmp)
            text = path.read_text(encoding="utf-8")
            self.assertIn("HEALTH SCORE", text)
            self.assertIn("NETWORK", text)


if __name__ == "__main__":
    unittest.main()
