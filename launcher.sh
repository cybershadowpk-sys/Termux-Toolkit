#!/usr/bin/env bash
# CSP TERMUX TOOLKIT launcher. Resolves symlinks so the 'csp-termux' command works.
SRC="${BASH_SOURCE[0]}"
while [ -h "$SRC" ]; do
  DIR="$(cd -P "$(dirname "$SRC")" && pwd)"
  SRC="$(readlink "$SRC")"
  [[ $SRC != /* ]] && SRC="$DIR/$SRC"
done
ROOT="$(cd -P "$(dirname "$SRC")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 not found. Run: pkg install python"
  exit 1
fi
exec python3 "$ROOT/main.py" "$@"
