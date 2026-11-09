"""Draw the myCobot Studio icon and write every format the packages need.

    python packaging/icons/make_icons.py

Writes:
    packaging/icons/mycobot_studio.png      512 px (Linux .desktop, macOS .app via PyInstaller + Pillow)
    packaging/icons/mycobot_studio.ico      16-256 px, PNG-compressed entries (Windows exe + installer)
    mycobot_studio/static/img/studio_icon.png   64 px favicon for the web page
Only numpy + OpenCV are needed (both are Studio dependencies).
"""
import struct
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "packaging" / "icons"
FAVICON = ROOT / "mycobot_studio" / "static" / "img" / "studio_icon.png"


def draw(size=1024):
    s = size
    img = np.zeros((s, s, 4), np.uint8)
    # rounded-square background
    r = int(s * 0.18)
    bg = (51, 41, 31, 255)               # BGRA of #1f2933 (the header colour)
    cv2.rectangle(img, (r, 0), (s - r, s), bg, -1)
    cv2.rectangle(img, (0, r), (s, s - r), bg, -1)
    for cx, cy in ((r, r), (s - r, r), (r, s - r), (s - r, s - r)):
        cv2.circle(img, (cx, cy), r, bg, -1, cv2.LINE_AA)
    white, accent, orange = (245, 245, 245, 255), (232, 115, 26, 255), (40, 160, 255, 255)
    w = int(s * 0.075)
    base = (int(s * 0.30), int(s * 0.78))
    j1 = (int(s * 0.30), int(s * 0.55))
    j2 = (int(s * 0.62), int(s * 0.36))
    tip = (int(s * 0.74), int(s * 0.58))
    cv2.rectangle(img, (int(s * 0.17), int(s * 0.78)), (int(s * 0.43), int(s * 0.85)), white, -1, cv2.LINE_AA)
    for a, b in ((base, j1), (j1, j2), (j2, tip)):
        cv2.line(img, a, b, white, w, cv2.LINE_AA)
    for p in (j1, j2):
        cv2.circle(img, p, int(w * 0.95), accent, -1, cv2.LINE_AA)
        cv2.circle(img, p, int(w * 0.4), white, -1, cv2.LINE_AA)
    # suction cup + a cube being picked
    cv2.rectangle(img, (tip[0] - int(w * 0.7), tip[1]), (tip[0] + int(w * 0.7), tip[1] + int(w * 0.6)), white, -1)
    c = int(s * 0.12)
    cv2.rectangle(img, (tip[0] - c // 2, tip[1] + int(w * 0.75)), (tip[0] + c // 2, tip[1] + int(w * 0.75) + c), orange, -1)
    return img


def png_bytes(img, size):
    small = cv2.resize(img, (size, size), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".png", small)
    assert ok
    return buf.tobytes()


def write_ico(path, img, sizes=(16, 24, 32, 48, 64, 128, 256)):
    blobs = [png_bytes(img, n) for n in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for n, blob in zip(sizes, blobs):
        entries += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    path.write_bytes(header + entries + b"".join(blobs))


def main():
    img = draw()
    OUT.mkdir(parents=True, exist_ok=True)
    FAVICON.parent.mkdir(parents=True, exist_ok=True)
    (OUT / "mycobot_studio.png").write_bytes(png_bytes(img, 512))
    write_ico(OUT / "mycobot_studio.ico", img)
    FAVICON.write_bytes(png_bytes(img, 64))
    icons_res = ROOT / "mycobot_studio" / "resources" / "icons"
    icons_res.mkdir(parents=True, exist_ok=True)
    (icons_res / "mycobot_studio.png").write_bytes(png_bytes(img, 256))
    print("icons written to", OUT, "and", FAVICON)


if __name__ == "__main__":
    main()
