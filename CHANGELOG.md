# Changelog

## [1.2.0]
### Changed
- Navigation is only numbers + Enter. Exit with `00` + Enter. `0` + Enter goes back. Letter keys no longer exit.
- Hacker-style boot: the title decrypts from random glyphs. Dashboard divider has a moving scanner.

### Changed
- Command prompt now reads `╔══[ SHB@CYBERSHADOWPK ]══[ SYSTEM ACTIVE ]` and `╚══► EXECUTE_OPERATION :`.
  Type the number and press Enter.
- Footer shows keyboard hints only. Touch buttons have been removed (no tap handling, no mouse mode).

### Fixed
- The app no longer closes when one screen hits an error. The problem is shown on that screen.
- Closing the terminal or pressing `q` by accident no longer exits silently: exit needs `q` twice
  (or `0` then Enter). Any other key cancels the exit request.
- Errors and screen changes are logged to logs/toolkit.log to help find problems.

### Added
- Team name `CyberShadowPakistan` in the dashboard header. Links are full `https://t.me/...` links.
### Added
- Touch buttons: tap a menu row to open it, tap a footer button to act. Turn on/off in Configuration (item 7).
- Uppercase command `CSP-TERMUX-TOOLKIT` (also `csp-termux` and `cybershadowpk`).

### Fixed
- Right-hand borders were cut on some screens: text now stops one column before the edge.
- Footer status message was cut off on the configuration screen.
### Changed
- Full-screen application: runs in the terminal's alternate screen. The Termux welcome text and
  previous output are hidden while the toolkit is open and restored when it closes.
- Navigation between Dashboard, System Intelligence, Live Monitor, Process Monitor and Configuration
  screens with single key presses (no Enter). Back with `b`, refresh with `r`, exit with `q`.
- Handles terminal resize, Ctrl+C, SIGTERM/SIGHUP and unexpected errors, restoring the cursor and
  terminal settings in every case.
### Added
- One-command installer (`install.sh`) for Termux, with dependency checks and safe re-install.
- Guarded uninstaller (`uninstall.sh`) with `--yes` and `--purge`.
- Update system: `csp-termux --update` and `--check-update`, with rollback on failure.
- Redesigned dashboard: brand header, numbered operations, boot and scan animations, themes,
  exit sequence, configuration screen.
- Health score with fix advice, deep storage scan, thermal, network and software inventory.

### Changed
- Settings moved outside the project folder (`~/.config/csp-termux/`). Old settings are migrated once.

### Fixed
- Crash on Android Python where `os.getloadavg()` is missing.
- Uninstaller now refuses to delete a folder that does not look like the toolkit.
- Installer works when run as `curl ... | bash`.

## [1.1.0]
- Health score, deep storage scan, thermal and network info.

## [1.0.0]
- Initial release.
