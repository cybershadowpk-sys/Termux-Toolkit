"""Update checker and safe updater for CSP TERMUX TOOLKIT. Standard library only.

Git installs are updated with `git pull --ff-only`. Other installs download the
GitHub source archive, check it, back up the current files, apply the update,
and restore the backup if anything fails. Settings live outside the repo and
are never touched.
"""
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

REPO = "cybershadowpk-sys/Termux-Toolkit"
DEFAULT_RAW_BASE = f"https://raw.githubusercontent.com/{REPO}/main"
DEFAULT_TARBALL = f"https://codeload.github.com/{REPO}/tar.gz/refs/heads/main"
KEEP = {".git", "config", "logs"}  # never replaced by an update
MAX_DOWNLOAD = 60 * 1024 * 1024
VERSION_RE = re.compile(r'^VERSION\s*=\s*"(\d+)\.(\d+)\.(\d+)"', re.M)


class UpdateError(Exception):
    pass


def parse_version(text):
    match = VERSION_RE.search(text or "")
    return tuple(int(part) for part in match.groups()) if match else None


def format_version(version):
    return ".".join(str(part) for part in version) if version else "unknown"


def read_local_version(root):
    try:
        text = (Path(root) / "core" / "version.py").read_text(encoding="utf-8")
    except OSError:
        return None
    return parse_version(text)


def _fetch(url, limit, timeout=20):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise UpdateError("download is larger than expected; refusing it")
    return data


def fetch_remote_version():
    base = os.environ.get("CSP_TERMUX_RAW_BASE", DEFAULT_RAW_BASE).rstrip("/")
    try:
        data = _fetch(f"{base}/core/version.py", 65536, timeout=15)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise UpdateError(f"cannot reach GitHub ({exc}). Check your internet connection.")
    version = parse_version(data.decode("utf-8", "replace"))
    if version is None:
        raise UpdateError("the remote version file could not be read")
    return version


def check(root):
    local = read_local_version(root)
    remote = fetch_remote_version()
    return {"local": local, "remote": remote,
            "update_available": local is None or remote > local}


def _is_git_install(root):
    return (Path(root) / ".git").is_dir() and shutil.which("git") is not None


def _update_git(root):
    try:
        result = subprocess.run(["git", "-C", str(root), "pull", "--ff-only"],
                                capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as exc:
        raise UpdateError(f"git could not run: {exc}")
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise UpdateError(f"git pull failed: {detail}")


def _safe_members(tar):
    members = tar.getmembers()
    for member in members:
        if member.name.startswith("/") or ".." in Path(member.name).parts:
            raise UpdateError(f"unsafe path in archive: {member.name}")
        if member.issym() or member.islnk() or member.isdev():
            raise UpdateError("links and device files are not allowed in the archive")
    return members


def _download_archive(tmp, url=None):
    url = url or os.environ.get("CSP_TERMUX_TARBALL_URL", DEFAULT_TARBALL)
    try:
        data = _fetch(url, MAX_DOWNLOAD, timeout=120)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise UpdateError(f"download failed ({exc}). Your current version is unchanged.")
    archive = tmp / "update.tar.gz"
    archive.write_bytes(data)
    return archive


def _extract(archive, dest):
    try:
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(dest, members=_safe_members(tar))
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise UpdateError(f"downloaded archive is damaged: {exc}")
    tops = [item for item in dest.iterdir() if item.is_dir()]
    if len(tops) != 1:
        raise UpdateError("downloaded archive has an unexpected layout")
    return tops[0]


def _snapshot(root, dest):
    for item in Path(root).iterdir():
        if item.name in KEEP or item.name == "__pycache__":
            continue
        if item.is_dir():
            shutil.copytree(item, dest / item.name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(item, dest / item.name)


def _replace_code(root, source):
    """Remove current code files (never KEEP items) and copy source in."""
    root = Path(root)
    for item in root.iterdir():
        if item.name in KEEP:
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()
    for item in source.iterdir():
        if item.name in KEEP:
            continue
        if item.is_dir():
            shutil.copytree(item, root / item.name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(item, root / item.name)


def _update_archive(root, url=None):
    root = Path(root)
    tmp = Path(tempfile.mkdtemp(prefix="cshb-update-"))
    try:
        archive = _download_archive(tmp, url)
        extract_dir = tmp / "extract"
        extract_dir.mkdir()
        new_tree = _extract(archive, extract_dir)
        try:
            new_version = parse_version((new_tree / "core" / "version.py").read_text(encoding="utf-8"))
        except OSError:
            new_version = None
        if new_version is None:
            raise UpdateError("downloaded package has no valid version; nothing was changed")
        snapshot = tmp / "snapshot"
        snapshot.mkdir()
        _snapshot(root, snapshot)
        try:
            _replace_code(root, new_tree)
        except Exception as exc:
            _replace_code(root, snapshot)
            raise UpdateError(f"update failed and the previous version was restored: {exc}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _update_archive_from(root, url):
    """Archive update from an explicit URL (used by tests)."""
    _update_archive(root, url)


def update(root):
    """Returns a dict with status 'up_to_date' or 'updated'. Raises UpdateError."""
    info = check(root)
    if not info["update_available"]:
        return {"status": "up_to_date", **info}
    method = "git" if _is_git_install(root) else "archive"
    before = read_local_version(root)
    if method == "git":
        _update_git(root)
    else:
        _update_archive(root)
    after = read_local_version(root)
    if after is None:
        raise UpdateError("update finished but the installed version cannot be read")
    return {"status": "updated", "method": method, "from": before, "to": after}


def cli(root, check_only=False):
    """Command-line entry used by `csp-termux --update` / `--check-update`."""
    from core import ui
    from core.version import VERSION
    ui.hero("UPDATE CENTER  \u00b7  official GitHub repository")
    ui.info(f"Installed version: {VERSION}")
    try:
        if check_only:
            info = check(root)
            ui.kv("Latest version", format_version(info["remote"]))
            if info["update_available"]:
                ui.warn("An update is available. Run: csp-termux --update")
            else:
                ui.ok("You already have the latest version.")
            return 0
        result = update(root)
    except UpdateError as exc:
        ui.error(str(exc))
        return 1
    if result["status"] == "up_to_date":
        ui.ok(f"Already up to date ({format_version(result['remote'])}).")
    else:
        ui.ok(f"Updated {format_version(result['from'])} \u2192 {format_version(result['to'])} "
              f"using {result['method']} mode.")
        ui.info("Your settings were kept. Restart the toolkit to use the new version.")
    return 0
