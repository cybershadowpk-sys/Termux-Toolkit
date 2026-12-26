"""Termux full information: environment, installed tools, every installed package,
and a confirmed install of missing common tools. Real data only."""
import os
import platform
import shutil
import subprocess
import time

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


PROTECTED = {"python", "git", "curl"}  # the toolkit needs these, so they cannot be removed here
HISTORY_FILES = (".bash_history", ".zsh_history", ".sh_history")


def removable_tools(tools):
    return [row for row in tools if row["installed"] and row["pkg"] not in PROTECTED]


def uninstall_package(pkg, timeout=600):
    """pkg uninstall for one package. Returns (ok, message)."""
    if pkg in PROTECTED:
        return False, f"[ ERR ] {pkg} is protected: the toolkit needs it."
    if shutil.which("pkg") is None:
        return False, "[ ERR ] pkg not found. Open Termux and try again."
    try:
        result = subprocess.run(["pkg", "uninstall", "-y", pkg], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"[ ERR ] Remove did not finish: {exc}"
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "").strip()[-160:]
        return False, f"[ ERR ] pkg uninstall failed: {tail}"
    return True, f"[ OK ] Removed {pkg}."


def shell_history(limit=25):
    """Last commands from the Termux shell history file, if your shell keeps one."""
    home = os.path.expanduser("~")
    for name in HISTORY_FILES:
        path = os.path.join(home, name)
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8", errors="replace") as handle:
                    lines = [line.rstrip("\n") for line in handle if line.strip()]
            except OSError:
                continue
            return name, lines[-limit:]
    return None, []


def recent_files(limit=8):
    """Newest regular files in the home folder (names only, nothing is read)."""
    home = os.path.expanduser("~")
    found = []
    try:
        with os.scandir(home) as entries:
            for entry in entries:
                if entry.name.startswith(".") or not entry.is_file(follow_symlinks=False):
                    continue
                stat = entry.stat(follow_symlinks=False)
                found.append((stat.st_mtime, entry.name, stat.st_size))
    except OSError:
        return []
    found.sort(reverse=True)
    return [(name, time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime)), size)
            for mtime, name, size in found[:limit]]


def git_projects(depth=2, limit=20):
    """Git repositories inside the home folder, up to two levels deep."""
    home = os.path.expanduser("~")
    found = []
    for root, dirs, _files in os.walk(home):
        level = root[len(home):].count(os.sep)
        if level >= depth:
            dirs[:] = []
            continue
        if os.path.isdir(os.path.join(root, ".git")):
            found.append(os.path.relpath(root, home))
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "storage"]
        if len(found) >= limit:
            break
    return found


def activity():
    history_name, history = shell_history()
    software = col.get_software_info()
    return {
        "history_file": history_name,
        "history": history,
        "recent": recent_files(),
        "repos": git_projects(),
        "python_packages": software.get("Python packages"),
    }


def scan():
    return {"env": environment(), "tools": tool_status(), "packages": package_list(),
            "activity": activity()}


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


def render(data, message="", remove_choices=None):
    tools = data["tools"]
    installed = sum(1 for row in tools if row["installed"])
    ui.hero("TERMUX FULL INFO  \u00b7  packages, tools, environment")
    if remove_choices is not None:
        ui.section("REMOVE A TOOL  (type its number, then 9 + Enter;  0 cancels)")
        if not remove_choices:
            ui.kv("Removable", "No removable tools are installed")
        for number, row in enumerate(remove_choices, 1):
            print(f"  {ui.paint(str(number).rjust(2), ui.BOLD, ui.RED)}  {ui.paint(row['cmd'], ui.WHITE)}"
                  f"  {ui.paint('(pkg ' + row['pkg'] + ')', ui.GREY)}")
        protected = [row["cmd"] for row in tools if row["installed"] and row["pkg"] in PROTECTED]
        if protected:
            ui.kv("Protected", ", ".join(protected) + "  (needed by the toolkit)")
        print()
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
    act = data.get("activity") or {}
    ui.section("YOUR TERMUX ACTIVITY")
    if act.get("history_file"):
        ui.kv("Shell history", f"{act['history_file']}  (last {len(act['history'])} commands)")
        for number, command in enumerate(act["history"], 1):
            print(f"  {ui.paint(str(number).rjust(3), ui.GREY)}  {ui.paint(command[:90], ui.WHITE)}")
    else:
        ui.kv("Shell history", "No history file yet (it appears after you run commands)")
    print()
    ui.kv("Python packages", act.get("python_packages"))
    if act.get("repos"):
        ui.kv("Git projects", ", ".join(act["repos"]))
    else:
        ui.kv("Git projects", "None found in your home folder")
    if act.get("recent"):
        print(f"  {ui.paint('Recent files in home:', ui.BOLD, ui.CYAN)}")
        for name, when, size in act["recent"]:
            print(f"    {ui.paint(name[:34].ljust(34), ui.WHITE)} {ui.paint(when, ui.GREY)}  {col.human_bytes(size)}")
    print()
    if message:
        ui.info(message)
