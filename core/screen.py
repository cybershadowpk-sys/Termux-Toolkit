"""Full-screen terminal engine for Termux (standard library only).

- Enters the terminal's alternate screen buffer, so the Termux welcome text and
  earlier output are hidden while the toolkit runs.
- Hides the cursor and restores it on exit.
- Reads single key presses (no Enter needed) and arrow keys.
- Restores the terminal settings and the original screen on every exit path:
  normal exit, Ctrl+C, SIGTERM/SIGHUP, and unexpected errors.
"""
import atexit
import os
import re
import select
import shutil
import signal
import sys
import termios
import tty

ALT_ON = "\x1b[?1049h"
ALT_OFF = "\x1b[?1049l"
CURSOR_HIDE = "\x1b[?25l"
CURSOR_SHOW = "\x1b[?25h"
MOUSE_ON = "\x1b[?1000h\x1b[?1006h"   # touch/mouse press reports (SGR format)
MOUSE_OFF = "\x1b[?1006l\x1b[?1000l"
RESET = "\x1b[0m"
GREY = "\x1b[38;5;245m"
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
KEY_SEQUENCES = {"[A": "up", "OA": "up", "[B": "down", "OB": "down",
                 "[5~": "pgup", "[6~": "pgdn", "[H": "home", "[F": "end"}


class NoTerminalError(RuntimeError):
    pass


def clip(text, width):
    """Cut a line to `width` visible characters, keeping its colour codes."""
    out = []
    visible = 0
    index = 0
    while index < len(text):
        match = ANSI_RE.match(text, index)
        if match:
            out.append(match.group(0))
            index = match.end()
            continue
        if visible >= width:
            break
        out.append(text[index])
        visible += 1
        index += 1
    return "".join(out)


def _exit_on_signal(signum, frame):
    raise SystemExit(128 + signum)


class Screen:
    def __init__(self, mouse=True):
        self.fd = None
        self.saved = None
        self.active = False
        self.mouse = mouse
        self.previous_handlers = {}

    def __enter__(self):
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise NoTerminalError("CSP TERMUX TOOLKIT needs an interactive terminal. Open Termux and run it there.")
        self.fd = sys.stdin.fileno()
        self.saved = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)  # keys arrive one by one; Ctrl+C still raises KeyboardInterrupt
        for sig in (signal.SIGTERM, signal.SIGHUP):
            self.previous_handlers[sig] = signal.signal(sig, _exit_on_signal)
        atexit.register(self.restore)
        self.active = True
        self._write(ALT_ON + CURSOR_HIDE + "\x1b[2J\x1b[H" + RESET + (MOUSE_ON if self.mouse else ""))
        return self

    def set_mouse(self, enabled):
        """Turn touch/mouse reporting on or off while the screen is open."""
        if enabled == self.mouse:
            return
        self.mouse = enabled
        if self.active:
            self._write(MOUSE_ON if enabled else MOUSE_OFF)

    def __exit__(self, exc_type, exc, traceback):
        self.restore()
        return False

    def restore(self):
        """Put the terminal back the way it was. Safe to call more than once."""
        if not self.active:
            return
        self.active = False
        for sig, previous in self.previous_handlers.items():
            try:
                signal.signal(sig, previous)
            except (OSError, ValueError):
                pass
        try:
            self._write(MOUSE_OFF + RESET + CURSOR_SHOW + ALT_OFF)
        except (OSError, ValueError):
            pass
        if self.saved is not None:
            try:
                termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)
            except (termios.error, OSError):
                pass

    def _write(self, text):
        sys.stdout.write(text)
        sys.stdout.flush()

    def size(self):
        """(columns, rows) of the current terminal. Re-read on every call."""
        columns, rows = shutil.get_terminal_size((80, 24))
        return max(20, columns), max(8, rows)

    def draw(self, lines, footer):
        """Redraw the whole screen in one write. The last row is the footer.

        Text stops one column before the right edge, so terminals never
        wrap or cut the right-hand borders.
        """
        columns, rows = self.size()
        width = columns - 1
        parts = []
        for row in range(rows - 1):
            text = lines[row] if row < len(lines) else ""
            parts.append(f"\x1b[{row + 1};1H{clip(text, width)}{RESET}\x1b[K")
        parts.append(f"\x1b[{rows};1H{GREY}{clip(footer, width)}{RESET}\x1b[K")
        self._write(CURSOR_HIDE + "\x1b[H" + "".join(parts))

    def read_key(self, timeout):
        """Return a key name, or None if nothing was pressed within `timeout`."""
        ready, _, _ = select.select([self.fd], [], [], timeout)
        if not ready:
            return None
        data = os.read(self.fd, 1)
        if not data:
            return "closed"  # the terminal went away
        char = data.decode("utf-8", "ignore")
        if char in ("\r", "\n"):
            return "enter"
        if char in ("\x7f", "\x08"):
            return "backspace"
        if char != "\x1b":
            return char
        sequence = ""
        while len(sequence) < 24:
            ready, _, _ = select.select([self.fd], [], [], 0.03)
            if not ready:
                break
            part = os.read(self.fd, 1).decode("utf-8", "ignore")
            sequence += part
            if part.isalpha() or part == "~":
                break
        if sequence.startswith("[<"):  # SGR mouse report: [<button;x;yM  (press) or ...m (release)
            fields = sequence[2:-1].split(";")
            if sequence.endswith("M") and len(fields) == 3 and fields[0] == "0":
                try:
                    return f"mouse:{int(fields[1])}:{int(fields[2])}"
                except ValueError:
                    pass
            return "ignore"
        return KEY_SEQUENCES.get(sequence, "esc")
