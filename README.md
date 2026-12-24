# CSP TERMUX TOOLKIT

Developer: **ShahidHackerBoy** · Brand: **CSP TERMUX TOOLKIT** · Version **1.2.0** · License **MIT**

A professional Android Termux toolkit with a hacker-style dashboard for system intelligence,
live monitoring and process inspection. It reads real device data only, needs **no root**,
and uses only the Python standard library.

## Features

| Menu | What it does |
|------|--------------|
| 01 System Intelligence | Health score (A to F) with fix advice, device, CPU clock and governor, thermal sensors, RAM, storage, network counters, Termux package and Python package counts, uptime, battery. Optional deep storage scan of your home folder. |
| 02 Live System Monitor | Real-time CPU load, RAM and network speed with sparkline graphs. |
| 03 Process Monitor | Top processes by memory, read from `/proc`. |
| 04 Configuration | Animations on/off, color animations on/off, colors on/off, themes (Neon Green, Cyber Blue, Amber, Mono), animation speed, live refresh interval. Saved permanently. |

Missing data is shown as "Not available" and never replaced with made-up numbers.

## Community

- Team: CyberShadowPakistan
- Telegram channel: https://t.me/Cybershadowpk
- Contact the developer: https://t.me/ShahidHackerBoy

## Install (one command)

Run this in Termux:

```bash
curl -fsSL https://raw.githubusercontent.com/cybershadowpk-sys/Termux-Toolkit/main/install.sh | bash
```

The installer runs these steps for you:

```bash
pkg update -y                 # refresh package lists
pkg upgrade -y                # upgrade installed packages
pkg install -y git python curl unzip   # only the ones missing
pkg install -y termux-api     # optional, for battery data
git clone https://github.com/cybershadowpk-sys/Termux-Toolkit.git ~/CSP-TERMUX-TOOLKIT
```

It then creates the global `csp-termux` command (and a `cybershadowpk` alias for older installs).
To skip the upgrade step, run: `CSP_TERMUX_SKIP_UPGRADE=1 bash install.sh`
Running it again updates the existing install instead of creating a second copy.

Then start the toolkit from any folder:

```bash
csp-termux
```

## Screens and keys

The toolkit opens full-screen (like a normal Linux full-screen app). When you exit, your Termux
screen comes back exactly as it was.

| Key | Action |
|-----|--------|
| 1 to 4 | Open System Intelligence, Live Monitor, Process Monitor, Configuration |
| Tap a menu row | Open it (touch buttons, on by default) |
| Tap a footer button | Same as its key |
| b | Back to the dashboard |
| r | Refresh the current screen |
| d | Deep storage scan (System Intelligence) |
| s | Save a report (System Intelligence) |
| Up / Down | Scroll long screens |
| q (twice) or 0 then Enter | Exit the toolkit |
| Ctrl+C | Exit the toolkit safely |

## Usage

```bash
csp-termux                      # main menu
csp-termux --sysinfo            # system report, no menu
csp-termux --sysinfo --json     # machine-readable JSON
csp-termux --live               # live monitor directly
csp-termux --no-anim            # turn off animations for this run
csp-termux --no-color           # plain text output
csp-termux --version            # installed version
csp-termux --check-update       # is a newer version available?
csp-termux --update             # update to the latest version
```

## Updating

```bash
csp-termux --update
```

- Git installs use `git pull --ff-only`.
- Other installs download the official GitHub source archive, verify it, back up the current
  files, and restore them automatically if the update fails.
- Your settings are stored outside the project folder (`~/.config/csp-termux/settings.json`),
  so updates never overwrite them.

## Uninstall

```bash
bash ~/CSP-TERMUX-TOOLKIT/uninstall.sh          # asks before each step
bash ~/CSP-TERMUX-TOOLKIT/uninstall.sh --yes    # no questions
bash ~/CSP-TERMUX-TOOLKIT/uninstall.sh --purge  # also delete saved settings
```

## Requirements

- Android with **Termux** (install from F-Droid; the Play Store build is outdated)
- Internet for the first install and for updates
- Optional: the **Termux:API** app plus `pkg install termux-api` for battery data

Supported: Android ARM64 (`aarch64`) and other Termux architectures. Python 3.8 or newer.

## Manual install (if you prefer step by step)

```bash
pkg update -y && pkg upgrade -y
pkg install -y git python curl unzip
git clone https://github.com/cybershadowpk-sys/Termux-Toolkit.git ~/CSP-TERMUX-TOOLKIT
bash ~/CSP-TERMUX-TOOLKIT/install.sh
csp-termux
```

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `csp-termux: command not found` | Run `bash ~/CSP-TERMUX-TOOLKIT/install.sh` again. |
| Installer says it is for Termux only | Run it inside the Termux app, not another terminal. |
| `git: command not found` | `pkg install -y git`, then run the install again. |
| Update says cannot reach GitHub | Check internet, then retry `csp-termux --update`. |
| Battery shows "Not available" | Install the Termux:API app, then `pkg install termux-api`. |
| Animations are slow | Set animation speed to fast in 04, or use `--no-anim`. |

## Privacy and security

- Everything runs on your device. The toolkit sends no data anywhere, except the update check
  and download from the official GitHub repository.
- No API keys, passwords or tokens are stored in this repository.
- Shell commands are run without a shell interpreter. Archive updates reject unsafe paths.
- Defensive, read-only system information only.

## Repository layout

```
main.py            entry point and main menu
launcher.sh        global command wrapper
install.sh         one-command installer
uninstall.sh       guarded uninstaller
update.sh          shortcut for --update
core/              UI, animations, collectors, health, settings, updater
modules/system/    system intelligence, live monitor, process monitor
tests/             unit and installer tests
```

## Development

```bash
python3 -m unittest discover -s tests -v
```

## Changelog

See [CHANGELOG.md](CHANGELOG.md).

## License

MIT License. Copyright (c) 2026 CSP TERMUX TOOLKIT / ShahidHackerBoy. See [LICENSE](LICENSE).
