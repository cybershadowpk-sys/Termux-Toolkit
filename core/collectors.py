"""Data collectors for Linux and Android (Termux) system information.

Every collector returns None when a value cannot be read, so the UI shows
"Not available" instead of crashing. No root and no third-party packages.
"""
import json
import os
import platform
import re
import shutil
import subprocess
import time


def _read_file(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return None


def _run(cmd, timeout=3):
    """Run a command without a shell. Returns stripped stdout or None."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() or None


def human_bytes(num):
    if num is None:
        return None
    size = float(num)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024
    return None


def format_uptime(seconds):
    if seconds is None:
        return None
    seconds = int(seconds)
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f"{days}d")
    parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


# ---------- Device ----------

def _getprop(key):
    return _run(["getprop", key])


def _termux_version():
    env_value = os.environ.get("TERMUX_VERSION")
    if env_value:
        return env_value
    return _run(["dpkg-query", "-W", "-f=${Version}", "termux-tools"])


def get_device_info():
    manufacturer = _getprop("ro.product.manufacturer")
    model = _getprop("ro.product.model")
    device = " ".join(part for part in (manufacturer, model) if part) or None
    try:
        kernel = os.uname().release
    except OSError:
        kernel = None
    return {
        "Device": device,
        "Android version": _getprop("ro.build.version.release"),
        "Architecture": platform.machine() or None,
        "Kernel": kernel,
        "Hostname": platform.node() or None,
        "Termux version": _termux_version(),
        "Python version": platform.python_version(),
    }


# ---------- CPU ----------

def parse_cpu_model(text):
    if not text:
        return None
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        if key.strip() in ("model name", "Hardware", "Processor"):
            value = value.strip()
            if value:
                return value
    return None


def _load_average():
    try:
        return " ".join(f"{value:.2f}" for value in os.getloadavg())
    except (AttributeError, OSError):
        text = _read_file("/proc/loadavg")
        if text:
            return " ".join(text.split()[:3]) or None
        return None


def get_cpu_info():
    cores = os.cpu_count()
    return {
        "CPU model": parse_cpu_model(_read_file("/proc/cpuinfo")),
        "CPU cores": str(cores) if cores else None,
        "Load average": _load_average(),
    }


def parse_freq_values(values):
    """Turn raw scaling_cur_freq text (kHz) into a list of ints."""
    result = []
    for value in values:
        try:
            result.append(int(str(value).strip()))
        except (TypeError, ValueError):
            continue
    return result


def get_cpu_freq_info():
    base = "/sys/devices/system/cpu"
    try:
        cpus = sorted(d for d in os.listdir(base) if re.fullmatch(r"cpu\d+", d))
    except OSError:
        return None
    raw = [_read_file(f"{base}/{cpu}/cpufreq/scaling_cur_freq") for cpu in cpus]
    freqs = parse_freq_values(raw)
    if not freqs:
        return None
    governor = _read_file(f"{base}/cpu0/cpufreq/scaling_governor")
    return {
        "min_mhz": min(freqs) // 1000,
        "max_mhz": max(freqs) // 1000,
        "online_cores": len(freqs),
        "governor": governor.strip() if governor else None,
    }


# ---------- Thermal ----------

def parse_thermal(zones):
    """zones: list of (type_text, temp_text). Returns list of (name, celsius)."""
    readings = []
    for name, raw in zones:
        try:
            value = int(str(raw).strip())
        except (TypeError, ValueError):
            continue
        celsius = value / 1000 if abs(value) > 1000 else float(value)
        if -20 < celsius < 150:
            readings.append(((name or "zone").strip() or "zone", round(celsius, 1)))
    return readings


def get_thermal_info():
    base = "/sys/class/thermal"
    try:
        entries = sorted(d for d in os.listdir(base) if d.startswith("thermal_zone"))
    except OSError:
        return None
    zones = [(_read_file(f"{base}/{d}/type"), _read_file(f"{base}/{d}/temp")) for d in entries]
    readings = parse_thermal(zones)
    if not readings:
        return None
    name, celsius = max(readings, key=lambda item: item[1])
    return {"max_c": celsius, "hottest_zone": name, "sensors": len(readings)}


# ---------- Memory ----------

def parse_meminfo(text):
    if not text:
        return None
    values = {}
    for line in text.splitlines():
        match = re.match(r"(\w+):\s+(\d+)", line)
        if match:
            values[match.group(1)] = int(match.group(2)) * 1024
    total = values.get("MemTotal")
    available = values.get("MemAvailable")
    if not total or available is None:
        return None
    used = max(total - available, 0)
    return {
        "total": total,
        "available": available,
        "used": used,
        "percent": round(used * 100 / total, 1),
    }


def get_memory_info():
    return parse_meminfo(_read_file("/proc/meminfo"))


# ---------- Storage ----------

def get_storage_info(path=None):
    path = path or os.path.expanduser("~")
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return None
    percent = round(usage.used * 100 / usage.total, 1) if usage.total else 0.0
    return {
        "path": path,
        "total": usage.total,
        "used": usage.used,
        "free": usage.free,
        "percent": percent,
    }


def scan_home(path=None, top=6, budget_seconds=6.0, max_files=60000):
    """Measure folders inside the home directory. Symlinks are skipped so
    shared storage is not counted twice. Stops early when a limit is hit."""
    base = os.path.realpath(path or os.path.expanduser("~"))
    try:
        children = list(os.scandir(base))
    except OSError:
        return None
    start = time.monotonic()
    files = 0
    partial = False
    sizes = []
    for entry in children:
        total = 0
        try:
            if entry.is_symlink():
                continue
            if entry.is_file(follow_symlinks=False):
                total = entry.stat(follow_symlinks=False).st_size
            elif entry.is_dir(follow_symlinks=False):
                for root, _dirs, names in os.walk(entry.path):
                    for name in names:
                        files += 1
                        try:
                            total += os.lstat(os.path.join(root, name)).st_size
                        except OSError:
                            pass
                        if files >= max_files or time.monotonic() - start > budget_seconds:
                            partial = True
                            break
                    if partial:
                        break
        except OSError:
            pass
        sizes.append((entry.name, total))
        if partial:
            break
    sizes.sort(key=lambda item: item[1], reverse=True)
    return {
        "path": base,
        "top": sizes[:top],
        "total_bytes": sum(size for _, size in sizes),
        "partial": partial,
        "files_scanned": files,
    }


# ---------- Network ----------

def parse_net_dev(text):
    """Parse /proc/net/dev into {iface: (rx_bytes, tx_bytes)}, skipping loopback."""
    stats = {}
    for line in (text or "").splitlines():
        if ":" not in line:
            continue
        name, _, rest = line.partition(":")
        name = name.strip()
        parts = rest.split()
        if name == "lo" or len(parts) < 9:
            continue
        try:
            stats[name] = (int(parts[0]), int(parts[8]))
        except ValueError:
            continue
    return stats


def get_network_info():
    stats = parse_net_dev(_read_file("/proc/net/dev"))
    if not stats:
        return None
    interfaces = []
    for name in sorted(stats):
        state = _read_file(f"/sys/class/net/{name}/operstate")
        interfaces.append({
            "name": name,
            "state": state.strip() if state else "unknown",
            "rx": stats[name][0],
            "tx": stats[name][1],
        })
    return {
        "interfaces": interfaces,
        "rx_total": sum(item["rx"] for item in interfaces),
        "tx_total": sum(item["tx"] for item in interfaces),
    }


# ---------- Software & processes ----------

def get_software_info():
    packages = _run(["dpkg-query", "-W", "-f=${Package}\n"], timeout=8)
    package_count = len(packages.splitlines()) if packages else None
    try:
        from importlib import metadata
        names = {dist.metadata["Name"] for dist in metadata.distributions()}
        python_count = len([name for name in names if name])
    except Exception:
        python_count = None
    processes = None
    try:
        processes = sum(1 for entry in os.listdir("/proc") if entry.isdigit())
    except OSError:
        pass
    return {
        "Termux packages": package_count,
        "Python packages": python_count,
        "Visible processes": processes,
    }


# ---------- Uptime ----------

def parse_uptime(text):
    try:
        return float(text.split()[0])
    except (AttributeError, IndexError, ValueError):
        return None


def get_uptime():
    return parse_uptime(_read_file("/proc/uptime"))


# ---------- Battery ----------

def parse_battery_json(text):
    """Parse output of `termux-battery-status` (needs Termux:API)."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict) or "percentage" not in data:
        return None
    return {
        "percentage": data.get("percentage"),
        "status": data.get("status"),
        "temperature": data.get("temperature"),
        "source": "Termux:API",
    }


def get_battery_info():
    info = parse_battery_json(_run(["termux-battery-status"], timeout=5))
    if info:
        return info
    capacity = _read_file("/sys/class/power_supply/battery/capacity")
    if capacity and capacity.strip().isdigit():
        status = _read_file("/sys/class/power_supply/battery/status")
        return {
            "percentage": int(capacity.strip()),
            "status": status.strip() if status else None,
            "temperature": None,
            "source": "sysfs",
        }
    return None


# ---------- All ----------

def collect_all(deep=False):
    data = {
        "device": get_device_info(),
        "cpu": get_cpu_info(),
        "cpu_freq": get_cpu_freq_info(),
        "thermal": get_thermal_info(),
        "memory": get_memory_info(),
        "storage": get_storage_info(),
        "network": get_network_info(),
        "software": get_software_info(),
        "uptime_seconds": get_uptime(),
        "battery": get_battery_info(),
        "collected_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    if deep:
        data["deep_scan"] = scan_home()
    return data
