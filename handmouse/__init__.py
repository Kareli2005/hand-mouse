"""Hand Mouse: control the desktop with one hand in front of the webcam."""

import os
import sys

# Both must happen before other modules import these libraries.
import cv2  # noqa: F401  (imported first on purpose)
# Some OpenCV builds point Qt at their own plugins, which crashes the overlay.
os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)
os.environ.pop("QT_QPA_FONTDIR", None)
# Unused helper of pyautogui that exits the whole program if tkinter is missing.
sys.modules.setdefault("mouseinfo", None)
