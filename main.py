#!/usr/bin/env python3
"""CSP TERMUX TOOLKIT - entry point."""
import argparse
import json
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from core import app as tk  # noqa: E402
from core import collectors  # noqa: E402
from core import health  # noqa: E402
from core import settings  # noqa: E402
from core import ui  # noqa: E402
from core.screen import NoTerminalError  # noqa: E402
from core.version import DEVELOPER, VERSION  # noqa: E402
from modules.system import sysinfo  # noqa: E402

normalize_choice = tk.normalize_choice


def setup_logging():
    log_dir = ROOT / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=log_dir / "toolkit.log", level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s")
    except OSError:
        logging.basicConfig(level=logging.WARNING)


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="csp-termux",
                                     description="CSP TERMUX TOOLKIT - Professional Termux Toolkit")
    parser.add_argument("--version", action="version", version=f"CSP TERMUX TOOLKIT {VERSION}")
    parser.add_argument("--no-color", action="store_true", help="disable colored output")
    parser.add_argument("--no-anim", action="store_true", help="disable animations")
    parser.add_argument("--sysinfo", action="store_true", help="print system report and exit")
    parser.add_argument("--live", action="store_true", help="open the live monitor screen")
    parser.add_argument("--deep", action="store_true", help="with --sysinfo: include deep scan")
    parser.add_argument("--json", action="store_true", help="with --sysinfo: JSON output")
    parser.add_argument("--update", action="store_true", help="update to the latest version")
    parser.add_argument("--check-update", action="store_true", help="check for a newer version")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])
    tk.FLAGS["no_color"] = args.no_color
    tk.FLAGS["no_anim"] = args.no_anim
    setup_logging()

    if args.update or args.check_update:
        from core import updater
        return updater.cli(ROOT, check_only=args.check_update)

    settings.migrate_legacy(ROOT, tk.CONFIG_DIR)
    cfg = settings.load(tk.CONFIG_DIR)
    tk.apply_runtime(cfg)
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
        tk.run_app(cfg, start="live" if args.live else "dashboard")
    except NoTerminalError as exc:
        ui.error(str(exc))
        return 1
    except KeyboardInterrupt:
        ui.info("Interrupted. Bye!")
        return 130
    except Exception as exc:
        ui.error(f"Unexpected error: {exc}. Details were saved to logs/toolkit.log")
        return 1
    ui.info(f"Goodbye from CSP TERMUX TOOLKIT, {DEVELOPER}!")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(0)
