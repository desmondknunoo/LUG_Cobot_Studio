"""Where Studio finds its bundled resources and where it keeps the user's own files.

Bundled, read-only (inside the package, or inside the PyInstaller bundle):
    mycobot_studio/static, templates, resources/{defaults,example_programs,picture_cards,voices,yolo}

Per-user, writable (survives upgrades and reinstalls):
    Windows  %APPDATA%\\myCobot Studio
    macOS    ~/Library/Application Support/myCobot Studio
    Linux    $XDG_DATA_HOME/mycobot-studio  (default ~/.local/share/mycobot-studio)
    Override with the MYCOBOT_STUDIO_HOME environment variable or `--data-dir`.

Layout of the user folder:
    studio_settings.json        last robot model, port and baud
    speech.json                 speech settings (GhanaNLP key lives here, never in the package)
    vision/<profile id>.json    AiKit camera offsets and learned calibration, one file per robot model
    programs/*.json             block programs saved from the GUI
    profiles/*.json             extra or overridden robot profiles
    models/                     optional yolov5s.onnx + coco.names, extra Piper voices
    speech_cache/, logs/
"""
import os
import shutil
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "static"
TEMPLATES_DIR = PACKAGE_DIR / "templates"
RESOURCES_DIR = PACKAGE_DIR / "resources"
DEFAULTS_DIR = RESOURCES_DIR / "defaults"
EXAMPLE_PROGRAMS_DIR = RESOURCES_DIR / "example_programs"
PICTURE_CARDS_DIR = RESOURCES_DIR / "picture_cards"
BUNDLED_VOICES_DIR = RESOURCES_DIR / "voices"
BUNDLED_YOLO_DIR = RESOURCES_DIR / "yolo"
ICONS_DIR = RESOURCES_DIR / "icons"

_user_dir_override = None


def set_user_data_dir(path):
    """Use `path` instead of the per-OS default (the --data-dir option and the tests)."""
    global _user_dir_override
    _user_dir_override = Path(path).expanduser().resolve() if path else None


def default_user_data_dir():
    env = os.environ.get("MYCOBOT_STUDIO_HOME")
    if env:
        return Path(env).expanduser()
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "myCobot Studio"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "myCobot Studio"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "mycobot-studio"


def user_data_dir():
    d = _user_dir_override or default_user_data_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d


def user_subdir(name):
    d = user_data_dir() / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def user_file(name, default_name=None):
    """Path of a per-user file; copied from resources/defaults/<default_name> the first time."""
    path = user_data_dir() / name
    if not path.exists() and default_name:
        src = DEFAULTS_DIR / default_name
        if src.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, path)
    return path


def programs_dir():
    return user_subdir("programs")


def vision_config_path(profile_id):
    """Per-model AiKit vision settings. The 280 M5 starts from the shipped calibration."""
    path = user_subdir("vision") / f"{profile_id}.json"
    if not path.exists():
        src = DEFAULTS_DIR / f"vision_{profile_id}.json"
        if src.exists():
            shutil.copyfile(src, path)
    return path


def asset_search_dirs():
    """Folders searched for optional large assets (YOLO weights, extra voices)."""
    desktop = Path.home() / "Desktop"
    return [user_subdir("models"), BUNDLED_YOLO_DIR, BUNDLED_VOICES_DIR,
            desktop / "AiKit_280M5_SAMPLES" / "scripts",
            desktop / "AI_KIT_UI" / "libraries" / "yolov5File"]


def find_asset(name):
    for d in asset_search_dirs():
        p = Path(d) / name
        if p.exists():
            return str(p)
    return None
