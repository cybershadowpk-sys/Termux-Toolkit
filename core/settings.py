"""User settings, stored outside the repository so updates never overwrite them.

Location: $CSP_TERMUX_CONFIG_DIR, else $XDG_CONFIG_HOME/csp-termux,
else ~/.config/csp-termux/settings.json. Invalid values fall back to defaults.
"""
import json
import os
import shutil
from pathlib import Path

DEFAULTS = {
    "animations": True,
    "color_animations": True,
    "color": True,
    "theme": "neon",
    "anim_speed": "normal",
    "refresh_seconds": 1.0,
    "touch": True,
}
VALID_THEMES = ("neon", "cyber", "amber", "mono")
VALID_SPEEDS = ("slow", "normal", "fast")


def user_config_dir():
    override = os.environ.get("CSP_TERMUX_CONFIG_DIR")
    if override:
        return Path(override)
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "csp-termux"


def settings_path(base):
    return Path(base) / "settings.json"


def migrate_legacy(root, base):
    """Copy settings from older versions once: inside the repo, or the old config folder."""
    new = settings_path(base)
    if new.exists():
        return
    candidates = [Path(root) / "config" / "settings.json",
                  Path.home() / ".config" / "cybershadowpk" / "settings.json"]
    for old in candidates:
        if old.is_file():
            try:
                new.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(old, new)
            except OSError:
                pass
            return


def _sanitize(raw):
    data = dict(DEFAULTS)
    for key in ("animations", "color_animations", "color", "touch"):
        if isinstance(raw.get(key), bool):
            data[key] = raw[key]
    if raw.get("theme") in VALID_THEMES:
        data["theme"] = raw["theme"]
    if raw.get("anim_speed") in VALID_SPEEDS:
        data["anim_speed"] = raw["anim_speed"]
    try:
        value = float(raw.get("refresh_seconds", DEFAULTS["refresh_seconds"]))
        data["refresh_seconds"] = min(10.0, max(0.5, value))
    except (TypeError, ValueError):
        pass
    return data


def load(base):
    try:
        raw = json.loads(settings_path(base).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(DEFAULTS)
    if not isinstance(raw, dict):
        return dict(DEFAULTS)
    return _sanitize(raw)


def save(base, data):
    path = settings_path(base)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_sanitize(data), indent=2), encoding="utf-8")
    return path
