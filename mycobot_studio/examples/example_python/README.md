# Example programs in Python

Plain-Python versions of the block programs in `examples/*.json`. Each script does what the
block program of the same name does, using the same robot / vision code and the same
calibration (`vision_config.json`) as Studio, but without the GUI.

**Stop Studio first.** Only one program can hold the serial port and the camera.

| Script | Block program | Needs |
|---|---|---|
| `example_1_wave_and_led.py` | `example_1_wave_and_led.json` | arm connected, nothing nearby |
| `example_2_pump_test_by_hand.py` | `example_2_pump_test_by_hand.json` | hold a cube to the cup when the LED is green |
| `example_3_pick_and_drop_left.py` | `example_3_pick_and_drop_left.json` | a cube on the board centre |
| `example_4_camera_pick_led.py` | `example_4_camera_pick_led.json` | AiKit board with markers, one coloured cube |
| `example_5_pick_by_joint_angles.py` | `example_5_pick_by_joint_angles.json` | re-teach the four poses at the top of the file |
| `tutorial_A_manual_pick_place.py` | `tutorial_A_manual_pick_place.json` | a cube on the board centre (`--cycles N`) |
| `tutorial_B_colour_sorter.py` | `tutorial_B_colour_sorter.json` | AiKit board with cubes (`--cubes N`) |

The pick-all programs from the subfolders are mirrored here one script per block program, with a
`--bin A|B|C|D` option in place of the block's bin dropdown:

| Folder | Scripts | Block programs |
|---|---|---|
| `cubes/` | `cubes_red_x4.py`, `cubes_blue_x4.py`, `cubes_green_x4.py`, `cubes_yellow_x4.py`, `cubes_mixed.py` | colour recognition |
| `cards/` | `cards_circles.py`, `cards_squares.py`, `cards_triangles.py`, `cards_rectangles.py`, `cards_mixed.py` | shape recognition |
| `qr/` | `qr_id1.py` … `qr_id4.py`, `qr_mixed.py`, `qr_open_link.py` (camera only, `--timeout`) | ArUco-marker cubes, QR links |
| `images/` | `images_mixed.py`, `images_recognise_speak.py` (camera + voice only), `images_speak_twi_then_pick.py` (`--language`) | picture cards + speech |

Run from the project folder:

```
py -3.13 examples\example_python\example_1_wave_and_led.py
py -3.13 examples\example_python\example_3_pick_and_drop_left.py --port COM4
py -3.13 examples\example_python\example_5_pick_by_joint_angles.py --port SIMULATED
```

Options shared by every script: `--port` (default `COM3`; `SIMULATED` runs without hardware and
prints the calls), `--model <id>`, `--baud <n>`, `--no-camera`. `-h` lists them.

`studio.py` is the shared setup. It returns `mc`, `vision` and `HOME_POSE`, the same names a block
program sees inside Studio, so the generated Python shown under *Python (generated)* in Studio can
be pasted into a script almost unchanged:

| In Studio | Here |
|---|---|
| `mc.sync_send_angles(HOME_POSE, 40)` | same |
| `mc.set_color(r, g, b)`, `mc.pump_on()`, `mc.jog_increment(j, deg, speed)` | same |
| `vision.pick('color')`, `vision.last_label()`, `vision.stop()` | same |
| `sleep(1)` | same (`from studio import sleep`) |
| `(mc.get_angles() or [0]*6)[0]` | `mc.get_angle(1)` |
| `vision.pick_all('color', 'red', None)`, `vision.read_qr(15)`, `vision.recognise('image', 20)` | same |
| `say(text)`, `set_language('tw')`, `open_link(text)` | same (`from studio import say, set_language, open_link`) |

The argument-driven wrappers next to the JSON files (`examples/cubes/pick_cubes.py`,
`pick_cards.py`, `pick_qr.py`, `pick_images.py`) cover the same ground with one script per set.
