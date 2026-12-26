# CSP TERMUX TOOLKIT

![Dashboard](assets/screenshot.jpg)

![System intelligence](assets/screenshot-2.jpg)

**Team:** CyberShadowPakistan · **Developer:** ShahidHackerBoy · **Version:** 1.0

A full-screen hacker-style toolkit for Android Termux. It shows real device information
(health score, CPU, thermal, RAM, storage, network, processes) with a live monitor.
No root needed.

- Channel: https://t.me/Cybershadowpk
- Contact: https://t.me/ShahidHackerBoy

## Install (step by step, from a new Termux)

Paste these one by one in Termux. Each line finishes before the next one starts.

```bash
# 1. Update Termux package lists
pkg update -y

# 2. Upgrade installed packages
pkg upgrade -y

# 3. Install the tools the toolkit needs
pkg install -y git python curl unzip

# 4. Download and install CSP TERMUX TOOLKIT
curl -fsSL https://raw.githubusercontent.com/cybershadowpk-sys/Termux-Toolkit/main/install.sh | bash
```

Or do all four in one go:

```bash
pkg update -y && pkg upgrade -y && pkg install -y git python curl unzip && curl -fsSL https://raw.githubusercontent.com/cybershadowpk-sys/Termux-Toolkit/main/install.sh | bash
```

The installer creates the commands `CSP-TERMUX-TOOLKIT` and `csp-termux`. Running it again only updates.

## Start the toolkit

```bash
CSP-TERMUX-TOOLKIT
```

(`csp-termux` works too.)

## How to use it

Everything is number + Enter. No touch needed.

| Type, then Enter | What it does |
|------------------|--------------|
| `1` | System Intelligence (health score, device, CPU, RAM, storage, network) |
| `2` | Live System Monitor |
| `3` | Process Monitor |
| `4` | Configuration (animations, colors, theme, speed, refresh rate) |
| `5` | Termux Cleaner (measure and clear the package cache, safe) |
| `6` | Termux Full Info: every installed package, tools present or missing, your Termux activity (shell history, recent files, git projects), environment. Inside: `2` installs missing common tools, `3` removes a tool you pick (core tools are protected). Both need `9` + Enter to confirm. |
| `0` | Back to the dashboard (single 0 + Enter). Leading zeros work: `01`, `02`... |
| `00` | **Exit the toolkit** |

Inside a screen, its own numbers are shown at the bottom. Up/Down scroll long screens.
When you exit, your Termux screen comes back exactly as it was.

## Update

```bash
CSP-TERMUX-TOOLKIT --update
```

Your settings are kept. To only check: `CSP-TERMUX-TOOLKIT --check-update`

## Uninstall

```bash
bash ~/CSP-TERMUX-TOOLKIT/uninstall.sh --yes
```

Add `--purge` to also delete your saved settings.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Could not resolve host: raw.githubusercontent.com` | Check internet. In Android Settings, Private DNS must be Off or Automatic. Then run again. |
| `CSP-TERMUX-TOOLKIT: command not found` | Run the install command again. |
| `Interactive terminal` message | Open the toolkit inside the Termux app, not from a script or another app. |
| Battery shows "Not available" | Install the Termux:API app, then run `pkg install termux-api`. |
| Animations are slow | Config (4), then 1 to turn animations off. |
| Something on a screen breaks | Logs are in `~/CSP-TERMUX-TOOLKIT/logs/toolkit.log`. |

## Requirements

- Android with Termux (install from F-Droid)
- Internet for install and update
- Python 3.8 or newer (installed automatically)

## Privacy

Everything runs on your device. The toolkit only contacts GitHub for install and update.
No passwords, API keys or tokens are stored in this repository.

## Development

```bash
python3 -m unittest discover -s tests -v
```

## Changelog

See [CHANGELOG.md](CHANGELOG.md).

## License

MIT License. Copyright (c) 2026 CSP TERMUX TOOLKIT / ShahidHackerBoy. See [LICENSE](LICENSE).
