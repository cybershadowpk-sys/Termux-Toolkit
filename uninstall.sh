#!/usr/bin/env bash
# Removes the csp-termux command and the toolkit files.
#   bash uninstall.sh          ask before each removal
#   bash uninstall.sh --yes    no questions
#   bash uninstall.sh --purge  also delete saved settings
set -Eeuo pipefail

INSTALL_DIR="${CSP_TERMUX_HOME:-$HOME/CSP-TERMUX-TOOLKIT}"
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"
LINK="$PREFIX_DIR/bin/csp-termux"
ALIAS="$PREFIX_DIR/bin/cybershadowpk"
UPPER="$PREFIX_DIR/bin/CSP-TERMUX-TOOLKIT"
CONFIG_DIR="${CSP_TERMUX_CONFIG_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/csp-termux}"
ASSUME_YES=0
PURGE=0

for arg in "$@"; do
  case "$arg" in
    --yes|-y) ASSUME_YES=1 ;;
    --purge) PURGE=1 ;;
    -h|--help) sed -n '2,5p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

confirm() {
  [ "$ASSUME_YES" = 1 ] && return 0
  if [ ! -r /dev/tty ]; then
    echo "[!] No terminal to ask on. Run again with --yes." >&2
    return 1
  fi
  local answer=""
  read -r -p "$1 [y/N] " answer </dev/tty || true
  [[ "$answer" =~ ^[Yy]$ ]]
}

is_toolkit_dir() {
  [ -f "$1/main.py" ] && [ -f "$1/core/version.py" ] && [ -f "$1/launcher.sh" ]
}

echo "CSP TERMUX TOOLKIT uninstaller"

if [ -L "$UPPER" ] && [ "$(readlink "$UPPER")" = "$(readlink "$LINK" 2>/dev/null)" ]; then rm -f "$UPPER"; fi
if [ -L "$ALIAS" ] && [ "$(readlink "$ALIAS")" = "$(readlink "$LINK" 2>/dev/null)" ]; then rm -f "$ALIAS"; fi
if [ -L "$LINK" ]; then
  if confirm "Remove the 'csp-termux' command?"; then
    rm -f "$LINK"
    echo "[+] Command removed."
  else
    echo "[*] Command kept."
  fi
fi

if [ -e "$INSTALL_DIR" ]; then
  if is_toolkit_dir "$INSTALL_DIR"; then
    if confirm "Delete the toolkit files in $INSTALL_DIR?"; then
      cd "$HOME"
      rm -rf -- "$INSTALL_DIR"
      echo "[+] Toolkit files removed."
    else
      echo "[*] Toolkit files kept."
    fi
  else
    echo "[!] $INSTALL_DIR does not look like a CSP TERMUX TOOLKIT install. Nothing deleted."
  fi
fi

if [ "$PURGE" = 1 ] && [ -d "$CONFIG_DIR" ]; then
  if confirm "Delete your saved settings in $CONFIG_DIR?"; then
    rm -rf -- "$CONFIG_DIR"
    echo "[+] Settings removed."
  fi
fi
echo "[+] Uninstall finished."
