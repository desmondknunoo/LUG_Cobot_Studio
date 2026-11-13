# LUG Cobot Studio

Lancaster University Ghana's cobot programming studio brings block programming, a jog panel and AiKit pick-and-place samples into a browser workspace for Elephant Robotics arms. The Windows LUG source launcher opens http://127.0.0.1:8770. The packaged launcher uses http://127.0.0.1:8765.

It was built for the **myCobot 280 M5** and now drives other models through selectable robot profiles.

| Model | Profile id | Driver | Serial | Status |
|---|---|---|---|---|
| myCobot 280 M5 (default) | `mycobot280_m5` | `MyCobot280` | USB, 115200 | verified, AiKit picking calibrated |
| myCobot 280 Pi / Jetson Nano | `mycobot280_pi` | `MyCobot280` | `/dev/ttyAMA0`, 1000000 | not yet verified |
| myCobot 320 M5 | `mycobot320_m5` | `MyCobot320` | USB, 115200 | gripper only, no camera, not yet verified |
| myCobot 320 M5 + camera | `mycobot320_m5_camera` | `MyCobot320` | USB, 115200 | gripper and USB camera, not yet verified |
| mechArm 270 M5 | `mecharm270_m5` | `MechArm270` | USB, 115200 | not yet verified |
| myPalletizer 260 M5 | `mypalletizer260_m5` | `MyPalletizer260` | USB, 115200 | not yet verified |
| myArm 300 Pi | `myarm300_pi` | `MyArm` | `/dev/ttyAMA0`, 115200 | not yet verified |
| ultraArm P340 | `ultraarm_p340` | `ultraArm` | USB, 115200 | gripper only, no camera, not yet verified |

Pick the model in the dropdown at the top left of the GUI, or start with `--model <id>`. Joint limits come from pymycobot 3.6.8.

The **myCobot 320 M5** and the **ultraArm P340** are gripper-only arms without a camera. Their profiles follow the sample programs that came with them, so the *gripper open* / *gripper close* blocks and buttons use each arm's own values (320: `set_gripper_state(0, 100, 1)` opens and `(1, 100, 1)` closes; ultraArm: `set_gripper_state(100, 500)` opens and `(0, 500)` closes). Studio hides their suction-pump controls, the AiKit vision panel and the vision toolbox category, and the camera and vision endpoints answer with a clear message. Both are marked **not yet verified**: the profiles were written from the supplied programs, not from Studio running on the hardware.

A **myCobot 320 M5 with a camera** has its own model, **myCobot 320 M5 + camera** (`mycobot320_m5_camera`). It uses the same gripper values and shows the AiKit vision panel and vision blocks. The camera, detection, *recognise* and QR reading work at once; camera picking needs the 320's AiKit poses taught first.

Only the 280 M5 has AiKit pick poses; on the other camera-equipped models vision detects and recognises objects but does not pick until you add poses, as [docs/ROBOT_PROFILES.md](docs/ROBOT_PROFILES.md) explains.

## Install

### Windows 10/11

1. Run `myCobotStudio-<version>-windows-x64-setup.exe`. It installs for your user without an admin prompt. Choose "Install for all users" in the first dialog if you want it in Program Files.
2. Start **myCobot Studio** from the Start menu. A console window shows the log, and closing it stops Studio. The **Quit** button in the GUI does the same.
3. The arm's USB-serial chip (CH9102 or CH340) needs its driver. Windows 11 usually installs it automatically; otherwise get it from Elephant Robotics.

No installer rights? Unzip `myCobotStudio-<version>-windows-x64-portable.zip` anywhere and run `myCobotStudio.exe`.

### Ubuntu / Debian (22.04 or newer, amd64)

```bash
sudo apt install ./mycobot-studio_2.0.0_amd64.deb
```

```bash
sudo usermod -aG dialout $USER
```

Log out and back in once so the serial-port group applies. Start **myCobot Studio** from the app menu, or run `mycobot-studio` in a terminal. The arm shows up as `/dev/ttyACM0` or `/dev/ttyUSB0`.

### macOS (Apple silicon)

1. Open `myCobotStudio-<version>-macos-arm64.dmg` and drag **myCobot Studio** to Applications.
2. The build is not notarized. The first time, right-click the app, choose **Open**, then confirm.
3. Allow camera access when macOS asks. The arm appears as `/dev/cu.usbserial-…` or `/dev/cu.wchusbserial…`. Newer macOS versions include the CH340/CH9102 driver.

### From source (any OS, Python 3.10 to 3.13)

```bash
python -m pip install -e .
```

```bash
mycobot-studio
```

`python -m mycobot_studio` works too. On Windows, `start_studio.bat` runs the source tree with `py -3.13`. Speech needs `pip install piper-tts` plus the voice from `python scripts/fetch_assets.py`.

The latest picture-card recognition, Learn card and the Twi voice live in the top-level `server.py`. After cloning, fetch the voices into `models/voices/` (they are not in the repository) and start it:

```bash
py -3.11 scripts/fetch_assets.py --twi --source
.\start.bat
```

On Windows, `start.bat` installs the source app's dependencies into `.venv-lug` on first launch and opens http://127.0.0.1:8770.

For offline Twi in the source app, run `python -m pip install "sherpa-onnx>=1.12,<2" "stable-twi-tts[twi]"` using the same Python interpreter as Studio. Nano-twi needs Sherpa 1.x for its eSpeak phonemizer. Extract the Nano-twi bundle into `models/voices/twi-candidates/nano-twi` and place the Stable Twi model and its config, tokens and voice list in `models/voices/twi-candidates/stable-twi-tts`. Under **Speech → Twi voice**, choose Nano-twi or Stable Twi and try a phrase. Stable Twi uses the `twi-6` voice and its weights are licensed CC BY-NC 4.0.

The YOLOv5 model is not included either (AGPL-3.0). It is only needed for the YOLO mode: put `yolov5s.onnx` and `coco.names` in `models/`.

## First run, settings and upgrading from Studio 1.x

Your settings, AiKit calibration and saved programs live in a per-user folder that survives upgrades and uninstalls:

| OS | Folder |
|---|---|
| Windows | `%APPDATA%\myCobot Studio` |
| macOS | `~/Library/Application Support/myCobot Studio` |
| Linux | `~/.local/share/mycobot-studio` |

The folder holds `studio_settings.json` (last model, port, baud), `speech.json`, `vision/<model>.json`, `programs/`, `profiles/`, `models/` and `logs/studio.log`. Override it with `--data-dir` or the `MYCOBOT_STUDIO_HOME` environment variable.

To bring over the calibration, speech settings and your own programs from a Studio 1.x folder (the old `server.py` layout), run this once:

```bash
mycobot-studio --import-settings "path\to\old\mycobot_studio"
```

It copies `vision_config.json` to `vision/mycobot280_m5.json`, copies `speech.json`, and copies every program in `workspaces/` that differs from the shipped examples.

## Using Studio

1. **Model and connect.** Choose the robot model, pick the serial port and press **Connect**. The 280 M5 defaults to 115200 baud, exactly as before. **SIMULATED** in the port list is a virtual arm for trying programs without hardware.
2. **Jog.** Nudge joints or the tool, go to the zero or observe pose, switch the pump, gripper and LED. **+ current pose** drops the live joint angles into the workspace as a block. The rows follow the model, so the myPalletizer shows four joints and X, Y, Z, RZ.
3. **Blocks.** Drag blocks from Robot, Motion, Read, Tool, AiKit vision and Time & speech, plus the standard Logic, Loops and Math. Press **▶ Run blocks**. The generated Python appears under *Python (generated)*. The **Blocks / Python / JSON** switch next to *saved programs…* swaps the block area for a text view. **Python** shows the generated code, and you can edit it and run it with **▶ Run Python**, but that is one-way: Python edits can't be turned back into blocks, so Studio warns before your first edit and discards the edits when you switch away (use **Download** to keep a `.py`). **JSON** is the program file itself; edit it and press **Apply to blocks** to load the change back. **Save** stores a program in your user folder. The shipped examples appear under *saved programs…* and can't be deleted.
4. **AiKit vision.** Put the AiKit board with its two ArUco markers under the camera, choose colour, shape, YOLOv5, QR or picture card, then press **Pick once** or **Auto pick**. **Teach offset from pump** corrects a pick that lands off-centre. Offsets are saved per mode and per robot model.
5. **E-STOP** stops the program, the vision loop and the arm's motion. **Quit** releases the camera and the serial port and stops the server.

Only one program can hold the serial port. Disconnect in Studio before using the arm from ROS 2 or another tool, as [ROS2_SETUP.md](../ROS2_SETUP.md) describes for the WSL hand-off.

The full guide covers pick-all examples, picture cards, speech in English and Twi, QR codes, the HTTP API and the command-line tools: [docs/USER_GUIDE.md](docs/USER_GUIDE.md). The [suction pump tutorial](docs/SUCTION_PUMP_TUTORIAL.md) covers wiring, safe heights and two worked examples.

## Command line

```text
mycobot-studio [--port 8765] [--host 127.0.0.1] [--model ID] [--no-browser] [--data-dir DIR]
mycobot-studio --list-models
mycobot-studio --import-settings DIR
mycobot-studio --self-test        # boots the app with the simulated arm, checks the API, exits 0/1
mycobot-studio-pick --colour red --bin A --port COM3     # pick without the GUI (Studio stopped)
```

Starting Studio a second time just opens the browser on the running instance.

## Project layout

```text
mycobot_studio/                 Python package (python -m mycobot_studio)
  cli.py                        command line, single-instance check, self-test, settings import
  app_paths.py                  bundled resources vs. per-user data folder
  server/web_app.py             Flask routes, StudioContext (arm + vision + speech + runner)
  server/program_runner.py      runs generated block code with a stop flag
  server/event_log.py           the GUI console
  robot/robot_profiles.py       one RobotProfile per model (driver, baud, limits, tools, poses, AiKit)
  robot/arm_connection.py       thread-safe serial connection, list fitting, whitelist
  robot/end_effectors.py        pump / gripper switching per profile
  robot/simulated_arm.py        virtual arm for tests and the SIMULATED port
  robot/ultraarm_adapter.py     maps the ultraArm G-code API onto the common calls
  vision/aikit_vision.py        camera thread, colour / shape / YOLOv5 / QR / card detection, pick sequence
  speech/text_to_speech.py      Piper, MMS Twi and GhanaNLP speech
  tools/                        pick_all_objects.py, pick_in_order.py (no GUI)
  templates/studio.html         the page
  static/css, static/js         studio.css, studio_app.js, studio_blocks.js
  static/vendor/blockly         Blockly 11.2.1, so Studio works offline
  resources/                    defaults, example_programs, picture_cards, voices, yolo, icons
examples/                       pick scripts per set (cubes, cards, qr, images) and PowerShell HTTP clients
scripts/                        fetch_assets.py, generate_example_programs.py
packaging/                      pyinstaller spec, windows (Inno Setup), linux (.deb), macos (.dmg), icons
tests/                          pytest suite; arms are simulated, no serial port is opened
docs/                           user guide, robot profiles, packaging, suction pump tutorial
.github/workflows/build.yml     CI: builds .exe, .deb and .dmg; releases on v* tags
```

## Building the packages

See [docs/PACKAGING.md](docs/PACKAGING.md). In short:

```bash
powershell -ExecutionPolicy Bypass -File packaging\windows\build_windows.ps1
```

```bash
bash packaging/linux/build_deb.sh
```

```bash
bash packaging/macos/build_dmg.sh
```

The `.dmg` can only be built on macOS. From Windows or Linux, push to GitHub and the workflow builds all three packages. Pushing a `v*` tag publishes them as a release.

## Third-party components and licences

- Blockly 11.2.1 (Apache-2.0) is vendored in `static/vendor/blockly`.
- pymycobot, Flask, OpenCV, NumPy and pyserial are installed from PyPI and bundled by PyInstaller.
- The Piper voice `en_US-lessac-medium` is bundled into the installers. Check its model card on Hugging Face before redistributing the installers publicly.
- The offline Twi voice (Meta MMS-TTS Akan) is CC BY-NC 4.0, non-commercial only. It is not bundled unless you build with `MYCOBOT_BUNDLE_MMS=1`. Users can drop it into their `models/voices` folder instead.
- YOLOv5 weights (AGPL-3.0) are not bundled. Put `yolov5s.onnx` and `coco.names` in your user `models/` folder. Studio also finds them in `Desktop\AiKit_280M5_SAMPLES\scripts`.
