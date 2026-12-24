import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main as app  # noqa: E402
from core import anim  # noqa: E402
from core import settings  # noqa: E402
from core import ui  # noqa: E402

ITEMS = [("01", "SYSTEM INTELLIGENCE", "Health \u00b7 CPU \u00b7 Thermal \u00b7 RAM \u00b7 Storage \u00b7 Network"),
         ("02", "LIVE SYSTEM MONITOR", "Real-time CPU \u00b7 RAM \u00b7 Network visualization"),
         ("03", "PROCESS MONITOR", "Active processes \u00b7 Memory consumption"),
         ("04", "CONFIGURATION", "Interface \u00b7 Color themes \u00b7 Animations \u00b7 Refresh rate")]
EXIT = ("00", "EXIT TOOLKIT", "")


def box_lines(lines):
    out = []
    for line in lines:
        plain = ui.ESC_RE.sub("", line)
        out.append(plain)
        if plain.startswith("\u255a"):
            break
    return out


class LayoutTests(unittest.TestCase):
    def check_widths(self, width):
        for name in ("neon", "cyber", "amber", "mono"):
            ui.apply_theme(name)
            ui.set_color(True)
            lines = ui.main_screen(width, "ShahidHackerBoy", "ANDROID / TERMUX", ITEMS, EXIT,
                                   shimmer=5, pulse=False)
            for plain in box_lines(lines):
                self.assertEqual(ui.visible_len(plain), width, f"{name} width {width}: {plain!r}")
        ui.apply_theme("neon")

    def test_main_screen_aligned_at_several_widths(self):
        for width in (36, 52, 72, 76):
            self.check_widths(width)

    def test_hero_compact_box_aligned(self):
        ui.set_color(False)
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            ui.hero("Developer: ShahidHackerBoy")
        rows = [line for line in buffer.getvalue().splitlines() if line[:1] in ("\u2554", "\u2551", "\u255a")]
        self.assertTrue(rows)
        self.assertEqual(len({len(row) for row in rows}), 1)
        ui.set_color(True)

    def test_fit_truncates(self):
        self.assertEqual(ui.fit("abcdefgh", 6), "abc...")
        self.assertEqual(ui.fit("abc", 6), "abc")

    def test_theme_switch_changes_palette(self):
        ui.apply_theme("amber")
        self.assertEqual(ui.SKY, "\033[38;5;214m")
        self.assertEqual(ui.theme_name(), "amber")
        ui.apply_theme("does-not-exist")
        self.assertEqual(ui.theme_name(), "neon")


class MenuTests(unittest.TestCase):
    def test_normalize_choice(self):
        self.assertEqual(app.normalize_choice("01"), "1")
        self.assertEqual(app.normalize_choice("4"), "4")
        self.assertEqual(app.normalize_choice("00"), "0")
        self.assertEqual(app.normalize_choice(" EXIT "), "0")
        self.assertEqual(app.normalize_choice("9"), "9")


class SettingsValidationTests(unittest.TestCase):
    def test_bad_values_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = settings.settings_path(tmp)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{"theme": "neon-glow", "anim_speed": "warp", '
                            '"refresh_seconds": 99, "animations": "yes"}', encoding="utf-8")
            cfg = settings.load(tmp)
            self.assertEqual(cfg["theme"], "neon")
            self.assertEqual(cfg["anim_speed"], "normal")
            self.assertEqual(cfg["refresh_seconds"], 10.0)
            self.assertTrue(cfg["animations"])

    def test_new_keys_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings.load(tmp)
            cfg.update(theme="cyber", anim_speed="fast", color_animations=False)
            settings.save(tmp, cfg)
            again = settings.load(tmp)
            self.assertEqual((again["theme"], again["anim_speed"], again["color_animations"]),
                             ("cyber", "fast", False))


class AnimTests(unittest.TestCase):
    def test_scan_returns_value_when_disabled(self):
        self.assertEqual(anim.run_with_scan("x", lambda a, b: a + b, 2, 3), 5)

    def test_threaded_path_returns_value_and_raises(self):
        original = anim.is_enabled
        anim.is_enabled = lambda: True
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(anim.run_with_scan("x", lambda: 42), 42)
                with self.assertRaises(ValueError):
                    anim.run_with_scan("x", lambda: (_ for _ in ()).throw(ValueError("boom")))
        finally:
            anim.is_enabled = original

    def test_sparkline(self):
        self.assertEqual(len(anim.sparkline([0, 50, 100, None])), 4)
        self.assertEqual(anim.sparkline([]), "")


if __name__ == "__main__":
    unittest.main()
