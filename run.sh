#!/usr/bin/env bash
# Start Hand Mouse with its own Python environment. Options are passed through.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
[ -x venv/bin/python ] || { echo "Run ./install.sh first."; exit 1; }
exec venv/bin/python hand_mouse.py "$@"
