# Hand Mouse

Control the mouse with one hand in front of the webcam. For Linux on **Xorg**, written for Zorin OS.

## Install

    git clone https://github.com/Kareli2005/hand-mouse.git
    cd hand-mouse
    ./install.sh

## Use

Open **Hand Mouse** from the app menu.

| To | Do this |
|---|---|
| Pause / resume | tray icon, or open Hand Mouse again, or `./run.sh --toggle` |
| Pause in a hurry | push the real mouse into the top-left corner |
| Quit | tray icon > Quit (or Ctrl+C in a terminal) |
| Change display | tray icon > Display, or `./run.sh --choose` |

For a keyboard shortcut: Settings > Keyboard > Custom Shortcuts, command
`/full/path/to/hand-mouse/run.sh --toggle`.

## Gestures

| Gesture | How |
|---|---|
| Move | index finger only, or open hand |
| Left click | pinch thumb + index and let go (other fingers open or folded) |
| Drag | keep pinching, move your hand, let go to drop |
| Double click | two quick pinches |
| Right click | pinch thumb + middle |
| Scroll | index + middle, move up or down (like a phone) |
| Back / forward | index + middle, quick sideways flick |
| Zoom | index + pinky (horns), move up = in, down = out |
| Rest | fist |

## Settings

Put your changes in `~/.config/hand-mouse/settings.json`, then quit and start again:

    {"TOUCH_GAP": 0.34, "SCROLL_SENSITIVITY": 60}

All names are listed at the top of `hand_mouse.py`. `TOUCH_GAP`: raise it if taps are
missed, lower it if it clicks too early.

## Update

    git pull && ./install.sh
