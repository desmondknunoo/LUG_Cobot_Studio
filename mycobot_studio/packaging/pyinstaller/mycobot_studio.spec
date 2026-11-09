# PyInstaller spec for myCobot Studio (one-folder build; the platform scripts wrap it in an installer).
#
#   python -m PyInstaller --noconfirm --clean packaging/pyinstaller/mycobot_studio.spec
#
# Output: dist/myCobotStudio/   (+ dist/myCobot Studio.app on macOS)
# Why one-folder: one-file builds unpack ~300 MB (OpenCV, onnxruntime) to a temp dir on every start.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parents[1]
PKG = ROOT / "mycobot_studio"
ICONS = ROOT / "packaging" / "icons"
IS_WIN, IS_MAC = sys.platform.startswith("win"), sys.platform == "darwin"

sys.path.insert(0, str(ROOT))
from mycobot_studio import __version__  # noqa: E402

# The web GUI, templates and shipped resources, at the same relative paths as in the source tree.
# The MMS Twi voice is CC BY-NC 4.0 (non-commercial): bundled only with MYCOBOT_BUNDLE_MMS=1.
import os  # noqa: E402
BUNDLE_MMS = os.environ.get("MYCOBOT_BUNDLE_MMS") == "1"
datas = []
for sub in ("static", "templates", "resources"):
    for f in (PKG / sub).rglob("*"):
        if not f.is_file() or "__pycache__" in f.parts or f.suffix == ".part":
            continue
        if "mms-tts-aka" in f.parts and not BUNDLE_MMS:
            continue
        datas.append((str(f), str(f.parent.relative_to(ROOT))))

hiddenimports = collect_submodules("mycobot_studio") + collect_submodules("pymycobot") + ["serial.tools.list_ports"]

# Offline speech is optional: bundle Piper / onnxruntime only when they are installed in the build env.
for optional in ("piper", "onnxruntime"):
    try:
        __import__(optional)
    except ImportError:
        print(f"[spec] {optional} not installed: building without it")
        continue
    # Skip training / model-conversion code: it needs torch or onnx and is never used at runtime.
    hiddenimports += collect_submodules(optional, filter=lambda n: ".train" not in n and ".quantization" not in n
                                        and ".transformers" not in n and ".tools" not in n)
    datas += collect_data_files(optional)

a = Analysis(
    [str(ROOT / "packaging" / "pyinstaller" / "studio_launcher.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="myCobotStudio" if not sys.platform.startswith("linux") else "mycobot-studio",
    console=not IS_MAC,            # Windows/Linux: the console window shows the log; closing it stops Studio
    icon=str(ICONS / ("mycobot_studio.ico" if IS_WIN else "mycobot_studio.png")),
    version=None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="myCobotStudio")

if IS_MAC:
    app = BUNDLE(
        coll,
        name="myCobot Studio.app",
        icon=str(ICONS / "mycobot_studio.png"),       # converted to .icns by PyInstaller (needs Pillow)
        bundle_identifier="org.mycobotstudio.app",
        info_plist={
            "CFBundleShortVersionString": __version__,
            "CFBundleVersion": __version__,
            "NSHumanReadableCopyright": "Developed by Desmond Kwame Nunoo, Emerging Technologies Centre Coordinator, Lancaster University Ghana",
            "NSCameraUsageDescription": "myCobot Studio uses the AiKit camera to find objects to pick.",
            "NSHighResolutionCapable": True,
        },
    )
