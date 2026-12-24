"""Live monitor: CPU, RAM and network speed, refreshed continuously."""
import time

from core import anim
from core import collectors as col
from core import ui

HISTORY = 40


def cpu_percent(cpu):
    try:
        cores = int(cpu.get("CPU cores"))
        load1 = float(str(cpu.get("Load average")).split()[0])
    except (TypeError, ValueError, IndexError, AttributeError):
        return None
    if cores <= 0:
        return None
    return min(100.0, load1 / cores * 100)


def run(root, interval=1.0, max_frames=None):
    del root
    cpu_hist, ram_hist, down_hist = [], [], []
    prev_rx = prev_tx = prev_time = None
    frame = 0
    try:
        while max_frames is None or frame < max_frames:
            cpu = col.get_cpu_info()
            mem = col.get_memory_info()
            net = col.get_network_info()
            now = time.monotonic()

            cpu_now = cpu_percent(cpu)
            ram_now = mem["percent"] if mem else None
            down = up = None
            if net and prev_time is not None and prev_rx is not None:
                elapsed = max(now - prev_time, 0.001)
                down = max(0.0, (net["rx_total"] - prev_rx) / elapsed)
                up = max(0.0, (net["tx_total"] - prev_tx) / elapsed)
            if net:
                prev_rx, prev_tx = net["rx_total"], net["tx_total"]
            prev_time = now

            cpu_hist = (cpu_hist + [cpu_now])[-HISTORY:]
            ram_hist = (ram_hist + [ram_now])[-HISTORY:]
            down_hist = (down_hist + [down])[-HISTORY:]

            ui.clear()
            ui.hero("LIVE MONITOR  \u00b7  Ctrl+C to exit")
            pulse = "\u25cf" if frame % 2 == 0 else "\u25cb"
            print(ui.paint(f" {pulse} LIVE ", ui.BOLD, ui.GREEN)
                  + ui.paint(f"refresh {interval:g}s  \u00b7  frame {frame + 1}", ui.GREY))
            print()

            ui.section("CPU LOAD")
            if cpu_now is not None:
                print(f"  {ui.bar(cpu_now)}")
                print(f"  {ui.paint(anim.sparkline(cpu_hist, 100), ui.CYAN)}")
            else:
                ui.kv("CPU load", None)
            print()

            ui.section("RAM")
            if ram_now is not None:
                print(f"  {ui.bar(ram_now)}")
                print(f"  {ui.paint(anim.sparkline(ram_hist, 100), ui.SKY)}")
            else:
                ui.kv("RAM", None)
            print()

            ui.section("NETWORK")
            if down is None:
                ui.kv("Download", "Measuring...")
                ui.kv("Upload", "Measuring...")
            else:
                ui.kv("Download", f"{col.human_bytes(down)}/s")
                ui.kv("Upload", f"{col.human_bytes(up)}/s")
                peak = max([v for v in down_hist if v] or [1])
                print(f"  {ui.paint(anim.sparkline(down_hist, peak), ui.GREEN)}")
            print()

            time.sleep(interval)
            frame += 1
    except KeyboardInterrupt:
        return
