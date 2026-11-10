"""Runs the Python that Blockly generates, in a thread, with a stop flag checked on every robot call.

Block programs see these names: mc, vision, sleep, print, say, set_language, open_link,
looks_like_link, math, HOME_POSE (the selected model's observe pose).
"""
import math
import re
import threading
import time
import traceback
import webbrowser


class Stopped(Exception):
    pass


class RobotProxy:
    """What block programs see as `mc`: every call checks the stop flag first."""

    def __init__(self, arm, stop_event):
        self._arm = arm
        self._stop = stop_event

    def _check(self):
        if self._stop.is_set():
            raise Stopped()

    def __getattr__(self, name):
        def call(*args):
            self._check()
            return self._arm.call(name, *args)
        return call

    def pump_on(self):
        self._check()
        self._arm.pump_on()

    def pump_off(self):
        self._check()
        self._arm.pump_off()

    def wait_angles(self, angles, timeout=12):
        self._check()
        return self._arm.wait_in_position(list(angles), 0, timeout, self._stop)

    def wait_coords(self, coords, timeout=12):
        self._check()
        return self._arm.wait_in_position(list(coords), 1, timeout, self._stop)


class VisionProxy:
    def __init__(self, vision, stop_event):
        self._vision = vision
        self._stop = stop_event

    def _check(self):
        if self._stop.is_set():
            raise Stopped()

    def pick_all(self, mode="color", target=None, bin=None, idle=6, *, drop_lower_mm=None):
        """Pick every matching object until none is seen for `idle` seconds; returns the count."""
        self._check()
        n = self._vision.pick_all(mode, target, bin, idle=idle, stop_event=self._stop, drop_lower_mm=drop_lower_mm)
        self._check()
        return n

    def pick(self, mode="color", target=None, bin=None, timeout=180):
        self._check()
        res = self._vision.pick_once(mode, timeout, self._stop, target, bin)
        self._check()
        return res

    def start(self, mode="color"):
        self._vision.start(mode, auto=True)

    def stop(self):
        self._vision.stop()

    def camera_on(self):
        self._vision.open_camera()

    def camera_off(self):
        self._vision.close_camera()

    def use_camera(self, index):
        """Switch to another USB camera (index 0, 1, 2...)."""
        self._check()
        self._vision.switch_camera(index)

    def last(self):
        return self._vision.last_detect

    def last_label(self):
        return (self._vision.last_detect or {}).get("label", "")

    def read_qr(self, timeout=10):
        """Wait up to `timeout` s for a QR code in the camera and return its text ("" if none)."""
        self._check()
        return self._vision.read_qr(float(timeout), self._stop)

    def recognise(self, mode="image", timeout=15, target=None):
        """Camera only: what the detector sees first (card name, colour, shape, qr ...); "" on timeout."""
        self._check()
        return self._vision.recognise(mode, float(timeout), self._stop, target)


def looks_like_link(text):
    t = (text or "").strip()
    return bool(re.match(r"^(https?://|www\.)\S+$", t, re.IGNORECASE))


def make_link_opener(log):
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
    return open_link


class ProgramRunner:
    def __init__(self, arm, vision, speech, log):
        self.arm, self.vision, self.speech, self.log = arm, vision, speech, log
        self.open_link = make_link_opener(log)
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

    def environment(self):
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

        def say(text, lang=None):
            """Speak text (blocking). lang: 'en' (Piper, offline) or a GhanaNLP code like 'tw'."""
            return self.speech.say(str(text), lang)

        return {"mc": RobotProxy(self.arm, stop), "vision": VisionProxy(self.vision, stop), "sleep": sleep,
                "print": self.log, "open_link": self.open_link, "looks_like_link": looks_like_link,
                "say": say, "set_language": self.speech.set_language, "math": math,
                "HOME_POSE": self.arm.profile.observe_pose, "__name__": "__blocks__"}

    def _exec(self, code):
        self.log("> Program started")
        try:
            exec(compile(code, "<blocks>", "exec"), self.environment())
        except Stopped:
            self.log("# Program stopped")
        except Exception:
            tb = traceback.format_exc().splitlines()
            where = next((line.strip() for line in tb if '"<blocks>"' in line), "")
            self.log(f"! Program error: {tb[-1]}  {where}")
        else:
            self.log("* Program finished")
        finally:
            self.running = False

    def stop(self):
        self.stop_event.set()

    def wait(self, timeout=None):
        if self.thread is not None:
            self.thread.join(timeout)
