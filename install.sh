#!/usr/bin/env bash
# One-time setup (safe to run again): Python environment + "Hand Mouse" in the app menu.
set -euo pipefail
dir="$(dirname "$(readlink -f "$0")")"
cd "$dir"

if [ ! -x venv/bin/python ]; then
    # mediapipe 0.10.15 needs Python 3.9 - 3.12
    python=""
    # 3.11 first: the overlay crashed (segfault) on Zorin with the system's Python 3.10.
    for c in "${PYTHON:-}" python3.11 "$HOME"/.pyenv/versions/3.11*/bin/python \
             python3.12 python3.10 python3 /usr/bin/python3; do
        if [ -n "$c" ] && "$c" -c 'import sys, venv, ensurepip; sys.exit(not (3, 9) <= sys.version_info[:2] <= (3, 12))' >/dev/null 2>&1; then
            python="$c"
            break
        fi
    done
    [ -n "$python" ] || { echo "Need Python 3.9-3.12 with venv: sudo apt install python3-venv"; exit 1; }
    "$python" -m venv venv
fi
venv/bin/python -m pip install --upgrade pip
venv/bin/python -m pip install -r requirements.txt

# mediapipe also pulls in a desktop OpenCV that ships its own copy of Qt. Two copies of Qt
# in one program crash the overlay, so keep only the headless OpenCV.
venv/bin/python -m pip uninstall -y opencv-python opencv-contrib-python
venv/bin/python -m pip install --force-reinstall --no-deps "$(grep '^opencv-python-headless' requirements.txt)"

apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
cat > "$apps/hand-mouse.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Hand Mouse
Comment=Control the mouse with your hand (start again to pause or resume)
Exec="$dir/run.sh"
Icon=input-mouse
Terminal=false
Categories=Utility;Accessibility;
DESKTOP

echo
echo "Done. Open 'Hand Mouse' from the app menu, or run: $dir/run.sh"
