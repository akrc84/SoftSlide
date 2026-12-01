"""Render the Picture-mode art from pictures.py into PNG files (standard library only).

    python tools/make_pictures.py            # all pictures
    python tools/make_pictures.py kitty moon # just these

Writes assets/pictures/<id>.png (pictures.SIZE square) and assets/pictures/thumbs/<id>.png
(pictures.THUMB square, box-filtered from the full image). Rendering is anti-aliased and runs one
picture per CPU core; a full run takes a few minutes. Re-run after changing a picture.
"""
import os
import struct
import sys
import time
import zlib
from multiprocessing import Pool

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import pictures  # noqa: E402

OUT = os.path.join(ROOT, "assets", "pictures")


def png(path, rgb, size):
    """Write an 8-bit RGB PNG, choosing the None/Sub/Up filter per row for smaller files."""
    stride = size * 3
    prev = bytes(stride)
    rows = []
    for y in range(size):
        row = rgb[y * stride:(y + 1) * stride]
        sub = bytes((row[i] - (row[i - 3] if i >= 3 else 0)) & 255 for i in range(stride))
        up = bytes((a - b) & 255 for a, b in zip(row, prev))
        best = min(((0, row), (1, sub), (2, up)), key=lambda c: sum(b if b < 128 else 256 - b for b in c[1]))
        rows.append(bytes([best[0]]) + best[1])
        prev = row

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(bytes([0x89]) + b"PNG" + bytes([13, 10, 26, 10])
                + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def build(name):
    t = time.perf_counter()
    full = pictures.render(name, pictures.SIZE)
    png(os.path.join(OUT, name + ".png"), full, pictures.SIZE)
    factor = pictures.SIZE // pictures.THUMB
    png(os.path.join(OUT, "thumbs", name + ".png"), pictures.downsample(full, pictures.SIZE, factor), pictures.THUMB)
    return name, time.perf_counter() - t


def main():
    names = sys.argv[1:] or list(pictures.PICTURES)
    unknown = [n for n in names if n not in pictures.PICTURES]
    if unknown:
        sys.exit(f"Unknown pictures: {', '.join(unknown)}")
    os.makedirs(os.path.join(OUT, "thumbs"), exist_ok=True)
    with Pool() as pool:
        for name, seconds in pool.imap_unordered(build, names):
            print(f"{name}: {seconds:.0f}s", flush=True)


if __name__ == "__main__":
    main()
