#!/usr/bin/env python3
"""Generate the PWA icons from one authored SVG.

The artwork is ours (a dumbbell bar mark), so the icons carry no third-party
licence. Requires `rsvg-convert` (librsvg) on PATH.

    uv run python .ai/tools/make_icons.py
"""

import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ICON_DIR = os.path.join(ROOT, "app", "static", "icons")

SOURCE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" rx="96" fill="#0f0f0f"/>
  <g stroke="#ffd60a" stroke-width="26" stroke-linecap="round">
    <line x1="150" y1="256" x2="362" y2="256"/>
    <line x1="128" y1="196" x2="128" y2="316"/>
    <line x1="384" y1="196" x2="384" y2="316"/>
    <line x1="86" y1="222" x2="86" y2="290"/>
    <line x1="426" y1="222" x2="426" y2="290"/>
  </g>
</svg>
"""

# Maskable icons need the mark inside the safe zone (80% centre circle).
SOURCE_MASKABLE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" fill="#0f0f0f"/>
  <g transform="translate(256,256) scale(0.72) translate(-256,-256)"
     stroke="#ffd60a" stroke-width="30" stroke-linecap="round">
    <line x1="150" y1="256" x2="362" y2="256"/>
    <line x1="128" y1="196" x2="128" y2="316"/>
    <line x1="384" y1="196" x2="384" y2="316"/>
    <line x1="86" y1="222" x2="86" y2="290"/>
    <line x1="426" y1="222" x2="426" y2="290"/>
  </g>
</svg>
"""


def main(argv=None):
    converter = shutil.which("rsvg-convert")
    if not converter:
        print("rsvg-convert not found (brew install librsvg)")
        return 1

    os.makedirs(ICON_DIR, exist_ok=True)
    jobs = [
        (SOURCE, "icon.svg", "icon-192.png", 192),
        (SOURCE, "icon.svg", "icon-512.png", 512),
        (SOURCE_MASKABLE, "maskable.svg", "maskable-512.png", 512),
    ]
    for svg, svg_name, png_name, size in jobs:
        svg_path = os.path.join(ICON_DIR, svg_name)
        with open(svg_path, "w", encoding="utf-8") as fh:
            fh.write(svg)
        subprocess.run([converter, "-w", str(size), "-h", str(size),
                        svg_path, "-o", os.path.join(ICON_DIR, png_name)],
                       check=True)
        print("wrote", os.path.join("app/static/icons", png_name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
