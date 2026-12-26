"""Termux cleaner: measures package and home caches, and clears the package cache.

Safety: the only action that changes anything is `pkg clean`, which removes
downloaded package archives. Files in your home folder are never deleted.
"""
import os
import subprocess

from core import collectors as col
from core import ui


def cache_locations():
    prefix = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")
    home = os.path.expanduser("~")
    return [
        ("Package archives (apt cache)", os.path.join(prefix, "var", "cache", "apt", "archives")),
        ("Home cache (~/.cache)", os.path.join(home, ".cache")),
    ]


def dir_size(path, limit_files=50000):
    """Total size and file count under path. Stops early at the file limit."""
    if not os.path.isdir(path):
        return None, 0
    total = 0
    count = 0
    for root, _dirs, names in os.walk(path):
        for name in names:
            count += 1
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
            if count >= limit_files:
                return total, count
    return total, count


def scan():
    rows = []
    for label, path in cache_locations():
        size, files = dir_size(path)
        rows.append({"label": label, "path": path, "size": size, "files": files})
    return rows


def clean_package_cache(timeout=300):
    """Run `pkg clean -y`. Returns (ok, message)."""
    try:
        result = subprocess.run(["pkg", "clean", "-y"], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"Could not run pkg clean: {exc}"
    output = (result.stdout or result.stderr or "").strip()
    if result.returncode != 0:
        return False, f"pkg clean failed: {output[-200:]}"
    return True, "Package cache cleaned."


def render(rows, message=""):
    ui.hero("TERMUX CLEANER  \u00b7  safe cache cleanup")
    ui.section("CACHE SIZE")
    if not rows:
        ui.kv("Cache", None)
    for row in rows:
        if row["size"] is None:
            ui.kv(row["label"], "Folder not found")
        else:
            size = col.human_bytes(row["size"])
            ui.kv(row["label"], f"{size}  ({row['files']} files)")
    print()
    ui.section("ACTIONS")
    ui.menu([
        ("1", "Scan caches", "Measure the cache folders again"),
        ("2", "Clean package cache", "Runs pkg clean. Confirm with 9 + Enter"),
        ("0", "Back", "Return to the dashboard"),
    ])
    if message:
        ui.info(message)
