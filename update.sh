#!/usr/bin/env bash
# Shortcut for: csp-termux --update
ROOT="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$ROOT/main.py" --update "$@"
