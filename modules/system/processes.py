"""Process monitor: top processes by memory, read from /proc."""
import os
import re

from core import collectors as col
from core import ui


def parse_status(text):
    info = {}
    for line in (text or "").splitlines():
        key, _, value = line.partition(":")
        if key in ("Name", "State", "VmRSS"):
            info[key] = value.strip()
    if "Name" not in info:
        return None
    rss = 0
    match = re.match(r"(\d+)", info.get("VmRSS", ""))
    if match:
        rss = int(match.group(1)) * 1024
    state = info.get("State", "?").split()[0] if info.get("State") else "?"
    return {"name": info["Name"], "state": state, "rss": rss}


def read_processes(limit=12):
    try:
        pids = [entry for entry in os.listdir("/proc") if entry.isdigit()]
    except OSError:
        return None
    procs = []
    for pid in pids:
        item = parse_status(col._read_file(f"/proc/{pid}/status"))
        if item:
            item["pid"] = int(pid)
            procs.append(item)
    procs.sort(key=lambda item: item["rss"], reverse=True)
    return {"visible": len(procs), "top": procs[:limit]}


def render(snapshot, total_ram):
    ui.clear()
    ui.hero("PROCESS MONITOR  \u00b7  sorted by memory")
    ui.section("TOP PROCESSES")
    if not snapshot:
        print("  " + ui.paint(ui.NA_TEXT, ui.GREY))
    else:
        print("  " + ui.paint(f"{'PID':>7}  {'NAME':<20} {'STATE':<6} {'RAM':>9}  SHARE", ui.BOLD, ui.GREY))
        for item in snapshot["top"]:
            share = item["rss"] * 100 / total_ram if total_ram else 0
            print(f"  {item['pid']:>7}  {item['name'][:20]:<20} {item['state']:<6} "
                  f"{col.human_bytes(item['rss']):>9}  {ui.bar(share, 14)}")
        print()
        ui.info(f"Visible processes: {snapshot['visible']}")
    print()
    ui.menu([("r", "Refresh", "Reload the list"), ("0", "Back", "Return to main menu")])


def run(root):
    del root  # not used; kept for a consistent module signature
    while True:
        mem = col.get_memory_info()
        total = mem["total"] if mem else 0
        render(read_processes(), total)
        choice = ui.ask("Choose")
        if choice in ("0", "b", "back", "q"):
            return
        if choice not in ("r", "refresh", ""):
            ui.warn("Invalid option")
            ui.pause()
