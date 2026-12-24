#!/usr/bin/env bash
# CSP TERMUX TOOLKIT - one-command installer.
#
#   curl -fsSL https://raw.githubusercontent.com/cybershadowpk-sys/Termux-Toolkit/main/install.sh | bash
#
# Safe to run again: an existing install is updated, never duplicated.
set -Eeuo pipefail

REPO_URL="${CSP_TERMUX_REPO:-https://github.com/cybershadowpk-sys/Termux-Toolkit.git}"
INSTALL_DIR="${CSP_TERMUX_HOME:-$HOME/CSP-TERMUX-TOOLKIT}"
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"
BIN_DIR="$PREFIX_DIR/bin"
COMMAND="csp-termux"

if [ -t 1 ]; then
  GREEN=$'\033[38;5;46m'; CYAN=$'\033[38;5;51m'; YELLOW=$'\033[38;5;220m'; RED=$'\033[38;5;196m'; RESET=$'\033[0m'
else
  GREEN=""; CYAN=""; YELLOW=""; RED=""; RESET=""
fi

say()  { printf '%s[*]%s %s\n' "$CYAN" "$RESET" "$*"; }
ok()   { printf '%s[+]%s %s\n' "$GREEN" "$RESET" "$*"; }
warn() { printf '%s[!]%s %s\n' "$YELLOW" "$RESET" "$*" >&2; }
die()  { printf '%s[x]%s %s\n' "$RED" "$RESET" "$*" >&2; exit 1; }
on_error() { printf '%s[x]%s Stopped at line %s. Run the same command again to retry.\n' "$RED" "$RESET" "$1" >&2; }
trap 'on_error $LINENO' ERR

printf '\n%s  CSP TERMUX TOOLKIT%s\n  Installer  \xc2\xb7  Developer: ShahidHackerBoy\n\n' "$CYAN" "$RESET"

# 1. Must be Termux (tests can bypass with CSP_TERMUX_ALLOW_NON_TERMUX=1)
if [ -z "${CSP_TERMUX_ALLOW_NON_TERMUX:-}" ]; then
  if [ ! -d /data/data/com.termux ] && [[ "${PREFIX:-}" != *com.termux* ]]; then
    die "This installer is for Android Termux. Install Termux from F-Droid, then run it again."
  fi
fi

# 2. System update: pkg update, pkg upgrade (skip with CSP_TERMUX_SKIP_UPGRADE=1)
export DEBIAN_FRONTEND=noninteractive
APT_OPTS=(-y -o Dpkg::Options::=--force-confnew)
if command -v pkg >/dev/null 2>&1; then
  if [ -z "${CSP_TERMUX_SKIP_UPGRADE:-}" ]; then
    say "Updating package lists:  pkg update"
    pkg update "${APT_OPTS[@]}" || warn "pkg update reported problems. Continuing."
    say "Upgrading installed packages:  pkg upgrade"
    pkg upgrade "${APT_OPTS[@]}" || warn "pkg upgrade reported problems. Continuing."
  else
    warn "Skipping system upgrade (CSP_TERMUX_SKIP_UPGRADE is set)."
  fi
fi

# 3. Required packages: git and python (curl and unzip are used by some tools)
missing=()
command -v git >/dev/null 2>&1 || missing+=(git)
command -v python3 >/dev/null 2>&1 || missing+=(python)
command -v curl >/dev/null 2>&1 || missing+=(curl)
command -v unzip >/dev/null 2>&1 || missing+=(unzip)
if [ ${#missing[@]} -gt 0 ]; then
  command -v pkg >/dev/null 2>&1 || die "Missing: ${missing[*]}. Install them with: pkg install -y ${missing[*]}"
  say "Installing packages:  pkg install ${missing[*]}"
  pkg install "${APT_OPTS[@]}" "${missing[@]}" || die "Package install failed. Check your internet, then run: pkg update"
fi

# 4. Optional packages: battery data needs termux-api (never stops the install)
if command -v pkg >/dev/null 2>&1 && ! command -v termux-battery-status >/dev/null 2>&1; then
  say "Installing optional package:  pkg install termux-api"
  pkg install "${APT_OPTS[@]}" termux-api >/dev/null 2>&1 || warn "termux-api not installed. Battery info will show Not available."
fi

python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' \
  || die "Python 3.8 or newer is required."
ok "Dependencies ready: $(python3 --version 2>&1), git $(git --version | awk '{print $3}')"

# 5. Download, or update an existing install (never a second copy)
if [ -d "$INSTALL_DIR/.git" ]; then
  say "Existing install found. Updating to the latest version..."
  git -C "$INSTALL_DIR" pull --ff-only \
    || die "Update failed. If you edited files in $INSTALL_DIR, move them away and run again."
elif [ -e "$INSTALL_DIR" ]; then
  backup="$INSTALL_DIR.backup-$(date +%Y%m%d-%H%M%S)"
  warn "$INSTALL_DIR exists but is not a git install. Moving it to $backup"
  mv "$INSTALL_DIR" "$backup"
  say "Downloading toolkit..."
  git clone --depth 1 "$REPO_URL" "$INSTALL_DIR"
else
  say "Downloading toolkit from GitHub..."
  git clone --depth 1 "$REPO_URL" "$INSTALL_DIR"
fi
[ -f "$INSTALL_DIR/main.py" ] || die "Download is incomplete: main.py is missing in $INSTALL_DIR"

# 6. Python requirements (only if the file lists any)
if grep -qvE '^[[:space:]]*(#|$)' "$INSTALL_DIR/requirements.txt" 2>/dev/null; then
  say "Installing Python requirements..."
  python3 -m pip install --quiet -r "$INSTALL_DIR/requirements.txt" || die "pip install failed."
fi

# 7. Permissions, folders and the global command
chmod +x "$INSTALL_DIR/launcher.sh" "$INSTALL_DIR/main.py" "$INSTALL_DIR/install.sh" \
         "$INSTALL_DIR/uninstall.sh" "$INSTALL_DIR/update.sh"
mkdir -p "$INSTALL_DIR/logs"
[ -d "$BIN_DIR" ] || die "Termux bin folder not found: $BIN_DIR"
ln -sfn "$INSTALL_DIR/launcher.sh" "$BIN_DIR/$COMMAND"
ok "Global command ready: $COMMAND"
ln -sfn "$INSTALL_DIR/launcher.sh" "$BIN_DIR/cybershadowpk"  # alias for users of the old name
ln -sfn "$INSTALL_DIR/launcher.sh" "$BIN_DIR/CSP-TERMUX-TOOLKIT"  # uppercase name
ok "Commands ready: CSP-TERMUX-TOOLKIT, csp-termux, cybershadowpk"

# 8. Verify the installed command runs
if ! "$BIN_DIR/$COMMAND" --version >/dev/null 2>&1; then
  die "Installed, but the test run failed. Try: python3 $INSTALL_DIR/main.py --version"
fi
ok "$("$BIN_DIR/$COMMAND" --version)"

echo
ok "Installation complete. Start the toolkit with:  $COMMAND"
say "Telegram channel:  https://t.me/Cybershadowpk"
say "Contact:           https://t.me/ShahidHackerBoy"
say "Update later with:  $COMMAND --update"
say "Remove with:        bash $INSTALL_DIR/uninstall.sh"
