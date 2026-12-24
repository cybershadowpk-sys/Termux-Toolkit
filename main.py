#!/usr/bin/env python3
"""CSP TERMUX TOOLKIT - main entry point."""
import argparse
import json
import logging
import os
import platform as pyplatform
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from core import anim  # noqa: E402
from core import collectors  # noqa: E402
from core import health  # noqa: E402
from core import settings  # noqa: E402
from core import ui  # noqa: E402
from core.version import DEVELOPER, VERSION  # noqa: E402
from modules.system import live  # noqa: E402
from modules.system import processes  # noqa: E402
from modules.system import sysinfo  # noqa: E402

MAIN_ITEMS = [
    ("01", "SYSTEM INTELLIGENCE", "Health \u00b7 CPU \u00b7 Thermal \u00b7 RAM \u00b7 Storage \u00b7 Network"),
    ("02", "LIVE SYSTEM MONITOR", "Real-time CPU \u00b7 RAM \u00b7 Network visualization"),
    ("03", "PROCESS MONITOR", "Active processes \u00b7 Memory consumption"),
    ("04", "CONFIGURATION", "Interface \u00b7 Color themes \u00b7 Animations \u00b7 Refresh rate"),
]
EXIT_ITEM = ("00", "EXIT TOOLKIT", "")
FLAGS = {"no_color": False, "no_anim": False}
CONFIG_DIR = settings.user_config_dir()


def setup_logging():
    log_dir = ROOT / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=log_dir / "toolkit.log", level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s")
    except OSError:
        logging.basicConfig(level=logging.WARNING)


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
    tty = sys.stdout.isatty()
    ui.set_color(cfg["color"] and not FLAGS["no_color"] and tty)
    ui.apply_theme(cfg["theme"])
    anim.set_enabled(cfg["animations"] and not FLAGS["no_anim"] and tty)
    anim.set_color_animations(cfg["color_animations"])
    anim.set_speed(cfg["anim_speed"])


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="csp-termux",
                                     description="CSP TERMUX TOOLKIT Professional Termux Toolkit")
    parser.add_argument("--version", action="version",
                        version=f"CSP TERMUX TOOLKIT {VERSION}")
    parser.add_argument("--no-color", action="store_true", help="disable colored output")
    parser.add_argument("--no-anim", action="store_true", help="disable animations")
    parser.add_argument("--sysinfo", action="store_true", help="print system report and exit")
    parser.add_argument("--live", action="store_true", help="open the live monitor directly")
    parser.add_argument("--deep", action="store_true", help="with --sysinfo: include deep scan")
    parser.add_argument("--json", action="store_true", help="with --sysinfo: JSON output")
    parser.add_argument("--update", action="store_true", help="update to the latest version")
    parser.add_argument("--check-update", action="store_true", help="check for a newer version")
    return parser.parse_args(argv)


def _onoff(value):
    return "ON" if value else "OFF"


def settings_screen(cfg):
    while True:
        ui.clear()
        ui.hero("CONFIGURATION  \u00b7  saved in your user config folder")
        ui.section("PREFERENCES")
        ui.kv("Animations", _onoff(cfg["animations"]))
        ui.kv("Color animations", _onoff(cfg["color_animations"]))
        ui.kv("Colors", _onoff(cfg["color"]))
        ui.kv("Theme", f"{ui.THEMES[cfg['theme']]['label']}  {ui.theme_preview(cfg['theme'])}")
        ui.kv("Animation speed", cfg["anim_speed"])
        ui.kv("Refresh interval", f"{cfg['refresh_seconds']:g} s")
        print()
        ui.menu([
            ("1", "Toggle animations", "Typing, boot and scan effects"),
            ("2", "Toggle color animations", "Moving title gradient"),
            ("3", "Toggle colors", "Colored output on or off"),
            ("4", "Select theme", "Neon, cyber blue, amber, mono"),
            ("5", "Animation speed", "slow, normal or fast"),
            ("6", "Refresh interval", "Live monitor update, 0.5 to 10 seconds"),
            ("0", "Back", "Return to main menu"),
        ])
        choice = normalize_choice(ui.ask("Choose"))
        if choice == "1":
            cfg["animations"] = not cfg["animations"]
        elif choice == "2":
            cfg["color_animations"] = not cfg["color_animations"]
        elif choice == "3":
            cfg["color"] = not cfg["color"]
        elif choice == "4":
            for index, name in enumerate(ui.THEME_NAMES, 1):
                print(f"  [{index}] {ui.THEMES[name]['label']:<16} {ui.theme_preview(name)}")
            pick = ui.ask("Theme number")
            if pick.isdigit() and 1 <= int(pick) <= len(ui.THEME_NAMES):
                cfg["theme"] = ui.THEME_NAMES[int(pick) - 1]
        elif choice == "5":
            speeds = {"1": "slow", "2": "normal", "3": "fast"}
            pick = ui.ask("1 slow \u00b7 2 normal \u00b7 3 fast")
            if pick in speeds:
                cfg["anim_speed"] = speeds[pick]
        elif choice == "6":
            raw = ui.ask("Seconds (0.5 to 10)")
            try:
                value = float(raw)
                if 0.5 <= value <= 10:
                    cfg["refresh_seconds"] = value
                else:
                    ui.warn("Out of range.")
                    ui.pause()
            except ValueError:
                ui.warn("Not a number.")
                ui.pause()
        elif choice == "0":
            settings.save(CONFIG_DIR, cfg)
            return
        else:
            ui.warn("Invalid option")
            ui.pause()
        settings.save(CONFIG_DIR, cfg)
        apply_runtime(cfg)


def main_menu(cfg):
    anim.splash(boot_checks())
    frame = 0
    while True:
        ui.clear()
        lines = ui.main_screen(
            ui.term_width(76), DEVELOPER, detect_platform(), MAIN_ITEMS, EXIT_ITEM,
            shimmer=frame if cfg["color_animations"] else 0,
            pulse=frame % 2 == 0,
        )
        anim.reveal(lines)
        frame += 1
        choice = normalize_choice(ui.command())
        if choice == "1":
            logging.info("Opened System Intelligence")
            sysinfo.run(ROOT)
        elif choice == "2":
            live.run(ROOT, interval=cfg["refresh_seconds"])
        elif choice == "3":
            processes.run(ROOT)
        elif choice == "4":
            settings_screen(cfg)
        elif choice == "0":
            anim.exit_sequence()
            ui.info(f"Goodbye from CSP TERMUX TOOLKIT, {DEVELOPER}!")
            return 0
        else:
            ui.warn("Invalid option. Choose 01 to 04, or 00 to exit.")
            ui.pause()


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])
    FLAGS["no_color"] = args.no_color
    FLAGS["no_anim"] = args.no_anim
    setup_logging()
    if args.update or args.check_update:
        from core import updater
        return updater.cli(ROOT, check_only=args.check_update)
    settings.migrate_legacy(ROOT, CONFIG_DIR)
    cfg = settings.load(CONFIG_DIR)
    apply_runtime(cfg)
    logging.info("Toolkit started v%s", VERSION)

    if args.sysinfo:
        data = collectors.collect_all(deep=args.deep)
        if args.json:
            out = dict(data)
            out["health"] = health.analyze(data)
            print(json.dumps(out, indent=2, default=str))
        else:
            sysinfo.print_report(data)
            if args.deep:
                sysinfo.run_deep_scan()
        return 0

    try:
        if args.live:
            live.run(ROOT, interval=cfg["refresh_seconds"])
            return 0
        return main_menu(cfg)
    except KeyboardInterrupt:
        print()
        ui.info("Interrupted. Bye!")
        return 130


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(0)
