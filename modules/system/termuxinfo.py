"""Termux full information: environment, installed tools, every installed package,
and a confirmed install of missing common tools. Real data only."""
import os
import platform
import shutil
import subprocess

from core import collectors as col
from core import ui

# (command, Termux package that provides it)
TOOLS = [
    ("git", "git"), ("python3", "python"), ("pip", "python"), ("node", "nodejs"), ("npm", "nodejs"),
    ("curl", "curl"), ("wget", "wget"), ("ssh", "openssh"), ("vim", "vim"), ("nano", "nano"),
    ("tmux", "tmux"), ("zip", "zip"), ("unzip", "unzip"), ("tar", "tar"), ("openssl", "openssl-tool"),
    ("sqlite3", "sqlite"), ("make", "make"), ("clang", "clang"), ("go", "golang"), ("ruby", "ruby"),
    ("php", "php"), ("jq", "jq"), ("ffmpeg", "ffmpeg"), ("proot", "proot"),
    ("termux-battery-status", "termux-api"),
]


def _first_line(cmd):
    """First line of `cmd --version` output (stdout or stderr). Never raises."""
    try:
        result = subprocess.run([cmd, "--version"], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    text = (result.stdout or result.stderr or "").strip().splitlines()
    return text[0][:60] if text else None


def tool_status():
    rows = []
    for cmd, pkg in TOOLS:
        found = shutil.which(cmd) is not None
        if cmd == "termux-battery-status":
            version = "Termux:API tool" if found else None
        else:
            version = _first_line(cmd) if found else None
        rows.append({"cmd": cmd, "pkg": pkg, "installed": found, "version": version})
    return rows


def environment():
    home = os.path.expanduser("~")
    storage = os.path.isdir(os.path.join(home, "storage"))
    return [
        ("Termux version", col._termux_version()),
        ("Architecture", platform.machine()),
        ("Python", platform.python_version()),
        ("Package manager", "pkg (apt)" if shutil.which("pkg") else "not found"),
        ("Shell", os.environ.get("SHELL")),
        ("Terminal type", os.environ.get("TERM")),
        ("Home folder", home),
        ("Prefix", os.environ.get("PREFIX")),
        ("Storage access", "granted" if storage else "not granted (run termux-setup-storage)"),
    ]


def package_list(timeout=30):
    """Every installed Termux package as (name, version), sorted by name."""
    output = col._run(["dpkg-query", "-W", "-f=${Package}\t${Version}\n"], timeout=timeout)
    if not output:
        return []
    rows = []
    for line in output.splitlines():
        name, _, version = line.partition("\t")
        if name:
            rows.append((name, version))
    return sorted(rows)


def scan():
    return {"env": environment(), "tools": tool_status(), "packages": package_list()}


def missing_packages(tools):
    return sorted({row["pkg"] for row in tools if not row["installed"]})


def install_missing(tools, timeout=1200):
    """pkg install for the missing tools. Returns (ok, message)."""
    packages = missing_packages(tools)
    if not packages:
        return True, "[ OK ] Every common tool is already installed."
    if shutil.which("pkg") is None:
        return False, "[ ERR ] pkg not found. Open Termux and try again."
    try:
        result = subprocess.run(["pkg", "install", "-y", *packages], capture_output=True,
                                text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"[ ERR ] Install did not finish: {exc}"
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "").strip()[-160:]
        return False, f"[ ERR ] pkg install failed: {tail}"
    return True, f"[ OK ] Installed: {', '.join(packages)}"


def render(data, message=""):
    tools = data["tools"]
    installed = sum(1 for row in tools if row["installed"])
    ui.hero("TERMUX FULL INFO  \u00b7  packages, tools, environment")
    ui.section("ENVIRONMENT")
    for label, value in data["env"]:
        ui.kv(label, value)
    print()
    ui.section(f"TOOLS  ({installed} of {len(tools)} installed)")
    for row in tools:
        if row["installed"]:
            mark = ui.paint("\u2714", ui.BOLD, ui.GREEN)
            detail = ui.paint(row["version"] or "installed", ui.WHITE)
        else:
            mark = ui.paint("\u2716", ui.BOLD, ui.RED)
            detail = ui.paint(f"missing  (pkg install {row['pkg']})", ui.GREY)
        print(f"  {mark} {ui.paint(row['cmd'].ljust(22), ui.CYAN)} {detail}")
    print()
    packages = data["packages"]
    ui.section(f"INSTALLED PACKAGES  ({len(packages)})")
    if not packages:
        ui.kv("Packages", "Not available (dpkg could not be read)")
    for name, version in packages:
        print(f"  {ui.paint(name.ljust(30), ui.WHITE)} {ui.paint(version, ui.GREY)}")
    print()
    if message:
        ui.info(message)
