"""Camera + AiKit vision pipelines (colour / shape / YOLOv5), merged from AiKit_280M5_SAMPLES.

Flow for every mode, exactly as the sample scripts do it:
  1. skip 20 warm-up frames
  2. 20 frames: average the two ArUco marker centres -> crop window
  3. 10 frames: average again -> pixel-to-mm scale and image centre
  4. detect; after 20 stable detections pick the cube with the pump and drop it in its sorting zone
"""
import json
import math
import os
import re
import threading
import time
import traceback

import cv2
import numpy as np

from mycobot_studio.research_log import csv_path_for, research_settings, timestamp, write_attempt

HOME_POSE = [0.61, 45.87, -92.37, -41.3, 2.02, 9.58]       # arm out of the camera's view
GRAB_POSE = [18.8, -7.91, -54.49, -23.02, -0.79, -14.76]   # above the work area
TOOL_RPY = [179.87, -3.78, -62.75]                          # pump pointing straight down
DROP_COORDS = [                                             # sorting zones, indexed like the samples
    [132.2, -136.9, 200.8, -178.24, -3.72, -107.17],       # 0 = D
    [238.8, -124.1, 204.3, -169.69, -5.52, -96.52],        # 1 = C
    [115.8, 177.3, 210.6, 178.06, -0.92, -6.11],           # 2 = A
    [-6.9, 173.2, 201.5, 179.93, 0.63, 33.83],             # 3 = B
]
ZONE_NAMES = ["D", "C", "A", "B"]

HSV = {
    # Yellow must stop below green's first hue: yellow is checked first, so any overlap turns green
    # cubes yellow and drops them in yellow's bin. OpenCV hue runs 0..179; yellow ~20-32, green 40+.
    "yellow": (np.array([11, 85, 70]), np.array([33, 255, 245])),
    "red": (np.array([0, 43, 46]), np.array([8, 255, 255])),
    "green": (np.array([36, 43, 35]), np.array([90, 255, 255])),
    "blue": (np.array([100, 43, 46]), np.array([124, 255, 255])),
    "cyan": (np.array([78, 43, 46]), np.array([99, 255, 255])),
}
COLOR_ZONE = {"yellow": 3, "red": 0, "cyan": 2, "blue": 2, "green": 1}


def colour_ranges(custom=None):
    """Colour name -> list of (lo, hi) HSV ranges. `custom` (the vision config's "hsv") replaces the
    defaults for a camera whose colours differ: {"red": [[[0, 40, 80], [10, 255, 255]], [[150, 40, 80],
    [179, 255, 255]]], ...}, or one [lo, hi] pair per colour. Its order is the detection order."""
    out = {}
    for name, rng in (custom or HSV).items():
        if name not in COLOR_ZONE:
            raise ValueError(f"unknown colour {name!r}; known: {', '.join(COLOR_ZONE)}")
        pairs = [rng] if len(rng) == 2 and len(rng[0]) == 3 and not hasattr(rng[0][0], "__len__") else rng
        ranges = []
        for lo, hi in pairs:
            lo, hi = np.array(lo, dtype=np.uint8), np.array(hi, dtype=np.uint8)
            if lo.shape != (3,) or hi.shape != (3,) or (lo > hi).any():
                raise ValueError(f"bad HSV range for {name}: {lo.tolist()}..{hi.tolist()}")
            ranges.append((lo, hi))
        out[name] = ranges
    return out
SHAPE_ZONE = {"circle": 0, "square": 1, "rectangle": 2, "triangle": 3}

MODES = ("color", "shape", "yolov5", "qr", "image")

# "image" mode = the kit's picture cards, recognised by SIFT keypoints against models/cards/<zone>/<name>.jpeg
CARDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "cards")

# "QR" mode = the kit's small ArUco markers (ids 1-4) stuck on cubes, binned by id like the encode sample.
QR_ZONE = {1: 2, 2: 3, 3: 1, 4: 0}   # id 1 -> A, 2 -> B, 3 -> C, 4 -> D (ZONE_NAMES indices)

DEFAULT_CONFIG = {
    "camera_index": 0,
    "modes": {
        # camera_x/y: pump centre relative to the arm when over the image centre (mm)
        # crop: fractions of the ArUco centres used to cut the frame (y2*, y1*, x1*, x2*)
        # Values from this kit's AI_KIT_UI offset files (libraries/offset/myCobot 280 for M5_*.txt),
        # which were tuned by hand there; the stock samples use 160/0/100, 162/15/65.5 and 150/10/65.
        "color":  {"camera_x": 135, "camera_y": 20, "crop": [0.78, 1.1, 0.86, 1.08], "pick_z": 100, "check_z": 100},
        "shape":  {"camera_x": 200, "camera_y": 50, "crop": [0.78, 1.1, 0.88, 1.06], "pick_z": 88,  "check_z": 88},   # flat cards: ~30 mm lower than cubes
        "yolov5": {"camera_x": 165, "camera_y": 10, "crop": [0.78, 1.1, 0.88, 1.06], "pick_z": 70,  "check_z": 70},
        "qr":     {"camera_x": 135, "camera_y": 20, "crop": [0.78, 1.1, 0.86, 1.08], "pick_z": 117, "check_z": 117,
                   "exposure": -7},   # marker cubes; darker exposure so the glossy stickers don't blow out
        "image":  {"camera_x": 200, "camera_y": 50, "crop": [0.78, 1.1, 0.88, 1.06], "pick_z": 79,  "check_z": 79},   # picture cards
    },
}


def find_asset(name):
    """yolov5s.onnx / coco.names: look in ./models, then the Elephant sample folders on the Desktop."""
    here = os.path.dirname(os.path.abspath(__file__))
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    for d in (os.path.join(here, "models"),
              os.path.join(desktop, "AiKit_280M5_SAMPLES", "scripts"),
              os.path.join(desktop, "AI_KIT_UI", "libraries", "yolov5File")):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


class Vision:
    def __init__(self, robot, log, config_path):
        self.robot = robot
        self.log = log
        self.config_path = config_path
        self.cfg = self._load_config()

        self.cap = None
        self.cam_lock = threading.RLock()      # open / close / switch / scan never overlap
        self.thread = None
        self.stop_event = threading.Event()
        self.jpeg = None
        self.jpeg_lock = threading.Lock()

        self.drop_lower_mm = None
        self.mode = None
        self.auto = False
        self.state = "idle"        # idle | calibrating | detecting | picking | error
        self.detail = ""
        self.last_detect = None
        self.picks = 0
        self.pick_done = threading.Event()
        self.pick_stop = threading.Event()
        self.pick_thread = None

        self.aruco_dict = cv2.aruco.Dictionary_get(cv2.aruco.DICT_6X6_250)
        self.aruco_params = cv2.aruco.DetectorParameters_create()
        self._qr_reader = cv2.QRCodeDetector()
        self.net = None
        self.classes = []
        self._reset_calibration()

    # ---------------------------------------------------------------- robot geometry
    @property
    def aikit(self):
        """Pick geometry of the selected robot model (profile 'aikit'), or None when not calibrated for it.
        A plain Robot without a profile (Studio 1.x scripts) gets the 280 M5 values."""
        profile = getattr(self.robot, "profile", None)
        if profile is None:
            return {"observe_pose": HOME_POSE, "grab_pose": GRAB_POSE, "tool_rpy": TOOL_RPY, "approach_z": 170.6,
                    "carry_pose": [None, -0.71, -54.49, -23.02, -0.79, None], "carry_side": 50.0, "drop_coords": DROP_COORDS}
        return getattr(profile, "aikit", None)

    def _geometry(self):
        g = self.aikit
        if g is None:
            raise RuntimeError(f"AiKit pick poses are not set up for the {self.robot.profile.name}")
        return g

    def use_config(self, config_path):
        """Switch to another settings file (a different robot model was selected)."""
        self.stop()
        self.config_path = config_path
        self.cfg = self._load_config()
        self._fit = None

    # ---------------------------------------------------------------- config
    def _load_config(self):
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        cfg["research"] = research_settings({})
        try:
            with open(self.config_path, encoding="utf-8") as f:
                saved = json.load(f)
            cfg["camera_index"] = saved.get("camera_index", cfg["camera_index"])
            cfg["release_z"] = saved.get("release_z")   # taught soft-drop height in the bins (tool Z, mm); None = not taught
            cfg["calib"] = [p for p in saved.get("calib", []) if all(k in p for k in ("u", "v", "X", "Y"))]
            if saved.get("hsv"):
                colour_ranges(saved["hsv"])            # a broken table falls back to the defaults
                cfg["hsv"] = saved["hsv"]
            cfg["research"] = research_settings(saved)
            for m in MODES:
                cfg["modes"][m].update(saved.get("modes", {}).get(m, {}))
            if "qr" not in saved.get("modes", {}) and "color" in saved.get("modes", {}):
                cfg["modes"]["qr"] = dict(cfg["modes"]["color"])   # marker cubes are cubes: same geometry
            if "image" not in saved.get("modes", {}) and "shape" in saved.get("modes", {}):
                cfg["modes"]["image"] = dict(cfg["modes"]["shape"])  # picture cards are flat cards too
        except (OSError, ValueError):
            pass
        return cfg

    def save_config(self, new_cfg):
        if "camera_index" in new_cfg:
            self.cfg["camera_index"] = int(new_cfg["camera_index"])
        if "release_z" in new_cfg:   # None / "" clears it: drops fall back to lowering drop_lower_mm
            z = new_cfg["release_z"]
            self.cfg["release_z"] = None if z in (None, "") else self._check_release_z(float(z))
        if "hsv" in new_cfg:     # per-camera colour ranges; None / {} goes back to the defaults
            if new_cfg["hsv"]:
                colour_ranges(new_cfg["hsv"])
            self.cfg["hsv"] = new_cfg["hsv"] or None
        if "calib" in new_cfg:   # replace the learned camera->arm points (empty list clears them)
            self.cfg["calib"] = [p for p in new_cfg["calib"] if all(k in p for k in ("u", "v", "X", "Y"))][-40:]
            self._fit = None
        if "research" in new_cfg:   # research-mode switches and labels (see research_log.py)
            merged = dict(self.cfg.get("research") or {})
            merged.update(new_cfg["research"] or {})
            self.cfg["research"] = research_settings({"research": merged})
            self._fit = None
        for m, vals in new_cfg.get("modes", {}).items():
            if m in MODES:
                self.cfg["modes"][m].update({k: vals[k] for k in ("camera_x", "camera_y", "pick_z", "check_z", "crop", "scale_x", "scale_y", "exposure") if k in vals})
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, indent=2)
        return self.cfg

    def teach_offset(self, mode):
        """Correct camera_x/camera_y so the last detection would have landed where the pump is now.

        Workflow after a missed pick: jog the pump tip onto the cube, then call this.
        """
        if mode not in MODES:
            raise ValueError(f"unknown mode {mode!r}")
        last = self.last_detect
        if not last:
            raise RuntimeError("Nothing detected yet: run a pick first, then jog the pump onto the cube")
        coords = self.robot.read("get_coords", 5)
        if not coords:
            raise RuntimeError("Could not read the arm's coordinates")
        dx, dy = coords[0] - last["x"], coords[1] - last["y"]
        m = self.cfg["modes"][mode]
        m["camera_x"] = round(m["camera_x"] + dx, 1)
        m["camera_y"] = round(m["camera_y"] + dy, 1)
        dz = coords[2] - m["pick_z"]
        m["pick_z"] = m["check_z"] = round(coords[2], 1)   # the pump tip is on the cube: that is the pick height
        self.save_config({})
        self.log(f"Taught {mode} offset: x {dx:+.1f} y {dy:+.1f} z {dz:+.1f} mm -> "
                 f"camera_x={m['camera_x']} camera_y={m['camera_y']} pick_z={m['pick_z']}")
        return {"dx": round(dx, 1), "dy": round(dy, 1), "dz": round(dz, 1), "mode": m}

    # ---------------------------------------------------------------- soft drop into the bins
    def _check_release_z(self, z):
        """A release height must be below every bin's approach point (it is where the arm lowers TO)."""
        top = min(c[2] for c in self._geometry()["drop_coords"])
        if not 0 < z < top:
            raise ValueError(f"Release height {z:.1f} mm is outside 0..{top:.1f} mm (it must be below the bin approach height)")
        return round(z, 1)

    def teach_release(self):
        """Use the pump's current height as the soft-drop height for every bin.

        Workflow: with a cube on the pump, jog it down into a bin until the cube is just above the
        floor (a few mm), then call this. Every pick then lowers to this height before releasing."""
        coords = self.robot.read("get_coords", 5)
        if not coords:
            raise RuntimeError("Could not read the arm's coordinates")
        self.cfg["release_z"] = self._check_release_z(float(coords[2]))
        self.save_config({})
        self.log(f"Taught release height: z={self.cfg['release_z']} mm (all bins)")
        return {"release_z": self.cfg["release_z"]}

    def _release_z(self, above_z):
        """Where to let go: the taught height, else `drop_lower_mm` (block / script / profile) below the approach."""
        taught = self.cfg.get("release_z")
        if taught is not None:
            return min(float(taught), above_z)
        descent = self.drop_lower_mm if self.drop_lower_mm is not None else self._geometry().get("drop_lower_mm", 55)
        return above_z - float(descent)

    # ---------------------------------------------------------------- camera
    @property
    def camera_supported(self):
        """False when the selected robot model has no camera fitted (profile `has_camera` = False)."""
        profile = getattr(getattr(self, "robot", None), "profile", None)
        return bool(getattr(profile, "has_camera", True))

    def _require_camera(self):
        if not self.camera_supported:
            name = getattr(getattr(getattr(self, "robot", None), "profile", None), "name", "robot")
            raise RuntimeError(f"The {name} has no camera: AiKit vision is not available for this model")

    def open_camera(self):
        self._require_camera()
        with self.cam_lock:
            self._open_camera()

    def _open_camera(self):
        if self.cap is not None and self.cap.isOpened():
            return
        idx = int(self.cfg["camera_index"])
        cap = None
        for _ in range(4):                      # DirectShow may refuse to reopen for a moment after release
            cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
            if cap.isOpened():
                break
            cap.release()
            cap = None
            time.sleep(0.5)
        if cap is None:
            raise RuntimeError(f"Camera {idx} could not be opened (unplugged, or in use by another program?)")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap = cap
        self.log(f"Camera {idx} opened")
        if self.thread is None or not self.thread.is_alive():
            self.stop_event.clear()
            self.thread = threading.Thread(target=self._worker, daemon=True)
            self.thread.start()

    def set_exposure(self, value=None):
        """Manual camera exposure (DirectShow scale, e.g. -7 .. -4); None restores auto exposure.

        qr mode uses a darker setting: the glossy marker stickers blow out under the zone's light."""
        cap = self.cap
        if cap is None:
            return
        try:
            if value is None:
                cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
            else:
                cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
                cap.set(cv2.CAP_PROP_EXPOSURE, float(value))
            self.log(f"Camera exposure {'auto' if value is None else value}")
        except Exception as e:
            self.log(f"Camera exposure not adjustable: {e}")

    def close_camera(self):
        with self.cam_lock:
            self._close_camera()

    def _close_camera(self):
        self.stop()
        # Stop the frame-grabbing thread before releasing, or the device stays busy.
        self.stop_event.set()
        t = self.thread
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=2)
        cap, self.cap = self.cap, None
        if cap is not None:
            cap.release()
            with self.jpeg_lock:
                self.jpeg = None
            self.log("Camera closed")

    def switch_camera(self, index):
        """Close the current camera, remember `index` in the config and open that one."""
        self._require_camera()
        index = int(index)
        with self.cam_lock:
            self._close_camera()
            self.cfg["camera_index"] = index
            self.save_config({})
            time.sleep(0.5)
            self._open_camera()
        return index

    def list_cameras(self, max_index=6):
        """Probe USB camera indices 0..max_index-1 and return the ones that open.

        The camera currently in use is reported without probing (opening it twice fails on DirectShow)."""
        with self.cam_lock:
            return self._list_cameras(max_index)

    def _list_cameras(self, max_index):
        found = []
        current = int(self.cfg["camera_index"]) if self.camera_open else None
        for idx in range(max_index):
            if idx == current:
                found.append({"index": idx, "name": f"USB camera {idx} (in use)"})
                continue
            cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
            ok = cap.isOpened()
            if ok:
                w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                found.append({"index": idx, "name": f"USB camera {idx} ({w}x{h})"})
            cap.release()
            time.sleep(0.3)                     # let DirectShow release the device before the next probe / reopen
        return found

    @property
    def camera_open(self):
        return self.cap is not None and self.cap.isOpened()

    def frames(self):
        """MJPEG generator for the browser."""
        blank = np.zeros((480, 640, 3), np.uint8)
        cv2.putText(blank, "camera off", (220, 250), cv2.FONT_HERSHEY_SIMPLEX, 1, (120, 120, 120), 2)
        _, blank_jpeg = cv2.imencode(".jpg", blank)
        blank_jpeg = blank_jpeg.tobytes()
        while True:
            with self.jpeg_lock:
                data = self.jpeg
            if data is None or not self.camera_open:
                data = blank_jpeg
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + data + b"\r\n"
            time.sleep(0.05)

    # ---------------------------------------------------------------- control
    def start(self, mode, auto=True, dry_run=False, target=None, bin=None, detect_only=False, drop_lower_mm=None):
        if drop_lower_mm is not None and not 0 <= drop_lower_mm <= 55:
            raise ValueError("Bin descent must be between 0 and 55 mm")
        self._require_camera()
        self.drop_lower_mm = drop_lower_mm
        self.dry_run = dry_run      # dry run: detect and park the pump above the object, never pick
        self.detect_only = detect_only   # camera only: report detections, never move the arm
        self.target = target or None   # colour mode: only this colour (red/green/blue/yellow/cyan); None = first found
        # bin: "A".."D" drops every object in that bin instead of the zone the detector assigns
        self.bin_override = ZONE_NAMES.index(bin.upper()) if isinstance(bin, str) and bin.upper() in ZONE_NAMES else None
        self.last_seen = time.time()
        self.skip_spots = []        # (x, y, label) of objects that beat every retry this run; ignored from then on
        if mode not in MODES:
            raise ValueError(f"unknown mode {mode!r}; use one of {MODES}")
        if mode == "yolov5":
            self._load_yolo()
        self.open_camera()
        self.pick_stop.clear()
        self.pick_done.clear()
        self._reset_calibration()
        self.last_detect = None
        self.mode, self.auto = mode, auto
        exposure = self.cfg["modes"][mode].get("exposure")
        self.set_exposure(exposure)          # None = auto; qr mode defaults to a darker manual setting
        self.state, self.detail = "calibrating", "Looking for the two ArUco markers"
        self.log(f"Vision {mode} started ({'auto loop' if auto else 'single pick'})")
        if self.robot.connected:
            threading.Thread(target=self._go_observe, daemon=True).start()
        else:
            self.log("Robot not connected: detection only, no picking")

    def stop(self):
        was = self.mode
        self.mode, self.auto = None, False
        self.state, self.detail = "idle", ""
        if was and self.cfg["modes"].get(was, {}).get("exposure") is not None:
            self.set_exposure(None)
        self.pick_stop.set()
        self.pick_done.set()
        if was:
            self.log(f"Vision {was} stopped")

    def pick_all(self, mode, target=None, bin=None, idle=6.0, max_picks=50, timeout=900.0, stop_event=None, *, drop_lower_mm=None):
        """Keep picking until nothing matching is seen for `idle` seconds. Returns how many were picked."""
        self.start(mode, auto=True, target=target, bin=bin, drop_lower_mm=drop_lower_mm)
        first = self.picks
        t0 = time.time()
        while time.time() - t0 < timeout:
            if stop_event is not None and stop_event.is_set():
                break
            if self.state == "error":
                self.stop()
                raise RuntimeError(self.detail or "vision error")
            if self.state != "detecting":
                self.last_seen = time.time()          # calibrating or picking: not idle
            elif time.time() - self.last_seen > idle:
                break
            if self.picks - first >= max_picks:
                break
            time.sleep(0.2)
        self.stop()
        n = self.picks - first
        self.log(f"Picked {n} object(s); nothing left to pick")
        return n

    def recognise(self, mode="image", timeout=15.0, stop_event=None, target=None):
        """Camera only: run the detector until something is seen and return its label ("" on timeout)."""
        self.start(mode, auto=True, target=target, detect_only=True)
        end = time.time() + timeout
        try:
            while time.time() < end:
                if stop_event is not None and stop_event.is_set():
                    return ""
                if self.state == "error":
                    raise RuntimeError(self.detail or "vision error")
                if self.pick_done.wait(0.1) and self.last_detect:
                    return self.last_detect["label"]
            return ""
        finally:
            self.stop()

    def _announce(self, label, mode):
        """Say what is about to be picked, if a speaker is attached and announcing is on."""
        spk = getattr(self, "speaker", None)
        if spk is None or not spk.cfg.get("announce_picks", True):
            return
        try:
            from speech import pick_phrase
            spk.say(pick_phrase(label, mode))
        except Exception as e:
            self.log(f"Announce failed: {e}")

    def read_qr(self, timeout=10.0, stop_event=None):
        """Decode the first QR code the camera sees (no arm motion). Returns its text, or "" on timeout."""
        self.open_camera()
        end = time.time() + timeout
        while time.time() < end:
            if stop_event is not None and stop_event.is_set():
                return ""
            raw = getattr(self, "last_raw", None)
            if raw is not None:
                try:
                    ok, texts, pts, _ = self._qr_reader.detectAndDecodeMulti(raw)
                except Exception:
                    ok, texts = False, []
                if ok:
                    for text in texts:
                        if text and text.strip():
                            self.log(f"QR code: {text.strip()}")
                            return text.strip()
            time.sleep(0.15)
        return ""

    def pick_once(self, mode, timeout=180.0, stop_event=None, target=None, bin=None):
        """Run one calibrate-detect-pick cycle and return what was picked. Used by the blocks."""
        self.start(mode, auto=False, target=target, bin=bin)
        end = time.time() + timeout
        while time.time() < end:
            if self.pick_done.wait(0.1):
                if self.state == "error":
                    raise RuntimeError(self.detail or "vision error")
                return self.last_detect
            if stop_event is not None and stop_event.is_set():
                self.stop()
                return None
        self.stop()
        raise TimeoutError(f"No {mode} object was picked within {timeout:.0f}s")

    def status(self):
        return {"camera": self.camera_open, "camera_index": int(self.cfg["camera_index"]), "mode": self.mode, "auto": self.auto, "state": self.state,
                "detail": self.detail, "last": self.last_detect, "picks": self.picks,
                "supported": self.camera_supported,
                "yolo": self.net is not None}

    # ---------------------------------------------------------------- pipeline
    def _reset_calibration(self):
        self.warm = 20
        self.init_num = 0
        self.nparams = 0
        self.sum_x1 = self.sum_x2 = self.sum_y1 = self.sum_y2 = 0
        self.x1 = self.x2 = self.y1 = self.y2 = 0
        self.c_x = self.c_y = 0
        self.ratio = 0
        self.num = 0
        self.real_sx = self.real_sy = 0
        self.cache_x = self.cache_y = 0
        self.sum_u = self.sum_v = 0.0
        self._last_uv = (0.0, 0.0)
        self.crop_x0 = self.crop_y0 = 0

    def _load_yolo(self):
        if self.net is not None:
            return
        weights, names = find_asset("yolov5s.onnx"), find_asset("coco.names")
        if not weights or not names:
            raise RuntimeError("yolov5s.onnx / coco.names not found (put them in mycobot_studio/models)")
        self.net = cv2.dnn.readNet(weights)
        with open(names, encoding="utf-8") as f:
            self.classes = f.read().strip().split("\n")
        self.log(f"YOLOv5 model loaded from {weights}")

    def _go_observe(self):
        try:
            home = self._geometry()["observe_pose"]
            self.robot.call("send_angles", home, 20)
            self.robot.wait_in_position(home, 0, stop_event=self.pick_stop)
        except Exception as e:
            self.log(f"Could not move to the observe pose: {e}")

    def _worker(self):
        while not self.stop_event.is_set():
            cap = self.cap
            if cap is None:
                time.sleep(0.1)
                continue
            ok, raw = cap.read()
            if not ok:
                time.sleep(0.05)
                continue
            self.last_raw = raw
            frame = raw
            mode = self.mode
            if mode:
                try:
                    frame = self.transform_frame(raw, mode)
                    self._process(frame, mode)
                except Exception as e:
                    tb = traceback.format_exc().splitlines()
                    err = f"{type(e).__name__}: {e}  ({' | '.join(l.strip() for l in tb[-3:-1])})"
                    self.log("Vision error: " + err)
                    self.mode, self.state, self.detail = None, "error", err
                    self.pick_done.set()
                cv2.putText(frame, f"{mode}: {self.state} {self.detail}", (8, 22),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            if frame is None or frame.size == 0:
                frame = raw
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if ok:
                with self.jpeg_lock:
                    self.jpeg = buf.tobytes()

    def transform_frame(self, frame, mode):
        frame = cv2.resize(frame, (0, 0), fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
        self.last_big = frame            # full (uncropped) frame: ArUco calibration is measured on this
        self.crop_x0 = self.crop_y0 = 0  # where the crop starts, to map detections back to full-frame pixels
        if self.x1 != self.x2:
            # Crop to the zone between the two markers: rows from the upper marker to the lower one,
            # columns from the left one to the right one, with the samples' margin factors.
            a, b, c, d = self.cfg["modes"][mode]["crop"]
            top, bottom = min(self.y1, self.y2), max(self.y1, self.y2)
            left, right = min(self.x1, self.x2), max(self.x1, self.x2)
            y0, x0 = max(0, int(top * a)), max(0, int(left * c))
            cropped = frame[y0:int(bottom * b), x0:int(right * d)]
            if cropped.size:
                frame = cropped
                self.crop_x0, self.crop_y0 = x0, y0
        return frame

    def _process(self, frame, mode):
        if self.state == "picking":
            return
        if self.warm > 0:
            self.warm -= 1
            return

        if self.init_num <= 20 or self.nparams <= 10:
            # Measure the markers on the full frame so the crop margins can never cut them off.
            params = self.get_calculate_params(getattr(self, "last_big", frame))
            if params is None:
                self.detail = "Looking for the two ArUco markers"
                return
            x1, x2, y1, y2 = params
            self.draw_marker(frame, x1 - self.crop_x0, y1 - self.crop_y0)
            self.draw_marker(frame, x2 - self.crop_x0, y2 - self.crop_y0)
            if self.init_num < 20:
                self.sum_x1 += x1; self.sum_x2 += x2; self.sum_y1 += y1; self.sum_y2 += y2
                self.init_num += 1
                self.detail = f"crop {self.init_num}/20"
                return
            if self.init_num == 20:
                self.x1, self.y1 = int(self.sum_x1 / 20.0), int(self.sum_y1 / 20.0)
                self.x2, self.y2 = int(self.sum_x2 / 20.0), int(self.sum_y2 / 20.0)
                self.sum_x1 = self.sum_x2 = self.sum_y1 = self.sum_y2 = 0
                self.init_num += 1
                return
            if self.nparams < 10:
                self.sum_x1 += x1; self.sum_x2 += x2; self.sum_y1 += y1; self.sum_y2 += y2
                self.nparams += 1
                self.detail = f"scale {self.nparams}/10"
                return
            # nparams == 10
            self.nparams += 1
            self.c_x = (self.sum_x1 + self.sum_x2) / 20.0
            self.c_y = (self.sum_y1 + self.sum_y2) / 20.0
            px = abs(self.sum_x1 - self.sum_x2) / 10.0 + abs(self.sum_y1 - self.sum_y2) / 10.0
            self.ratio = 220.0 / px
            self.state, self.detail = "detecting", ""
            self.log("Camera calibrated")
            return

        result = {"color": self.color_detect, "shape": self.shape_detect, "yolov5": self.yolo_detect,
                  "qr": self.qr_detect, "image": self.image_detect}[mode](frame)
        if result is None:
            self.detail = "no object"
            return
        x, y, label, zone = result
        if getattr(self, "bin_override", None) is not None:
            zone = self.bin_override
        real_x, real_y = self.get_position(x, y, mode)
        if self._skipped(real_x, real_y, label):
            # Not counted as "seen", so pick_all() still ends once only unpickable objects are left.
            self.detail = f"skipping {label} that could not be picked"
            return
        self.last_seen = time.time()
        u, v = self._last_uv
        self.detail = f"{label} -> zone {ZONE_NAMES[zone]}"
        self.last_detect = {"label": label, "zone": ZONE_NAMES[zone], "x": round(real_x, 1), "y": round(real_y, 1),
                            "u": round(u, 1), "v": round(v, 1)}
        if self.num == 20:
            ax, ay = self.real_sx / 20.0, self.real_sy / 20.0
            uv = (self.sum_u / 20.0, self.sum_v / 20.0)
            self.num = self.real_sx = self.real_sy = 0
            self.sum_u = self.sum_v = 0.0
            self._decide_move(ax, ay, zone, label, mode, uv)
        else:
            self.num += 1
            self.real_sx += real_x
            self.real_sy += real_y
            self.sum_u = getattr(self, "sum_u", 0.0) + u
            self.sum_v = getattr(self, "sum_v", 0.0) + v

    def _decide_move(self, x, y, zone, label, mode, uv=(0.0, 0.0)):
        # Only pick once the object has stopped moving (same averaged spot twice in a row).
        if (abs(x - self.cache_x) + abs(y - self.cache_y)) / 2 > 5:
            self.cache_x, self.cache_y = x, y
            return
        self.cache_x = self.cache_y = 0
        if getattr(self, "detect_only", False):
            self.pick_done.set()          # recognise(): the detection is the result, the arm stays put
            return
        if not self.robot.connected:
            self.log(f"Detected {label} at x={x:.1f} y={y:.1f} (zone {ZONE_NAMES[zone]}); robot not connected, not picking")
            if not self.auto:
                self.mode = None
                self.state = "idle"
            self.pick_done.set()
            return
        self.state = "picking"
        job = self._park_job if getattr(self, "dry_run", False) else self._pick_job
        self.pick_thread = threading.Thread(target=job, args=(x, y, zone, label, mode, uv), daemon=True)
        self.pick_thread.start()

    def _park_job(self, x, y, zone, label, mode, uv=None):
        """Dry run: hover the pump 30 mm above the detected object so the offset can be checked and taught."""
        r, m, ev = self.robot, self.cfg["modes"][mode], self.pick_stop
        try:
            g = self._geometry()
            GRAB, RPY, APPROACH_Z = g["grab_pose"], list(g["tool_rpy"]), g.get("approach_z", 170.6)
            self.log(f"Dry run: parking above {label} at x={x:.1f} y={y:.1f}; jog the pump onto the cube, then Teach offset")
            r.call("send_angles", GRAB, 25)
            r.wait_in_position(GRAB, 0, stop_event=ev)
            r.call("send_coords", [x, y, APPROACH_Z] + RPY, 40, 1)
            r.wait_in_position([x, y, APPROACH_Z] + RPY, 1, stop_event=ev)
            r.call("send_coords", [x, y, m["pick_z"] + 30] + RPY, 30, 1)
            r.wait_in_position([x, y, m["pick_z"] + 30] + RPY, 1, stop_event=ev)
            self.last_detect = {"label": label, "zone": ZONE_NAMES[zone], "x": round(x, 1), "y": round(y, 1)}
        except Exception as e:
            self.log(f"Dry run failed: {e}")
        finally:
            self.mode, self.state, self.detail = None, "idle", "parked above object"
            self.pick_done.set()

    # Offsets (mm) tried when a grab fails: the object is re-detected after every attempt, so these
    # are relative to where the camera currently sees it.
    RETRY_OFFSETS = [(0, 0), (6, 0), (0, -6), (-6, 0), (0, 6), (6, -6), (6, 6), (-6, -6), (-6, 6),
                     (12, 0), (0, -12), (-12, 0), (0, 12)]

    def _pick_job(self, x, y, zone, label, mode, uv=(0.0, 0.0)):
        ev = self.pick_stop
        rs = research_settings(self.cfg)
        offsets = self.RETRY_OFFSETS[:rs["max_attempts"]] if rs["enabled"] else self.RETRY_OFFSETS
        if rs["enabled"]:
            self._research_obj = getattr(self, "_research_obj", 0) + 1
        try:
            self.log(f"Picking {label} at x={x:.1f} y={y:.1f} -> zone {ZONE_NAMES[zone]}")
            self._announce(label, mode)
            for attempt, (dx, dy) in enumerate(offsets):
                if ev.is_set():
                    return
                tx, ty = x + dx, y + dy
                row = {"mode": mode, "label": label, "attempt_idx": attempt, "detected_u": uv[0], "detected_v": uv[1],
                       "target_x": tx, "target_y": ty, "offset_dx": dx, "offset_dy": dy, "bin": ZONE_NAMES[zone],
                       "fit_active": self._affine() is not None, "n_calib_points": len(self.cfg.get("calib", [])),
                       "t_start": timestamp()}
                self._grasp(tx, ty, mode, zone)
                if ev.is_set():
                    self._research_row(rs, row, "stopped")
                    return
                seen = self._detect_now(label, mode, near=(x, y))
                # 25 mm: cards/cubes can sit 40 mm apart, so a neighbour must not count as "still there"
                dist = math.dist((seen[0], seen[1]), (x, y)) if seen is not None else None
                still_there = dist is not None and dist < 25
                row.update(check_seen=seen is not None, check_dist_mm=dist)
                if not still_there:
                    self._research_row(rs, row, "picked")
                    self._learn(uv, tx, ty, label)
                    try:
                        placed = self._place(zone)
                    except Exception:
                        self.auto = False
                        raise
                    if not placed:
                        return
                    self.picks += 1
                    self.log(f"Pick #{self.picks} done" + (f" (after {attempt} retries)" if attempt else ""))
                    return
                self._research_row(rs, row, "gave_up" if attempt == len(offsets) - 1 else "missed")
                self.robot.release()
                self.log(f"Grab missed at x={tx:.1f} y={ty:.1f}; object still at x={seen[0]:.1f} y={seen[1]:.1f}, retrying")
                x, y, uv = seen[0], seen[1], (seen[2], seen[3])
            # Without this the object is detected again straight away and the whole retry list restarts,
            # over and over until pick_all()'s timeout. Remember the spot and move on to the others.
            self.skip_spots.append((x, y, label))
            self.log(f"Gave up on {label} at x={x:.1f} y={y:.1f} after {len(offsets)} tries; "
                     f"skipping it for the rest of this run (check the offsets with Dry run)")
            home = self._geometry()["observe_pose"]
            self.robot.call("send_angles", home, 25)
            self.robot.wait_in_position(home, 0, stop_event=ev)
        except Exception as e:
            self.log(f"Pick failed: {e}")
        finally:
            if self.auto and self.mode:
                self.state, self.detail = "detecting", ""
            else:
                self.mode, self.state = None, "idle"
            self.pick_done.set()

    def _grasp(self, x, y, mode, zone=0):
        """Approach, descend, grip (pump on / gripper close), rise 5 cm straight up, then go to the carry pose."""
        r, m, ev = self.robot, self.cfg["modes"][mode], self.pick_stop
        g = self._geometry()
        GRAB, RPY, APPROACH_Z = g["grab_pose"], list(g["tool_rpy"]), g.get("approach_z", 170.6)
        if getattr(getattr(r, "profile", None), "tool", "") == "gripper":
            r.release()                 # open the gripper before going down over the object
        r.call("send_angles", GRAB, 25)
        r.wait_in_position(GRAB, 0, stop_event=ev)
        r.call("send_coords", [x, y, APPROACH_Z] + RPY, 40, 1)
        r.call("send_coords", [x, y, m["pick_z"]] + RPY, 40, 1)
        r.wait_in_position([x, y, m["check_z"]] + RPY, 1, stop_event=ev)
        if ev.is_set():
            return
        r.grip()
        time.sleep(1.5)
        # Straight up 8 cm first (linear move, no sideways motion) so the lifted cube clears its
        # neighbours before the arm swings anywhere; then settle so the next move starts from there.
        up = [x, y, m["pick_z"] + 80] + RPY
        r.call("send_coords", up, 30, 1)
        r.wait_in_position(up, 1, stop_event=ev)
        time.sleep(0.4)
        # Carry pose from the samples: upper arm vertical, forearm tilted back, tool high and well away
        # from the arm body (never fold into the observe pose with a cube on the nozzle: it gets knocked off).
        # J1 is turned towards the target bin's side so the raised arm is out of the camera's view of
        # the zone; otherwise the grab check can't see the cube and reports a false success.
        tmp = r.read("get_angles", 10) or GRAB
        side = g.get("carry_side", 50.0) * (1 if g["drop_coords"][zone][1] > 0 else -1)
        carry = [side if v is None and i == 0 else (tmp[i] if v is None else v)
                 for i, v in enumerate(g.get("carry_pose", [None, -0.71, -54.49, -23.02, -0.79, None]))]
        r.call("send_angles", carry, 30)
        # Strict: the grab check must not run while the arm is still over the zone hiding the cube.
        if not r.wait_in_position(carry, 0, timeout=8.0, stop_event=ev, strict=True):
            time.sleep(2.0)
        time.sleep(1.0)   # let the camera deliver a fresh frame without the arm in it

    def _place(self, zone):
        """Soft drop: go above the bin, lower slowly to the release height, let go, lift straight out.

        Returns False only when stopped before the release. The waits are the tolerant kind (arrived,
        or stopped moving): this firmware seldom confirms coordinate moves, and holding the object
        over the bin forever is worse than letting go a little high, which is logged instead."""
        r, ev = self.robot, self.pick_stop
        g = self._geometry()
        above_bin = list(g["drop_coords"][zone])
        release = list(above_bin)
        release[2] = self._release_z(above_bin[2])

        if ev.is_set():
            return False
        r.call("send_coords", above_bin, 40, 1)
        r.wait_in_position(above_bin, 1, stop_event=ev)
        if ev.is_set():
            return False
        r.call("send_coords", release, 15, 1)            # slow: the object must not swing on the way down
        r.wait_in_position(release, 1, timeout=10.0, stop_event=ev)
        if ev.is_set():
            return False
        now = r.read("get_coords", 3)
        if now and now[2] - release[2] > 15:
            self.log(f"Arm stopped at z={now[2]:.1f}, {now[2] - release[2]:.0f} mm above the release height "
                     f"{release[2]:.1f}; releasing there (check the release height in the vision panel)")
        r.release()
        time.sleep(0.8)                                  # let the object settle (vacuum vents / gripper opens) before the lift

        # Lift straight out of the bin before swinging back, so the rim is not clipped.
        r.call("send_coords", above_bin, 25, 1)
        r.wait_in_position(above_bin, 1, stop_event=ev)
        if not ev.is_set():
            home = g["observe_pose"]
            r.call("send_angles", home, 25)
            r.wait_in_position(home, 0, stop_event=ev)
        return True

    def _detect_now(self, label, mode, near=None):
        """Run the detector once on the latest frame. Returns (x, y, u, v) of the object or None.

        For the grab check `near` is the pick spot (arm mm): in shape mode every detected shape is
        considered and the one closest to it is returned, so another, larger card elsewhere on the
        board can't make a missed card look "gone"."""
        raw = getattr(self, "last_raw", None)
        if raw is None or not self.ratio:
            return None
        frame = self.transform_frame(raw, mode)
        if mode == "color":
            # Two cubes can share a colour: look at the one nearest the pick spot, not simply the biggest,
            # or a missed grab looks like a success whenever the other cube is the larger blob.
            saved, self.target = self.target, label
            try:
                res = self.color_detect(frame, near=near)
            finally:
                self.target = saved
        elif mode in ("shape", "qr", "image"):
            cands = {"shape": lambda f: self.shape_detect(f, all_shapes=True),
                     "qr": lambda f: self.qr_detect(f, all_markers=True),
                     "image": lambda f: self.image_detect(f, all_cards=True)}[mode](frame)
            if not cands:
                return None
            if near is not None:
                positions = [self.get_position(c[0], c[1], mode) for c in cands]
                i = min(range(len(cands)), key=lambda k: math.dist(positions[k], near))
                res = cands[i]
            else:
                res = cands[0]
        else:
            res = self.yolo_detect(frame)
            if res is not None and res[2] != label:
                res = None
        if res is None:
            return None
        rx, ry = self.get_position(res[0], res[1], mode)
        u, v = self._last_uv
        return rx, ry, u, v

    # ---------------------------------------------------------------- learned camera -> arm mapping
    def _research_row(self, rs, row, result):
        """Append one pick attempt to the research CSV when research mode is on. Never breaks a pick."""
        if not rs["enabled"]:
            return
        try:
            row = dict(row, result=result, t_end=timestamp(), run_id=rs["run_id"], condition=rs["condition"],
                       layout_id=rs["layout_id"], object_idx=getattr(self, "_research_obj", 0))
            write_attempt(csv_path_for(rs, getattr(self, "config_path", ".")), row)
        except Exception as e:
            self.log(f"Research log: could not write the CSV row ({e})")

    def _learning_on(self):
        """False only when research mode is on with learning switched off (the ablation conditions)."""
        rs = research_settings(self.cfg)
        return not rs["enabled"] or rs["learning"]

    def _learn(self, uv, X, Y, label):
        """Store a confirmed (camera mm, arm mm) pair; with 3+ points the mapping is fitted from them."""
        if not self._learning_on():
            return
        u, v = uv
        if abs(u) + abs(v) == 0:
            return
        pts = self.cfg.setdefault("calib", [])
        pts.append({"u": round(u, 1), "v": round(v, 1), "X": round(X, 1), "Y": round(Y, 1), "label": label})
        del pts[:-40]
        self._fit = None
        self.save_config({})
        self.log(f"Learned calibration point #{len(pts)}: camera ({u:.0f},{v:.0f}) -> arm ({X:.1f},{Y:.1f})")

    def _affine(self):
        """Least-squares fit X = a*u + b*v + c, Y = d*u + e*v + f from the learned points, or None."""
        if not self._learning_on():
            return None
        if getattr(self, "_fit", None) is not None:
            return self._fit or None
        pts = self.cfg.get("calib", [])
        # Need enough points, spread over the board, or the fit extrapolates wildly off-centre.
        if len(pts) < 4 or np.std([p["u"] for p in pts]) < 15 or np.std([p["v"] for p in pts]) < 15:
            self._fit = False
            return None
        A = np.array([[p["u"], p["v"], 1.0] for p in pts])
        X = np.array([p["X"] for p in pts])
        Y = np.array([p["Y"] for p in pts])
        if np.linalg.matrix_rank(A) < 3:
            self._fit = False
            return None
        self._fit = (np.linalg.lstsq(A, X, rcond=None)[0], np.linalg.lstsq(A, Y, rcond=None)[0])
        return self._fit

    # ---------------------------------------------------------------- ArUco calibration
    def draw_marker(self, img, x, y):
        cv2.rectangle(img, (x - 20, y - 20), (x + 20, y + 20), (0, 255, 0), 2)
        cv2.putText(img, f"({x},{y})", (x, y), cv2.FONT_HERSHEY_COMPLEX_SMALL, 1, (243, 0, 0), 2)

    def get_calculate_params(self, img):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = cv2.aruco.detectMarkers(gray, self.aruco_dict, parameters=self.aruco_params)
        if ids is None or len(corners) < 2:
            return None
        # The board's two markers sit inside the frame; the kit's spare ArUco cards lying in the bins
        # show up at the very edges, so ignore anything in the outer 8 % and keep the two largest.
        h, w = gray.shape[:2]
        cands = []
        for mid, c in zip(ids.flatten().tolist(), corners):
            cx, cy = c[0][:, 0].mean(), c[0][:, 1].mean()
            if 0.08 * w < cx < 0.92 * w and 0.08 * h < cy < 0.92 * h:
                cands.append((cv2.contourArea(c[0].astype(np.float32)), mid, c))
        if len(cands) < 2:
            return None
        # The board's markers are at opposite corners of the zone; marker cubes (qr mode) lie inside it
        # and look bigger, so take the pair that is farthest apart rather than the two largest.
        centres = [c[0].mean(axis=0) for _, _, c in cands]
        best, pair = -1.0, (0, 1)
        for i in range(len(cands)):
            for j in range(i + 1, len(cands)):
                d = float(np.linalg.norm(centres[i] - centres[j]))
                if d > best:
                    best, pair = d, (i, j)
        (a1, _, c1), (a2, _, c2) = cands[pair[0]], cands[pair[1]]
        self.marker_px = float(np.sqrt((a1 + a2) / 2.0))   # marker side in full-frame pixels
        x1, y1 = int(c1[0][:, 0].mean()), int(c1[0][:, 1].mean())
        x2, y2 = int(c2[0][:, 0].mean()), int(c2[0][:, 1].mean())
        return x1, x2, y1, y2

    def get_position(self, x, y, mode=None):
        """Pixel -> arm base coordinates (mm)."""
        m = self.cfg["modes"][mode or self.mode or "color"]
        # u, v: object position in "camera millimetres" relative to the ArUco centre (v runs down the
        # image, u across it). With 3+ learned picks an affine fit maps them to arm coordinates;
        # until then the samples' formula with per-axis scale and offset is used.
        # x, y are pixels in the cropped frame; c_x, c_y were measured on the full frame.
        x, y = x + getattr(self, "crop_x0", 0), y + getattr(self, "crop_y0", 0)
        u, v = (x - self.c_x) * self.ratio, (y - self.c_y) * self.ratio
        self._last_uv = (u, v)
        fit = self._affine()
        if fit is not None:
            cx, cy = fit
            return float(cx[0] * u + cx[1] * v + cx[2]), float(cy[0] * u + cy[1] * v + cy[2])
        return (v * m.get("scale_x", 1.0) + m["camera_x"]), (u * m.get("scale_y", 1.0) + m["camera_y"])

    # ---------------------------------------------------------------- detectors
    def _skipped(self, x, y, label):
        """True if (x, y) arm mm is where an object of this label beat every retry earlier in this run."""
        return any(lbl == label and math.dist((x, y), (sx, sy)) < 25 for sx, sy, lbl in getattr(self, "skip_spots", []))

    def color_detect(self, img, near=None):
        """First colour (in HSV order) with a cube-sized blob. Returns (x, y, label, zone) or None.

        Blobs at spots in skip_spots are passed over so the next cube gets picked. With `near` (arm mm,
        used by the grab check) the blob closest to that spot is returned instead of the largest."""
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        target = getattr(self, "target", None)
        table = colour_ranges((getattr(self, "cfg", None) or {}).get("hsv"))
        wanted = [(target, table[target])] if target in table else list(table.items())
        lim = min(img.shape[0], img.shape[1])
        calibrated = bool(getattr(self, "ratio", 0))
        for name, ranges in wanted:
            mask = cv2.inRange(hsv, *ranges[0])
            for lo, hi in ranges[1:]:                       # e.g. red on both ends of the hue circle
                mask |= cv2.inRange(hsv, lo, hi)
            # Remove speckles (wood grain, shadow edges) so they neither count as a cube nor join one.
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cands = []
            for c in sorted(contours, key=cv2.contourArea, reverse=True):
                x, y, w, h = cv2.boundingRect(c)
                if not lim / 10 < min(w, h) < lim:
                    continue
                cx, cy = (x * 2 + w) / 2, (y * 2 + h) / 2
                pos = self.get_position(cx, cy, "color") if calibrated else None
                if pos is not None and near is None and self._skipped(pos[0], pos[1], name):
                    continue
                cands.append((cx, cy, x, y, w, h, pos))
            if not cands:
                continue
            if near is not None and calibrated:
                cx, cy, x, y, w, h, _ = min(cands, key=lambda k: math.dist(k[6], near))
            else:
                cx, cy, x, y, w, h, _ = cands[0]
            cv2.rectangle(img, (x, y), (x + w, y + h), (153, 153, 0), 2)
            cv2.putText(img, name, (x, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (153, 153, 0), 2)
            return cx, cy, name, COLOR_ZONE[name]
        return None

    def _classify_shape(self, img, cnt):
        """Name a contour triangle / square / rectangle / circle and draw it. Returns (x, y, label, zone) or None."""
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)
        corners = len(approx)
        rect = cv2.minAreaRect(cnt)
        box = cv2.boxPoints(rect).astype(int)
        x, y = int(rect[0][0]), int(rect[0][1])
        if corners == 3:
            label = "triangle"
        elif corners == 4:
            w = math.dist(box[0], box[1])
            h = math.dist(box[0], box[3])
            label = "square" if 0.9 < w / float(h) < 1.1 else "rectangle"
        elif corners >= 5:
            label = "circle"
        else:
            return None
        cv2.drawContours(img, [box], 0, (153, 153, 0), 2)
        cv2.drawContours(img, [cnt], 0, (0, 0, 255), 3)
        cv2.putText(img, label, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        return x, y, label, SHAPE_ZONE[label]

    def shape_detect(self, img, all_shapes=False):
        """Find shapes; with self.target set (circle/square/triangle/rectangle) only that shape counts.

        Returns the largest match, or every match as a list when all_shapes is True."""
        target = getattr(self, "target", None)
        found = []   # (area, (x, y, label, zone))
        # 1) the sample's pass: hard contrast boost + Canny, tuned for the kit's shape cards
        cal = cv2.addWeighted(img, 65.6, img, 0, -8191.5)
        gray = cv2.cvtColor(cal, cv2.COLOR_BGR2GRAY)
        erosion = cv2.erode(gray, np.ones((2, 2), np.uint8), iterations=2)
        dilation = cv2.dilate(erosion, np.ones((1, 1), np.uint8), iterations=2)
        _, threshold = cv2.threshold(dilation, 175, 255, cv2.THRESH_BINARY)
        # The samples ran Canny on this and needed the outline to close; a broken edge loses the
        # whole shape. Take the dark shapes as solid blobs instead (black on the white card).
        blobs = cv2.morphologyEx(cv2.bitwise_not(threshold), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        contours, _ = cv2.findContours(blobs, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        h, w = img.shape[:2]
        min_shape = 0.012 * h * w       # relative to the crop so smaller cards still count
        max_shape = 0.40 * h * w        # the dark board around the zone is not a shape
        for cnt in contours:
            area = cv2.contourArea(cnt)
            bx, by, bw, bh = cv2.boundingRect(cnt)
            touches_edge = bx <= 1 or by <= 1 or bx + bw >= w - 1 or by + bh >= h - 1
            if min_shape < area < max_shape and not touches_edge:
                res = self._classify_shape(img, cnt)
                if res is not None:
                    found.append((area, res))
        if not found:
            # 2) fallback for bright coloured objects (a painted cube turns white in pass 1):
            #    anything clearly saturated against the white board
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            mask = cv2.inRange(hsv, np.array([0, 70, 60]), np.array([180, 255, 255]))
            kernel = np.ones((5, 5), np.uint8)
            mask = cv2.morphologyEx(cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel), cv2.MORPH_CLOSE, kernel)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            min_area = 0.02 * img.shape[0] * img.shape[1]
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > min_area:
                    res = self._classify_shape(img, cnt)
                    if res is not None:
                        found.append((area, res))
        # The ArUco markers are black squares on white too: drop anything sitting on either marker.
        side = getattr(self, "marker_px", 0)
        if side and self.x1 != self.x2:
            marks = [(self.x1 - self.crop_x0, self.y1 - self.crop_y0), (self.x2 - self.crop_x0, self.y2 - self.crop_y0)]
            found = [f for f in found if all(math.dist((f[1][0], f[1][1]), mk) > 1.3 * side for mk in marks)]
        if target in SHAPE_ZONE:
            found = [f for f in found if f[1][2] == target]
        if all_shapes:
            return [f[1] for f in found]
        if not found:
            return None
        return max(found, key=lambda f: f[0])[1]

    def qr_detect(self, img, all_markers=False):
        """ArUco-marker cubes: returns (x, y, "qr N", zone) for the nearest-to-camera marker (or all).

        The board's own two markers are skipped; self.target "1".."4" restricts to that id."""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = cv2.aruco.detectMarkers(gray, self.aruco_dict, parameters=self.aruco_params)
        if ids is None:
            return [] if all_markers else None
        side = getattr(self, "marker_px", 0)
        marks = [(self.x1 - self.crop_x0, self.y1 - self.crop_y0), (self.x2 - self.crop_x0, self.y2 - self.crop_y0)]
        target = getattr(self, "target", None)
        found = []
        for mid, c in zip(ids.flatten().tolist(), corners):
            cx, cy = c[0][:, 0].mean(), c[0][:, 1].mean()
            if side and self.x1 != self.x2 and any(math.dist((cx, cy), mk) < 1.3 * side for mk in marks):
                continue                                   # one of the board's corner markers
            if target not in (None, "") and str(mid) != str(target):
                continue
            area = cv2.contourArea(c[0].astype(np.float32))
            zone = QR_ZONE.get(mid, (mid - 1) % 4)
            cv2.polylines(img, [c[0].astype(int)], True, (255, 178, 50), 2)
            cv2.putText(img, f"id {mid}", (int(cx) - 15, int(cy) - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 178, 50), 2)
            found.append((area, (int(cx), int(cy), f"qr {mid}", zone)))
        # Real QR codes too (printed cards, a phone screen...): the decoded text picks the bin -
        # "A".."D" or "1".."4" directly, anything else by its first letter/digit, else bin A.
        try:
            ok, texts, pts, _ = self._qr_reader.detectAndDecodeMulti(img)
        except Exception:
            ok, texts, pts = False, [], None
        if ok and pts is not None:
            for text, quad in zip(texts, pts):
                text = (text or "").strip()
                if not text:
                    continue
                if target not in (None, "") and str(target).lower() != text.lower():
                    continue
                key = text.upper()
                if key in ZONE_NAMES:
                    zone = ZONE_NAMES.index(key)
                elif key.isdigit() and int(key) in QR_ZONE:
                    zone = QR_ZONE[int(key)]
                elif key[:1] in ZONE_NAMES:
                    zone = ZONE_NAMES.index(key[:1])
                elif key[:1].isdigit() and int(key[:1]) in QR_ZONE:
                    zone = QR_ZONE[int(key[:1])]
                else:
                    zone = 2
                quad = quad.reshape(-1, 2)
                cx, cy = quad[:, 0].mean(), quad[:, 1].mean()
                cv2.polylines(img, [quad.astype(int)], True, (0, 200, 255), 2)
                cv2.putText(img, text[:16], (int(cx) - 30, int(cy) - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)
                found.append((cv2.contourArea(quad.astype(np.float32)), (int(cx), int(cy), f"qr {text[:24]}", zone)))
        if all_markers:
            return [f[1] for f in found]
        if not found:
            return None
        return max(found, key=lambda f: f[0])[1]

    # ---------------------------------------------------------------- picture cards (SIFT)
    def _load_cards(self):
        """Reference cards: models/cards/<zone letter>/<name>.jpeg -> SIFT descriptors, once."""
        if getattr(self, "_cards", None) is not None:
            return self._cards
        self._sift = cv2.SIFT_create()
        self._flann = cv2.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=50))
        cards = []
        for zone_letter in ZONE_NAMES:
            folder = os.path.join(CARDS_DIR, zone_letter)
            if not os.path.isdir(folder):
                continue
            for fn in sorted(os.listdir(folder)):
                if not fn.lower().endswith((".jpg", ".jpeg", ".png")):
                    continue
                ref = cv2.imread(os.path.join(folder, fn))
                if ref is None:
                    continue
                kp, des = self._sift.detectAndCompute(ref, None)
                if des is None:
                    des = np.zeros((0, 128), np.float32)   # low-detail card: appearance matching only
                name = re.sub(r"_\d+$", "", os.path.splitext(fn)[0]).replace("_", " ")
                cards.append({"name": name, "zone": ZONE_NAMES.index(zone_letter), "kp": kp, "des": des,
                              "shape": ref.shape[:2], "thumb": self._card_thumb(ref)})
        self._cards = cards
        self.log(f"Loaded {len(cards)} reference card images from {CARDS_DIR}")
        return cards

    def learn_card(self, name, bin="A"):
        """Teach a new picture card: crop the card in the camera view and store it as a reference.

        Camera only. The card should be the only object in the zone. Returns {"file", "keypoints"}."""
        name = re.sub(r"[^A-Za-z0-9 _-]", "", str(name or "")).strip()
        if not name:
            raise ValueError("Give the card a name")
        bin = (bin or "A").upper()
        if bin not in ZONE_NAMES:
            raise ValueError("bin must be A, B, C or D")
        self.open_camera()
        raw = None
        for _ in range(20):
            raw = getattr(self, "last_raw", None)
            if raw is not None:
                break
            time.sleep(0.1)
        if raw is None:
            raise RuntimeError("No camera frame yet")
        if self.x1 == self.x2:
            # not calibrated yet: locate the two board markers once so the frame can be cropped to the zone
            big = cv2.resize(raw, (0, 0), fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
            params = self.get_calculate_params(big)
            if params is None:
                raise RuntimeError("Both ArUco markers must be visible to find the zone")
            self.x1, self.x2, self.y1, self.y2 = params
        frame = self.transform_frame(raw, "image")
        blobs = self._card_blobs(frame)
        if not blobs:
            raise RuntimeError("No card found in the zone: put one card on the white area, away from the markers")
        x, y, bw, bh = blobs[0]
        h, w = frame.shape[:2]
        pad = int(0.15 * max(bw, bh))
        crop = frame[max(0, y - pad):min(h, y + bh + pad), max(0, x - pad):min(w, x + bw + pad)]
        kp = cv2.SIFT_create().detect(crop, None)
        folder = os.path.join(CARDS_DIR, bin)
        os.makedirs(folder, exist_ok=True)
        base = name.replace(" ", "_")
        path, i = os.path.join(folder, base + ".jpeg"), 1
        while os.path.exists(path):
            i += 1
            path = os.path.join(folder, f"{base}_{i}.jpeg")
        cv2.imwrite(path, crop)
        self._cards = None                                 # reload references on the next detection
        self.log(f"Learned card '{name}' -> bin {bin} ({len(kp)} keypoints) {path}")
        if len(kp) < 20:
            self.log("Warning: few keypoints; a card with more detail (or better light) recognises more reliably")
        return {"file": path, "keypoints": len(kp), "name": name, "bin": bin}

    def list_cards(self):
        out = []
        for zone_letter in ZONE_NAMES:
            folder = os.path.join(CARDS_DIR, zone_letter)
            if os.path.isdir(folder):
                for fn in sorted(os.listdir(folder)):
                    if fn.lower().endswith((".jpg", ".jpeg", ".png")):
                        out.append({"bin": zone_letter, "name": re.sub(r"_\d+$", "", os.path.splitext(fn)[0]).replace("_", " "), "file": fn})
        return out

    CARD_THUMB = 96          # size the card crops are compared at
    CARD_MIN_SCORE = 0.45    # normalised correlation needed to call a card recognised

    def _card_blobs(self, frame):
        """Bounding boxes (x, y, w, h) of things lying on the zone, largest first; markers and the border excluded."""
        gray = cv2.medianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), 5)
        hh, ww = gray.shape
        m = max(6, int(0.1 * min(hh, ww)))
        strip = np.concatenate([gray[m:2 * m, m:-m].ravel(), gray[-2 * m:-m, m:-m].ravel(),
                                gray[m:-m, m:2 * m].ravel(), gray[m:-m, -2 * m:-m].ravel()])
        background = float(np.median(strip))
        mask = (np.abs(gray.astype(np.int16) - background) > 35).astype(np.uint8) * 255
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        side = getattr(self, "marker_px", 0)
        marks = ([(self.x1 - self.crop_x0, self.y1 - self.crop_y0), (self.x2 - self.crop_x0, self.y2 - self.crop_y0)]
                 if self.x1 != self.x2 else [])
        boxes = []
        for c in contours:
            x, y, bw, bh = cv2.boundingRect(c)
            if x <= 1 or y <= 1 or x + bw >= ww - 1 or y + bh >= hh - 1:
                continue                                   # the dark board around the zone
            if bw * bh < 0.005 * ww * hh:
                continue
            cx, cy = x + bw / 2, y + bh / 2
            if side and any(math.dist((cx, cy), mk) < 1.3 * side for mk in marks):
                continue                                   # an ArUco marker
            boxes.append((x, y, bw, bh))
        boxes.sort(key=lambda b: -(b[2] * b[3]))
        return boxes

    def _card_thumb(self, img):
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
        g = cv2.resize(g, (self.CARD_THUMB, self.CARD_THUMB), interpolation=cv2.INTER_AREA)
        g = cv2.GaussianBlur(g, (3, 3), 0).astype(np.float32)
        return (g - g.mean()) / (g.std() + 1e-6)

    def _card_similarity(self, thumb, card):
        """Best normalised correlation of a card crop against a reference over the four 90-degree turns."""
        best = -1.0
        for k in range(4):
            ref = np.rot90(card["thumb"], k)
            best = max(best, float((thumb * ref).mean()))
        return best

    def image_detect(self, img, all_cards=False):
        """Find the picture cards in the frame. Returns (x, y, name, zone) of the best one (or all of them).

        Each card is first segmented as a blob on the zone, then its appearance is compared with every
        reference (normalised correlation at four rotations); SIFT matches add confidence when the camera
        resolves enough detail. The blob centre is the pick point."""
        cards = self._load_cards()
        if not cards:
            return [] if all_cards else None
        target = (getattr(self, "target", None) or "").strip().lower()
        results = []
        for (x, y, bw, bh) in self._card_blobs(img)[:6]:
            pad = int(0.15 * max(bw, bh))
            crop = img[max(0, y - pad):y + bh + pad, max(0, x - pad):x + bw + pad]
            if crop.size == 0:
                continue
            thumb = self._card_thumb(crop)
            kp2, des2 = self._sift.detectAndCompute(crop, None)
            best = None
            for card in cards:
                if target and target not in card["name"].lower():
                    continue
                score = self._card_similarity(thumb, card)
                if des2 is not None and len(kp2) >= 8:
                    try:
                        matches = self._flann.knnMatch(card["des"], des2, k=2)
                        good = [m for m, n in (p for p in matches if len(p) == 2) if m.distance < 0.75 * n.distance]
                        score += min(len(good), 30) / 100.0          # up to +0.3 for strong keypoint support
                    except cv2.error:
                        pass
                if best is None or score > best[0]:
                    best = (score, card)
            if best is None or best[0] < self.CARD_MIN_SCORE:
                cv2.rectangle(img, (x, y), (x + bw, y + bh), (0, 165, 255), 1)
                cv2.putText(img, "unknown card", (x, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 1)
                continue
            score, card = best
            cx, cy = x + bw // 2, y + bh // 2
            cv2.rectangle(img, (x, y), (x + bw, y + bh), (0, 255, 0), 2)
            cv2.putText(img, f"{card['name']} ({score:.2f})", (x, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)
            results.append((score, (cx, cy, card["name"], card["zone"])))
        results.sort(key=lambda r: -r[0])
        kept = [r[1] for r in results]
        if all_cards:
            return kept
        return kept[0] if kept else None

    def yolo_detect(self, img):
        INPUT = 640
        blob = cv2.dnn.blobFromImage(img, 1 / 255, (INPUT, INPUT), [0, 0, 0], 1, crop=False)
        self.net.setInput(blob)
        out = self.net.forward(self.net.getUnconnectedOutLayersNames())[0][0]
        h, w = img.shape[:2]
        xf, yf = w / INPUT, h / INPUT
        boxes, confs, ids = [], [], []
        for row in out:
            conf = float(row[4])
            if conf <= 0.45:
                continue
            scores = row[5:]
            cid = int(np.argmax(scores))
            if scores[cid] <= 0.5:
                continue
            cx, cy, bw, bh = row[:4]
            boxes.append([int((cx - bw / 2) * xf), int((cy - bh / 2) * yf), int(bw * xf), int(bh * yf)])
            confs.append(conf)
            ids.append(cid)
        if not boxes:
            return None
        keep = cv2.dnn.NMSBoxes(boxes, confs, 0.45, 0.45)
        if len(keep) == 0:
            return None
        i = max(np.array(keep).flatten(), key=lambda k: confs[k])
        left, top, bw, bh = boxes[i]
        cv2.rectangle(img, (left, top), (left + bw, top + bh), (255, 178, 50), 3)
        cx, cy = left + bw // 2, top + bh // 2
        cv2.circle(img, (cx, cy), 5, (255, 178, 50), 10)
        label = self.classes[ids[i]] if ids[i] < len(self.classes) else str(ids[i])
        cv2.putText(img, f"{label}:{confs[i]:.2f}", (left, max(top - 6, 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        return cx, cy, label, 0
