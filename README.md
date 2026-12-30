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

## Smoothness

- Cursor and drawn hand glide at 120 and 60 updates a second, whatever the camera does.
- Tracking runs at the camera's rate. The terminal prints what your webcam delivers.
- Still shaky: lower `STEADY_CUTOFF` (0.6). Feels delayed: raise `STEADY_BETA` (20) or
  lower `MOTION_SMOOTHING` (0.015).

## Code layout

| File | What is in it |
|---|---|
| `handmouse/config.py` | all settings |
| `handmouse/camera.py` | webcam capture |
| `handmouse/tracker.py` | the tracking thread that ties it together |
| `handmouse/filters.py` | jitter removal |
| `handmouse/landmarks.py` | hand points and geometry |
| `handmouse/recognizer.py`, `pinch.py`, `calibration.py` | pinch recognition |
| `handmouse/gestures.py` | gestures to mouse actions |
| `handmouse/mouse.py` | the smooth mouse |
| `handmouse/painter.py`, `overlay.py` | the drawn hand |
| `handmouse/app.py`, `tray.py`, `displays.py`, `instance.py` | startup, tray, displays |

## Update

    git pull && ./install.sh
