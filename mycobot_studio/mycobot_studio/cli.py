"""Command line for myCobot Studio.

    mycobot-studio                      start the server and open http://127.0.0.1:8765
    mycobot-studio --no-browser         start without opening a browser tab
    mycobot-studio --model mecharm270_m5   start with another robot model selected
    mycobot-studio --list-models        print the known robot models
    mycobot-studio --import-settings DIR   copy vision/speech settings + saved programs from a Studio 1.x folder
    mycobot-studio --self-test          start on a spare port with the simulated arm, check the API, exit

`python -m mycobot_studio` accepts the same options.
"""
import argparse
import json
import shutil
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from mycobot_studio import APP_NAME, __version__, app_paths

DEFAULT_PORT = 8765


def _studio_already_running(host, port):
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/api/info", timeout=1.5) as r:
            return json.load(r).get("app") == APP_NAME
    except Exception:
        return False


def _port_free(host, port):
    with socket.socket() as s:
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def import_settings(folder, log=print):
    """Copy a Studio 1.x folder's vision_config.json, speech.json and own saved programs into the user folder."""
    folder = Path(folder)
    copied = []
    src = folder / "vision_config.json"
    if src.exists():
        shutil.copyfile(src, app_paths.user_subdir("vision") / "mycobot280_m5.json")
        copied.append("vision_config.json -> vision/mycobot280_m5.json")
    src = folder / "speech.json"
    if src.exists():
        shutil.copyfile(src, app_paths.user_data_dir() / "speech.json")
        copied.append("speech.json")
    examples = {p.name: p for p in app_paths.EXAMPLE_PROGRAMS_DIR.glob("*.json")}
    for p in sorted((folder / "workspaces").glob("*.json")):
        same_as_example = p.name in examples and p.read_bytes() == examples[p.name].read_bytes()
        if not same_as_example:
            shutil.copyfile(p, app_paths.programs_dir() / p.name)
            copied.append(f"workspaces/{p.name} -> programs/")
    for line in copied or ["nothing to import"]:
        log("  " + line)
    return copied


def _speech_check(ctx):
    """Synthesise (never play) one phrase with the offline English voice, when Piper is available."""
    try:
        import piper  # noqa: F401
    except ImportError:
        return ("offline English voice (piper not installed)", None)
    from mycobot_studio.speech.text_to_speech import _voice_path
    voice = ctx.speech.cfg["piper_voice"]
    if not Path(_voice_path(voice)).exists():
        return (f"offline English voice ({voice}.onnx not bundled)", None)
    try:
        wav = ctx.speech._piper_wav("self test")
        return ("offline English voice", Path(wav).stat().st_size > 1000)
    except Exception as e:
        return (f"offline English voice: {e}", False)


def _self_test(args):
    """Boot the real app on a spare port with the simulated arm and exercise the main endpoints."""
    import logging
    import tempfile
    from werkzeug.serving import make_server

    from mycobot_studio.server import StudioContext, create_app

    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    if not args.data_dir:
        app_paths.set_user_data_dir(tempfile.mkdtemp(prefix="mycobot-studio-selftest-"))
    ctx = StudioContext(model=args.model, enable_speech=False)
    srv = make_server("127.0.0.1", 0, create_app(ctx), threaded=True)
    port = srv.server_port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    def get(path, data=None):
        req = urllib.request.Request(base + path, data=None if data is None else json.dumps(data).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read()
            return json.loads(raw) if r.headers.get_content_type() == "application/json" else raw

    checks = []
    try:
        checks.append(("page", b"studio_blocks.js" in get("/")))
        checks.append(("blockly vendored", len(get("/static/vendor/blockly/blockly.min.js")) > 100_000))
        profiles = get("/api/profiles")
        checks.append(("profiles", len(profiles["profiles"]) >= 4))
        checks.append(("connect simulated", get("/api/connect", {"port": "SIMULATED"})["ok"]))
        get("/api/cmd", {"name": "send_angles", "args": [[1, 2, 3, 4, 5, 6], 50]})
        checks.append(("move", get("/api/status")["robot"]["angles"][:2] == [1.0, 2.0]))
        get("/api/run", {"code": "mc.grip()\nmc.release()\nmc.sync_send_angles(HOME_POSE, 40)\nprint('selftest ok')"})
        ctx.runner.wait(5)
        checks.append(("program", any("selftest ok" in e["msg"] for e in get("/api/log?since=0"))))
        checks.append(("examples", "cubes_red_x4" in get("/api/workspaces")))
        checks.append(("switch model", get("/api/profile", {"id": "mypalletizer260_m5"})["joint_count"] == 4))
    except Exception as e:
        checks.append((f"exception: {e}", False))
    finally:
        srv.shutdown()
        ctx.close()
    checks.append(_speech_check(ctx))
    for name, ok in checks:
        print(f"[{'SKIP' if ok is None else 'PASS' if ok else 'FAIL'}] {name}")
    ok = all(ok is not False for _, ok in checks)
    print("SELF-TEST " + ("PASSED" if ok else "FAILED"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mycobot-studio", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    ap.add_argument("--host", default="127.0.0.1", help="interface to listen on (default 127.0.0.1 = this PC only)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"HTTP port (default {DEFAULT_PORT})")
    ap.add_argument("--model", default=None, help="robot model id (see --list-models); default: last used, else mycobot280_m5")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    ap.add_argument("--data-dir", default=None, help="user data folder (default: per-OS app data folder)")
    ap.add_argument("--list-models", action="store_true", help="print the robot models and exit")
    ap.add_argument("--import-settings", metavar="DIR", help="import settings from a Studio 1.x folder and exit")
    ap.add_argument("--self-test", action="store_true", help="run a quick check with the simulated arm and exit")
    args = ap.parse_args(argv)

    if args.data_dir:
        app_paths.set_user_data_dir(args.data_dir)

    if args.list_models:
        from mycobot_studio.robot import load_profiles
        for p in load_profiles(app_paths.user_subdir("profiles")).values():
            tag = "" if p.verified else "  (not yet verified on hardware)"
            print(f"{p.id:22} {p.name:30} {p.driver:16} {p.default_baud} baud{tag}")
        return 0
    if args.import_settings:
        print(f"Importing into {app_paths.user_data_dir()}")
        import_settings(args.import_settings)
        return 0
    if args.self_test:
        sys.exit(_self_test(args))

    url_host = "127.0.0.1" if args.host in ("0.0.0.0", "") else args.host
    url = f"http://{url_host}:{args.port}"
    if not _port_free(args.host, args.port):
        if _studio_already_running(url_host, args.port):
            print(f"{APP_NAME} is already running at {url}; opening it.")
            if not args.no_browser:
                webbrowser.open(url)
            return 0
        print(f"Port {args.port} is used by another program; start with --port <other port>.", file=sys.stderr)
        return 2

    import logging
    from werkzeug.serving import make_server

    from mycobot_studio.server import StudioContext, create_app
    from mycobot_studio.vision import MODES

    logging.getLogger("werkzeug").setLevel(logging.WARNING)  # the status poll would flood the console
    ctx = StudioContext(model=args.model)
    srv = make_server(args.host, args.port, create_app(ctx), threaded=True)
    ctx.shutdown_hook = srv.shutdown
    ctx.log(f"{APP_NAME} {__version__} on {url}  (model: {ctx.arm.profile.name}; vision modes: {', '.join(MODES)})")
    ctx.log(f"Settings and saved programs: {app_paths.user_data_dir()}")
    if not args.no_browser:
        threading.Thread(target=lambda: (time.sleep(1.0), webbrowser.open(url)), daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        ctx.close()
    print(f"{APP_NAME} stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
