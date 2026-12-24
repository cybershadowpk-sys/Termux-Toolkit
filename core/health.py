"""Health analysis: turns raw readings into a score, grade and advice."""

GRADES = [(90, "A", "Excellent"), (75, "B", "Good"), (60, "C", "Fair"),
          (40, "D", "Poor"), (0, "F", "Critical")]


def _finding(level, title, advice=None, penalty=0):
    return {"level": level, "title": title, "advice": advice, "penalty": penalty}


def _load_per_core(cpu):
    try:
        cores = int(cpu.get("CPU cores"))
        load1 = float(str(cpu.get("Load average")).split()[0])
    except (TypeError, ValueError, IndexError, AttributeError):
        return None
    if cores <= 0:
        return None
    return load1 / cores


def analyze(data):
    findings = []

    storage = data.get("storage")
    if storage:
        free = 100 - storage["percent"]
        if free < 10:
            findings.append(_finding("critical", f"Storage almost full ({free:.0f}% free)",
                                     "Run: pkg clean. Move large files out of Termux home.", 25))
        elif free < 20:
            findings.append(_finding("warning", f"Storage getting low ({free:.0f}% free)",
                                     "Open Deep storage scan to find the biggest folders.", 10))
        else:
            findings.append(_finding("ok", f"Storage healthy ({free:.0f}% free)"))
    else:
        findings.append(_finding("info", "Storage could not be read"))

    memory = data.get("memory")
    if memory:
        available = 100 - memory["percent"]
        if available < 15:
            findings.append(_finding("critical", f"Memory pressure ({available:.0f}% available)",
                                     "Close background apps. Android may kill Termux sessions.", 20))
        elif available < 25:
            findings.append(_finding("warning", f"Memory running low ({available:.0f}% available)",
                                     "Close unused apps to keep long jobs stable.", 10))
        else:
            findings.append(_finding("ok", f"Memory comfortable ({available:.0f}% available)"))
    else:
        findings.append(_finding("info", "Memory could not be read"))

    ratio = _load_per_core(data.get("cpu") or {})
    if ratio is None:
        findings.append(_finding("info", "CPU load could not be read"))
    elif ratio > 1.0:
        findings.append(_finding("warning", f"CPU overloaded ({ratio:.1f} load per core)",
                                 "Check running processes with: top", 10))
    else:
        findings.append(_finding("ok", f"CPU load normal ({ratio:.2f} per core)"))

    thermal = data.get("thermal")
    if thermal:
        temp = thermal["max_c"]
        if temp >= 55:
            findings.append(_finding("critical", f"Device very hot ({temp} C)",
                                     "Stop heavy tasks and let the phone cool down.", 30))
        elif temp >= 45:
            findings.append(_finding("warning", f"Device warm ({temp} C)",
                                     "Heavy tasks will be throttled. Consider a short break.", 15))
        else:
            findings.append(_finding("ok", f"Temperature normal ({temp} C)"))
    else:
        findings.append(_finding("info", "Temperature sensors not readable on this device"))

    battery = data.get("battery")
    if battery is None:
        findings.append(_finding("info", "Battery data unavailable",
                                 "Install the Termux:API app, then run: pkg install termux-api"))
    else:
        level = battery.get("percentage")
        status = str(battery.get("status") or "").upper()
        if level is not None and level < 15 and status != "CHARGING":
            findings.append(_finding("warning", f"Low battery ({level}%)",
                                     "Plug in the charger before long jobs.", 10))
        else:
            findings.append(_finding("ok", "Battery level fine"))
        try:
            temp = float(battery.get("temperature"))
        except (TypeError, ValueError):
            temp = None
        if temp is not None and temp >= 42:
            findings.append(_finding("warning", f"Battery running hot ({temp} C)",
                                     "Remove the case and avoid charging while busy.", 10))

    network = data.get("network")
    if network is None:
        findings.append(_finding("info", "No network interfaces found"))
    elif any(item["state"] == "up" for item in network["interfaces"]):
        findings.append(_finding("ok", "Network interface is up"))
    else:
        findings.append(_finding("info", "No network interface reports as up",
                                 "Check Wi-Fi or mobile data."))

    score = max(0, 100 - sum(item["penalty"] for item in findings))
    grade, label = "F", "Critical"
    for threshold, letter, name in GRADES:
        if score >= threshold:
            grade, label = letter, name
            break
    return {"score": score, "grade": grade, "label": label, "findings": findings}
