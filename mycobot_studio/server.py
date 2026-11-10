"""LUG Cobot Studio (Lancaster University Ghana) - block programming + jog GUI + AiKit vision for Elephant Robotics arms.

Run:  start.bat, then open http://127.0.0.1:8770
      start.bat --model mecharm270_m5             start with another robot model selected
      start.bat --list-models                      print the known robot models
      py -3.11 server.py --port 8771               listen on another port

The robot model (myCobot 280 M5, 280 Pi, 320 M5, mechArm 270, myPalletizer 260, myArm 300, ultraArm P340)
is chosen in the header dropdown; the choice is remembered in studio_settings.json. Each model has its own
AiKit calibration file (vision_config.json for the 280 M5, vision_config_<model>.json for the others).
"""
import json
import math
import os
import re
import sys
import threading
import time
import traceback
import webbrowser
from collections import deque
from urllib.request import urlopen

from flask import Flask, Response, jsonify, request, send_from_directory

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mycobot_studio.robot import ArmConnection, DEFAULT_PROFILE_ID, get_profile, load_profiles  # noqa: E402
from vision import Vision, MODES  # noqa: E402
from speech import Speech  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv[:-1] else 8770
WORKSPACES = os.path.join(HERE, "workspaces")
SETTINGS_PATH = os.path.join(HERE, "studio_settings.json")   # last robot model, port and baud
PROFILES_DIR = os.path.join(HERE, "profiles")                  # optional JSON overrides, see docs/ROBOT_PROFILES.md
os.makedirs(WORKSPACES, exist_ok=True)


def vision_config_path(profile_id):
    """Per-model AiKit calibration: the 280 M5 keeps the original vision_config.json."""
    if profile_id == DEFAULT_PROFILE_ID:
        return os.path.join(HERE, "vision_config.json")
    return os.path.join(HERE, f"vision_config_{profile_id}.json")


def load_settings():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(**kw):
    data = load_settings()
    data.update(kw)
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass

app = Flask(__name__, static_folder=os.path.join(HERE, "static"), static_url_path="")


@app.get("/api/lug-studio")
def studio_identity():
    return "LUG Cobot Studio"

# ------------------------------------------------------------------ log
LOG = deque(maxlen=500)
LOG_LOCK = threading.Lock()
LOG_SEQ = [0]


def log(*parts):
    msg = " ".join(str(p) for p in parts)
    with LOG_LOCK:
        LOG_SEQ[0] += 1
        LOG.append({"n": LOG_SEQ[0], "t": time.strftime("%H:%M:%S"), "msg": msg})
    print(msg, flush=True)


def _startup_model():
    """--model on the command line, else the model used last time, else the myCobot 280 M5."""
    if "--model" in sys.argv[:-1]:
        return sys.argv[sys.argv.index("--model") + 1]
    return load_settings().get("model") or DEFAULT_PROFILE_ID


PROFILES = load_profiles(PROFILES_DIR if os.path.isdir(PROFILES_DIR) else None, log)
try:
    _profile = get_profile(_startup_model(), PROFILES)
except KeyError as e:
    log(str(e))
    _profile = get_profile(DEFAULT_PROFILE_ID, PROFILES)
robot = ArmConnection(log, _profile, profiles=PROFILES)
vision = Vision(robot, log, vision_config_path(robot.profile.id))
speech = Speech(log, os.path.join(HERE, "speech.json"))
vision.speaker = speech          # picks announce themselves ("red cube", "triangle card", ...)


# ------------------------------------------------------------------ program runner
class Stopped(Exception):
    pass


class McProxy:
    """What block programs see as `mc`: every call checks the stop flag first."""

    def __init__(self, stop_event):
        self._stop = stop_event

    def _check(self):
        if self._stop.is_set():
            raise Stopped()

    def __getattr__(self, name):
        def call(*args):
            self._check()
            return robot.call(name, *args)
        return call

    def pump_on(self):
        self._check()
        robot.pump_on()

    def pump_off(self):
        self._check()
        robot.pump_off()

    def wait_angles(self, angles, timeout=12):
        self._check()
        return robot.wait_in_position(list(angles), 0, timeout, self._stop)

    def wait_coords(self, coords, timeout=12):
        self._check()
        return robot.wait_in_position(list(coords), 1, timeout, self._stop)


class VisionProxy:
    def __init__(self, stop_event):
        self._stop = stop_event

    def pick_all(self, mode="color", target=None, bin=None, idle=6, *, drop_lower_mm=None):
        """Pick every matching object until none is seen for `idle` seconds; returns the count."""
        if self._stop.is_set():
            raise Stopped()
        n = vision.pick_all(mode, target, bin, idle=idle, stop_event=self._stop, drop_lower_mm=drop_lower_mm)
        if self._stop.is_set():
            raise Stopped()
        return n

    def pick(self, mode="color", target=None, bin=None, timeout=180):
        if self._stop.is_set():
            raise Stopped()
        res = vision.pick_once(mode, timeout, self._stop, target, bin)
        if self._stop.is_set():
            raise Stopped()
        return res

    def start(self, mode="color"):
        vision.start(mode, auto=True)

    def stop(self):
        vision.stop()

    def camera_on(self):
        vision.open_camera()

    def camera_off(self):
        vision.close_camera()

    def use_camera(self, index):
        """Switch to another USB camera (index 0, 1, 2…)."""
        if self._stop.is_set():
            raise Stopped()
        vision.switch_camera(index)

    def last(self):
        return vision.last_detect

    def last_label(self):
        return (vision.last_detect or {}).get("label", "")

    def read_qr(self, timeout=10):
        """Wait up to `timeout` s for a QR code in the camera and return its text ("" if none)."""
        if self._stop.is_set():
            raise Stopped()
        return vision.read_qr(float(timeout), self._stop)

    def learn_card(self, name, bin="A"):
        """Camera only: store the card in view as a new picture-card reference."""
        if self._stop.is_set():
            raise Stopped()
        return vision.learn_card(name, bin)

    def recognise(self, mode="image", timeout=15, target=None):
        """Camera only: what the detector sees first (card name, colour, shape, qr ...); "" on timeout."""
        if self._stop.is_set():
            raise Stopped()
        return vision.recognise(mode, float(timeout), self._stop, target)


def say(text, lang=None):
    """Speak text (blocking). lang: 'en' (Piper, offline) or a GhanaNLP code like 'tw'; None = current setting."""
    return speech.say(str(text), lang)


def set_language(lang):
    speech.set_language(lang)


def looks_like_link(text):
    t = (text or "").strip()
    return bool(re.match(r"^(https?://|www\.)\S+$", t, re.IGNORECASE))


def open_link(text):
    """Open `text` in the default browser when it is a web link. Returns True if opened."""
    t = (text or "").strip()
    if not looks_like_link(t):
        log(f"Not a link, not opening: {t[:80]!r}")
        return False
    if t.lower().startswith("www."):
        t = "https://" + t
    log(f"Opening in the browser: {t}")
    webbrowser.open(t)
    return True


class Runner:
    def __init__(self):
        self.thread = None
        self.stop_event = threading.Event()
        self.running = False
        self.started = 0.0

    def run(self, code):
        if self.running:
            raise RuntimeError("A program is already running; stop it first")
        self.stop_event.clear()
        self.running = True
        self.started = time.time()
        self.thread = threading.Thread(target=self._exec, args=(code,), daemon=True)
        self.thread.start()

    def _env(self):
        stop = self.stop_event

        def sleep(seconds):
            end = time.time() + float(seconds)
            while True:
                if stop.is_set():
                    raise Stopped()
                left = end - time.time()
                if left <= 0:
                    return
                time.sleep(min(0.05, left))

        return {"mc": McProxy(stop), "vision": VisionProxy(stop), "sleep": sleep, "print": log,
                "open_link": open_link, "looks_like_link": looks_like_link, "say": say, "set_language": set_language,
                "math": math, "HOME_POSE": robot.profile.observe_pose, "__name__": "__blocks__"}

    def _exec(self, code):
        log("> Program started")
        try:
            exec(compile(code, "<blocks>", "exec"), self._env())
        except Stopped:
            log("# Program stopped")
        except Exception:
            tb = traceback.format_exc().splitlines()
            where = next((l.strip() for l in tb if '"<blocks>"' in l), "")
            log(f"! Program error: {tb[-1]}  {where}")
        else:
            log("* Program finished")
        finally:
            self.running = False

    def stop(self):
        self.stop_event.set()


runner = Runner()


# ------------------------------------------------------------------ helpers
def body():
    return request.get_json(force=True, silent=True) or {}


def fail(msg, code=400):
    return jsonify({"error": str(msg)}), code


def safe_name(name):
    name = re.sub(r"[^A-Za-z0-9 _-]", "", name or "").strip()
    return name[:60]


# ------------------------------------------------------------------ routes: pages
@app.after_request
def no_cache(resp):
    # Studio's scripts change often; a cached blocks.js makes saved programs fail to load.
    resp.headers["Cache-Control"] = "no-store, must-revalidate"
    return resp


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/video")
def video():
    try:
        vision.open_camera()
    except Exception as e:
        log(f"Camera error: {e}")
    return Response(vision.frames(), mimetype="multipart/x-mixed-replace; boundary=frame")


# ------------------------------------------------------------------ routes: robot model
@app.route("/api/profiles")
def profiles():
    return jsonify({"current": robot.profile.id, "profiles": [p.to_dict() for p in PROFILES.values()]})


@app.route("/api/profile", methods=["GET", "POST"])
def profile():
    if request.method == "POST":
        if runner.running:
            return fail("Stop the running program before changing the robot model", 409)
        try:
            p = robot.set_profile(body().get("id", ""))
        except KeyError as e:
            return fail(e)
        vision.use_config(vision_config_path(p.id))
        save_settings(model=p.id)
        return jsonify(p.to_dict())
    return jsonify(robot.profile.to_dict())


# ------------------------------------------------------------------ routes: robot
@app.route("/api/ports")
def ports():
    return jsonify(ArmConnection.ports())


@app.route("/api/connect", methods=["POST"])
def connect():
    b = body()
    try:
        angles = robot.connect(b.get("port", ""), b.get("baud") or robot.profile.default_baud)
    except Exception as e:
        return fail(e)
    save_settings(port=robot.port, baud=robot.baud)
    return jsonify({"ok": True, "angles": angles})


@app.route("/api/disconnect", methods=["POST"])
def disconnect():
    robot.disconnect()
    return jsonify({"ok": True})


@app.route("/api/cmd", methods=["POST"])
def cmd():
    b = body()
    name, args = b.get("name", ""), b.get("args", [])
    try:
        if name == "pump_on":
            result = robot.pump_on()
        elif name == "pump_off":
            result = robot.pump_off()
        elif name == "go_pose":                      # named pose of the selected model: "zero", "observe"
            pose = robot.profile.poses.get(args[0]) if args else None
            if pose is None:
                return fail(f"{robot.profile.name} has no pose {args[0] if args else ''!r}")
            result = robot.call("send_angles", list(pose), int(args[1]) if len(args) > 1 else 50)
        else:
            result = robot.call(name, *args)
    except Exception as e:
        return fail(e)
    return jsonify({"ok": True, "result": result})


@app.route("/api/status")
def status():
    with LOG_LOCK:
        last = LOG_SEQ[0]
    return jsonify({"robot": robot.status(), "vision": vision.status(),
                    "runner": {"running": runner.running, "elapsed": round(time.time() - runner.started, 1) if runner.running else 0},
                    "log_seq": last})


@app.route("/api/log")
def get_log():
    since = int(request.args.get("since", 0))
    with LOG_LOCK:
        items = [e for e in LOG if e["n"] > since]
    return jsonify(items)


# ------------------------------------------------------------------ routes: programs
@app.route("/api/run", methods=["POST"])
def run():
    code = body().get("code", "")
    if not code.strip():
        return fail("No code to run")
    try:
        runner.run(code)
    except Exception as e:
        return fail(e, 409)
    return jsonify({"ok": True})


@app.route("/api/stop", methods=["POST"])
def stop():
    runner.stop()
    vision.stop()
    err = None
    if robot.connected:
        try:
            robot.call("stop")
        except Exception as e:
            err = str(e)
    log("STOP pressed")
    return jsonify({"ok": True, "error": err})


# ------------------------------------------------------------------ routes: vision
@app.route("/api/vision/start", methods=["POST"])
def vision_start():
    b = body()
    try:
        lower = b.get("drop_lower_mm")     # optional: mm to lower into the bin when no release height is taught
        vision.start(b.get("mode", "color"), bool(b.get("auto", True)), bool(b.get("dry_run", False)),
                     b.get("target"), b.get("bin"), drop_lower_mm=None if lower in (None, "") else float(lower))
    except Exception as e:
        return fail(e)
    return jsonify({"ok": True})


@app.route("/api/vision/stop", methods=["POST"])
def vision_stop():
    vision.stop()
    return jsonify({"ok": True})


@app.route("/api/camera/start", methods=["POST"])
def camera_start():
    try:
        vision.open_camera()
    except Exception as e:
        return fail(e)
    return jsonify({"ok": True, "index": vision.cfg["camera_index"]})


@app.route("/api/camera/stop", methods=["POST"])
def camera_stop():
    vision.close_camera()
    return jsonify({"ok": True})


@app.route("/api/camera/select", methods=["POST"])
def camera_select():
    try:
        idx = vision.switch_camera(body().get("index", 0))
    except Exception as e:
        return fail(e)
    log(f"Switched to USB camera {idx}")
    return jsonify({"ok": True, "index": idx})


@app.route("/api/cameras")
def cameras():
    return jsonify(vision.list_cameras())


@app.route("/api/vision/config", methods=["GET", "POST"])
def vision_config():
    if request.method == "POST":
        try:
            return jsonify(vision.save_config(body()))
        except Exception as e:
            return fail(e)
    return jsonify(vision.cfg)


@app.route("/api/say", methods=["POST"])
def api_say():
    b = body()
    try:
        spoken = speech.say(str(b.get("text", "")), b.get("lang"))
    except Exception as e:
        return fail(e)
    return jsonify({"ok": True, "spoken": spoken})


@app.route("/api/speech/said")
def api_speech_said():
    """Spoken lines after ?since=n, for the chat panel (shows the Twi / Ewe / ... text as well as the English)."""
    return jsonify(speech.said_since(int(request.args.get("since", 0))))


@app.route("/api/speech", methods=["GET", "POST"])
def api_speech():
    if request.method == "POST":
        try:
            return jsonify(speech.save(body()))
        except Exception as e:
            return fail(e)
    return jsonify(speech.status())


@app.route("/api/recognise")
def api_recognise():
    """Camera only: ?mode=image|color|shape|qr&timeout=10&target=... -> {"label": ...}"""
    try:
        label = vision.recognise(request.args.get("mode", "image"), float(request.args.get("timeout", 10)),
                                 None, request.args.get("target") or None)
    except Exception as e:
        return fail(e)
    return jsonify({"label": label})


@app.route("/api/cards", methods=["GET", "POST"])
def api_cards():
    """GET: the known picture cards. POST {"name", "bin"}: learn the card in the camera view (camera only)."""
    if request.method == "POST":
        b = body()
        try:
            return jsonify(vision.learn_card(b.get("name", ""), b.get("bin", "A")))
        except Exception as e:
            return fail(e)
    return jsonify(vision.list_cards())


@app.route("/api/qr")
def read_qr():
    """Decode a QR code from the camera: {"text": ..., "link": bool}. ?timeout=5 (seconds), &open=1 opens links."""
    timeout = float(request.args.get("timeout", 5))
    text = vision.read_qr(timeout)
    opened = bool(request.args.get("open")) and open_link(text)
    return jsonify({"text": text, "link": looks_like_link(text), "opened": opened})


@app.route("/api/vision/teach", methods=["POST"])
def vision_teach():
    try:
        return jsonify(vision.teach_offset(body().get("mode", "color")))
    except Exception as e:
        return fail(e)


@app.route("/api/vision/teach_release", methods=["POST"])
def vision_teach_release():
    """The pump's current height becomes the soft-drop height for every bin."""
    try:
        return jsonify(vision.teach_release())
    except Exception as e:
        return fail(e)


# ------------------------------------------------------------------ routes: saved workspaces
@app.route("/api/workspaces")
def list_workspaces():
    names = sorted(f[:-5] for f in os.listdir(WORKSPACES) if f.endswith(".json"))
    return jsonify(names)


@app.route("/api/workspaces/<name>", methods=["GET", "PUT", "DELETE"])
def workspace(name):
    name = safe_name(name)
    if not name:
        return fail("Bad name")
    path = os.path.join(WORKSPACES, name + ".json")
    if request.method == "GET":
        if not os.path.exists(path):
            return fail("Not found", 404)
        with open(path, encoding="utf-8") as f:
            return jsonify(json.load(f))
    if request.method == "DELETE":
        if os.path.exists(path):
            os.remove(path)
        return jsonify({"ok": True})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(body(), f)
    return jsonify({"ok": True, "name": name})


def is_lug_studio_running():
    try:
        with urlopen(f"http://127.0.0.1:{PORT}/api/lug-studio", timeout=2) as response:
            return response.read(64) == b"LUG Cobot Studio"
    except OSError:
        return False


def open_browser():
    for _ in range(20):
        if is_lug_studio_running():
            webbrowser.open(f"http://127.0.0.1:{PORT}")
            return
        time.sleep(0.25)


if __name__ == "__main__":
    import logging
    if "--list-models" in sys.argv:
        for p in PROFILES.values():
            tag = "" if p.verified else "  (not yet verified on hardware)"
            print(f"{p.id:22} {p.name:30} {p.driver:16} {p.default_baud} baud{tag}")
        sys.exit(0)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)  # the status poll would flood the console
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            if not is_lug_studio_running():
                sys.exit(f"Port {PORT} is in use. Run start.bat --port 8771 to choose another port.")
            print(f"LUG Cobot Studio is already running on http://127.0.0.1:{PORT} - opening it instead.")
            if "--no-browser" not in sys.argv:
                webbrowser.open(f"http://127.0.0.1:{PORT}")
            sys.exit(0)
    log(f"LUG Cobot Studio on http://127.0.0.1:{PORT}  (model: {robot.profile.name}; modes: {', '.join(MODES)})")
    if "--no-browser" not in sys.argv:
        threading.Thread(target=open_browser, daemon=True).start()
    app.run(host="127.0.0.1", port=PORT, threaded=True, debug=False, use_reloader=False)
