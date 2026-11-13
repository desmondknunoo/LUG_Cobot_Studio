"""Flask app: the Studio page, the robot / vision / speech JSON API and the MJPEG camera stream."""
import json
import re
import threading
import time

from flask import Flask, Response, jsonify, render_template, request

from mycobot_studio import APP_NAME, __version__, app_paths
from mycobot_studio.robot import ArmConnection, load_profiles
from mycobot_studio.robot.robot_profiles import DEFAULT_PROFILE_ID
from mycobot_studio.server.event_log import EventLog
from mycobot_studio.server.program_runner import ProgramRunner, looks_like_link


class StudioSettings:
    """studio_settings.json in the user folder: last robot model, port and baud."""

    def __init__(self, path):
        self.path = path
        self.data = {"model": DEFAULT_PROFILE_ID, "port": "", "baud": None}
        try:
            self.data.update(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    def get(self, key, default=None):
        return self.data.get(key, default)

    def update(self, **kw):
        self.data.update(kw)
        try:
            self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        except OSError:
            pass


class StudioContext:
    """Everything one Studio server owns: settings, log, arm, camera/vision, speech, program runner."""

    def __init__(self, model=None, log=None, driver_factory=None, enable_speech=True):
        from mycobot_studio.speech import Speech
        from mycobot_studio.vision import Vision

        self.log = log or EventLog(log_file=app_paths.user_subdir("logs") / "studio.log")
        self.settings = StudioSettings(app_paths.user_data_dir() / "studio_settings.json")
        self.profiles = load_profiles(app_paths.user_subdir("profiles"), self.log)
        model = model or self.settings.get("model") or DEFAULT_PROFILE_ID
        if model not in self.profiles:
            self.log(f"Unknown robot model {model!r} in settings; using {DEFAULT_PROFILE_ID}")
            model = DEFAULT_PROFILE_ID
        kw = {"driver_factory": driver_factory} if driver_factory else {}
        self.arm = ArmConnection(self.log, self.profiles[model], profiles=self.profiles, **kw)
        self.vision = Vision(self.arm, self.log, app_paths.vision_config_path(model))
        self.speech = Speech(self.log)
        if not enable_speech:
            self.speech.cfg["enabled"] = False
        self.vision.speaker = self.speech      # picks announce themselves ("red cube", "triangle card", ...)
        self.runner = ProgramRunner(self.arm, self.vision, self.speech, self.log)
        self.shutdown_hook = None

    def select_model(self, model_id):
        if self.runner.running:
            raise RuntimeError("Stop the running program before changing the robot model")
        profile = self.arm.set_profile(model_id)
        self.vision.use_config(app_paths.vision_config_path(profile.id))
        self.settings.update(model=profile.id)
        return profile

    def close(self):
        self.runner.stop()
        try:
            self.vision.close_camera()
        except Exception:
            pass
        self.arm.disconnect()


def _safe_name(name):
    return re.sub(r"[^A-Za-z0-9 _-]", "", name or "").strip()[:60]


def create_app(ctx):
    app = Flask(__name__, static_folder=str(app_paths.STATIC_DIR), static_url_path="/static",
                template_folder=str(app_paths.TEMPLATES_DIR))
    app.config["STUDIO"] = ctx
    log, arm, vision, speech, runner = ctx.log, ctx.arm, ctx.vision, ctx.speech, ctx.runner

    def body():
        return request.get_json(force=True, silent=True) or {}

    def fail(msg, code=400):
        return jsonify({"error": str(msg)}), code

    @app.after_request
    def no_cache(resp):
        # Studio's scripts change between versions; a cached blocks file makes saved programs fail to load.
        resp.headers["Cache-Control"] = "no-store, must-revalidate"
        return resp

    # ------------------------------------------------------------ pages
    @app.route("/")
    def index():
        return render_template("studio.html", version=__version__, app_name=APP_NAME)

    @app.route("/video")
    def video():
        try:
            vision.open_camera()
        except Exception as e:
            log(f"Camera error: {e}")
        return Response(vision.frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

    # ------------------------------------------------------------ app info / lifecycle
    @app.route("/api/info")
    def info():
        return jsonify({"app": APP_NAME, "version": __version__, "data_dir": str(app_paths.user_data_dir())})

    @app.route("/api/shutdown", methods=["POST"])
    def shutdown():
        log("Quit pressed: closing the camera and the serial port")
        hook = ctx.shutdown_hook

        def later():
            time.sleep(0.3)
            ctx.close()
            if hook:
                hook()
        threading.Thread(target=later, daemon=True).start()
        return jsonify({"ok": True})

    # ------------------------------------------------------------ robot model
    @app.route("/api/profiles")
    def profiles():
        return jsonify({"current": arm.profile.id,
                        "profiles": [p.to_dict() for p in ctx.profiles.values()]})

    @app.route("/api/profile", methods=["GET", "POST"])
    def profile():
        if request.method == "POST":
            try:
                p = ctx.select_model(body().get("id", ""))
            except Exception as e:
                return fail(e, 409 if "running" in str(e) else 400)
            return jsonify(p.to_dict())
        return jsonify(arm.profile.to_dict())

    # ------------------------------------------------------------ robot
    @app.route("/api/ports")
    def ports():
        return jsonify(ArmConnection.ports())

    @app.route("/api/connect", methods=["POST"])
    def connect():
        b = body()
        try:
            angles = arm.connect(b.get("port", ""), b.get("baud") or arm.profile.default_baud)
        except Exception as e:
            return fail(e)
        ctx.settings.update(port=arm.port, baud=arm.baud)
        return jsonify({"ok": True, "angles": angles})

    @app.route("/api/disconnect", methods=["POST"])
    def disconnect():
        arm.disconnect()
        return jsonify({"ok": True})

    @app.route("/api/cmd", methods=["POST"])
    def cmd():
        b = body()
        name, args = b.get("name", ""), b.get("args", [])
        try:
            if name == "pump_on":
                result = arm.pump_on()
            elif name == "pump_off":
                result = arm.pump_off()
            elif name == "go_pose":
                pose = arm.profile.poses.get(args[0]) if args else None
                if pose is None:
                    return fail(f"{arm.profile.name} has no pose {args[0] if args else ''!r}")
                result = arm.call("send_angles", list(pose), int(args[1]) if len(args) > 1 else 50)
            else:
                result = arm.call(name, *args)
        except Exception as e:
            return fail(e)
        return jsonify({"ok": True, "result": result})

    @app.route("/api/status")
    def status():
        return jsonify({"robot": arm.status(), "vision": vision.status(),
                        "runner": {"running": runner.running,
                                   "elapsed": round(time.time() - runner.started, 1) if runner.running else 0},
                        "log_seq": log.seq})

    @app.route("/api/log")
    def get_log():
        return jsonify(log.since(int(request.args.get("since", 0))))

    # ------------------------------------------------------------ programs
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
        if arm.connected:
            try:
                arm.call("stop")
            except Exception as e:
                err = str(e)
        log("STOP pressed")
        return jsonify({"ok": True, "error": err})

    # ------------------------------------------------------------ vision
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

    @app.route("/api/recognise")
    def api_recognise():
        """Camera only: ?mode=image|color|shape|qr&timeout=10&target=... -> {"label": ...}"""
        try:
            label = vision.recognise(request.args.get("mode", "image"), float(request.args.get("timeout", 10)),
                                     None, request.args.get("target") or None)
        except Exception as e:
            return fail(e)
        return jsonify({"label": label})

    @app.route("/api/qr")
    def read_qr():
        """Decode a QR code from the camera: {"text": ..., "link": bool}. ?timeout=5 (seconds), &open=1 opens links."""
        text = vision.read_qr(float(request.args.get("timeout", 5)))
        opened = bool(request.args.get("open")) and runner.open_link(text)
        return jsonify({"text": text, "link": looks_like_link(text), "opened": opened})

    # ------------------------------------------------------------ speech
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

    # ------------------------------------------------------------ saved programs
    # Shipped examples are read-only; the user's own programs live in <user data>/programs and win on a name clash.
    def program_files():
        files = {p.stem: p for p in app_paths.EXAMPLE_PROGRAMS_DIR.glob("*.json")}
        files.update({p.stem: p for p in app_paths.programs_dir().glob("*.json")})
        return files

    @app.route("/api/workspaces")
    def list_workspaces():
        return jsonify(sorted(program_files()))

    @app.route("/api/workspaces/<name>", methods=["GET", "PUT", "DELETE"])
    def workspace(name):
        name = _safe_name(name)
        if not name:
            return fail("Bad name")
        user_path = app_paths.programs_dir() / (name + ".json")
        if request.method == "GET":
            path = program_files().get(name)
            if path is None:
                return fail("Not found", 404)
            return jsonify(json.loads(path.read_text(encoding="utf-8")))
        if request.method == "DELETE":
            if user_path.exists():
                user_path.unlink()
            elif (app_paths.EXAMPLE_PROGRAMS_DIR / (name + ".json")).exists():
                return fail("Built-in examples can't be deleted", 403)
            return jsonify({"ok": True})
        user_path.write_text(json.dumps(body()), encoding="utf-8")
        return jsonify({"ok": True, "name": name})

    return app
