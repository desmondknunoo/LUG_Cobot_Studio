"""How picture-card recognition works in LUG Cobot Studio - a stand-alone, commented walk-through.

This is the same algorithm as Vision.image_detect() in vision.py, written out step by step so it can be
read, tested and changed on its own. It needs only OpenCV + numpy. Run it on a saved camera frame:

    py -3.13 examples/images/how_recognition_works.py frame.jpg

Pipeline (see recognition_pipeline.json for the same thing as data):

  1. FRAME        the camera frame is upscaled 1.5x (as the AiKit samples do) and cropped to the white
                  "Camera Zone" using the two ArUco markers on the board (Studio does this at calibration).
  2. SEGMENT      everything that differs from the zone's background is a candidate card. The background
                  level is the median grey of a strip just inside the zone's edges (no card lies there), so a
                  white card on a grey zone (light off) and a printed picture on a bright zone (light on)
                  both show up. Blobs touching the border (the dark board) and blobs on the ArUco markers are
                  dropped. Each remaining blob gives a bounding box; its centre is later the pick point.
  3. THUMBNAIL    each candidate crop and each reference image is reduced to a 96x96 grey "thumb",
                  blurred a little and normalised to zero mean / unit std. That removes brightness and
                  contrast differences between the camera and the stored reference.
  4. COMPARE      similarity = mean(thumb_live * thumb_ref), i.e. normalised cross-correlation, taken as the
                  best of the four 90-degree rotations (cards are placed in any orientation). SIFT keypoint
                  matches (Lowe ratio 0.75) add up to +0.30 when the camera resolves enough detail; they are
                  a bonus, not a requirement, because the 640x480 AiKit camera often yields too few.
  5. DECIDE       the reference with the highest score wins if score >= 0.45, else the blob is "unknown card".
                  The label is the reference file name (models/cards/<bin>/<name>.jpeg) and the bin is the
                  folder letter: A recyclable, B hazardous, C kitchen, D other.
  6. ACT (Studio) the name is spoken (Piper English or the offline Twi voice), the blob centre is mapped to
                  arm millimetres with the learned camera->arm calibration, the pump descends to the card
                  height (pick_z 79 vs 117 for cubes), lifts 8 cm straight up, checks with the camera that the
                  card is gone, and drops it in the bin.

Learning a new card ("Learn card" button / block / POST /api/cards): step 2 is run on the live frame, the
largest blob is cropped with a 15 % margin and saved as models/cards/<bin>/<name>.jpeg. Nothing is trained;
the next detection simply has one more reference to compare against.
"""
import os
import sys

import cv2
import numpy as np

THUMB = 96          # comparison size in pixels
MIN_SCORE = 0.45    # minimum normalised correlation to accept a match
CARDS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "models", "cards")
BINS = {"A": "recyclable", "B": "hazardous", "C": "kitchen", "D": "other"}


def thumb(img):
    """96x96 grey, slightly blurred, zero mean / unit std -> robust to brightness and contrast."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    g = cv2.resize(g, (THUMB, THUMB), interpolation=cv2.INTER_AREA)
    g = cv2.GaussianBlur(g, (3, 3), 0).astype(np.float32)
    return (g - g.mean()) / (g.std() + 1e-6)


def load_references():
    """Every models/cards/<bin>/<name>.jpeg becomes {name, bin, thumb, sift descriptors}."""
    sift = cv2.SIFT_create()
    refs = []
    for letter in "ABCD":
        folder = os.path.join(CARDS_DIR, letter)
        if not os.path.isdir(folder):
            continue
        for fn in sorted(os.listdir(folder)):
            if not fn.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            img = cv2.imread(os.path.join(folder, fn))
            if img is None:
                continue
            kp, des = sift.detectAndCompute(img, None)
            name = os.path.splitext(fn)[0]
            name = name.rsplit("_", 1)[0] if name.rsplit("_", 1)[-1].isdigit() else name   # cup_2 -> cup
            refs.append({"name": name.replace("_", " "), "bin": letter, "thumb": thumb(img), "des": des})
    return refs, sift


def segment_cards(frame):
    """Step 2: bounding boxes of things lying on the zone, largest first."""
    gray = cv2.medianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), 5)
    h, w = gray.shape
    m = max(6, int(0.1 * min(h, w)))
    # background = median of a strip just inside the edges (cards are never placed there)
    strip = np.concatenate([gray[m:2 * m, m:-m].ravel(), gray[-2 * m:-m, m:-m].ravel(),
                            gray[m:-m, m:2 * m].ravel(), gray[m:-m, -2 * m:-m].ravel()])
    background = float(np.median(strip))
    mask = (np.abs(gray.astype(np.int16) - background) > 35).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))   # join picture + card rim
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in contours:
        x, y, bw, bh = cv2.boundingRect(c)
        if x <= 1 or y <= 1 or x + bw >= w - 1 or y + bh >= h - 1:
            continue                                   # touches the border: the dark board, not a card
        if bw * bh < 0.005 * w * h:
            continue                                   # specks
        boxes.append((x, y, bw, bh))
    boxes.sort(key=lambda b: -(b[2] * b[3]))
    return boxes


def similarity(live_thumb, ref_thumb):
    """Step 4: normalised cross-correlation, best of the four rotations."""
    return max(float((live_thumb * np.rot90(ref_thumb, k)).mean()) for k in range(4))


def recognise(frame, refs, sift):
    """Steps 2-5 for one frame. Returns a list of (x, y, name, bin, score) - one per card found."""
    flann = cv2.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=50))
    results = []
    for (x, y, bw, bh) in segment_cards(frame)[:6]:
        pad = int(0.15 * max(bw, bh))
        crop = frame[max(0, y - pad):y + bh + pad, max(0, x - pad):x + bw + pad]
        t = thumb(crop)
        kp, des = sift.detectAndCompute(crop, None)
        best = None
        for ref in refs:
            score = similarity(t, ref["thumb"])
            if des is not None and ref["des"] is not None and len(kp) >= 8 and len(ref["des"]) >= 2:
                good = [m for m, n in (p for p in flann.knnMatch(ref["des"], des, k=2) if len(p) == 2)
                        if m.distance < 0.75 * n.distance]
                score += min(len(good), 30) / 100.0        # keypoint bonus, at most +0.30
            if best is None or score > best[0]:
                best = (score, ref)
        if best and best[0] >= MIN_SCORE:
            results.append((x + bw // 2, y + bh // 2, best[1]["name"], best[1]["bin"], round(best[0], 2)))
        else:
            results.append((x + bw // 2, y + bh // 2, "unknown card", None, round(best[0], 2) if best else 0.0))
    return results


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    frame = cv2.imread(sys.argv[1])
    refs, sift = load_references()
    print(f"{len(refs)} reference cards")
    for x, y, name, b, score in recognise(frame, refs, sift):
        where = f"bin {b} ({BINS[b]})" if b else "no bin"
        print(f"at pixel ({x},{y}): {name}  score {score}  -> {where}")
