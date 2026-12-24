"""Full-screen application for CSP TERMUX TOOLKIT.

Screens: Dashboard, System Intelligence, Live Monitor, Process Monitor, Configuration.
Each screen is drawn in the alternate screen buffer. Module output is captured
and placed in the frame, so the monitoring code is reused unchanged.
"""
import contextlib
import io
import logging
import os
import platform as pyplatform
import re
import shutil
import threading
import time
from pathlib import Path

from core import anim
from core import collectors as col
from core import settings
from core import ui
from core.screen import Screen
from core.version import DEVELOPER
from modules.system import live
from modules.system import processes
from modules.system import sysinfo

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = settings.user_config_dir()
FLAGS = {"no_color": False, "no_anim": False}

MENU_ITEMS = [
    ("01", "SYSTEM INTELLIGENCE", "Health \u00b7 CPU \u00b7 Thermal \u00b7 RAM \u00b7 Storage \u00b7 Network"),
    ("02", "LIVE SYSTEM MONITOR", "Real-time CPU \u00b7 RAM \u00b7 Network visualization"),
    ("03", "PROCESS MONITOR", "Active processes \u00b7 Memory consumption"),
    ("04", "CONFIGURATION", "Interface \u00b7 Color themes \u00b7 Animations \u00b7 Refresh rate"),
]
EXIT_ITEM = ("00", "EXIT TOOLKIT", "")
ROUTE_KEYS = {"1": "sysinfo", "2": "live", "3": "processes", "4": "config"}
REFRESH_PRESETS = (0.5, 1.0, 2.0, 5.0, 10.0)
SPEEDS = ("slow", "normal", "fast")
BUTTONS = {
    "dashboard": [("1", "System"), ("2", "Live"), ("3", "Process"), ("4", "Config"), ("0", "Exit")],
    "sysinfo": [("r", "Refresh"), ("d", "Deep scan"), ("s", "Save"), ("b", "Back"), ("q", "Exit")],
    "live": [("r", "Refresh"), ("b", "Back"), ("q", "Exit")],
    "processes": [("r", "Refresh"), ("b", "Back"), ("q", "Exit")],
    "config": [("1", "Anim"), ("2", "ColAnim"), ("3", "Color"), ("4", "Theme"), ("5", "Speed"),
               ("6", "Refresh"), ("7", "Touch"), ("b", "Back"), ("q", "Exit")],
}
CLEAR_RE = re.compile(r"\x1b\[2J\x1b\[H")


def normalize_choice(raw):
    """Accept '1' or '01' for options, '0', '00', 'q' or 'exit' to quit."""
    raw = (raw or "").strip().lower()
    if raw in ("00", "0", "q", "exit", "quit"):
        return "0"
    if raw in ("01", "02", "03", "04"):
        return raw[1]
    return raw


def detect_platform():
    if os.path.isdir("/data/data/com.termux") or "com.termux" in os.environ.get("PREFIX", ""):
        return "ANDROID / TERMUX"
    return f"{pyplatform.system()} / {pyplatform.machine()}".upper()


def boot_checks():
    """Real environment checks shown on the boot screen."""
    return [
        (f"Detecting platform ({pyplatform.machine() or 'unknown'})", True),
        ("Checking Termux environment", detect_platform() == "ANDROID / TERMUX"),
        ("Probing thermal sensors", os.path.isdir("/sys/class/thermal")),
        ("Checking Termux:API tools", shutil.which("termux-battery-status") is not None),
        ("Loading core engine", True),
    ]


def apply_runtime(cfg):
    """Push saved settings into the UI and animation layers."""
    tty_ok = os.isatty(1)
    ui.set_color(cfg["color"] and not FLAGS["no_color"] and tty_ok)
    ui.apply_theme(cfg["theme"])
    anim.set_enabled(cfg["animations"] and not FLAGS["no_anim"] and tty_ok)
    anim.set_color_animations(cfg["color_animations"])
    anim.set_speed(cfg["anim_speed"])


def capture(func, *args, **kwargs):
    """Run a module's print-based renderer and return its output as lines."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        func(*args, **kwargs)
    text = CLEAR_RE.sub("", buffer.getvalue())
    lines = text.split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    return lines


def _process_snapshot():
    mem = col.get_memory_info()
    return processes.read_processes(), (mem["total"] if mem else 0)


class App:
    def __init__(self, cfg, start="dashboard"):
        self.cfg = cfg
        self.scr = None
        self.route = start
        self.scroll = 0
        self.status = ""
        self.quit = False
        self.frame = 0
        self.dirty = True
        self.sys_data = None
        self.deep_result = None
        self.proc_snapshot = None
        self.proc_total = 0
        self.live_state = live.LiveState()
        self.live_text = []
        self.live_due = 0.0
        self.anim_due = 0.0
        self.row_targets = {}   # body line index -> route, for tappable menu rows
        self.buttons = []       # (first_col, last_col, key) for tappable footer buttons
        self.input_buf = ""     # digits typed on the SELECT line, chosen with Enter
        self.exit_armed = False  # first q / 0 asks for confirmation; the second one exits

    # ----- helpers -----

    def busy(self, message, func, *args):
        """Run func in a thread while the scanner animates. Returns func's result."""
        result = {}

        def worker():
            try:
                result["value"] = func(*args)
            except BaseException as exc:  # re-raised below in the main thread
                result["error"] = exc

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        index = 0
        while thread.is_alive():
            self.scr.draw(["", "", anim.scan_frame(message, index)], "Please wait...")
            time.sleep(0.08)
            index += 1
        if "error" in result:
            raise result["error"]
        return result.get("value")

    def prompt_lines(self):
        """The old-style prompt under the menu: type a number, then press Enter."""
        lines = [
            "",
            ui.paint("  \u250c\u2500\u2500[operator@CSP-TERMUX-TOOLKIT]\u2500[~]", ui.BLUE),
            ui.paint("  \u2514\u2500# ", ui.BLUE) + ui.paint("SELECT_OPERATION ", ui.BOLD, ui.SKY)
            + ui.paint(self.input_buf + "_", ui.BOLD, ui.WHITE),
        ]
        if self.status:
            lines.append(ui.paint("  " + self.status, ui.YELLOW))
        return lines

    def request_exit(self):
        """First request asks for confirmation; the second request exits."""
        if self.exit_armed:
            logging.info("exit confirmed by user")
            self.quit = True
        else:
            self.exit_armed = True
            self.status = "Press q again (or 0 then Enter) to exit"

    def go(self, route):
        logging.info("screen: %s -> %s", self.route, route)
        self.exit_armed = False
        self.route = route
        self.scroll = 0
        self.status = ""
        if route == "live":
            self.live_state = live.LiveState()
            self.live_due = 0.0
        if route == "processes":
            self.proc_snapshot = None

    def refresh(self):
        if self.route == "sysinfo":
            self.sys_data = None
            self.deep_result = None
            self.status = "Refreshed."
        elif self.route == "live":
            self.live_due = 0.0
        elif self.route == "processes":
            self.proc_snapshot = None
            self.status = "Refreshed."
        elif self.route == "config":
            self.cfg.update(settings.load(CONFIG_DIR))
            apply_runtime(self.cfg)
            self.status = "Settings reloaded."

    # ----- screen bodies -----

    def build_body(self):
        if self.route == "dashboard":
            self.frame += 1
            columns, _ = self.scr.size()
            lines = ui.main_screen(
                max(36, min(columns - 1, 76)), DEVELOPER, detect_platform(), MENU_ITEMS, EXIT_ITEM,
                shimmer=self.frame if self.cfg["color_animations"] else 0,
                pulse=self.frame % 2 == 0,
            )
            lines = lines[:-2]  # the prompt is drawn by prompt_lines() below the menu
            self.row_targets = {}
            for index, line in enumerate(lines):
                plain = ui.ESC_RE.sub("", line)
                for key, _label, _desc in MENU_ITEMS + [EXIT_ITEM]:
                    if f"{key}  \u25c8" in plain:
                        target = ROUTE_KEYS.get(key[1], "dashboard") if key != "00" else "exit"
                        self.row_targets[index] = target
                        self.row_targets[index + 1] = target  # the description line too
            return lines + self.prompt_lines()
        if self.route == "sysinfo":
            if self.sys_data is None:
                self.sys_data = self.busy("Scanning system", col.collect_all)
            body = capture(sysinfo.print_report, self.sys_data)
            if self.deep_result is not None:
                body += [""] + capture(sysinfo.render_deep_scan, self.deep_result)
            return body
        if self.route == "live":
            return self.live_text or [""]
        if self.route == "processes":
            if self.proc_snapshot is None:
                self.proc_snapshot, self.proc_total = self.busy("Reading processes", _process_snapshot)
            return capture(processes.render, self.proc_snapshot, self.proc_total)
        if self.route == "config":
            return capture(self.render_config) + self.prompt_lines()
        return []

    def render_config(self):
        cfg = self.cfg
        on = lambda value: "ON" if value else "OFF"  # noqa: E731
        ui.hero("CONFIGURATION  \u00b7  press 1-6 to change")
        ui.section("PREFERENCES")
        ui.kv("1  Animations", on(cfg["animations"]))
        ui.kv("2  Color animations", on(cfg["color_animations"]))
        ui.kv("3  Colors", on(cfg["color"]))
        ui.kv("4  Theme", f"{ui.THEMES[cfg['theme']]['label']}  {ui.theme_preview(cfg['theme'])}")
        ui.kv("5  Animation speed", cfg["anim_speed"])
        ui.kv("6  Refresh interval", f"{cfg['refresh_seconds']:g} s")
        ui.kv("7  Touch buttons", on(cfg["touch"]))
        print()
        ui.section("STORAGE")
        ui.kv("Settings file", str(settings.settings_path(CONFIG_DIR)))

    # ----- input -----

    def change_setting(self, key):
        cfg = self.cfg
        if key == "1":
            cfg["animations"] = not cfg["animations"]
        elif key == "2":
            cfg["color_animations"] = not cfg["color_animations"]
        elif key == "3":
            cfg["color"] = not cfg["color"]
        elif key == "4":
            names = ui.THEME_NAMES
            cfg["theme"] = names[(names.index(cfg["theme"]) + 1) % len(names)]
        elif key == "5":
            cfg["anim_speed"] = SPEEDS[(SPEEDS.index(cfg["anim_speed"]) + 1) % len(SPEEDS)]
        elif key == "7":
            cfg["touch"] = not cfg["touch"]
            if self.scr is not None:
                self.scr.set_mouse(cfg["touch"])
        elif key == "6":
            presets = REFRESH_PRESETS
            current = cfg["refresh_seconds"]
            later = [value for value in presets if value > current]
            cfg["refresh_seconds"] = later[0] if later else presets[0]
        settings.save(CONFIG_DIR, cfg)
        apply_runtime(cfg)
        self.status = "Saved."

    def submit(self):
        """Enter pressed: act on the typed number."""
        text = normalize_choice(self.input_buf)
        self.input_buf = ""
        if not text:
            return
        if self.route == "dashboard":
            if text in ROUTE_KEYS.values() or text in ROUTE_KEYS:
                self.go(ROUTE_KEYS.get(text, text))
            elif text == "0":
                self.request_exit()
            else:
                self.status = f"No option {text}. Choose 1 to 4, or 0 to exit."
        elif self.route == "config":
            if text in ("1", "2", "3", "4", "5", "6", "7"):
                self.change_setting(text)
            else:
                self.status = f"No setting {text}. Choose 1 to 7."
        else:
            self.status = "Numbers work on the dashboard and configuration. Use the letters here."

    def handle(self, key):
        self.status = ""
        if key not in ("q", "enter") and self.exit_armed:
            self.exit_armed = False  # any other key cancels the exit request
        if key == "closed":
            logging.info("terminal closed; leaving")
            self.quit = True
            return
        if key == "enter":
            self.submit()
            return
        if key == "backspace":
            self.input_buf = self.input_buf[:-1]
            return
        if len(key) == 1 and key.isdigit():
            if len(self.input_buf) < 2:
                self.input_buf += key
            return
        self.input_buf = ""  # any other key cancels a half-typed number
        if key == "q":
            self.request_exit()
            return
        if key == "up":
            self.scroll -= 1
        elif key == "down":
            self.scroll += 1
        elif key == "pgup":
            self.scroll -= 10
        elif key == "pgdn":
            self.scroll += 10
        elif key == "home":
            self.scroll = 0
        elif key == "end":
            self.scroll = 10 ** 6
        elif key == "r":
            self.refresh()
        elif key in ("b", "esc", "0") and self.route != "dashboard":
            self.go("dashboard")
        elif self.route == "dashboard":
            if key in ROUTE_KEYS:
                self.go(ROUTE_KEYS[key])
            elif key == "0":
                self.request_exit()
        elif self.route == "sysinfo":
            if key == "d":
                self.deep_result = self.busy("Scanning Termux home", col.scan_home)
                self.status = "Deep scan finished."
            elif key == "s" and self.sys_data is not None:
                path = sysinfo.save_report(self.sys_data, ROOT / "logs")
                self.status = f"Saved: {path.name}"

    def footer(self):
        """Footer text. Also records where each button sits so taps can be matched."""
        self.buttons = []
        text = ""
        if self.route in ("dashboard", "config"):
            text = " Type a number, then Enter   "
        for key, label in BUTTONS.get(self.route, []):
            segment = f" [{key}] {label} "
            self.buttons.append((len(text) + 1, len(text) + len(segment), key))
            text += segment
        if self.status and self.route not in ("dashboard", "config"):
            text += "   |   " + self.status
        return text

    def handle_tap(self, x, y):
        """Handle a tap at screen column x, row y (1-based)."""
        rows = self.scr.size()[1]
        if y == rows:
            for first, last, key in self.buttons:
                if first <= x <= last:
                    if key == "0" and self.route == "dashboard":
                        self.request_exit()
                    else:
                        self.handle(key)
                    return
            return
        target = self.row_targets.get(y - 1 + self.scroll) if self.route == "dashboard" else None
        if target == "exit":
            self.request_exit()
        elif target:
            self.go(target)

    # ----- main loop -----

    def error_lines(self, exc):
        return [
            "",
            ui.paint("  This screen hit a problem, but the toolkit is still running.", ui.YELLOW),
            ui.paint(f"  Reason: {exc}", ui.WHITE),
            ui.paint("  Details are in logs/toolkit.log", ui.GREY),
            "",
            ui.paint("  Press b to go back to the dashboard, or q twice to exit.", ui.GREY),
        ]

    def draw(self, body):
        rows = self.scr.size()[1] - 1
        self.scroll = max(0, min(self.scroll, max(0, len(body) - rows)))
        self.scr.draw(body[self.scroll:], self.footer())

    def run(self):
        with Screen(mouse=self.cfg["touch"]) as scr:
            self.scr = scr
            if anim.is_enabled():
                anim.splash(boot_checks())
            last_size = None
            while not self.quit:
                now = time.monotonic()
                if self.route == "live" and now >= self.live_due:
                    try:
                        data = live.sample(self.live_state)
                        self.live_text = capture(
                            live.render_frame, self.live_state, data,
                            self.cfg["refresh_seconds"], "LIVE MONITOR  \u00b7  b back  \u00b7  q exit")
                    except Exception as exc:  # keep the app open; show the problem on the screen
                        logging.exception("live monitor error")
                        self.live_text = self.error_lines(exc)
                    self.live_due = now + self.cfg["refresh_seconds"]
                    self.dirty = True
                if self.route == "dashboard" and anim.is_enabled() and now >= self.anim_due:
                    self.anim_due = now + 0.6
                    self.dirty = True
                size = scr.size()
                if size != last_size:
                    last_size = size
                    self.dirty = True
                if self.dirty:
                    self.dirty = False
                    try:
                        body = self.build_body()
                    except Exception as exc:  # keep the app open; show the problem on the screen
                        logging.exception("screen error on %s", self.route)
                        body = self.error_lines(exc)
                    self.draw(body)
                key = scr.read_key(0.2)
                if key is None or key == "ignore":
                    continue
                try:
                    if key.startswith("mouse:"):
                        _, x_text, y_text = key.split(":")
                        self.handle_tap(int(x_text), int(y_text))
                    else:
                        self.handle(key)
                except Exception as exc:
                    logging.exception("input error on %s", self.route)
                    self.status = f"Error: {exc}"
                self.dirty = True
        return 0


def run_app(cfg, start="dashboard"):
    """Entry used by main.py. Raises NoTerminalError when not in a terminal."""
    try:
        return App(cfg, start).run()
    except Exception:
        logging.exception("unexpected error in the full-screen interface")
        raise
