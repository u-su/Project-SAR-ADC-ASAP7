#!/bin/bash
# Screenshot of the whole desktop into docs/img/<name>.png, without the desktop panel at the
# bottom of the screen (it shows the clock).
# usage: scripts/shot.sh <name> [seconds to wait first]
sleep ${2:-1}
cd "$(dirname "$0")/.."
python3 - "$1" <<'EOF'
import re, subprocess, sys
from PIL import ImageGrab
img = ImageGrab.grab()
w, h = img.size
cut = h
tree = subprocess.run(["xwininfo", "-root", "-tree"], capture_output=True, text=True).stdout
for m in re.finditer(r'"xfce4-panel".*?(\d+)x(\d+)\+(-?\d+)\+(-?\d+)\s+\+(-?\d+)\+(-?\d+)', tree):
    pw, ph, ay = int(m.group(1)), int(m.group(2)), int(m.group(6))
    if pw == w and ay + ph == h:                   # the panel along the bottom edge
        cut = min(cut, ay)
img.crop((0, 0, w, cut)).save(f"docs/img/{sys.argv[1]}.png")
EOF
