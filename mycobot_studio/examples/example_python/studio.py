"""Shared setup for the Python versions of the Studio example programs.

Gives a script the same names a block program sees inside Studio (`mc`, `vision`, `sleep`,
`HOME_POSE`, `say`, `set_language`, `open_link`) but talking to the arm and the camera directly,
so Studio must be stopped first (only one program can hold the serial port and the camera).

    from studio import connect
    mc, vision, HOME_POSE = connect()
    mc.sync_send_angles(HOME_POSE, 40)

Every example accepts the same options:
    --model <id>         robot model; without it a numbered menu of Studio's models is shown
                         (the one Studio last used is pre-selected; Enter keeps it)
    --list-models        print the models and exit
    --port COM3          serial port (default: the model's default port, else COM3;
                         SIMULATED = no hardware, prints the calls)
    --baud <n>           default: the model's baud rate
    --no-camera          do not open the camera (examples that never use vision)
    --yes                skip the confirmation when a script's taught poses are for another model
"""
import argparse
import atexit
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from mycobot_studio import app_paths  # noqa: E402
from mycobot_studio.robot import ArmConnection, DEFAULT_PROFILE_ID, get_profile, load_profiles  # noqa: E402

sleep = time.sleep


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


_speech = None


def _get_speech():
    global _speech
    if _speech is None:
        from mycobot_studio.speech import Speech
        _speech = Speech(log)
    return _speech


def say(text, lang=None):
    """Speak text out loud (blocking), like the 'say' block. lang: 'en' or a GhanaNLP code such as 'tw'."""
    return _get_speech().say(str(text), lang)


def set_language(lang):
    """Like the 'speech language' block: 'en' (Piper, offline) or tw / ee / gaa / dag / ha (GhanaNLP)."""
    _get_speech().set_language(lang)


def open_link(text):
    """Open `text` in the browser when it is an http(s):// or www. link; otherwise just print it."""
    from mycobot_studio.server.program_runner import make_link_opener
    return make_link_opener(log)(text)


class Arm:
    """Thin stand-in for Studio's `mc`: mc.<driver command>(...) plus pump_on / pump_off / grip / release."""

    def __init__(self, conn):
        self._conn = conn

    def __getattr__(self, name):
        def call(*args):
            return self._conn.call(name, *args)
        return call

    def pump_on(self):
        self._conn.pump_on()

    def pump_off(self):
        self._conn.pump_off()

    def grip(self):
        """Close the tool: the pump on a 280 M5, the gripper on a 320 / ultraArm."""
        self._conn.grip()

    def release(self):
        """Open the tool: the pump off on a 280 M5, the gripper open on a 320 / ultraArm."""
        self._conn.release()

    def get_angle(self, joint):
        """Angle of one joint (1-6), like the 'angle of J…' block."""
        return (self._conn.call("get_angles") or [0] * 6)[joint - 1]


class Camera:
    """Thin stand-in for Studio's `vision`: pick / pick_all / last_label / stop / recognise / read_qr."""

    def __init__(self, vis):
        self._vision = vis

    def pick(self, mode="color", target=None, bin=None, timeout=180):
        return self._vision.pick_once(mode, timeout, None, target, bin)

    def pick_all(self, mode="color", target=None, bin=None, idle=6):
        return self._vision.pick_all(mode, target, bin, idle=idle)

    def last(self):
        return self._vision.last_detect

    def last_label(self):
        return (self._vision.last_detect or {}).get("label", "")

    def recognise(self, mode="image", timeout=15, target=None):
        return self._vision.recognise(mode, float(timeout), None, target)

    def read_qr(self, timeout=10):
        return self._vision.read_qr(float(timeout))

    def stop(self):
        self._vision.stop()


def parse_args(description, extra=None):
    ap = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=None, help="robot model id; omit to pick from a menu (--list-models shows them)")
    ap.add_argument("--list-models", action="store_true", help="print the known robot models and exit")
    ap.add_argument("--port", default=None, help="serial port (default: the model's, else COM3); SIMULATED = dry run")
    ap.add_argument("--baud", type=int, default=None, help="default: the model's baud rate")
    ap.add_argument("--no-camera", action="store_true", help="do not open the camera")
    ap.add_argument("--yes", action="store_true", help="run taught poses on another model without asking")
    if extra:
        extra(ap)
    return ap.parse_args()


def _last_studio_model():
    """The model Studio last used: the LUG server's studio_settings.json next to server.py, else the
    packaged app's copy in the user data folder, else the built-in default."""
    for path in (os.path.join(ROOT, "studio_settings.json"), app_paths.user_data_dir() / "studio_settings.json"):
        try:
            with open(path, encoding="utf-8") as f:
                model = json.load(f).get("model")
            if model:
                return model
        except (OSError, ValueError):
            pass
    return DEFAULT_PROFILE_ID


def _describe(p, needs_camera):
    tags = []
    if p.verified:
        tags.append("verified on hardware")
    if needs_camera:
        tags.append("AiKit picking ready" if p.aikit is not None else "no AiKit pick poses")
    elif not p.has_camera:
        tags.append("no camera")
    if not p.supports_pump:
        tags.append("no pump")
    if not p.has_led:
        tags.append("no LED")
    return f"{p.name}  [{p.id}]" + (f"  - {', '.join(tags)}" if tags else "")


def list_models(profiles, needs_camera=False, current=None):
    ids = list(profiles)
    for i, pid in enumerate(ids, 1):
        mark = "*" if pid == current else " "
        print(f" {mark}{i:2d}. {_describe(profiles[pid], needs_camera)}")
    return ids


def choose_model(profiles, needs_camera=False):
    """Numbered menu of the robot models; Enter keeps the one Studio last used."""
    default = _last_studio_model()
    if default not in profiles:
        default = DEFAULT_PROFILE_ID
    if not sys.stdin.isatty():                     # no terminal (piped / scheduled): keep the default
        return default
    print("Which robot are you using?  (* = the one Studio last used)")
    ids = list_models(profiles, needs_camera, default)
    while True:
        try:
            answer = input(f"Model number or id [{default}]: ").strip()
        except EOFError:
            return default
        if not answer:
            return default
        if answer.isdigit() and 1 <= int(answer) <= len(ids):
            return ids[int(answer) - 1]
        if answer in profiles:
            return answer
        print(f"  '{answer}' is not a model; type 1-{len(ids)} or an id from the list")


def connect(description=__doc__, extra=None, camera=True, taught_on=None):
    """Parse the common options, pick the robot model, connect the arm (and camera).

    Returns (mc, vision, HOME_POSE, args). `vision` is None when the camera is not opened.
    `taught_on` names the model (or a list of models sharing the same arm) whose joint angles /
    coordinates the script carries, so running it on another model asks for confirmation first
    (or pass --yes).
    The connection is closed automatically when the script exits (also on Ctrl-C).
    """
    args = parse_args(description, extra)
    needs_camera = camera and not args.no_camera
    profiles = load_profiles(app_paths.user_subdir("profiles"), log)
    if args.list_models:
        list_models(profiles, needs_camera, _last_studio_model())
        sys.exit(0)
    model = args.model or choose_model(profiles, needs_camera)
    profile = get_profile(model, profiles)
    args.model = profile.id
    if args.port is None:
        args.port = profile.default_port or "COM3"

    if needs_camera and profile.aikit is None:
        sys.exit(f"The {profile.name} has no AiKit pick poses yet, so camera picking is not available on it.\n"
                 f"Teach them in Studio (profiles/{profile.id}.json) or choose a model marked 'AiKit picking ready'.")
    taught_ids = [taught_on] if isinstance(taught_on, str) else list(taught_on or [])
    if taught_ids and profile.id not in taught_ids and not args.yes:
        taught = profiles[taught_ids[0]].name if taught_ids[0] in profiles else taught_ids[0]
        print(f"WARNING: the joint angles / coordinates in this script were taught on a {taught}.\n"
              f"On a {profile.name} they point somewhere else and may hit the table. Re-teach them first.")
        if not sys.stdin.isatty():
            sys.exit("Refusing to run without confirmation (pass --yes to override).")
        if input("Run anyway? [y/N]: ").strip().lower() not in ("y", "yes"):
            sys.exit("Stopped.")

    conn = ArmConnection(log, profile, profiles=profiles)
    conn.connect(args.port, args.baud or profile.default_baud)
    log(f"connected to {profile.name} ({profile.id}) on {args.port}")

    vis = None
    if needs_camera:
        from mycobot_studio.vision import Vision
        vis = Vision(conn, log, app_paths.vision_config_path(profile.id))
        try:
            vis.speaker = _get_speech()        # picks announce themselves, as in Studio
        except Exception as e:                 # speech is optional
            log(f"speech unavailable: {e}")
        vis.open_camera()

    def close():
        try:
            if vis is not None:
                vis.stop()
                vis.close_camera()
        finally:
            conn.disconnect()
            log("disconnected")
    atexit.register(close)

    return Arm(conn), (Camera(vis) if vis is not None else None), profile.observe_pose, args
