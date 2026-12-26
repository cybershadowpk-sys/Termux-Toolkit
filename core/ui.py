"""Terminal UI for CSP TERMUX TOOLKIT: themes, layouts and drawing helpers.

Standard library only. Layouts are built from plain strings so their widths
can be verified in tests and adapt to any terminal width.
"""
import re
import shutil

from core.version import CHANNEL_URL, CONTACT_URL, TEAM_NAME, VERSION_SHORT

ESC_RE = re.compile(r"\x1b\[[0-9;]*m")
BOLD = "\033[1m"
RESET = "\033[0m"
NA_TEXT = "Not available"

THEMES = {
    "neon": {"label": "Neon Green", "border": 28, "accent": 46, "second": 51,
             "heading": 231, "dim": 65, "ok": 46, "warn": 220, "err": 196,
             "grad": [22, 28, 34, 40, 46, 48, 49, 51, 87, 123, 159, 231]},
    "cyber": {"label": "Cyber Blue", "border": 25, "accent": 39, "second": 51,
              "heading": 231, "dim": 244, "ok": 84, "warn": 220, "err": 203,
              "grad": [18, 19, 20, 21, 27, 33, 39, 45, 51, 87, 123, 159, 195, 231]},
    "amber": {"label": "Amber Terminal", "border": 94, "accent": 214, "second": 220,
              "heading": 230, "dim": 137, "ok": 142, "warn": 208, "err": 196,
              "grad": [52, 94, 130, 166, 172, 178, 214, 220, 221, 223, 230]},
    "mono": {"label": "Mono Grey", "border": 240, "accent": 255, "second": 250,
             "heading": 231, "dim": 244, "ok": 250, "warn": 250, "err": 255,
             "grad": [240, 244, 248, 250, 252, 255, 231]},
}
THEME_NAMES = list(THEMES)

_enabled = True
_theme = "neon"
BLUE = SKY = CYAN = WHITE = GREY = GREEN = YELLOW = RED = ""
GRADIENT = []


def _esc(code):
    return f"\033[38;5;{code}m"


def apply_theme(name):
    """Switch palette. Unknown names fall back to 'neon'."""
    global _theme, BLUE, SKY, CYAN, WHITE, GREY, GREEN, YELLOW, RED, GRADIENT
    if name not in THEMES:
        name = "neon"
    t = THEMES[name]
    _theme = name
    BLUE = _esc(t["border"])
    SKY = _esc(t["accent"])
    CYAN = _esc(t["second"])
    WHITE = _esc(t["heading"])
    GREY = _esc(t["dim"])
    GREEN = _esc(t["ok"])
    YELLOW = _esc(t["warn"])
    RED = _esc(t["err"])
    GRADIENT = list(t["grad"])


def theme_name():
    return _theme


def theme_preview(name):
    t = THEMES.get(name, THEMES["neon"])
    return "".join(_esc(t[key]) + "\u2588" for key in ("border", "accent", "second", "heading")) + RESET


apply_theme("neon")


def set_color(enabled):
    global _enabled
    _enabled = bool(enabled)


def color_enabled():
    return _enabled


def paint(text, *styles):
    if not _enabled or not styles:
        return str(text)
    return "".join(styles) + str(text) + RESET


def visible_len(text):
    return len(ESC_RE.sub("", str(text)))


def fit(text, width):
    """Cut plain text to width characters, adding '...' when shortened."""
    text = str(text)
    if len(text) <= width:
        return text
    if width <= 3:
        return text[:max(width, 0)]
    return text[: width - 3] + "..."


def gradient(text, offset=0):
    """Blue-to-white gradient. offset shifts colors for shimmer effects."""
    if not _enabled or not GRADIENT:
        return str(text)
    count = max(len(text), 1)
    size = len(GRADIENT)
    out = []
    for index, char in enumerate(text):
        color = GRADIENT[(index * size // count + offset) % size]
        out.append(f"\033[38;5;{color}m{char}")
    return BOLD + "".join(out) + RESET


def display(value):
    if value is None or value == "":
        return NA_TEXT
    return str(value)


def term_width(maximum=76):
    columns = shutil.get_terminal_size((maximum, 24)).columns
    return max(36, min(columns, maximum))


def clear():
    if _enabled:
        print("\033[2J\033[H", end="", flush=True)


# ---------- Box layout helpers ----------

def _edge(inner, left, right, color=None):
    return paint(left + "\u2550" * inner + right, color if color is not None else BLUE)


def _line(inner, styled, align="left"):
    """One row inside the box. Pads the visible text to the box width."""
    cw = inner - 4
    if visible_len(styled) > cw:
        styled = ESC_RE.sub("", styled)[:cw]
    pad = cw - visible_len(styled)
    if align == "center":
        left = pad // 2
    elif align == "right":
        left = pad
    else:
        left = 0
    right = pad - left
    border = paint("\u2551", BLUE)
    return f"{border}  {' ' * left}{styled}{' ' * right}  {border}"


GLITCH_GLYPHS = "#$%&*<>/|01"


def _title_styled(inner, shimmer=0, glitch=False):
    """Gradient title. With glitch=True one letter flickers into a random symbol."""
    cw = inner - 4
    left = "\u25c8 CSP TERMUX TOOLKIT"
    right = f"VERSION {VERSION_SHORT}"
    gap = cw - len(left) - len(right)
    if glitch and _enabled and len(left) > 3:
        import random
        index = random.randrange(2, len(left))
        glyph = random.choice(GLITCH_GLYPHS)
        head = gradient(left[:index], shimmer)
        flicker = paint(glyph, BOLD, CYAN)
        tail = gradient(left[index + 1:], shimmer)
        left_styled = head + flicker + tail
    else:
        left_styled = gradient(left, shimmer)
    if gap < 1:
        return left_styled
    return left_styled + " " * gap + paint(right, BOLD, WHITE)


def _kv_styled(label, value, value_style=None):
    return paint(label, GREY) + paint(value, *(value_style or (SKY,)))


def main_screen(width, operator, platform_name, items, exit_item, shimmer=0, pulse=True, glitch=False):
    """Full dashboard: brand header, operations list, footer and prompt line.

    Returns a list of lines. Every line inside the box has the same width.
    """
    width = max(36, width)
    inner = width - 2
    cw = inner - 4
    lines = [_edge(inner, "\u2554", "\u2557")]
    lines.append(_line(inner, _title_styled(inner, shimmer, glitch)))
    sweep = (shimmer * 2) % (cw + 12) - 6 if shimmer else -100  # scanner position, 0 when off
    cells = []
    for index in range(cw):
        distance = abs(index - sweep)
        if distance == 0:
            cells.append(paint("\u2501", BOLD, WHITE))
        elif distance <= 3:
            cells.append(paint("\u2501", BOLD, CYAN))
        else:
            cells.append(paint("\u2501", BLUE))
    lines.append(_line(inner, "".join(cells)))
    lines.append(_line(inner, paint(fit("ADVANCED SYSTEM INTELLIGENCE & MONITORING TOOLKIT", cw), CYAN)))
    lines.append(_line(inner, ""))
    lines.append(_line(inner, _kv_styled("OPERATOR  : ", operator, (WHITE, BOLD))))
    lines.append(_line(inner, _kv_styled("PLATFORM  : ", platform_name)))
    lines.append(_line(inner, _kv_styled("TEAM      : ", TEAM_NAME, (CYAN, BOLD))))
    dot = "\u25cf" if pulse else "\u25cb"
    session = _kv_styled("SESSION   : ", "ACTIVE")
    status = _kv_styled("STATUS    : ", f"{dot} READY", (GREEN,))
    gap = cw - visible_len(session) - visible_len(status)
    lines.append(_line(inner, session + " " * gap + status if gap >= 2 else session))
    lines.append(_line(inner, _kv_styled("CHANNEL   : ", fit(CHANNEL_URL, cw - 12), (CYAN, BOLD))))
    lines.append(_line(inner, _kv_styled("CONTACT   : ", fit(CONTACT_URL, cw - 12), (CYAN, BOLD))))
    lines.append(_edge(inner, "\u2560", "\u2563"))
    lines.append(_line(inner, paint("SYSTEM OPERATIONS", BOLD, WHITE), "center"))
    lines.append(_edge(inner, "\u2560", "\u2563"))
    lines.append(_line(inner, ""))
    for key, label, desc in items:
        lines.append(_line(inner, paint(key, BOLD, SKY) + paint("  \u25c8  ", BLUE) + paint(label, BOLD, WHITE)))
        lines.append(_line(inner, paint("      \u2514\u2500 ", BLUE) + paint(fit(desc, cw - 10), GREY)))
        lines.append(_line(inner, ""))
    lines.append(_edge(inner, "\u2560", "\u2563"))
    key, label, _ = exit_item
    lines.append(_line(inner, paint(key, BOLD, SKY) + paint("  \u25c8  ", BLUE) + paint(label, BOLD, WHITE)))
    lines.append(_edge(inner, "\u2560", "\u2563"))
    lines.append(_line(inner, paint("CSP TERMUX TOOLKIT  //  SHB SYSTEMS", GREY)))
    lines.append(_edge(inner, "\u255a", "\u255d"))
    lines.append("")
    lines.append(paint("  \u250c\u2500\u2500[operator@CSP TERMUX TOOLKIT]\u2500[~]", BLUE))
    return lines


def command():
    """Main-menu prompt: └─# SELECT_OPERATION _"""
    prompt = (paint("  \u2514\u2500# ", BLUE) + paint("SELECT_OPERATION ", BOLD, SKY)
              + paint("_", BOLD, SKY) + " ")
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return "0"


def hero(subtitle=""):
    """Compact header for sub-screens."""
    width = term_width(72)
    inner = width - 2
    cw = inner - 4
    print()
    print(_edge(inner, "\u2554", "\u2557"))
    print(_line(inner, _title_styled(inner)))
    print(_line(inner, paint("PROFESSIONAL TERMUX TOOLKIT", BOLD, CYAN)))
    print(_line(inner, paint(fit(subtitle, cw), GREY)))
    print(_edge(inner, "\u255a", "\u255d"))
    print()


def section(title):
    width = term_width(72)
    fill = max(4, width - visible_len(title) - 6)
    print(paint("\u2501\u2501 ", SKY) + paint(title, BOLD, CYAN) + paint(" " + "\u2501" * fill, BLUE))


def kv(label, value, label_width=18):
    if term_width() < 60:
        label_width = 14
    text = display(value)
    value_out = paint(text, GREY) if text == NA_TEXT else paint(text, WHITE)
    print(f"  {paint(label.ljust(label_width), BLUE)} {value_out}")


def bar(percent, width=None, color=None):
    if width is None:
        width = max(8, min(24, term_width() // 3))
    percent = max(0.0, min(100.0, float(percent)))
    filled = round(width * percent / 100)
    if color is None:
        color = GREEN if percent < 60 else YELLOW if percent < 85 else RED
    return (paint("\u2588" * filled, color)
            + paint("\u2591" * (width - filled), GREY)
            + paint(f" {percent:5.1f}%", WHITE))


def finding(level, title, advice=None):
    icons = {
        "ok": ("\u2714", GREEN),
        "info": ("\u25cf", GREY),
        "warning": ("\u25b2", YELLOW),
        "critical": ("\u2716", RED),
    }
    icon, color = icons.get(level, ("\u25cf", GREY))
    print(f"  {paint(icon, BOLD, color)} {paint(title, WHITE)}")
    if advice:
        print(f"      {paint('\u2192 ' + advice, GREY)}")


def menu(items):
    for key, label, desc in items:
        print(f"  {paint(f'[{key}]', BOLD, SKY)} {paint(label, BOLD, WHITE)}  {paint(desc, GREY)}")
    print()


def ask(prompt):
    try:
        return input(paint(f"{prompt} \u203a ", BOLD, SKY)).strip().lower()
    except EOFError:
        return "0"


def pause():
    ask("Press Enter to continue")


def ok(msg):
    print(paint("[\u2714] ", BOLD, GREEN) + msg)


def info(msg):
    print(paint("[\u25cf] ", BOLD, SKY) + msg)


def warn(msg):
    print(paint("[\u25b2] ", BOLD, YELLOW) + msg)


def error(msg):
    print(paint("[\u2716] ", BOLD, RED) + msg)
