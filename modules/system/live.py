"""Live monitor: CPU, RAM and network speed. Sampling and drawing are separate
so the full-screen app can redraw frames without re-running the loop."""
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


class LiveState:
    def __init__(self):
        self.cpu_hist = []
        self.ram_hist = []
        self.down_hist = []
        self.prev_rx = None
        self.prev_tx = None
        self.prev_time = None
        self.frame = 0


def sample(state):
    """Read CPU, RAM and network counters once and update the history."""
    cpu = col.get_cpu_info()
    mem = col.get_memory_info()
    net = col.get_network_info()
    now = time.monotonic()

    cpu_now = cpu_percent(cpu)
    ram_now = mem["percent"] if mem else None
    down = up = None
    if net and state.prev_time is not None and state.prev_rx is not None:
        elapsed = max(now - state.prev_time, 0.001)
        down = max(0.0, (net["rx_total"] - state.prev_rx) / elapsed)
        up = max(0.0, (net["tx_total"] - state.prev_tx) / elapsed)
    if net:
        state.prev_rx, state.prev_tx = net["rx_total"], net["tx_total"]
    state.prev_time = now

    state.cpu_hist = (state.cpu_hist + [cpu_now])[-HISTORY:]
    state.ram_hist = (state.ram_hist + [ram_now])[-HISTORY:]
    state.down_hist = (state.down_hist + [down])[-HISTORY:]
    state.frame += 1
    return {"cpu": cpu_now, "ram": ram_now, "down": down, "up": up}


def render_frame(state, data, interval, subtitle):
    """Print one frame (no screen clearing; the caller decides where it goes)."""
    ui.hero(subtitle)
    pulse = "\u25cf" if state.frame % 2 == 0 else "\u25cb"
    print(ui.paint(f" {pulse} LIVE ", ui.BOLD, ui.GREEN)
          + ui.paint(f"refresh {interval:g}s  \u00b7  frame {state.frame}", ui.GREY))
    print()

    ui.section("CPU LOAD")
    if data["cpu"] is not None:
        print(f"  {ui.bar(data['cpu'])}")
        print(f"  {ui.paint(anim.sparkline(state.cpu_hist, 100), ui.CYAN)}")
    else:
        ui.kv("CPU load", None)
    print()

    ui.section("RAM")
    if data["ram"] is not None:
        print(f"  {ui.bar(data['ram'])}")
        print(f"  {ui.paint(anim.sparkline(state.ram_hist, 100), ui.SKY)}")
    else:
        ui.kv("RAM", None)
    print()

    ui.section("NETWORK")
    if data["down"] is None:
        ui.kv("Download", "Measuring...")
        ui.kv("Upload", "Measuring...")
    else:
        ui.kv("Download", f"{col.human_bytes(data['down'])}/s")
        ui.kv("Upload", f"{col.human_bytes(data['up'])}/s")
        peak = max([v for v in state.down_hist if v] or [1])
        print(f"  {ui.paint(anim.sparkline(state.down_hist, peak), ui.GREEN)}")
    print()


def run(root, interval=1.0, max_frames=None):
    """Plain-terminal loop (used by --sysinfo style scripts and tests)."""
    del root
    state = LiveState()
    frame = 0
    try:
        while max_frames is None or frame < max_frames:
            data = sample(state)
            ui.clear()
            render_frame(state, data, interval, "LIVE MONITOR  \u00b7  Ctrl+C to exit")
            time.sleep(interval)
            frame += 1
    except KeyboardInterrupt:
        return
