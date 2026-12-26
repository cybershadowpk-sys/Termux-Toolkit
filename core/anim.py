"""Animations: typing, boot sequence, scanning, spinners and sparklines.

Every effect checks is_enabled() first, so nothing animates when output is
piped, when animations are off, or when the terminal is not interactive.
Frame counts are small to keep CPU and battery use low.
"""
import random
import shutil
import sys
import threading
import time

from core import ui

SPINNER = ["\u280b", "\u2819", "\u2839", "\u2838", "\u283c", "\u2834", "\u2826", "\u2827", "\u2807", "\u280f"]
SPARK = "\u2581\u2582\u2583\u2584\u2585\u2586\u2587\u2588"
SPEED_FACTOR = {"slow": 1.8, "normal": 1.0, "fast": 0.5}

_enabled = True
_color_anim = True
_factor = 1.0


def set_enabled(value):
    global _enabled
    _enabled = bool(value)


def set_color_animations(value):
    global _color_anim
    _color_anim = bool(value)


def set_speed(name):
    global _factor
    _factor = SPEED_FACTOR.get(name, 1.0)


def is_enabled():
    return _enabled and sys.stdout.isatty()


def color_anim_enabled():
    return is_enabled() and _color_anim


def _pause(seconds):
    time.sleep(seconds * _factor)


def typewriter(text, delay=0.03):
    if not is_enabled():
        print(text)
        return
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        _pause(delay)
    print()


def progress_line(label, seconds=0.3, status="[ OK ]", good=True):
    """Prints 'label ....... [ OK ]' with a dot animation."""
    width = 40
    color = ui.GREEN if good else ui.YELLOW
    if not is_enabled():
        print(f"{label.ljust(width)} {ui.paint(status, ui.BOLD, color)}")
        return
    steps = 6
    for step in range(steps + 1):
        dots = "." * (step * max(0, width - len(label)) // steps)
        sys.stdout.write(f"\r{ui.paint(label, ui.WHITE)} {ui.paint(dots, ui.GREY)}")
        sys.stdout.flush()
        _pause(seconds / steps)
    sys.stdout.write(f"\r{ui.paint(label.ljust(width), ui.WHITE)} {ui.paint(status, ui.BOLD, color)}\n")
    sys.stdout.flush()


def sparkline(values, top=None):
    """Turn numbers into a tiny bar graph. top sets a fixed 0..top scale."""
    data = [0.0 if v is None else float(v) for v in values]
    if not data:
        return ""
    low = 0.0 if top is not None else min(data)
    high = float(top) if top is not None else max(data)
    span = (high - low) or 1.0
    chars = []
    for value in data:
        index = int((value - low) / span * (len(SPARK) - 1))
        chars.append(SPARK[max(0, min(len(SPARK) - 1, index))])
    return "".join(chars)


def _spinner_frame(message, index):
    frame = SPINNER[index % len(SPINNER)]
    return f"  {ui.paint(frame, ui.BOLD, ui.SKY)} {ui.paint(message + '...', ui.WHITE)}"


def _scan_frame(message, index):
    width = 20
    cycle = 2 * (width - 1)
    position = index % cycle
    position = position if position < width else cycle - position
    cells = []
    for cell in range(width):
        distance = abs(cell - position)
        if distance == 0:
            cells.append(ui.paint("\u2588", ui.BOLD, ui.SKY))
        elif distance == 1:
            cells.append(ui.paint("\u2593", ui.SKY))
        elif distance == 2:
            cells.append(ui.paint("\u2592", ui.CYAN))
        else:
            cells.append(ui.paint("\u2591", ui.GREY))
    return f"  {ui.paint('SCANNING', ui.BOLD, ui.CYAN)} [{''.join(cells)}] {ui.paint(message + '...', ui.WHITE)}"


def _threaded(frame_fn, message, func, args, kwargs):
    """Run func in a worker thread while drawing frames. Returns func's result."""
    result = {}

    def worker():
        try:
            result["value"] = func(*args, **kwargs)
        except BaseException as exc:  # re-raised in the calling thread
            result["error"] = exc

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    index = 0
    clear_width = max(20, shutil.get_terminal_size((80, 24)).columns - 1)
    while thread.is_alive():
        sys.stdout.write("\r" + frame_fn(message, index))
        sys.stdout.flush()
        _pause(0.07)
        index += 1
    sys.stdout.write("\r" + " " * clear_width + "\r")
    sys.stdout.flush()
    if "error" in result:
        raise result["error"]
    return result.get("value")


def run_with_spinner(message, func, *args, **kwargs):
    if not is_enabled():
        return func(*args, **kwargs)
    return _threaded(_spinner_frame, message, func, args, kwargs)


def run_with_scan(message, func, *args, **kwargs):
    """Sweeping scanner bar shown while func runs (system scans)."""
    if not is_enabled():
        return func(*args, **kwargs)
    return _threaded(_scan_frame, message, func, args, kwargs)


def shimmer_title(text, frames=12):
    """Title whose gradient moves, when color animations are on."""
    if not color_anim_enabled() or frames <= 1:
        print(ui.gradient(text))
        return
    for step in range(frames):
        sys.stdout.write("\r" + ui.gradient(text, step))
        sys.stdout.flush()
        _pause(0.06)
    print()


def matrix_rain(seconds=1.6):
    """Falling green characters across the whole screen, then cleared. Decorative only."""
    if not is_enabled() or not _color_anim:
        return
    columns, rows = shutil.get_terminal_size((80, 24))
    columns = min(columns, 120)
    glyphs = "01アイウ#$%&*<>/\\[]{}"
    rng = random.Random()
    drops = [rng.randint(-rows, 0) for _ in range(columns)]
    speeds = [rng.choice((1, 1, 2)) for _ in range(columns)]
    frames = max(1, int(seconds / 0.05))
    sys.stdout.write("\x1b[2J")
    for _ in range(frames):
        buffer = []
        for x in range(columns):
            head = drops[x]
            if 0 <= head < rows:
                buffer.append(f"\x1b[{head + 1};{x + 1}H" + ui.paint(rng.choice(glyphs), ui.BOLD, ui.WHITE))
            for trail in range(1, 6):
                y = head - trail
                if 0 <= y < rows:
                    color = ui.GREEN if trail < 3 else ui.GREY
                    buffer.append(f"\x1b[{y + 1};{x + 1}H" + ui.paint(rng.choice(glyphs), color))
            drops[x] = head + speeds[x]
            if drops[x] - 6 > rows:
                drops[x] = rng.randint(-rows // 2, 0)
        sys.stdout.write("".join(buffer))
        sys.stdout.flush()
        _pause(0.05)
    sys.stdout.write("\x1b[2J\x1b[H")
    sys.stdout.flush()


def decrypt(text, frames=16, delay=0.045):
    """Hacker-style reveal: random glyphs resolve into the title, left to right."""
    if not color_anim_enabled():
        print(ui.gradient(text))
        return
    glyphs = "01#$%&*<>/\\[]{}"
    rng = random.Random()
    for step in range(frames):
        revealed = (step * len(text)) // max(1, frames - 1)
        out = []
        for index, char in enumerate(text):
            if char == " " or index < revealed:
                out.append(ui.gradient(char, step) if index < revealed else char)
            else:
                out.append(ui.paint(rng.choice(glyphs), ui.BOLD, ui.GREEN))
        sys.stdout.write("\r" + "".join(out))
        sys.stdout.flush()
        _pause(delay)
    sys.stdout.write("\r" + ui.gradient(text) + "\n")
    sys.stdout.flush()


def reveal(lines, delay=0.008):
    """Print menu lines with a quick top-to-bottom reveal."""
    if not is_enabled():
        print("\n".join(lines))
        return
    for index, line in enumerate(lines):
        print(line)
        if index < 60:
            _pause(delay)
    sys.stdout.flush()


def splash(checks):
    """Startup animation. checks: list of (label, good) computed by main."""
    if not is_enabled():
        return
    ui.clear()
    matrix_rain()
    print()
    decrypt("  C S P   T E R M U X   T O O L K I T")
    typewriter("  Professional Termux Toolkit  \u00b7  boot sequence", 0.015)
    print()
    for label, good in checks:
        progress_line("  " + label, 0.3, status="[ OK ]" if good else "[ WARN ]", good=good)
    print()
    print(ui.paint("  Boot complete. Launching interface...", ui.BOLD, ui.GREEN))
    _pause(0.3)


def exit_sequence():
    if not is_enabled():
        return
    for label in ("Stopping background tasks", "Releasing sensors", "Saving preferences"):
        progress_line("  " + label, 0.25)
    typewriter("  Session closed. See you soon.", 0.02)


scan_frame = _scan_frame
