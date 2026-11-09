#!/usr/bin/env bash
# Build the Debian/Ubuntu package of myCobot Studio.
#
#   bash packaging/linux/build_deb.sh            # uses python3 (3.10-3.12 recommended)
#   PYTHON=python3.12 bash packaging/linux/build_deb.sh
#
# Steps: venv with the pinned build requirements -> unit tests -> PyInstaller one-folder build
# -> self-test of the built binary (simulated arm) -> dpkg-deb package:
#   /opt/mycobot-studio/            the frozen app
#   /usr/bin/mycobot-studio         launcher
#   /usr/share/applications/mycobot-studio.desktop, /usr/share/icons/hicolor/512x512/apps/mycobot-studio.png
# Output: dist/mycobot-studio_<version>_<arch>.deb
# Needs: python3-venv, dpkg-dev (dpkg-deb). No root needed to build.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
PYTHON="${PYTHON:-python3}"
VENV="${VENV:-$HOME/.cache/mycobot-studio-build-venv}"
# Build outside a Windows-mounted folder when run from WSL (/mnt/c is slow and has no Unix permissions).
WORK="${WORK:-$HOME/.cache/mycobot-studio-build}"
# A stalled download otherwise blocks pip forever (seen under WSL).
export PIP_DEFAULT_TIMEOUT="${PIP_DEFAULT_TIMEOUT:-60}" PIP_PROGRESS_BAR=off

if [ ! -x "$VENV/bin/python" ]; then
  "$PYTHON" -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r requirements-build.txt
"$VENV/bin/python" -m pip install -q "piper-tts" || echo "piper-tts not installable here: building without offline speech"

VERSION="$("$VENV/bin/python" -c 'import mycobot_studio; print(mycobot_studio.__version__)')"
ARCH="$(dpkg --print-architecture)"
echo "== myCobot Studio $VERSION (.deb for $ARCH)"

"$VENV/bin/python" packaging/icons/make_icons.py
if [ "${SKIP_TESTS:-0}" != "1" ]; then
  "$VENV/bin/python" -m pytest -q -p no:cacheprovider
fi

rm -rf "$WORK"
mkdir -p "$WORK"
"$VENV/bin/python" -m PyInstaller --noconfirm --clean \
  --distpath "$WORK/dist" --workpath "$WORK/build" packaging/pyinstaller/mycobot_studio.spec

echo "== self-test of the built binary"
"$WORK/dist/myCobotStudio/mycobot-studio" --self-test

PKG="$WORK/pkg"
mkdir -p "$PKG/DEBIAN" "$PKG/opt" "$PKG/usr/bin" "$PKG/usr/share/applications" \
         "$PKG/usr/share/icons/hicolor/512x512/apps" "$PKG/usr/share/doc/mycobot-studio"
cp -a "$WORK/dist/myCobotStudio" "$PKG/opt/mycobot-studio"
cat > "$PKG/usr/bin/mycobot-studio" <<'EOF'
#!/bin/sh
exec /opt/mycobot-studio/mycobot-studio "$@"
EOF
chmod 755 "$PKG/usr/bin/mycobot-studio"
install -m 644 packaging/linux/mycobot-studio.desktop "$PKG/usr/share/applications/"
install -m 644 packaging/icons/mycobot_studio.png "$PKG/usr/share/icons/hicolor/512x512/apps/mycobot-studio.png"
install -m 644 README.md CHANGELOG.md "$PKG/usr/share/doc/mycobot-studio/"

SIZE_KB="$(du -sk "$PKG" | cut -f1)"
cat > "$PKG/DEBIAN/control" <<EOF
Package: mycobot-studio
Version: $VERSION
Section: science
Priority: optional
Architecture: $ARCH
Maintainer: Desmond Kwame Nunoo <noreply@example.invalid>
Installed-Size: $SIZE_KB
Depends: libc6, libglib2.0-0
Recommends: pulseaudio-utils | alsa-utils, xdg-utils
Description: Block programming and AiKit vision for Elephant Robotics arms
 myCobot Studio is a browser-based GUI (served locally) for the myCobot 280/320,
 mechArm 270, myPalletizer 260, myArm and ultraArm: Blockly programs, a jog
 panel, and AiKit camera pick-and-place (colour, shape, YOLOv5, QR, cards).
 Add your user to the "dialout" group to access the arm's serial port.
EOF
cat > "$PKG/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q /usr/share/icons/hicolor || true
echo "myCobot Studio installed. Serial access: sudo usermod -aG dialout \$USER (then log out and in)."
EOF
chmod 755 "$PKG/DEBIAN/postinst"
find "$PKG/opt" -type d -exec chmod 755 {} +

mkdir -p "$ROOT/dist"
OUT="$ROOT/dist/mycobot-studio_${VERSION}_${ARCH}.deb"
dpkg-deb --root-owner-group --build "$PKG" "$OUT"
dpkg-deb --info "$OUT" | sed -n '1,12p'
echo "== built $OUT"
