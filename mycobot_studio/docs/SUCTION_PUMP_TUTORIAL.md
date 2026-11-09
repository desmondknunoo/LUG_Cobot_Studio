# Using the AiKit suction pump with myCobot Studio

A beginner's tutorial for the Elephant Robotics **myCobot 280 M5** with the **AiKit** suction-pump end effector, programmed through **myCobot Studio** (the Blockly web GUI in this folder).

By the end you will be able to:

1. switch the pump on and off three different ways,
2. pick a cube up and put it down without crushing anything,
3. teach positions with the jog panel and turn them into a program,
4. run two complete programs: a manual pick-and-place loop and a camera-driven colour sorter,
5. fix the most common problems.

Both programs in this tutorial ship with Studio (in `mycobot_studio/resources/example_programs/`) and appear under *saved programs…*, so you can load them instead of building them by hand:

| Program | Saved as (in the **saved programs…** list) |
|---|---|
| Use case A – manual pick and place | `tutorial_A_manual_pick_place` |
| Use case B – colour sorter | `tutorial_B_colour_sorter` |

---

## 0. Before you start

**Hardware checklist**

- The arm is powered (the Atom LED on the wrist is lit) and the USB cable from the M5 base is plugged into the PC. On this PC the arm shows up as **COM3** (CH9102 USB-serial, 115200 baud).
- The suction pump is mounted on the flange and its ribbon cable goes to the **M5 base** (not to the Atom on the wrist).
- The AiKit board with the two ArUco markers is on the table, and the USB camera looks straight down at it.
- The space around the arm is clear. It will swing out over the board.

**Software**

Start the server and open the GUI:

```bash
py -3.13 -m mycobot_studio
```

(or double-click `start_studio.bat`, or start the installed **myCobot Studio** app). The browser opens http://127.0.0.1:8765. Use `py -3.13`, not plain `python`: the system Python is 3.8 and does not have `pymycobot`, OpenCV or Flask.

**Connect** – in the top bar choose `COM3 - USB-Enhanced-SERIAL CH9102` and press **Connect**. The badge turns green and the jog panel starts showing live joint angles and tool coordinates. If the badge says "No reply from the arm", read [Troubleshooting](#6-troubleshooting).

**Know where E-STOP is** – the red **E-STOP** button top right stops the running program, the vision loop and the arm's current motion. Keep the mouse near it the first few times you run anything.

---

## 1. How the pump is wired and switched

The AiKit pump has no "gripper" command of its own. It is just a vacuum pump and a solenoid valve driven by two **basic-output pins on the M5 base**:

| M5 base pin | Logic level | Pump |
|---|---|---|
| 2 and 5 | **LOW (0)** | **on** – pump runs, valve closed, cube is held |
| 2 and 5 | **HIGH (1)** | **off** – pump stops, valve opens, cube is released |

So "pump on" means *write 0 to pin 2 and to pin 5*, and "pump off" means *write 1 to both*. This is exactly what Elephant's sample scripts do (`AiKit_280M5_SAMPLES/scripts/aikit_color.py`):

```python
def pump_on(self):
    self.mc.set_basic_output(2, 0)
    self.mc.set_basic_output(5, 0)

def pump_off(self):
    self.mc.set_basic_output(2, 1)
    self.mc.set_basic_output(5, 1)
```

Studio wraps the same two calls (the 280 M5 profile's `suction_pump` pins `[2, 5]` in `mycobot_studio/robot/robot_profiles.py`), so you have three ways to switch the pump:

**a) The buttons.** In the jog panel press **Pump on** and **Pump off**. Use these first, with nothing under the pump, just to hear it run. Then hold a cube against the suction cup and press **Pump on**: it should stick. Press **Pump off**: it drops.

**b) The block.** In the **Tool** category drag out *suction pump [on ▾]*. It has a dropdown with `on` and `off`. This is the block you will use in every program.

**c) The generated Python.** Every block program is turned into Python and run on the server. The pump block becomes:

```python
mc.pump_on()
mc.pump_off()
```

You can see this live in the *Python (generated)* box under the workspace. If you ever want to drive a pin by hand there is also a *set base pin [2] [low ▾]* block in **Tool**; `pump on` is simply that block twice, for pins 2 and 5, set to `low`.

> **Why LOW means on:** the pump board switches on when its input is pulled to ground. Nothing to remember beyond "0 = on, 1 = off" for these two pins.

---

## 2. Safe pick height and approach

A suction cup only works if it is pressed flat onto the cube. Too high and there is no seal; too low and the arm pushes the cube into the board, stalls and may trip a servo. The sample scripts settled on these numbers for the standard AiKit cubes, and Studio's vision modes use the same ones:

| Mode | Approach height (Z) | Pick height (Z) | Note |
|---|---|---|---|
| colour cubes | 170.6 mm | **100 mm** | arm checks it reached Z ≈ 103 before the pump fires |
| shape blocks | 170.6 mm | **65.5 mm** | thinner pieces |
| YOLOv5 objects | 170.6 mm | **65 mm** | |

(Z is the height of the pump tip above the arm's base, in millimetres, as shown in the jog panel.)

The **tool orientation** must point the cup straight down. Use the three angles from the samples for every coordinate move over the board:

```
RX = 179.87    RY = -3.78    RZ = -62.75
```

The pick sequence that works, step by step:

1. **Approach from above.** Move to the pick X/Y at **Z = 170.6**, cup pointing down.
2. **Descend straight down** to the pick Z (100 for a cube). Use a *move to X Y Z…* block with path **linear** so the arm goes vertically.
3. **Pump on.**
4. **Wait about 1.5 s.** The vacuum needs time to build before you lift. If you lift immediately, the cube stays behind.
5. **Lift** back to Z = 170.6 (or higher) before moving sideways.
6. Travel to the drop point and come down to a few centimetres above the surface.
7. **Pump off**, then **wait 0.5 s** so the cube actually lets go before the arm moves away.

Two rules of thumb:

- **Never move sideways at pick height.** Go up first, then across, then down. The arm's own self-collision protection will not save the cube or the board.
- **Keep speeds modest (25–40)** for coordinate moves over the board. Faster moves overshoot and the first few millimetres of a descent are where the pump touches down.

The *move to* block has a **wait until there** checkbox (on by default). Leave it on: the program then waits for the arm to arrive before the next block runs, so the pump fires at the bottom of the descent and not halfway down.

---

## 3. Teaching positions with the jog panel

You do not need to type coordinates. Drive the arm where you want it, then capture the pose.

1. **Loosen the arm, if you like.** Press **Release servos** and move the arm by hand roughly into place, then press **Power on** to lock the servos again.
2. **Fine-tune with the jog buttons.** In the jog panel set *step* to 5 ° for joints or 10 mm for the tool, set *speed* with the slider (30–50 is comfortable), and click the **J1–J6 ±** buttons to move single joints, or the **X / Y / Z / RX / RY / RZ ±** buttons to move the tool in straight lines. The live readout at the top of the panel shows where you are.
3. **Press "+ current pose".** Studio inserts a *move joints J1…J6 speed […]* block into the workspace with the arm's current six joint angles filled in (and the jog slider's speed). Drag it into your program where that pose belongs.
4. **Repeat** for each pose: a safe pose above the work area, the pick point, the drop point.

For the small vertical moves (down onto the cube, up again) it is easier to use **coordinate** blocks: read X, Y and Z off the jog panel while the pump is sitting on the cube, then make two *move to* blocks with the same X and Y and the approach Z / pick Z from section 2.

A good habit is to teach the pick point like this:

- jog until the cup is touching the top of the cube and the cube is centred under it,
- note Z (that is your **pick Z**),
- press **Pump on**, nudge Z up by 10 mm with the jog button, and check the cube came with it,
- **Pump off**, then write the X/Y/Z into your blocks.

---

## 4. Use case A – manual pick and place, N times

**Saved program:** `tutorial_A_manual_pick_place` (pick it from the **saved programs…** list, then press **▶ Run blocks**).

**What it does.** Starting from the AiKit observe pose, it repeats three times: move to a safe pose above the board, go above the pick point, descend, pump on, wait, lift, swing to zone A, descend, pump off, wait, lift. Then it returns to the observe pose. Put a cube back on the pick point between cycles (or lower the repeat count to 1 the first time).

The pick point here is **X = 160, Y = 0** (the centre of the board as seen by the camera in colour mode) and the drop point is Elephant's **zone A** coordinate. Replace them with the values you taught in section 3.

**The blocks** (indentation shows what is inside the loop):

```
print  "manual pick and place"
go to [AiKit observe] pose  speed 40
repeat 3 times
    print  "cycle start"
    move joints  J1 18.8  J2 -7.91  J3 -54.49  J4 -23.02  J5 -0.79  J6 -14.76   speed 30   ☑ wait        ← safe pose above the board
    move to  X 160  Y 0  Z 170.6   RX 179.87  RY -3.78  RZ -62.75   speed 40  path linear  ☑ wait        ← above the pick point
    move to  X 160  Y 0  Z 100     RX 179.87  RY -3.78  RZ -62.75   speed 40  path linear  ☑ wait        ← down onto the cube
    suction pump [on]
    wait 1.5 seconds
    move to  X 160  Y 0  Z 170.6   RX 179.87  RY -3.78  RZ -62.75   speed 40  path linear  ☑ wait        ← lift
    move to  X 115.8  Y 177.3  Z 210.6   RX 178.06  RY -0.92  RZ -6.11   speed 40  path linear  ☑ wait  ← above zone A
    move to  X 115.8  Y 177.3  Z 130     RX 178.06  RY -0.92  RZ -6.11   speed 40  path linear  ☑ wait  ← down
    suction pump [off]
    wait 0.5 seconds
    move to  X 115.8  Y 177.3  Z 210.6   RX 178.06  RY -0.92  RZ -6.11   speed 40  path linear  ☑ wait  ← back up
go to [AiKit observe] pose  speed 40
print  "done"
```

Where to find each block: *print* is in **Time** (and **Text**), *go to pose* in **Robot**, *repeat* in **Loops**, *move joints* and *move to* in **Motion**, *suction pump* in **Tool**, *wait seconds* in **Time**.

**The Python Studio generates** from those blocks (shown in the *Python (generated)* box; this is what actually runs on the server):

```python
print('manual pick and place')
mc.sync_send_angles(HOME_POSE, int(40))
for count in range(3):
  print('cycle start')
  mc.sync_send_angles([18.8, -7.91, -54.49, -23.02, -0.79, -14.76], int(30))
  mc.sync_send_coords([160, 0, 170.6, 179.87, -3.78, -62.75], int(40), 1)
  mc.sync_send_coords([160, 0, 100, 179.87, -3.78, -62.75], int(40), 1)
  mc.pump_on()
  sleep(1.5)
  mc.sync_send_coords([160, 0, 170.6, 179.87, -3.78, -62.75], int(40), 1)
  mc.sync_send_coords([115.8, 177.3, 210.6, 178.06, -0.92, -6.11], int(40), 1)
  mc.sync_send_coords([115.8, 177.3, 130, 178.06, -0.92, -6.11], int(40), 1)
  mc.pump_off()
  sleep(0.5)
  mc.sync_send_coords([115.8, 177.3, 210.6, 178.06, -0.92, -6.11], int(40), 1)
mc.sync_send_angles(HOME_POSE, int(40))
print('done')
```

`HOME_POSE` is the AiKit observe pose `[0.61, 45.87, -92.37, -41.3, 2.02, 9.58]`, which keeps the arm out of the camera's view. `sync_send_*` is the "wait until there" version of each move.

**Making it yours**

- Change the **3** in *repeat* to however many cubes you have; the loop is what makes this a "do it N times" program.
- To use your own taught poses, delete the *move joints* block and drop in the one from **+ current pose**; edit X/Y/Z in the *move to* blocks.
- If the cube is not released cleanly, lower the drop Z (130 here) a little, or lengthen the 0.5 s wait.
- If you want the arm to pause so you can reset the cube, add *wait 3 seconds* at the end of the loop body.

---

## 5. Use case B – a vision-driven colour sorter

**Saved program:** `tutorial_B_colour_sorter`.

**What it does.** The *AiKit: pick one object by colour* block runs the whole sample pipeline once: move to the observe pose, find the two ArUco markers and calibrate the camera, detect the biggest red / green / blue / yellow / cyan cube, drive the pump down onto it (Z = 100), lift, drop it in that colour's zone and come back to the observe pose. The program calls it four times in a loop and prints what it picked each time.

Red goes to zone D, green to C, blue and cyan to A, yellow to B (the sample's mapping).

**The blocks:**

```
print  "colour sorter - put cubes on the AiKit board"
go to [AiKit observe] pose  speed 40
repeat 4 times
    AiKit: pick one object by [colour]
    print  ( create text with  "picked: "  [last detected label] )
    wait 1 seconds
AiKit: stop vision
go to [AiKit observe] pose  speed 40
print  "all cubes sorted"
```

*AiKit: pick one object by*, *AiKit: stop vision* and *last detected label* are in **AiKit vision**; *create text with* is in **Text** (it joins the fixed text and the label into one line for the console).

**Generated Python:**

```python
print('colour sorter - put cubes on the AiKit board')
mc.sync_send_angles(HOME_POSE, int(40))
for count in range(4):
  vision.pick('color')
  print('picked: ' + str(vision.last_label()))
  sleep(1)
vision.stop()
mc.sync_send_angles(HOME_POSE, int(40))
print('all cubes sorted')
```

**Running it**

1. Put up to four cubes on the board, not touching each other and not covering the ArUco markers.
2. Make sure the camera is on (the live view in the vision panel shows the board) and the mode dropdown there says **colour**. If the view shows the wrong camera, press **Scan** and pick the right one from the **camera** dropdown; the choice is remembered. A program can do the same with the *camera [on/off]* and *use USB camera # [n]* blocks in **AiKit vision**.
3. Load `tutorial_B_colour_sorter` and press **▶ Run blocks**. Watch the console: `Camera calibrated`, `Picking red at x=… y=… -> zone D`, `Pick #1 done`, `picked: red`, and so on.
4. Each pick waits up to three minutes for a stable detection. If the board is empty the block eventually stops with a timeout error in the console; that is harmless.

**Tuning if the pump lands off-centre.** The camera-to-arm conversion is `arm_x = camera_x + pixel_offset`, `arm_y = camera_y + pixel_offset`, so the three numbers in the vision panel (`offset x`, `y`, `pick z`) shift every pick:

| Symptom | Change | Direction |
|---|---|---|
| cup lands **behind** the cube (too close to the arm) | `offset x` | increase by 2–5 mm |
| cup lands **in front of** the cube (too far from the arm) | `offset x` | decrease |
| cup lands **left** of the cube (left as seen in the camera image) | `offset y` | increase |
| cup lands **right** of the cube (right in the camera image) | `offset y` | decrease |
| pump runs but does not touch the cube | `pick z` | lower by 1–2 mm |
| arm pushes the cube / stalls on contact | `pick z` | raise by 1–2 mm |

Change one value, press **Save** in the vision panel (it is stored in `vision/mycobot280_m5.json` in your user data folder), and try **Pick once** from the panel to check before running the whole program. The defaults are 160 / 0 / 100 for colour mode, 162 / 15 / 65.5 for shape and 150 / 10 / 65 for YOLOv5.

Note that these offsets only affect the *AiKit* blocks and the vision panel; use case A uses the plain coordinates you typed.

**Variations**

- Change the dropdown to **shape** or **YOLOv5** to sort by shape or by object class (YOLOv5 needs `yolov5s.onnx` and `coco.names` in `models/`; see the README).
- Replace *repeat 4 times* with *repeat while* **true** from **Loops** to sort until you press **■ Stop**.
- The *AiKit: start auto picking by…* block does the same loop inside the vision thread without blocking your program, so the blocks after it run immediately. Use *pick one object* when you want the program to wait for each pick.

---

## 6. Troubleshooting

**The pump runs but the cube is not lifted**

- *No seal.* The cup must sit flat on the cube's top face. Look at the cup while the arm descends; if it touches only an edge, the cube is off-centre: fix your X/Y (use case A) or `offset x` / `offset y` (use case B).
- *Cube too low.* The cup never reaches the cube. Lower `pick z` (or the pick Z in your *move to* block) 1–2 mm at a time. For colour cubes Z = 100 is the sample's value. In the *AiKit* blocks the server also waits until the arm reports it has reached `check_z` (`pick z + 3` in colour mode, equal to `pick z` in the others) before firing the pump, so if the arm cannot quite get down there the pump fires late or not at all.
- *Lifted too early.* Keep the 1.5 s wait after *pump on*. A tired pump may need 2 s.
- *Blocked cup or tubing.* Press **Pump on** and put a finger over the cup: you should feel strong suction. If not, check the silicone tube from the pump to the cup and the cable to the M5 base.
- *The pump fires and immediately releases.* Something set pins 2/5 HIGH again: look for a stray *suction pump off* or *set base pin* block, or the E-STOP log line.

**The arm does not move at all**

- *COM3 is held by another program.* Only one program can open the serial port. Close Elephant's **AI_KIT_UI**, myBlockly, myStudio, any Python window running an `aikit_*.py` sample and any serial monitor, then press **Connect** again. "No reply from the arm on COM3" or "Access is denied" in the console are the usual signs.
- *Not connected.* The badge top-left must be green with `● COM3`. Programs that call `mc.*` while disconnected fail with "Robot is not connected" in the console.
- *Servos released.* After **Release servos** the arm goes limp and ignores moves; press **Power on**.
- *Another program is still running.* The **▶ Run blocks** button is greyed out while a program runs; press **■ Stop** first.
- *The move is unreachable.* Coordinates far outside the board, or with a different RX/RY/RZ, can make the arm refuse a linear move (it just stays put). Try the same X/Y/Z with the standard orientation from section 2, or break the move into a *move joints* to a nearby taught pose plus a short *move to*.

**What E-STOP does**

Pressing the red **E-STOP** (or **■ Stop**) does three things at once: it raises a stop flag so the running block program ends at its next instruction, it stops the vision loop, and it sends the arm's `stop` command, which halts the current motion. It does **not** switch the pump off or cut servo power: a cube held by the pump stays held, which is the safe choice when the arm stops mid-air. After an E-STOP press **Pump off** yourself if you want to drop the cube, and press **Observe pose** or **Zero pose** in the jog panel to bring the arm back. The console shows `STOP pressed` and `# Program stopped`.

**Checking the pump pins directly**

In the **Tool** category use *set base pin [2] [low]* and *set base pin [5] [low]* to turn the pump on by hand, and the same two blocks with `high` to turn it off. If those work but the *suction pump* block does not, something in the program ran *pump off* right after it (look at the generated Python).

---

## Quick reference

| Action | Jog panel | Block (category) | Generated Python |
|---|---|---|---|
| pump on | **Pump on** | *suction pump [on]* (Tool) | `mc.pump_on()` |
| pump off | **Pump off** | *suction pump [off]* (Tool) | `mc.pump_off()` |
| approach height over the board | | *move to … Z 170.6* (Motion) | `mc.sync_send_coords([x, y, 170.6, 179.87, -3.78, -62.75], 40, 1)` |
| pick height, colour cube | | *move to … Z 100* (Motion) | `mc.sync_send_coords([x, y, 100, 179.87, -3.78, -62.75], 40, 1)` |
| hold before lifting | | *wait 1.5 seconds* (Time) | `sleep(1.5)` |
| pause after releasing | | *wait 0.5 seconds* (Time) | `sleep(0.5)` |
| observe pose (arm out of camera view) | **Observe pose** | *go to [AiKit observe] pose* (Robot) | `mc.sync_send_angles(HOME_POSE, 40)` |
| one camera pick | **Pick once** | *AiKit: pick one object by [colour]* (AiKit vision) | `vision.pick('color')` |
| what was picked | | *last detected label* (AiKit vision) | `vision.last_label()` |
| capture the current pose as a block | **+ current pose** | inserts *move joints …* | `mc.sync_send_angles([...], speed)` |
