"""Regenerate the Explorer ICO files from the vendored Fluent artwork."""

import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SIZES = (16, 20, 24, 32, 40, 48, 64)
BLUE = "#2385D0"
GREEN = "#17905D"
GOLD = "#B47D14"
ICONS = {
    "open": ("folder_open", GOLD),
    "open-new": ("window_new", BLUE),
    "update": ("arrow_download", BLUE),
    "commit": ("checkmark_circle", GREEN),
    "push": ("arrow_upload", BLUE),
    "add": ("add_circle", GREEN),
    "log": ("history", "#9967D4"),
    "clone-here": ("cloud_arrow_down", BLUE),
    "init-here": ("folder_add", GOLD),
}


def generate(action, glyph, colour):
    sources = {
        int(path.stem.split("_")[-2]): path
        for path in (ROOT / "svg").glob(f"ic_fluent_{glyph}_*_regular.svg")
    }
    directory = bytearray(struct.pack("<HHH", 0, 1, len(SIZES)))
    frames = bytearray()
    for size in SIZES:
        source = min(sources, key=lambda width: (abs(width - size), -width))
        svg = sources[source].read_text(encoding="utf-8").replace("#212121", colour)
        png = subprocess.check_output(
            ["rsvg-convert", "--width", str(size), "--height", str(size)],
            input=svg.encode(),
        )
        # ICO offsets count from the six-byte header past all 16-byte entries.
        offset = 6 + 16 * len(SIZES) + len(frames)
        directory.extend(struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(png), offset))
        frames.extend(png)
    (ROOT / f"{action}.ico").write_bytes(directory + frames)


if __name__ == "__main__":
    for action, (glyph, colour) in ICONS.items():
        generate(action, glyph, colour)
