"""Terminal behaviour tests. They run the real app inside a pseudo-terminal,
send key presses, and check the alternate screen, cursor, navigation,
Ctrl+C, resize and terminal restore. Linux/Android only (uses pty + termios)."""
import fcntl
import json
import os
import select
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALT_ON = b"\x1b[?1049h"
ALT_OFF = b"\x1b[?1049l"
HIDE = b"\x1b[?25l"
SHOW = b"\x1b[?25h"


def _make_controlling_terminal():
    os.setsid()
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)


class Session:
    def __init__(self, cfg_dir, cols=100, rows=30, args=()):
        self.master, self.slave = os.openpty()
        self.set_size(cols, rows)
        self.before = termios.tcgetattr(self.slave)
        env = dict(os.environ, TERM="xterm-256color", CSP_TERMUX_CONFIG_DIR=cfg_dir)
        env.pop("COLUMNS", None)
        env.pop("LINES", None)
        self.proc = subprocess.Popen(
            [sys.executable, str(ROOT / "main.py"), *args],
            stdin=self.slave, stdout=self.slave, stderr=self.slave,
            env=env, preexec_fn=_make_controlling_terminal)
        self.log = b""
        self.pending = b""
        self.after = None

    def set_size(self, cols, rows):
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def _pump(self, timeout):
        ready, _, _ = select.select([self.master], [], [], timeout)
        if not ready:
            return False
        try:
            data = os.read(self.master, 65536)
        except OSError:
            return False
        if not data:
            return False
        self.log += data
        self.pending += data
        return True

    def read_until(self, needle, timeout=15):
        """Wait for `needle` in output not yet consumed by an earlier read."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            index = self.pending.find(needle)
            if index >= 0:
                self.pending = self.pending[index + len(needle):]
                return
            if not self._pump(0.1) and self.proc.poll() is not None:
                break
        raise AssertionError(f"never saw {needle!r}; recent output: {self.log[-300:]!r}")

    def send(self, data):
        os.write(self.master, data)

    def finish(self, timeout=20):
        deadline = time.time() + timeout
        while self.proc.poll() is None and time.time() < deadline:
            self._pump(0.1)
        while self._pump(0.05):
            pass
        code = self.proc.wait(timeout=5)
        self.after = termios.tcgetattr(self.slave)
        os.close(self.master)
        os.close(self.slave)
        return code


def _quiet_config(directory):
    path = Path(directory) / "settings.json"
    path.write_text(json.dumps({"animations": False, "color_animations": False}), encoding="utf-8")


class FullScreenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        _quiet_config(self.tmp.name)
        self.cfg = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_uses_alternate_screen_and_restores_terminal(self):
        s = Session(self.cfg)
        s.read_until(b"SYSTEM OPERATIONS")
        self.assertTrue(s.log.startswith(ALT_ON), "app must start by entering the alternate screen")
        self.assertIn(HIDE, s.log)
        self.assertNotIn(b"Welcome to Termux", s.log)
        s.send(b"qq")
        self.assertEqual(s.finish(), 0)
        self.assertGreater(s.log.rindex(ALT_OFF), s.log.index(ALT_ON))
        self.assertIn(SHOW, s.log[s.log.rindex(ALT_OFF) - 40:] + s.log[s.log.rindex(ALT_OFF):])
        self.assertEqual(s.after, s.before, "terminal settings must be restored exactly")

    def test_every_screen_opens_and_returns(self):
        s = Session(self.cfg)
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"1\r")
        s.read_until(b"HEALTH SCORE")
        s.send(b"b")
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"2\r")
        s.read_until(b"CPU LOAD")
        s.send(b"b")
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"3\r")
        s.read_until(b"TOP PROCESSES")
        s.send(b"b")
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"4\r")
        s.read_until(b"CONFIGURATION")
        s.send(b"b")
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"qq")
        self.assertEqual(s.finish(), 0)
        self.assertEqual(s.after, s.before)

    def test_ctrl_c_restores_screen_and_terminal(self):
        s = Session(self.cfg)
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"\x03")
        code = s.finish()
        self.assertEqual(code, 130)
        self.assertIn(ALT_OFF, s.log)
        self.assertEqual(s.after, s.before)

    def test_resize_redraws_to_new_size(self):
        s = Session(self.cfg, cols=100, rows=30)
        s.read_until(b"SYSTEM OPERATIONS")
        s.set_size(120, 40)
        s.read_until(b"\x1b[40;1H", timeout=8)  # footer moves to the new last row
        s.send(b"qq")
        self.assertEqual(s.finish(), 0)

    def test_configuration_saves_permanently(self):
        s = Session(self.cfg)
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"4\r")
        s.read_until(b"CONFIGURATION")
        s.send(b"3\r")  # toggle colors off
        s.read_until(b"Saved.")
        s.send(b"b")
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"qq")
        self.assertEqual(s.finish(), 0)
        saved = json.loads((Path(self.cfg) / "settings.json").read_text(encoding="utf-8"))
        self.assertFalse(saved["color"])


class TouchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        _quiet_config(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_tap_on_system_monitor_row_opens_it(self):
        s = Session(self.tmp.name, cols=100, rows=30)
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"\x1b[<0;10;19M")  # press at column 10, row 19 = the "02 LIVE SYSTEM MONITOR" row
        s.read_until(b"CPU LOAD")
        s.send(b"qq")
        self.assertEqual(s.finish(), 0)
        self.assertEqual(s.after, s.before)

    def test_footer_button_tap_goes_back(self):
        s = Session(self.tmp.name, cols=100, rows=30)
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"2\r")
        s.read_until(b"CPU LOAD")
        # footer is the last row. " [r] Refresh " takes columns 1-13, so "[b] Back" spans 14-23.
        s.send(b"\x1b[<0;16;30M")
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"qq")
        self.assertEqual(s.finish(), 0)

    def test_touch_off_never_enables_mouse_reporting(self):
        Path(self.tmp.name, "settings.json").write_text(
            json.dumps({"animations": False, "color_animations": False, "touch": False}), encoding="utf-8")
        s = Session(self.tmp.name)
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"qq")
        self.assertEqual(s.finish(), 0)
        self.assertNotIn(b"\x1b[?1000h", s.log)

    def test_touch_on_enables_and_disables_mouse_reporting(self):
        s = Session(self.tmp.name)
        s.read_until(b"SYSTEM OPERATIONS")
        s.send(b"qq")
        self.assertEqual(s.finish(), 0)
        self.assertIn(b"\x1b[?1000h", s.log)
        self.assertIn(b"\x1b[?1000l", s.log)


class NoTerminalTests(unittest.TestCase):
    def test_refuses_to_run_without_a_terminal(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, CSP_TERMUX_CONFIG_DIR=tmp)
            result = subprocess.run([sys.executable, str(ROOT / "main.py")],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    env=env, input=b"", timeout=20)
            self.assertEqual(result.returncode, 1)
            self.assertIn(b"interactive terminal", result.stdout)


if __name__ == "__main__":
    unittest.main()
