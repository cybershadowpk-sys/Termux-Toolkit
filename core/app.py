"""Full-screen application for CSP TERMUX TOOLKIT.

Everything is driven by numbers: type a number, press Enter.
  00 + Enter   exit the toolkit
  0  + Enter   back to the dashboard
Module output is captured and drawn inside the frame; the monitoring code
(collectors, health, live sampling, process reading) is reused unchanged.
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
from modules.system import cleaner
from modules.system import termuxinfo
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
    ("05", "TERMUX CLEANER", "Measure and clear package cache (safe)"),
    ("06", "TERMUX FULL INFO", "Every package, installed tools, environment"),
]
EXIT_ITEM = ("00", "EXIT TOOLKIT", "")
ROUTE_KEYS = {"1": "sysinfo", "2": "live", "3": "processes", "4": "config", "5": "cleaner", "6": "termuxinfo"}
REFRESH_PRESETS = (0.5, 1.0, 2.0, 5.0, 10.0)
SPEEDS = ("slow", "normal", "fast")
HINTS = {
    "dashboard": "Type a number + Enter     00 + Enter = EXIT",
    "sysinfo": "1 refresh   2 deep scan   3 save   0 back   00 EXIT",
    "live": "1 refresh   0 back   00 EXIT",
    "processes": "1 refresh   up/down scroll   0 back   00 EXIT",
    "config": "1-7 change   8 reload   0 back   00 EXIT",
    "cleaner": "1 scan   2 clean package cache   0 back   00 EXIT",
    "termuxinfo": "1 refresh   2 install missing   3 remove a tool   0 back   00 EXIT",
}
CLEAR_RE = re.compile(r"\x1b\[2J\x1b\[H")
PROMPT_ROUTES = ("dashboard", "sysinfo", "processes", "config", "termuxinfo", "cleaner")


def normalize_choice(raw):
    """Kept for compatibility: '01' -> '1', '00' -> '0'."""
    raw = (raw or "").strip().lower()
    if raw in ("00", "0"):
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
        self.input_buf = ""  # digits typed on the prompt, chosen with Enter
        self.clean_rows = None
        self.clean_msg = ""
        self.clean_pending = False
        self.tinfo = None
        self.tinfo_msg = ""
        self.tinfo_pending = False
        self.tinfo_action = None   # None, "install", "remove"
        self.tinfo_mode = None     # None or "remove" (the list of removable tools is showing)
        self.tinfo_target = None   # the tool chosen for removal

    # ----- helpers -----

    def busy(self, message, func, *args):
        """Run func in a thread while the scanner animates. Returns func's result."""
        result = {}

        def worker():
            try:
                result["value"] = func(*args)
            except BaseException as exc:  # re-raised in the main thread below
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
        """Command prompt under the screen. Type a number, then press Enter."""
        lines = [
            "",
            ui.paint("  \u2554\u2550\u2550[ SHB@CYBERSHADOWPK ]\u2550\u2550\u2550\u2550\u2550\u2550[ SYSTEM ACTIVE ]", ui.BLUE),
            ui.paint("  \u2551", ui.BLUE),
            ui.paint("  \u255a\u2550\u2550\u25ba ", ui.BLUE) + ui.paint("EXECUTE_OPERATION : ", ui.BOLD, ui.SKY)
            + ui.paint(self.input_buf + "_", ui.BOLD, ui.WHITE),
        ]
        if self.status:
            lines.append(ui.paint("  " + self.status, ui.YELLOW))
        return lines

    def go(self, route):
        logging.info("screen: %s -> %s", self.route, route)
        self.route = route
        self.scroll = 0
        self.status = ""
        if route == "live":
            self.live_state = live.LiveState()
            self.live_due = 0.0
        if route == "processes":
            self.proc_snapshot = None
        if route == "termuxinfo":
            self.tinfo = None
            self.tinfo_msg = ""
            self.tinfo_pending = False
            self.tinfo_action = self.tinfo_mode = self.tinfo_target = None
        if route == "cleaner":
            self.clean_rows = None
            self.clean_msg = ""
            self.clean_pending = False

    def refresh(self):
        if self.route == "sysinfo":
            self.sys_data = None
            self.deep_result = None
            self.status = "[ OK ] Refreshed."
        elif self.route == "live":
            self.live_due = 0.0
        elif self.route == "processes":
            self.proc_snapshot = None
            self.status = "Refreshed."
        elif self.route == "config":
            self.cfg.update(settings.load(CONFIG_DIR))
            apply_runtime(self.cfg)
            self.status = "[ OK ] Settings reloaded."

    def error_lines(self, exc):
        return [
            "",
            ui.paint("  This screen hit a problem, but the toolkit is still running.", ui.YELLOW),
            ui.paint(f"  Reason: {exc}", ui.WHITE),
            ui.paint("  Details are in logs/toolkit.log", ui.GREY),
            "",
            ui.paint("  Type 0 + Enter to go back, or 00 + Enter to exit.", ui.GREY),
        ]

    # ----- screen bodies -----

    def build_body(self):
        if self.route == "dashboard":
            self.frame += 1
            columns, _ = self.scr.size()
            lines = ui.main_screen(
                max(36, min(columns - 1, 76)), DEVELOPER, detect_platform(), MENU_ITEMS, EXIT_ITEM,
                shimmer=self.frame if self.cfg["color_animations"] else 0,
                pulse=self.frame % 2 == 0,
                glitch=self.cfg["color_animations"] and self.frame % 11 == 0,
            )
            lines = lines[:-2]  # the prompt is drawn by prompt_lines() below the menu
            return lines 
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
            return capture(self.render_config) 
        if self.route == "termuxinfo":
            if self.tinfo is None:
                self.tinfo = self.busy("Reading Termux packages and tools", termuxinfo.scan)
            removable = termuxinfo.removable_tools(self.tinfo["tools"]) if self.tinfo_mode == "remove" else None
            if self.tinfo_msg:
                self.status = self.tinfo_msg  # shown on the pinned prompt line, always visible
            return capture(termuxinfo.render, self.tinfo, "", removable)
        if self.route == "cleaner":
            if self.clean_rows is None:
                self.clean_rows = self.busy("Measuring caches", cleaner.scan)
            return capture(cleaner.render, self.clean_rows, self.clean_msg) 
        return []

    def render_config(self):
        cfg = self.cfg
        on = lambda value: "ON" if value else "OFF"  # noqa: E731
        ui.hero("CONFIGURATION  \u00b7  type 1-6 to change")
        ui.section("PREFERENCES")
        ui.kv("1  Animations", on(cfg["animations"]))
        ui.kv("2  Color animations", on(cfg["color_animations"]))
        ui.kv("3  Colors", on(cfg["color"]))
        ui.kv("4  Theme", f"{ui.THEMES[cfg['theme']]['label']}  {ui.theme_preview(cfg['theme'])}")
        ui.kv("5  Animation speed", cfg["anim_speed"])
        ui.kv("6  Refresh interval", f"{cfg['refresh_seconds']:g} s")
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
        elif key == "6":
            later = [value for value in REFRESH_PRESETS if value > cfg["refresh_seconds"]]
            cfg["refresh_seconds"] = later[0] if later else REFRESH_PRESETS[0]
        settings.save(CONFIG_DIR, cfg)
        apply_runtime(cfg)
        self.status = "[ OK ] Settings saved."

    def invalid(self, raw, valid):
        self.status = f"[ ERR ] OPERATION {raw} NOT FOUND :: valid {valid}  |  0 BACK  |  00 EXIT"

    def submit(self):
        """Enter pressed: act on the typed number. Leading zeros are fine (01 = 1)."""
        raw = self.input_buf
        self.input_buf = ""
        if not raw:
            return
        if raw == "00":
            logging.info("exit requested with 00")
            self.quit = True
            return
        text = str(int(raw)) if raw.isdigit() else raw
        if text == "0" and self.route == "termuxinfo" and self.tinfo_mode:
            self.tinfo_mode = self.tinfo_action = self.tinfo_target = None
            self.tinfo_msg = "[ INFO ] Cancelled."
            return
        if text == "0":
            if self.route == "dashboard":
                self.status = "[ INFO ] Already on the dashboard. Type 00 + Enter to exit."
            else:
                self.go("dashboard")
            return
        if self.route == "dashboard":
            if text in ROUTE_KEYS:
                self.go(ROUTE_KEYS[text])
            else:
                self.invalid(raw, "01-06")
        elif self.route == "sysinfo":
            if text == "1":
                self.refresh()
            elif text == "2":
                self.deep_result = self.busy("Scanning Termux home", col.scan_home)
                self.status = "[ OK ] Deep scan finished."
            elif text == "3" and self.sys_data is not None:
                path = sysinfo.save_report(self.sys_data, ROOT / "logs")
                self.status = f"[ OK ] Report saved: {path.name}"
            else:
                self.invalid(raw, "1-3")
        elif self.route in ("live", "processes"):
            if text == "1":
                self.refresh()
            else:
                self.invalid(raw, "1")
        elif self.route == "termuxinfo":
            tools = self.tinfo["tools"] if self.tinfo else []
            if self.tinfo_mode == "remove":
                choices = termuxinfo.removable_tools(tools)
                if text == "9":
                    if self.tinfo_action == "remove" and self.tinfo_target:
                        ok, message = self.busy("Removing tool", termuxinfo.uninstall_package,
                                                self.tinfo_target["pkg"])
                        self.tinfo_msg = message
                        self.status = "[ OK ] Removed." if ok else "[ ERR ] Remove failed."
                        self.tinfo_mode = self.tinfo_action = self.tinfo_target = None
                        self.tinfo = None
                    else:
                        self.status = "[ INFO ] Choose a tool number first."
                elif text.isdigit() and 1 <= int(text) <= len(choices):
                    self.tinfo_target = choices[int(text) - 1]
                    self.tinfo_action = "remove"
                    self.tinfo_msg = (f"[ WARN ] Remove {self.tinfo_target['cmd']} "
                                      f"(pkg {self.tinfo_target['pkg']})? Type 9 + Enter. 0 cancels.")
                else:
                    self.invalid(raw, f"1-{len(choices)}")
            else:
                if text == "1":
                    self.tinfo = None
                    self.tinfo_msg = "[ OK ] Termux information refreshed."
                    self.tinfo_action = None
                elif text == "2":
                    self.tinfo_action = "install"
                    self.tinfo_msg = "[ WARN ] Installs missing common tools with pkg. Type 9 + Enter to confirm."
                elif text == "3":
                    self.tinfo_mode = "remove"
                    self.tinfo_action = None
                    self.tinfo_msg = "[ INFO ] Pick a tool number to remove. Core tools are protected."
                elif text == "9" and self.tinfo_action == "install":
                    ok, message = self.busy("Installing missing tools", termuxinfo.install_missing, tools)
                    self.tinfo_msg = message
                    self.tinfo_action = None
                    self.tinfo = None
                    self.status = "[ OK ] Install finished." if ok else "[ ERR ] Install failed."
                elif text == "9":
                    self.status = "[ INFO ] Nothing to confirm. Type 2 or 3 first."
                else:
                    self.invalid(raw, "1-3")
        elif self.route == "cleaner":
            if text == "1":
                self.clean_rows = None
                self.clean_msg = "[ OK ] Caches measured again."
                self.clean_pending = False
            elif text == "2":
                self.clean_pending = True
                self.clean_msg = "[ WARN ] Runs 'pkg clean' (downloaded package files only). Type 9 + Enter to confirm."
            elif text == "9" and self.clean_pending:
                ok, message = self.busy("Cleaning package cache", cleaner.clean_package_cache)
                self.clean_msg = f"[ {'OK' if ok else 'ERR'} ] {message}"
                self.clean_pending = False
                self.clean_rows = None
            elif text == "9":
                self.status = "[ INFO ] Nothing to confirm. Type 2 first."
            else:
                self.invalid(raw, "1-2")
        elif self.route == "config":
            if text in ("1", "2", "3", "4", "5", "6"):
                self.change_setting(text)
            elif text == "7":
                self.refresh()
            else:
                self.invalid(raw, "1-7")

    def handle(self, key):
        """Handle one key press. Numbers are typed, Enter applies them, arrows scroll."""
        if key == "closed":
            logging.info("terminal closed; leaving")
            self.quit = True
            return
        if key == "enter":
            self.status = ""
            self.submit()
            return
        if key == "backspace":
            self.input_buf = self.input_buf[:-1]
            return
        if len(key) == 1 and key.isdigit():
            self.status = ""
            if len(self.input_buf) < 2:
                self.input_buf += key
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
        elif key == "esc":
            self.input_buf = ""
        # any other key (letters, symbols) is ignored, so typos cannot exit the app

    def footer(self):
        """Keyboard hints for the bottom row. A status message goes first so it is never cut off."""
        hints = HINTS.get(self.route, "")
        if self.status and self.route != "dashboard":
            return f" {self.status}   |   {hints}"
        return hints

    # ----- main loop -----

    def draw(self, body):
        pinned = self.prompt_lines() if self.route in PROMPT_ROUTES else []
        rows = self.scr.size()[1] - 1 - len(pinned)
        self.scroll = max(0, min(self.scroll, max(0, len(body) - rows)))
        self.scr.draw(body[self.scroll:], self.footer(), pinned)

    def run(self):
        with Screen() as scr:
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
                            self.cfg["refresh_seconds"], "LIVE MONITOR  \u00b7  0 back  \u00b7  00 exit")
                    except Exception as exc:  # keep the app open; show the problem on the screen
                        logging.exception("live monitor error")
                        self.live_text = self.error_lines(exc)
                    self.live_due = now + self.cfg["refresh_seconds"]
                    self.dirty = True
                if self.route in ("dashboard", "sysinfo", "config") and anim.is_enabled() and now >= self.anim_due:
                    self.anim_due = now + 0.25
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
