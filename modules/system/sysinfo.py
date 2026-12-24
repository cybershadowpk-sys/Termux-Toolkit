"""Linux / Android (Termux) system intelligence module."""
import datetime
from pathlib import Path

from core import anim
from core import collectors as col
from core import health
from core import ui


def build_rows(data):
    device = data.get("device") or {}
    cpu = data.get("cpu") or {}
    freq = data.get("cpu_freq")
    thermal = data.get("thermal")
    mem = data.get("memory")
    sto = data.get("storage")
    net = data.get("network")
    software = data.get("software") or {}
    bat = data.get("battery")

    cpu_rows = list(cpu.items())
    if freq:
        cpu_rows += [
            ("Clock range", f"{freq['min_mhz']}-{freq['max_mhz']} MHz"),
            ("Online cores", freq["online_cores"]),
            ("Governor", freq.get("governor")),
        ]
    if thermal:
        cpu_rows.append(("Hottest sensor", f"{thermal['max_c']} C ({thermal['hottest_zone']})"))
    else:
        cpu_rows.append(("Temperature", None))

    sections = [("DEVICE", list(device.items())), ("CPU & THERMAL", cpu_rows)]

    if mem:
        sections.append(("MEMORY", [
            ("Total", col.human_bytes(mem["total"])),
            ("Used", col.human_bytes(mem["used"])),
            ("Available", col.human_bytes(mem["available"])),
        ]))
    else:
        sections.append(("MEMORY", [("RAM", None)]))

    if sto:
        sections.append(("STORAGE", [
            ("Path", sto["path"]),
            ("Total", col.human_bytes(sto["total"])),
            ("Used", col.human_bytes(sto["used"])),
            ("Free", col.human_bytes(sto["free"])),
        ]))
    else:
        sections.append(("STORAGE", [("Storage", None)]))

    if net:
        names = ", ".join(f"{item['name']} ({item['state']})" for item in net["interfaces"])
        sections.append(("NETWORK", [
            ("Interfaces", names),
            ("Received total", col.human_bytes(net["rx_total"])),
            ("Sent total", col.human_bytes(net["tx_total"])),
        ]))
    else:
        sections.append(("NETWORK", [("Interfaces", None)]))

    sections.append(("SOFTWARE & PROCESSES", [
        ("Termux packages", software.get("Termux packages")),
        ("Python packages", software.get("Python packages")),
        ("Visible processes", software.get("Visible processes")),
    ]))
    sections.append(("UPTIME", [("Uptime", col.format_uptime(data.get("uptime_seconds")))]))

    if bat:
        temp = bat.get("temperature")
        sections.append(("BATTERY", [
            ("Level", f"{bat['percentage']}%"),
            ("Status", bat.get("status")),
            ("Temperature", f"{temp} C" if temp is not None else None),
            ("Source", bat.get("source")),
        ]))
    else:
        sections.append(("BATTERY", [
            ("Battery", None),
            ("Tip", "Install Termux:API app, then run: pkg install termux-api"),
        ]))
    return sections


def _usage_bars(data):
    bars = {}
    if data.get("memory"):
        bars["MEMORY"] = ("RAM used", data["memory"]["percent"])
    if data.get("storage"):
        bars["STORAGE"] = ("Disk used", data["storage"]["percent"])
    return bars


def summary_line(data):
    device = data.get("device") or {}
    parts = [device.get("Device"),
             f"Android {device['Android version']}" if device.get("Android version") else None]
    text = " \u00b7 ".join(part for part in parts if part)
    return f"Developer: ShahidHackerBoy  \u00b7  {text}" if text else "Developer: ShahidHackerBoy"


def render_health(report):
    score = report["score"]
    color = ui.GREEN if score >= 75 else ui.YELLOW if score >= 60 else ui.RED
    ui.section("HEALTH SCORE")
    print(f"  {ui.paint('Score'.ljust(18), ui.BLUE)} {ui.bar(score, color=color)}")
    print(f"  {ui.paint('Grade'.ljust(18), ui.BLUE)} "
          f"{ui.paint(report['grade'] + '  ' + report['label'], ui.BOLD, color)}")
    print()
    for item in report["findings"]:
        ui.finding(item["level"], item["title"], item.get("advice"))
    print()


def render(data):
    bars = _usage_bars(data)
    for title, rows in build_rows(data):
        ui.section(title)
        if title in bars:
            label, percent = bars[title]
            print(f"  {ui.paint(label.ljust(18), ui.BLUE)} {ui.bar(percent)}")
        for label, value in rows:
            ui.kv(label, value)
        print()
    print(ui.paint(f"Collected at {data.get('collected_at', ui.NA_TEXT)}", ui.GREY))


def print_report(data):
    ui.hero(summary_line(data))
    render_health(health.analyze(data))
    render(data)


def render_deep_scan(result):
    """Draw a deep-scan result (no scanning happens here)."""
    ui.section("DEEP STORAGE SCAN")
    if not result:
        ui.error("Could not read the home folder.")
        return
    total = result["total_bytes"] or 1
    for name, size in result["top"]:
        percent = size * 100 / total
        print(f"  {ui.paint(name[:22].ljust(22), ui.WHITE)} {ui.bar(percent, 20, ui.SKY)}  "
              f"{col.human_bytes(size)}")
    print()
    ui.info(f"Total in home: {col.human_bytes(result['total_bytes'])} "
            f"({result['files_scanned']} files checked, symlinks skipped)")
    if result["partial"]:
        ui.warn("Partial scan: stopped early (time or file limit reached).")


def run_deep_scan():
    result = anim.run_with_scan("Scanning Termux home", col.scan_home)
    render_deep_scan(result)


def save_report(data, logs_dir):
    logs_dir = Path(logs_dir)
    logs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = logs_dir / f"sysinfo-{stamp}.txt"
    report = health.analyze(data)
    lines = [
        "CSP TERMUX TOOLKIT - Linux System Intelligence Report",
        f"Collected: {data.get('collected_at', ui.NA_TEXT)}",
        "",
        "[HEALTH SCORE]",
        f"  Score             : {report['score']} / 100",
        f"  Grade             : {report['grade']} ({report['label']})",
    ]
    for item in report["findings"]:
        lines.append(f"  [{item['level'].upper()}] {item['title']}")
        if item.get("advice"):
            lines.append(f"      -> {item['advice']}")
    lines.append("")
    for title, rows in build_rows(data):
        lines.append(f"[{title}]")
        for label, value in rows:
            lines.append(f"  {label:<18}: {ui.display(value)}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run(root):
    logs_dir = Path(root) / "logs"
    while True:
        data = anim.run_with_scan("Scanning system", col.collect_all)
        ui.clear()
        print_report(data)
        ui.menu([
            ("r", "Refresh", "Reload all values"),
            ("d", "Deep storage scan", "Find the biggest folders in home"),
            ("s", "Save report", "Write a text report to logs/"),
            ("0", "Back", "Return to main menu"),
        ])
        choice = ui.ask("Choose")
        if choice in ("0", "b", "back", "q"):
            return
        if choice in ("r", "refresh"):
            continue
        if choice in ("d", "deep"):
            run_deep_scan()
            ui.pause()
            continue
        if choice in ("s", "save"):
            try:
                path = save_report(data, logs_dir)
                ui.ok(f"Report saved: {path}")
            except OSError as exc:
                ui.error(f"Could not save report: {exc}")
            ui.pause()
            continue
        ui.warn("Invalid option")
        ui.pause()
