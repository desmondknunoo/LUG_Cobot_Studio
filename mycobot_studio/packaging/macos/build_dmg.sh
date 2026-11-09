#!/usr/bin/env bash
# Build "myCobot Studio.app" and a .dmg. Runs on macOS only (hdiutil / the .app bundle format);
# on other systems use the GitHub Actions workflow, whose macos runner calls this script.
#
#   bash packaging/macos/build_dmg.sh
#   PYTHON=python3.12 bash packaging/macos/build_dmg.sh
#
# Output: dist/myCobotStudio-<version>-macos-<arch>.dmg (unsigned: first launch with right-click > Open,
# or sign + notarize with your Developer ID; see README "macOS").
set -euo pipefail

if [ "$(uname -s)" != "Darwin" ]; then
  echo "build_dmg.sh must run on macOS (use the GitHub Actions workflow from Windows/Linux)." >&2
  exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
PYTHON="${PYTHON:-python3}"
VENV="${VENV:-$ROOT/.venv-build}"
export PIP_DEFAULT_TIMEOUT="${PIP_DEFAULT_TIMEOUT:-60}" PIP_PROGRESS_BAR=off

[ -x "$VENV/bin/python" ] || "$PYTHON" -m venv "$VENV"
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r requirements-build.txt
"$VENV/bin/python" -m pip install -q "piper-tts" || echo "piper-tts not installable here: building without offline speech"

VERSION="$("$VENV/bin/python" -c 'import mycobot_studio; print(mycobot_studio.__version__)')"
ARCH="$(uname -m)"
echo "== myCobot Studio $VERSION (.dmg for $ARCH)"

"$VENV/bin/python" packaging/icons/make_icons.py
[ "${SKIP_TESTS:-0}" = "1" ] || "$VENV/bin/python" -m pytest -q -p no:cacheprovider

rm -rf build dist/myCobotStudio "dist/myCobot Studio.app"
"$VENV/bin/python" -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging/pyinstaller/mycobot_studio.spec

APP="dist/myCobot Studio.app"
echo "== self-test of the built app"
"$APP/Contents/MacOS/myCobotStudio" --self-test

# Ad-hoc signature so Gatekeeper reports "unidentified developer" instead of "damaged".
codesign --force --deep --sign - "$APP" || true

DMG="dist/myCobotStudio-${VERSION}-macos-${ARCH}.dmg"
STAGE="$(mktemp -d)"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
rm -f "$DMG"
if command -v create-dmg >/dev/null 2>&1; then
  create-dmg --volname "myCobot Studio" --app-drop-link 450 180 --icon "myCobot Studio.app" 150 180 \
    --window-size 600 380 "$DMG" "$STAGE/myCobot Studio.app" || hdiutil create -volname "myCobot Studio" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
else
  hdiutil create -volname "myCobot Studio" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
fi
rm -rf "$STAGE"
echo "== built $DMG"
