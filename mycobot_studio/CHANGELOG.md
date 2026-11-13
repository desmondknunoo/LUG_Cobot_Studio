# Changelog

All notable changes to myCobot Studio. Versions follow [semantic versioning](https://semver.org).

## [Unreleased]

### Added
- **myCobot 320 M5 + camera** (`mycobot320_m5_camera`): a new robot model for a 320 M5 with its electric gripper and a USB camera. It uses the same gripper values as the plain 320, keeps the AiKit vision panel and vision blocks, and has its own camera calibration file. Detection, *recognise* and QR reading work; camera picking grips with the gripper once AiKit poses are taught for the arm. The Python gripper example accepts both 320 models.
- **Gripper-only robot models: the myCobot 320 M5 and the ultraArm P340.** Both arms have a gripper but no suction pump and no camera, and both are driven from the sample programs that came with them:
  - Robot profiles now carry `has_camera` (false for the 320 and the ultraArm) and `default_tool` (which tool the *tool grip* / *tool release* blocks drive: the pump where there is one, otherwise the gripper).
  - Every profile's gripper entry carries the arm's own open/close values, its default speed and, where needed, the gripper mode and type. The *gripper open* / *gripper close* blocks and the GUI buttons use them, so the same program runs on every model: the 320 opens with `set_gripper_state(0, 100, 1)` and closes with `(1, 100, 1)`, the ultraArm opens with `set_gripper_state(100, 500)` and closes with `(0, 500)`.
  - New **tool grip** / **tool release** blocks that drive the pump on a 280 M5 and the gripper on a 320 or ultraArm.
  - The GUI hides the suction-pump buttons, the AiKit vision panel and the vision toolbox category for a model without a camera, and the camera and vision endpoints answer with a clear message instead of failing on a missing device. A camera-less robot also starts with a starter program that has no AiKit blocks.
  - Example programs `gripper_320_grab_and_drop` and `gripper_ultraarm_grab_and_drop` (block programs and Python versions) follow the supplied grab-and-drop programs.
- **Robot model picker in the LUG Cobot Studio GUI** (`server.py` + `static/`). The header and the About dialog have a model dropdown (myCobot 280 M5, 280 Pi, 320 M5, mechArm 270, myPalletizer 260, myArm 300, ultraArm P340), backed by the profile layer in `mycobot_studio/robot/`. Switching disconnects the arm, rebuilds the jog panel for the model's joints and axes, hides tools the arm lacks, selects the model's AiKit calibration file (`vision_config_<model>.json`) and is remembered in `studio_settings.json`. `vision.py` now takes its observe / grab / carry / drop poses from the selected model; models without AiKit poses detect but do not pick. New `server.py` options `--model`, `--list-models`, `--port`.
- Python versions of every example block program in `examples/example_python/` (one script per JSON, shared `studio.py` helper with an interactive robot-model menu, `--port SIMULATED` dry runs).
- An **About** button in the header opens a dialog with the app description, version, selected robot model and credits: developed by Desmond Kwame Nunoo, Emerging Technologies Centre Coordinator, Lancaster University Ghana. The "blocks + AiKit vision" subtitle moved there from the header.
- The same author name in the Python package metadata, the Windows installer publisher, the Debian maintainer field and the macOS copyright string.
- Tests for colour detection and the give-up path (`tests/test_vision_colour.py`).
- **Robot chat** panel in both GUIs. Everything the robot says (pick announcements, "say" blocks, the Speech panel) appears as a chat bubble written in the language it was spoken, such as Twi, with the English underneath, the language and the time. Typing in the chat box makes the robot say it. If a voice is missing, the words are still shown and marked "not spoken aloud". Backed by a spoken-line log in the speech module and a new `/api/speech/said?since=n` route; the panel lives in its own `speech_chat.js` and `speech_chat.css`. Tests in `tests/test_speech_chat.py`.

### Fixed
- Green cubes were sometimes read as yellow and dropped in yellow's bin: the two hue ranges overlapped. Yellow now ends at hue 33 and green starts at 36.
- A cube that beat all 13 retry offsets was detected again at once and retried until the 15-minute timeout. It is now skipped for the rest of the run, the arm returns to the observe pose and the other cubes are picked. "Pick all" still ends normally when only skipped cubes are left.
- With two cubes of the same colour, the grab check looked at the larger one. A missed grab could then count as a success if the other cube was bigger. The check now uses the cube nearest the pick spot, as shape, QR and picture-card modes already did.

## [2.0.0] - 2026-11-09

### Added
- **Robot models.** A profile layer (`mycobot_studio/robot/robot_profiles.py`) and a model dropdown in the GUI header. Profiles: myCobot 280 M5 (default), myCobot 280 Pi / Jetson Nano, myCobot 320 M5, mechArm 270 M5, myPalletizer 260 M5, myArm 300 Pi and ultraArm P340. Each profile sets the pymycobot class, baud rate, joint and coordinate limits, pump and gripper wiring, named poses and AiKit pick geometry.
- User profile overrides: JSON files in `<user data>/profiles/` are merged over the built-in profiles or add new ones.
- The jog panel follows the model: joint and axis rows, limits line, and pump, gripper and LED buttons only where the arm has them. A banner marks profiles not yet verified on hardware.
- Per-model AiKit calibration files (`vision/<model>.json`). Models without AiKit poses detect and recognise but do not pick.
- A **SIMULATED** port that drives a virtual arm, for trying programs without hardware.
- A **Quit** button that releases the camera and the serial port and stops the server.
- Single-instance start: launching Studio again opens the browser on the running instance.
- Command-line options `--port`, `--host`, `--model`, `--data-dir`, `--list-models`, `--import-settings` and `--self-test`.
- Console scripts `mycobot-studio` and `mycobot-studio-pick`, plus `python -m mycobot_studio`.
- Packaging: a PyInstaller spec, a Windows Inno Setup installer and portable zip, a Debian package built with dpkg-deb and a `.desktop` entry, and a macOS `.app` with a `.dmg`. The GitHub Actions workflow builds all three on every push and releases them on `v*` tags.
- A pytest suite with simulated or faked arms; no test opens a serial port.
- Cross-platform audio playback (afplay on macOS; paplay, aplay or ffplay on Linux) and camera backend selection (DirectShow on Windows only).
- `scripts/fetch_assets.py` for the Piper and MMS voices. Generated application icons.

### Changed
- **New layout.** The flat `server.py`, `robot.py`, `vision.py` and `speech.py` became the `mycobot_studio` package:
  - `server/web_app.py`, `server/program_runner.py`, `server/event_log.py`
  - `robot/arm_connection.py`, `robot/robot_profiles.py`, `robot/end_effectors.py`, `robot/simulated_arm.py`, `robot/ultraarm_adapter.py`
  - `vision/aikit_vision.py`, `speech/text_to_speech.py`, `tools/pick_all_objects.py`, `tools/pick_in_order.py`
  - `templates/studio.html`, `static/css/studio.css`, `static/js/studio_app.js`, `static/js/studio_blocks.js`
- Settings, calibration, saved programs, the speech cache and logs moved from the program folder to a per-user data folder, so installed copies can write them. Shipped example programs are read-only and listed alongside your own.
- Blockly 11.2.1 is vendored, so Studio no longer needs internet access to load.
- `models/cards` became `resources/picture_cards`; voices are found in `resources/voices` or the user `models/` folder.
- The duplicated example JSON in `examples/` and `workspaces/` became a single copy in `resources/example_programs`. `examples/make_pick_examples.py` moved to `scripts/generate_example_programs.py`.
- `start.bat` became `start_studio.bat`.

### Unchanged on purpose
- The myCobot 280 M5 path: `MyCobot280(port, 115200)`, the 0.3 s settle, the `get_angles()` liveness check, the command whitelist, pump pins 2 and 5 (LOW = on), and every AiKit pose, offset and retry rule.

## [1.x] - 2026-10-29 to 2026-11-09
- The single-folder Studio for the myCobot 280 M5: Blockly blocks, jog panel, AiKit colour, shape, YOLOv5, QR and picture-card picking, Piper, MMS and GhanaNLP speech, suction pump tutorial and example programs.
