"""QR code reader: watch the AiKit camera, decode QR codes, open links in the browser.

Works with Studio running (reads its camera stream) or on its own (opens the camera directly).

    py -3.13 examples/qr/qr_reader.py              # keep watching; opens each new link once, prints other text
    py -3.13 examples/qr/qr_reader.py --once       # stop after the first QR code
    py -3.13 examples/qr/qr_reader.py --no-open    # only print, never open a browser
"""
import argparse
import re
import sys
import time
import urllib.request
import webbrowser

import cv2
import numpy as np

STUDIO_STREAM = "http://127.0.0.1:8770/video"
LINK = re.compile(r"^(https?://|www\.)\S+$", re.IGNORECASE)


def studio_frames():
    """Yield frames from Studio's MJPEG stream, or None if Studio is not running."""
    try:
        resp = urllib.request.urlopen(STUDIO_STREAM, timeout=3)
    except Exception:
        return
    buf = b""
    while True:
        chunk = resp.read(8192)
        if not chunk:
            return
        buf += chunk
        while True:
            a, b = buf.find(b"\xff\xd8"), buf.find(b"\xff\xd9")
            if a == -1 or b == -1 or b < a:
                break
            jpg, buf = buf[a:b + 2], buf[b + 2:]
            img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                yield img


def camera_frames(index=0):
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY)
    if not cap.isOpened():
        sys.exit(f"camera {index} could not be opened (is Studio holding it?)")
    try:
        while True:
            ok, img = cap.read()
            if ok:
                yield img
    finally:
        cap.release()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--once", action="store_true", help="exit after the first code")
    ap.add_argument("--no-open", action="store_true", help="never open a browser, just print")
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--repeat-after", type=float, default=15.0, help="seconds before the same code counts again")
    args = ap.parse_args()

    frames = studio_frames()
    first = next(frames, None) if frames is not None else None
    if first is None:
        print("Studio stream not available, opening the camera directly")
        frames = camera_frames(args.camera)
    else:
        print("reading Studio's camera stream")
        frames = _chain(first, frames)

    reader = cv2.QRCodeDetector()
    seen = {}
    print("watching for QR codes... Ctrl-C to stop")
    for img in frames:
        try:
            ok, texts, _, _ = reader.detectAndDecodeMulti(img)
        except Exception:
            continue
        if not ok:
            continue
        for text in texts:
            text = (text or "").strip()
            if not text or time.time() - seen.get(text, 0) < args.repeat_after:
                continue
            seen[text] = time.time()
            if LINK.match(text):
                url = text if text.lower().startswith("http") else "https://" + text
                print(f"[{time.strftime('%H:%M:%S')}] link: {url}" + ("" if args.no_open else "  -> opening"))
                if not args.no_open:
                    webbrowser.open(url)
            else:
                print(f"[{time.strftime('%H:%M:%S')}] text: {text}")
            if args.once:
                return


def _chain(first, rest):
    yield first
    yield from rest


if __name__ == "__main__":
    main()
