# Robot profiles

Everything that differs between Elephant Robotics arms lives in one `RobotProfile` per model, in `mycobot_studio/robot/robot_profiles.py`. The GUI's model dropdown, `--model`, `--list-models` and `GET /api/profiles` all read the same list.

## What a profile holds

| Field | Meaning | 280 M5 value |
|---|---|---|
| `id`, `name` | dropdown key and label | `mycobot280_m5`, "myCobot 280 M5" |
| `driver` | pymycobot class, or `ultraArm` (adapter) | `MyCobot280` |
| `default_baud`, `baud_options` | serial speed | 115200, [115200, 1000000] |
| `default_port`, `port_hint` | preselected port, regex on the port description | "", `CH9102\|CH340\|CP210\|USB\|ACM` |
| `joint_count`, `angle_min`, `angle_max` | joints and limits (degrees) | 6, pymycobot limits |
| `coord_axes`, `coord_min`, `coord_max` | tool axes and limits | X Y Z RX RY RZ |
| `poses` | named joint poses; `zero` and `observe` drive the jog buttons and the *go to pose* block | AiKit observe pose |
| `end_effectors` | `suction_pump` and `gripper` and how they are switched | pump on base pins 2 + 5, LOW = on |
| `default_tool` | which tool the *tool grip* / *tool release* blocks drive: `suction_pump` or `gripper`. Empty means the pump when the profile has one, else the gripper | "" (pump) |
| `has_camera` | false hides the AiKit vision panel and the vision toolbox category, and makes the camera and vision endpoints answer "this model has no camera" | true |
| `has_led` | shows the LED picker | true |
| `aikit` | pick geometry: observe / grab / carry poses, tool orientation, approach height, drop zones A–D | tuned on a real kit |
| `verified` | false shows a "not yet verified" banner | true |

Joint and coordinate limits are copied from pymycobot 3.6.8 (`pymycobot/error.py`), which also rejects out-of-range commands.

Suction pump types:

- `basic_output`: `set_basic_output(pin, level)` on each pin; `active_low` means 0 = on. Used by the M5 bases.
- `rpi_gpio`: Raspberry Pi GPIO pins via `RPi.GPIO`, for the Pi editions. Only works when Studio runs on the arm's own Pi.
- `gpio_state`: `set_gpio_state(on/off)`, for the ultraArm.

Gripper types (the `gripper` entry of `end_effectors`):

| Key | Meaning | 280 M5 | myCobot 320 | ultraArm |
|---|---|---|---|---|
| `open` | value that opens the gripper | – (1 = close is the driver default) | 0 | 100 |
| `close` | value that closes the gripper | – | 1 | 0 |
| `speed` | default gripper speed when the caller gives none | 70 | 100 | 500 |
| `mode` | `set_gripper_mode` sent once after connecting | – | 0 (transparent) | – |
| `gripper_type` | third argument of `set_gripper_state` | – | 1 (adaptive) | – |
| `value_control` | false hides the raw *gripper to … %* block | – | false | – |

The *gripper open* / *gripper close* blocks and the GUI buttons always use these values, so one program runs on every model. The raw `set_gripper_state` / `set_gripper_value` calls stay untouched for scripts that drive the driver directly.

## How models differ in practice

- **Joint and axis counts.** Motion blocks always carry six values. Studio trims them for the myPalletizer (4 joints; coordinates X Y Z RZ, taken from X Y Z and RZ) and the ultraArm (3), and pads with 0 for the 7-joint myArm.
- **The myPalletizer's `send_coords`** takes no linear/angular mode; Studio drops that argument.
- **The ultraArm** uses a G-code API (`set_angles`, `get_angles_info`, `go_zero`). `UltraArmAdapter` maps the common calls onto it and homes the arm on connect.
- **Gripper-only models.** The myCobot 320 M5 and the ultraArm P340 have no suction pump and no camera. Their profiles carry only a `gripper`, `has_camera` is false, and Studio hides the pump buttons, the AiKit vision panel and the vision toolbox category. The camera and vision endpoints then answer with a clear message instead of failing on a missing device.
- **myCobot 320 M5 with a camera.** Choose **myCobot 320 M5 + camera** (`mycobot320_m5_camera`) when a USB camera is fitted over the work area. It drives the same electric gripper as the plain 320 (the *tool grip* / *tool release* blocks close and open it) and shows the AiKit vision panel. The camera, detection, *recognise* and QR reading work straight away. Picking from the camera needs AiKit poses taught for this arm (see below); until then a vision pick logs where it saw the object and leaves the arm still. Its camera offsets are kept in their own `vision/mycobot320_m5_camera.json`.
- **Commands a model does not have** answer "not supported by the <model>" instead of crashing.

## Adding or overriding a profile without changing code

Drop a JSON file into the `profiles/` folder of your user data folder (`%APPDATA%\myCobot Studio\profiles` on Windows). A file whose `id` (or file name) matches a built-in profile is merged over it, so you only list what changes. Any other id adds a new model. Restart Studio afterwards.

Fit a suction pump to the myCobot 320 and mark it verified:

```json
{
  "id": "mycobot320_m5",
  "end_effectors": { "suction_pump": { "type": "basic_output", "pins": [1, 2], "active_low": true } },
  "default_tool": "suction_pump",
  "verified": true
}
```

Give a model a camera it does not have (or take one away):

```json
{
  "id": "mycobot320_m5",
  "has_camera": false,
  "verified": true
}
```

`verified` only means "Studio has been run on this arm's hardware". Leave it false until you have actually driven the model.

## Teaching AiKit poses for another model

For the myCobot 320 M5 with a camera, save the JSON below as `profiles/mycobot320_m5_camera.json` and replace each placeholder with angles and coordinates read from your own arm. `tool_rpy` is the gripper pointing straight down, and `approach_z` must clear the objects with the open gripper.

Only the 280 M5 ships with AiKit geometry. For another arm, jog it to each position, read the angles or coordinates from the jog panel, and add an `aikit` section to its profile JSON. Start from the 280 M5 structure:

```json
{
  "id": "mecharm270_m5",
  "poses": { "observe": [0, 30, -30, 0, 60, 0] },
  "aikit": {
    "observe_pose": [0, 30, -30, 0, 60, 0],
    "grab_pose": [0, 10, -20, 0, 70, 0],
    "tool_rpy": [180, 0, 0],
    "approach_z": 160,
    "carry_pose": [null, 0, -30, 0, 60, null],
    "carry_side": 50,
    "drop_coords": [[120, -130, 180, 180, 0, 0], [220, -120, 180, 180, 0, 0], [110, 170, 180, 180, 0, 0], [0, 170, 180, 180, 0, 0]]
  }
}
```

The numbers above are placeholders, not tested values. The fields mean:

- `observe_pose`: joint angles that keep the arm out of the camera's view.
- `grab_pose`: joint angles above the work area, the start of every pick.
- `tool_rpy`: tool orientation with the suction cup pointing straight down.
- `approach_z`: safe height above the board, in mm.
- `carry_pose`: joint angles while carrying. `null` in the first slot is replaced by ±`carry_side` towards the target bin, and `null` in the last slot keeps the current wrist angle.
- `drop_coords`: tool coordinates over bins D, C, A, B, in that order.

Then run **Dry run** in the vision panel, check where the pump stops, and use **Teach offset from pump** to fix the camera offsets for that model.
