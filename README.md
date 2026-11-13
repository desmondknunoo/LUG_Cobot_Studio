# LUG Cobot Studio: setting it up on another computer

LUG Cobot Studio is a browser workspace for programming and jogging Elephant Robotics arms. It includes Blockly, Python and JSON views, AiKit camera picking, and optional English and Twi speech.

The Python and JSON editors highlight syntax. In JSON, **Tree view** lets you expand nested program data. Use **Dark mode** in the toolbar to switch the workspace theme.

It was built and tested on a **myCobot 280 M5** with the AiKit (suction pump, USB camera, board with two ArUco markers, bins A–D). This guide covers moving it to a computer with a **myCobot 320 M5** and an **ultraArm P340**.

## Repository layout

```
README.md            this file
mycobot_studio/      the whole app: run everything from inside this folder
  server.py          starts Studio
  requirements.txt   Python packages to install
  static/            the web GUI and the blocks
  workspaces/        saved block programs (cubes, cards, QR, picture cards)
  examples/          the same examples as HTTP and stand-alone Python, plus the recognition walkthrough
  models/            picture-card references and local model storage
  mycobot_studio/    robot profiles for each arm model
  docs/              ROBOT_PROFILES.md and other notes
```

For optional YOLOv5 and speech assets, see the [app README](mycobot_studio/README.md).

## 1. Install

1. Clone this repository or download and extract its source ZIP.
2. Install **Python 3.11** from python.org or run `winget install --id Python.Python.3.11 --exact`.
3. Plug in each arm by USB. If it does not appear as a COM port in Device Manager, install the CH9102 or CH340 USB serial driver from Elephant Robotics or the chip maker.

Only one program can use an arm's COM port and the camera at a time. Close myStudio, AiKit_UI and any other copy of Studio first.

## 2. Start Studio

```powershell
.\start.bat
```

Run this from the `mycobot_studio` folder. The first launch installs dependencies in a project-local virtual environment. The browser opens at http://127.0.0.1:8770. A second launch reopens the running LUG instance. If another app occupies the port, use `.\start.bat --port 8771`.

In the top bar:

1. Choose the arm model: **myCobot 320 M5**, **myCobot 320 M5 + camera** (if a USB camera is fitted) or **ultraArm P340**.
2. Choose its COM port and the baud rate (115200 for both).
3. Click **Connect**. The ultraArm homes itself on connect, so keep the space around it clear.

To use both arms, connect one at a time and switch models from the dropdown.

## 3. What works on each arm

| Feature | myCobot 280 M5 | myCobot 320 M5 | ultraArm P340 |
|---|---|---|---|
| Jog, poses, motion blocks | tested | should work | should work (3 axes: X Y Z) |
| Suction pump | tested, pins 2 + 5 | pins 1 + 2 are a guess, check wiring | `set_gpio_state` |
| Gripper | yes | yes | yes |
| Camera picking (cubes, cards, QR, pictures) | tested and calibrated | needs pick poses and calibration | needs pick poses and calibration |
| QR link reader (camera only) | works | works | works |
| Speech (English, Twi) | works | works | works |

The 320 and ultraArm profiles show a "not yet verified" banner until you confirm them.

Blocks always send six values. Studio trims them to three for the ultraArm, so joints and axes 4–6 are ignored there.

## 4. Fix the 320's pump pins if needed

If **Pump on** does nothing on the 320, find which base outputs your pump uses, then create this file:

`%APPDATA%\myCobot Studio\profiles\mycobot320_m5.json`

```json
{
  "id": "mycobot320_m5",
  "end_effectors": { "suction_pump": { "pins": [1, 2] } },
  "verified": true
}
```

Change `[1, 2]` to your pins and restart Studio. Only the fields you list are changed.

## 5. Set up camera picking on a new arm

Only the 280 M5 ships with AiKit pick positions. For the 320 or the ultraArm, teach them once:

1. Connect the arm, place the AiKit board and camera, and jog the arm with the jog panel.
2. Note the joint angles (or coordinates) for each of these positions:
   - **observe**: the arm is fully out of the camera's view.
   - **grab**: above the middle of the board, the start of every pick.
   - **carry**: lifted, used while moving to a bin. The nozzle must stay away from the arm's body.
   - **drop positions** above bins D, C, A and B, in that order.
3. Put them in an `aikit` section of a profile file in the same folder as step 4: `mycobot320_m5_camera.json` for a 320 with a camera, or `ultraarm_p340.json`. Select **myCobot 320 M5 + camera** in the dropdown, not the plain 320, which hides the camera. The field list and an example are in `mycobot_studio/docs/ROBOT_PROFILES.md`. Restart Studio.
4. Make sure both ArUco markers on the board are in the camera view. Studio calibrates on them by itself when vision starts and logs "Camera calibrated".
5. Put one cube on the board and click **Dry run**. The arm moves above the cube without picking.
6. If the nozzle is off target, hold the nozzle over the cube and click **Teach offset from pump**.
7. Repeat until Dry run lands on the cube, then try **Pick once**.

Do not reuse the 280's calibration numbers. Every arm and camera mount needs its own. Each successful pick adds a calibration point, so accuracy improves with use.

Picking rules built into Studio, kept for every arm:

- Lift straight up before moving sideways, so a held cube does not knock others over.
- Carry with the arm turned to the side, so it does not hide the board from the camera.
- Cards are flat, so card picks go down to the board. Cube picks stop at cube height.

## 6. Example programs

Open them from the **saved programs** dropdown. They are grouped as:

- **Cubes**: one colour (red, blue, green, yellow) or mixed, each colour to its own bin.
- **Cards**: shapes (circle, square, triangle, etc.), flat cards.
- **QR cubes**: ArUco-id cubes and real QR codes.
- **Picture cards + speech**: recognises the picture, says its name, then sorts it into bin A–D.

The same examples exist as HTTP and stand-alone Python under `examples/`. Close Studio before running a Python example, because it needs the COM port and the camera. Pass the arm and port as options:

```bash
.\.venv-lug\Scripts\python.exe examples/example_python/cubes/cubes_mixed.py --model mycobot320_m5 --port COM4
```

`--list-models` prints every model id, and `--port SIMULATED` does a dry run without an arm.

## 7. Speech

The Speech panel sets the language and whether each pick is announced before it happens.

- **English**: Piper, offline.
- **Twi**: Choose Nano-twi, Stable Twi, Meta MMS or GhanaNLP Khaya under **Speech → Twi voice**. See the [speech setup](mycobot_studio/docs/USER_GUIDE.md) for offline voices.
- **Other Ghanaian languages**: GhanaNLP Khaya, online. Paste your API key in the Speech panel.

## 8. Teach new picture cards

Put a single card in the camera zone, type its name, choose its bin and click **Learn card**. The picture is saved under `models/cards/<bin>/` and recognised from then on. No training step is needed.

How recognition works is explained step by step in `examples/images/how_recognition_works.py` and `examples/images/recognition_pipeline.json`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `py` not found, or Python 3.11 is unavailable | Install Python 3.11 with the Windows Python launcher and run `start.bat` again. |
| COM port "Access denied" / PermissionError | Another program has the port open. Close it and reconnect. |
| "Camera could not be opened" | Another program or a second Studio has the camera. Close it and click **Camera** again. |
| Arm picks in the wrong place | Check both ArUco markers are visible and not moved, then use **Dry run** and **Teach offset from pump**. |
| QR codes not detected | Turn the AiKit light off. Glare hides the code. |
| No sound | Check the Windows output device. Speech is optional and Studio keeps working without it. |
