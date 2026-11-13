# myCobot Studio user guide

The README covers installing and the basic workflow. This guide covers the AiKit examples, speech, QR codes, the HTTP API and the command-line tools. Commands use `mycobot-studio` (installed app or `pip install -e .`). From a source checkout on Windows you can use `py -3.13 -m mycobot_studio` instead.

## Pick-all examples (colour and shape recognition, pick and drop)

Three ways to run the same thing, all using the calibration in your user folder's `vision/<model>.json`:

| | How | Choosing the bin |
|---|---|---|
| **Blocks** | *saved programs…* (grouped) → **Cubes**: `cubes_red_x4`, `cubes_blue_x4`, `cubes_green_x4`, `cubes_yellow_x4`, `cubes_mixed` · **Cards**: `cards_circles`, `cards_squares`, `cards_triangles`, `cards_rectangles`, `cards_mixed` · **QR cubes**: `qr_id1` … `qr_id4`, `qr_mixed` → ▶ Run | the **bin** dropdown on the "AiKit: pick all …" block |
| **HTTP** (Studio running) | `examples\cubes\pick_cubes_http.ps1 -Colour red -Bin A` · `examples\cards\pick_cards_http.ps1 -Shape triangle -Bin B` · `examples\qr\pick_qr_http.ps1 -Id 2 -Bin D` (curl lines inside each) | `-Bin` / `"bin"` |
| **Python** (Studio stopped) | `python examples/cubes/pick_cubes.py red --bin A` · `python examples/cards/pick_cards.py triangle --bin B` · `python examples/qr/pick_qr.py 2 --bin D`, or `mycobot-studio-pick --colour red --bin A` | `--bin` |

Each run keeps picking until no matching object has been seen for 6 s; "x4" just means put four of that kind on the board. Cubes pick at `pick_z` 117, flat cards at 79. QR cubes are the kit's cubes carrying ArUco markers, binned 1→A, 2→B, 3→C, 4→D. By-shape bins are circle→D, square→C, rectangle→A, triangle→B. The vision panel also has a **bin** dropdown for the Pick once / Auto pick buttons.

`python scripts/generate_example_programs.py` regenerates the example block programs in `mycobot_studio/resources/example_programs/`.

## Picture cards and speech

Image mode recognises the kit's picture cards by SIFT keypoints against `mycobot_studio/resources/picture_cards/<bin>/<name>.jpeg`: 31 references from the samples, such as plastic bottle, newspaper, light stick, gas tank, shrimp, tomatoes, flowerpot and cup. Add your own cards as cropped photos there.

Every pick in every mode is announced out loud before the arm moves ("red cube", "triangle card", "QR cube number 2", "tomatoes"):

- **English** is spoken offline by Piper with the `en_US-lessac-medium` ONNX voice.
- **Twi** has a voice selector under **Speech → Twi voice**. Choose **Nano-twi** for offline Asante Twi, **Stable Twi** for its offline `twi-6` voice, or **Meta MMS** to use the previous offline voice. The local word list `twi_phrases` in `speech.json` maps common announcements such as “red cube” to “kɔkɔɔ”. You can also type full Twi sentences into the Speech panel or a *say* block.
- **Ewe, Ga, Dagbani, Hausa** and the **GhanaNLP Khaya** Twi voice use GhanaNLP's API. Paste your key in the Speech panel to enable online translation and speech.

To try an offline Twi voice, follow the [model and runtime setup](../README.md#from-source-any-os-python-310-to-313), restart Studio, then select the voice under **Speech**. Type “Akwaaba! Yɛawie.” and press **Say** to hear it. Enable **Announce picks** to use the same voice for colour and object names. A voice marked **setup required** is missing its runtime or model files.

Playback uses winsound on Windows, `afplay` on macOS and `paplay`, `aplay` or `ffplay` on Linux.

Blocks: *say*, *speech language*, *recognise … with the camera* (camera only), *pick all picture cards showing …*. Programs: `images_mixed`, `images_recognise_speak`, `images_speak_twi_then_pick`. Scripts: `examples/images/pick_images.py [name] [--language tw]`, `recognise_and_speak.py`, `pick_images_http.ps1`.

## QR codes (camera only, the arm never moves)

Use the *read QR code text* block with *open … in the browser if it is a link* (program `qr_open_link`), call `GET /api/qr?timeout=5&open=1`, or run `python examples/qr/qr_reader.py`. The script watches continuously and opens each new link once; it takes `--once` and `--no-open`. Real QR codes also work for picking: the decoded text picks the bin (A–D or 1–4).

## Example programs

These ship with Studio and appear under *saved programs…*. Run them in this order:

| Program | What it does | Needs |
|---|---|---|
| `example_1_wave_and_led` | zero pose, waves joint 1 and 6 with LED colours, ends in the observe pose | arm connected, nothing nearby |
| `example_2_pump_test_by_hand` | LED turns green, pump on 5 s, LED red, pump off; no arm motion | hold a cube to the cup when the LED is green |
| `example_3_pick_and_drop_left` | picks at X 160 / Y 0 (board centre) and drops 60 mm to the left | a cube on the board centre |
| `example_4_camera_pick_led` | observe pose, one colour pick, LED lights in the cube's colour | AiKit board with markers, one coloured cube |
| `example_5_pick_by_joint_angles` | pick-and-place using four taught joint poses only (no camera, no coordinates) | re-teach the four poses with **+ current pose** before the first run |
| `gripper_320_grab_and_drop` | myCobot 320 M5: open the gripper, close it on the object, carry it to the drop pose, open it again (5 times) | an object to pick, the poses taught for your table |
| `gripper_ultraarm_grab_and_drop` | ultraArm P340: close the gripper on the object, move to the drop coordinates, open it again (5 times) | an object to pick, the coordinates taught for your table |
| `tutorial_A_manual_pick_place`, `tutorial_B_colour_sorter` | the two worked examples from the [suction pump tutorial](SUCTION_PUMP_TUTORIAL.md) | see the tutorial |

The examples were written for the 280 M5. On other models check the coordinates first.

## Robots without a camera or a pump

The myCobot 320 M5 and the ultraArm P340 have a gripper but neither a suction pump nor a camera. Pick the model in the header dropdown and Studio adapts:

- The **pump** buttons and the *suction pump* block are gone; the **gripper** buttons and blocks stay.
- The **AiKit vision** panel and the whole vision toolbox category are gone, and the camera and vision endpoints answer with "this model has no camera".
- The *gripper open* / *gripper close* blocks and buttons use each arm's own values, so you do not have to remember them: the 320 opens with `set_gripper_state(0, 100, 1)` and closes with `(1, 100, 1)`, the ultraArm opens with `set_gripper_state(100, 500)` and closes with `(0, 500)`. Leave the speed field empty to use the arm's own speed.
- The **tool grip** / **tool release** blocks always work: they close and open whatever tool the model has (the pump on a 280 M5, the gripper on a 320 or ultraArm).

Both models still show the "not yet verified" banner: their profiles were written from the sample programs that came with the arms, not from Studio running on the hardware.

### myCobot 320 M5 with a camera

If a USB camera is fitted over the work area, choose **myCobot 320 M5 + camera** in the dropdown instead. It drives the same gripper with the same values, and it keeps the **AiKit vision** panel and the vision toolbox category:

- Pick the camera in the vision panel's camera list. Live view, detection, *recognise* and QR reading work straight away.
- The *vision pick* blocks and **Pick** buttons grip with the gripper (*tool grip*), but only once AiKit poses are taught for this arm. Until then a pick logs where it saw the object and the arm does not move. [ROBOT_PROFILES.md](ROBOT_PROFILES.md) shows how to teach the poses.
- Its camera offsets are saved separately from the 280 M5's, in `vision/mycobot320_m5_camera.json`.

## Vision assets and calibration

YOLOv5 needs `yolov5s.onnx` and `coco.names`. Studio looks in your user folder's `models/`, in `mycobot_studio/resources/yolo/`, and in `Desktop\AiKit_280M5_SAMPLES\scripts` or `Desktop\AI_KIT_UI\libraries\yolov5File`.

Offsets (`camera_x`, `camera_y`, `pick_z`) per mode are editable in the vision panel and saved to `vision/<model>.json`. Successful picks also add learned camera-to-arm points to that file; with enough spread-out points Studio fits the mapping from them.

## HTTP API

Everything the GUI does goes through JSON endpoints on http://127.0.0.1:8765:

| Endpoint | Purpose |
|---|---|
| `GET /api/info` | app name, version, user data folder |
| `GET /api/profiles`, `GET/POST /api/profile {"id"}` | list robot models, read or change the selected one |
| `GET /api/ports`, `POST /api/connect {"port","baud"}`, `POST /api/disconnect` | serial connection (`"port": "SIMULATED"` for the virtual arm) |
| `POST /api/cmd {"name","args"}` | one whitelisted pymycobot call, `pump_on` / `pump_off`, `grip` / `release`, `gripper_open` / `gripper_close` (the gripper ones use the model's own values and speed), or `go_pose ["zero"/"observe", speed]` |
| `GET /api/status`, `GET /api/log?since=N` | arm, vision and program state; console lines |
| `POST /api/run {"code"}`, `POST /api/stop` | run generated block code; stop everything |
| `POST /api/vision/start {"mode","auto","dry_run","target","bin"}`, `POST /api/vision/stop` | AiKit picking |
| `GET/POST /api/vision/config`, `POST /api/vision/teach {"mode"}` | offsets and teaching |
| `POST /api/camera/start`, `/stop`, `/select {"index"}`, `GET /api/cameras`, `GET /video` | camera and MJPEG stream |
| `GET /api/recognise?mode=image&timeout=10`, `GET /api/qr?timeout=5&open=1` | camera-only recognition |
| `POST /api/say {"text","lang"}`, `GET/POST /api/speech` | speech |
| `GET /api/workspaces`, `GET/PUT/DELETE /api/workspaces/<name>` | saved block programs |
| `POST /api/shutdown` | the Quit button |

## Block program environment

Generated code runs with these names: `mc` (the arm; every call checks the stop flag), `vision`, `sleep`, `print`, `say`, `set_language`, `open_link`, `looks_like_link`, `math`, and `HOME_POSE` (the selected model's observe pose). Motion blocks always produce six joint or coordinate values; Studio trims or pads them to the selected model.
