# Building the installers

All three packages wrap the same PyInstaller one-folder build (`packaging/pyinstaller/mycobot_studio.spec`).

## Why PyInstaller

- It is the most mature freezer for this dependency set. It has maintained hooks for OpenCV, NumPy and onnxruntime, and it works on Windows, Linux and macOS from one spec.
- Briefcase wants its own project template and app-store style packaging, which is a poor fit for a Flask server plus native wheels.
- Nuitka compiles to C. That needs a C compiler on every build machine and takes much longer, for no benefit to an app that mostly waits on a serial port and a camera.
- One-folder rather than one-file: a one-file build unpacks about 300 MB to a temp folder on every start.

## Windows (.exe installer + portable zip)

```bash
powershell -ExecutionPolicy Bypass -File packaging\windows\build_windows.ps1
```

The script makes the icons, runs the tests, freezes the app into `dist\myCobotStudio\`, and runs `myCobotStudio.exe --self-test` against the simulated arm. It then writes `dist\myCobotStudio-<ver>-windows-x64-portable.zip` and, when Inno Setup 6 is installed, `dist\myCobotStudio-<ver>-windows-x64-setup.exe`.

Install Inno Setup without admin rights:

```bash
winget install JRSoftware.InnoSetup --scope user
```

Options: `-Python "py -3.12"` picks the interpreter, `-SkipTests` skips the tests, and `-SkipInstaller` builds only the zip.

## Linux (.deb)

```bash
bash packaging/linux/build_deb.sh
```

It needs `python3-venv` and `dpkg-dev`, but not fpm or root. The script builds in a venv under `~/.cache` and writes `dist/mycobot-studio_<ver>_<arch>.deb`. The package installs to `/opt/mycobot-studio` with `/usr/bin/mycobot-studio`, a `.desktop` entry and an icon.

From Windows, build inside WSL:

```bash
wsl -d Ubuntu -- bash -lc "cd /mnt/c/Users/AiUser1/Desktop/myCobot_Studio/mycobot_studio && bash packaging/linux/build_deb.sh"
```

A .deb built on Ubuntu 24.04 needs glibc 2.39 or newer. CI builds on Ubuntu 22.04 so the package also runs on 22.04.

## macOS (.app + .dmg)

```bash
bash packaging/macos/build_dmg.sh
```

This only runs on macOS, because `hdiutil` and `.app` bundles exist only there. It writes `dist/myCobotStudio-<ver>-macos-<arch>.dmg`. The app gets an ad-hoc signature. For distribution, sign it with a Developer ID and notarize it with `xcrun notarytool`. `create-dmg` (Homebrew) gives a nicer window; otherwise `hdiutil` is used.

## GitHub Actions

`.github/workflows/build.yml` runs a three-way matrix on every push and pull request:

| Runner | Output |
|---|---|
| `windows-latest` | setup.exe and portable zip |
| `ubuntu-22.04` | .deb |
| `macos-14` (Apple silicon) | .dmg |

Each job installs `requirements-build.txt` on Python 3.12, fetches the Piper voice, runs the platform script (tests and self-test included) and uploads the packages as artifacts. Pushing a tag such as `v2.0.0` also creates a GitHub release with all three packages attached.

For an Intel Mac build, add a matrix entry with an Intel macOS runner label that your GitHub plan offers.

## Large assets

`scripts/fetch_assets.py` downloads the Piper English voice into `mycobot_studio/resources/voices/`. Add `--twi` to also download the MMS Twi voice. The voices are kept out of git (see `.gitignore`).

The MMS voice is CC BY-NC 4.0. It is left out of builds unless you set `MYCOBOT_BUNDLE_MMS=1`.

## Versioning

The version lives in `mycobot_studio/__init__.py` (`__version__`). `pyproject.toml`, the installer names and the macOS bundle all read it from there. Record each release in `CHANGELOG.md`.
