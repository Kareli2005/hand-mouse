#!/usr/bin/env python3
"""hand_mouse.py - control the mouse with one hand; the hand is drawn over your desktop.

GESTURES
  Move          Index finger only, or open hand. The index fingertip is the cursor.
  Left click    Pinch thumb + index and let go. Other fingers may be open or folded.
  Drag          Keep pinching and move your hand; let go to drop (windows, files, text).
  Double click  Two quick index pinches.
  Right click   Pinch thumb + middle.
  Scroll        Index + middle up, others folded. Move the hand up or down.
  Swipe         Same two fingers, quick sideways flick = browser back / forward.
  Zoom          Index + pinky up, middle + ring folded. Move the hand up = zoom in,
                down = zoom out (sends Ctrl + mouse wheel).
  Rest          Fist: nothing happens.

The letters I M R P at the top of the screen show which fingers are seen as open
(Index, Middle, Ring, Pinky). If a gesture does not react, look there first.

FIRST RUN:  python hand_mouse.py --calibrate
Show six hand poses for a few seconds each (about 35 seconds), following the text on
screen. It learns your hand, saves it to hand_profile.npz, and then starts normally.
Repeat it whenever you like; delete the file to go back to the built-in settings.

If it misbehaves:  python hand_mouse.py --record
saves the hand points (numbers only, no pictures) to hand_log.csv for troubleshooting.

EVERYDAY USE (after ./install.sh): start "Hand Mouse" from the app menu.
  Pause / resume   tray icon, or start "Hand Mouse" again, or push the real mouse into
                   the top-left corner (pause only). `run.sh --toggle` does the same,
                   so you can bind it to a keyboard shortcut.
  Quit             tray icon > Quit, or Ctrl+C in the terminal.
  Display          asked once and remembered; change it in the tray or with --choose.

Your own settings go in ~/.config/hand-mouse/settings.json, for example
  {"TOUCH_GAP": 0.34, "SCROLL_SENSITIVITY": 60}
so that updating the program never overwrites them.
Requires an X11 (Xorg) session.
"""

from handmouse.app import main

if __name__ == "__main__":
    main()
