# myCobot 280 M5 — ROS 2 Jazzy simulation + control from WSL

Set up 2026-10-29 on this Windows 11 PC. Everything ROS lives inside the WSL2
distro named `Ubuntu` (Ubuntu 24.04, user `root`). GUI windows (Gazebo, RViz2)
appear on the Windows desktop through WSLg.

## What is installed

| Where | What |
|---|---|
| WSL `Ubuntu` | ROS 2 Jazzy desktop (RViz2), Gazebo Harmonic via `ros-jazzy-ros-gz`, `gz_ros2_control`, ros2_control + controllers, joint/robot state publishers, xacro, moveit_msgs, colcon, rosdep |
| WSL `Ubuntu` | `pymycobot` 4.0.7 + `pyserial` (system pip, `--break-system-packages`) |
| WSL `Ubuntu` | Workspace `~/mycobot_ws` with `MyCobot280Pi_ROS2_Package` and `elephantrobotics/mycobot_ros2` (branch `humble`) |
| Windows | `usbipd-win` (`C:\Program Files\usbipd-win\usbipd.exe`) to hand the arm's USB port to WSL |
| Windows | Portable Node.js 26 at `%LOCALAPPDATA%\Programs\node-portable\node-v26.13.0-win-x64` and the `rea-agents` CLI/MCP (see REA section) |

`~/.bashrc` in WSL already sources `/opt/ros/jazzy/setup.bash`. Source the
workspace overlay in every new shell that uses the packages:

```bash
source ~/mycobot_ws/install/setup.bash
```

## Opening a WSL shell

From PowerShell or Windows Terminal:

```bash
wsl -d Ubuntu
```

## Rebuild the workspace

```bash
cd ~/mycobot_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-select mycobot_description mycobot280_pi my_cobot_control
source install/setup.bash
```

Only these three packages are built. The rest of `mycobot_ros2` (320/320Pro/630 models,
MoveIt configs, etc.) is excluded with `COLCON_IGNORE` files because it targets Humble and is
not needed for the 280. The build was clean on Jazzy with no source changes other than the
two port/baud lines described below; `ros-jazzy-moveit-msgs` had to be installed by hand
because `my_cobot_control` declares it but the README's apt list omits it.

Local changes made to the cloned sources (re-apply if you re-clone):

- `src/mycobot280_pi/scripts/*.py` were `chmod +x` (the repo ships them non-executable, so
  `ros2 run mycobot280_pi move_mycobot.py` said "No executable found").
- `my_cobot_control/mycobot_controller.py` and `mycobot_controller_tf2.py`: serial port and
  baud come from `MYCOBOT_PORT` / `MYCOBOT_BAUD` (see section 3c).

Verified on 2026-10-29: Gazebo opens with the `mycobot_280` model, both controllers go
active, and `move_mycobot.py` drives the sim joints (`gazebo_screenshot.png`). RViz2 opens
with the 280 model plus the joint-slider GUI in mock mode (`rviz_screenshot.png`; RViz logs
"Cannot locate resource ... joint*.png" texture errors, which are cosmetic: the URDF refers
to PNG textures that the upstream repo does not ship). The real arm answered
`get_angles()` from WSL over `/dev/ttyACM0`.

## 1. Gazebo simulation (Harmonic / gz-sim)

```bash
source ~/mycobot_ws/install/setup.bash
ros2 launch mycobot280_pi mycobot.launch.py
```

Spawns the 280 in an empty world with `joint_state_broadcaster` and
`joint_trajectory_controller`. In a second shell, drive it:

```bash
source ~/mycobot_ws/install/setup.bash
ros2 run mycobot280_pi move_mycobot.py
```

Gripper variant: `ros2 launch mycobot280_pi mycobot_gripper.launch.py` and
`ros2 run mycobot280_pi move_mycobot_gripper.py [--auto]`.

Gazebo sometimes leaves processes behind. Clean up with:

```bash
killall -9 ruby gz
```

## 2. RViz2 with the 280 model (no hardware, joint sliders)

```bash
source ~/mycobot_ws/install/setup.bash
ros2 launch my_cobot_control mycobot_with_rviz.launch.py use_mock:=true
```

This starts `robot_state_publisher`, `joint_state_publisher_gui` (slider window), the
TF2 static frames and the controller node in MOCK mode, plus RViz2 with the package's
`mycobot_tf2.rviz` config. Without `use_mock:=true` the controller node tries the real
arm and falls back to MOCK if the port is missing.

## 3. Real arm from WSL (hardware controller node)

### 3a. Hand the USB port to WSL (usbipd)

The arm is the CH9102 USB-serial device, hardware id `1a86:55d4`, COM3 on Windows.
It is already **bound** (shared) once, which persists across reboots. Only one side
can hold it at a time: while it is attached to WSL, COM3 disappears from Windows and
the Windows myCobot Studio GUI cannot use it, and vice versa.

In PowerShell (no admin needed for attach/detach; `bind` needed admin once):

```powershell
& "C:\Program Files\usbipd-win\usbipd.exe" list
```

```powershell
& "C:\Program Files\usbipd-win\usbipd.exe" attach --wsl --hardware-id 1a86:55d4
```

Give it back to Windows:

```powershell
& "C:\Program Files\usbipd-win\usbipd.exe" detach --hardware-id 1a86:55d4
```

Use `--hardware-id`, not `--busid`: the arm's bus id changes when it re-enumerates
(it was 1-4, then 1-1 during setup).

If attach says `Device busy (exported)`, a Windows program still has COM3 open (for
example the myCobot Studio server, `server.py`). Close that program first; do not use
`bind --force` while the GUI is running.

If the device was ever unbound, re-share it once from an elevated PowerShell:

```powershell
& "C:\Program Files\usbipd-win\usbipd.exe" bind --hardware-id 1a86:55d4
```

### 3b. Inside WSL the arm is `/dev/ttyACM0`

The WSL kernel has no `ch341` driver, so the CH9102 is claimed by `cdc_acm` and shows
up as `/dev/ttyACM0` (not `ttyUSB0`). It belongs to group `dialout`; `root` can open it
directly. For a non-root user: `sudo usermod -aG dialout $USER` and re-login.

Quick connectivity test (script also at `~/test_arm.py`):

```bash
python3 ~/test_arm.py
```

```python
from pymycobot import MyCobot280
mc = MyCobot280("/dev/ttyACM0", 115200)
print(mc.get_angles())
```

### 3c. Launch the hardware controller node

The upstream package hard-coded the Raspberry Pi UART (`/dev/ttyAMA0`, 1 000 000 baud).
Both controller nodes were patched to read `MYCOBOT_PORT` and `MYCOBOT_BAUD` from the
environment, defaulting to `/dev/ttyACM0` and `115200` for the 280 M5.

```bash
source ~/mycobot_ws/install/setup.bash
export MYCOBOT_PORT=/dev/ttyACM0 MYCOBOT_BAUD=115200
ros2 launch my_cobot_control mycobot_with_tf2.launch.py use_mock:=false safe_z:=250.0 move_speed:=40
```

With RViz2 showing the live joint state:

```bash
ros2 launch my_cobot_control mycobot_with_rviz.launch.py use_mock:=false
```

Simpler node without TF2 (raw arm-frame mm coordinates):

```bash
ros2 launch my_cobot_control arm_controller.launch.py
```

Pick/place targets are `geometry_msgs/Point` on `/arm/target_pick` and `/arm/target_place`;
status on `/arm/status`, joint states on `/arm/joint_states`.

## Quick start (every session)

1. Open a WSL shell: `wsl -d Ubuntu`.
2. Source the overlay: `source ~/mycobot_ws/install/setup.bash` (the base Jazzy setup is
   already in `.bashrc`).
3. Simulation only? Jump to a use case below. Real arm? Disconnect it in myCobot Studio
   first, then in PowerShell attach it with
   `& "C:\Program Files\usbipd-win\usbipd.exe" attach --wsl --hardware-id 1a86:55d4`
   and check `ls -l /dev/ttyACM0` in WSL.
4. When you are finished with the arm in WSL, detach it (section 3a) so the Windows GUI can
   use COM3 again.

Each `ros2 launch` keeps a terminal busy, so open one WSL window per launch plus one for
commands. Ctrl+C in the launch window stops everything it started. If Gazebo refuses to
start a second time, run `killall -9 ruby gz`.

## Use cases

### A. Try a motion in simulation before touching the real arm

Gazebo runs the same `joint_trajectory_controller` interface a real ros2_control robot
would, so trajectories tested here are the ones to replay later.

```bash
# window 1
ros2 launch mycobot280_pi mycobot.launch.py
# window 2: canned home -> target demo
ros2 run mycobot280_pi move_mycobot.py
```

Send your own joint target (radians, joints 1..6) without writing code:

```bash
ros2 topic pub --once /joint_trajectory_controller/joint_trajectory trajectory_msgs/msg/JointTrajectory "{joint_names: [joint2_to_joint1, joint3_to_joint2, joint4_to_joint3, joint5_to_joint4, joint6_to_joint5, joint6output_to_joint6], points: [{positions: [0.5, 0.9, -0.8, 0.7, -0.3, 0.0], time_from_start: {sec: 3}}]}"
```

Watch the result: `ros2 topic echo /joint_states`. Convert degrees from the Studio GUI
or pymycobot to radians with `deg * 3.14159 / 180`.

### B. Teach poses with sliders, no hardware

```bash
ros2 launch my_cobot_control mycobot_with_rviz.launch.py use_mock:=true
```

Drag the joint sliders; RViz2 redraws the arm and TF tree live. Read the values back with
`ros2 topic echo --once /joint_states` and note them for a program. Useful for checking
reach and collisions with the table before a real pick.

### C. Visualize the real arm's pose in RViz2 (digital twin)

Attach the arm to WSL (quick start step 3), then:

```bash
export MYCOBOT_PORT=/dev/ttyACM0 MYCOBOT_BAUD=115200
ros2 launch my_cobot_control mycobot_with_rviz.launch.py use_mock:=false
```

The controller node reads the servos and publishes `/arm/joint_states`; jog the arm by hand
(after "Release servos" in Studio, or `mc.release_all_servos()`) and watch RViz follow. The
`/arm/workspace_limits` marker shows the reachable box the package author defined.

### D. Pick and place through ROS topics (real arm)

With use case C running, the node waits on two topics. Points are in **metres** in the
`camera_link` frame and are transformed to the arm base through TF2. `safe_z` is the hover
height in metres, `move_speed` 1 to 100.

```bash
ros2 launch my_cobot_control mycobot_with_tf2.launch.py use_mock:=false safe_z:=0.22 move_speed:=40
```

```bash
ros2 topic pub --once /arm/target_pick geometry_msgs/msg/Point "{x: 0.05, y: 0.02, z: 0.0}"
```

```bash
ros2 topic pub --once /arm/target_place geometry_msgs/msg/Point "{x: -0.05, y: 0.06, z: 0.0}"
```

Follow progress on `ros2 topic echo /arm/status`. Start with the arm's pre-grab pose clear
of the table and a low speed. The camera-to-base offsets are launch arguments
(`base_to_camera_x` etc., see the docstring at the top of `mycobot_with_tf2.launch.py`);
measure them for your AiKit board or the pick will land in the wrong spot. The upstream
node also calls gripper commands (`set_HTS_gripper_torque`); on the suction-pump AiKit those
calls are harmless no-ops, but pump control is not wired in, so use pymycobot
`set_basic_output(5, 0)` / `(5, 1)` for the pump as the AiKit samples do.

### E. Record and compare joint data

Log `/joint_states` to CSV while a trajectory runs (works for sim or real arm):

```bash
ros2 run mycobot280_pi log_joint_data.py
```

The script writes to `/home/tejas/mycobot/logs` by hand-coded path; edit that line in
`src/mycobot280_pi/scripts/log_joint_data.py` to `/root/mycobot_logs` before first use.
`python_node.py` goes further: it drives a sinusoidal trajectory through the
`follow_joint_trajectory` action, records the response and computes RMS tracking error
(needs `pip3 install --break-system-packages matplotlib`).

### F. Plain pymycobot from WSL (no ROS)

Everything the Windows samples do works in WSL once the port is attached:

```python
from pymycobot import MyCobot280
mc = MyCobot280("/dev/ttyACM0", 115200)
mc.send_angles([0, 0, 0, 0, 0, 0], 40)
print(mc.get_coords())
```

This is the easiest route to ROS-free scripts that still live next to the ROS workspace.
Remember that pymycobot is 4.0.7 here versus 3.6.8 on Windows; the 280 API is the same but
check the changelog before copying code that uses newer calls.

### G. Switching between myCobot Studio (Windows) and ROS (WSL)

| Want to use | Do this first |
|---|---|
| myCobot Studio / Windows scripts | `usbipd detach --hardware-id 1a86:55d4`, then press Connect in Studio |
| ROS nodes or pymycobot in WSL | Disconnect in Studio, then `usbipd attach --wsl --hardware-id 1a86:55d4` |

The attach fails with "Device busy (exported)" whenever Windows still has COM3 open.

### H. Next steps this stack enables

- Replace the hand-coded camera offsets with a published camera TF from an AiKit ArUco
  calibration (the pixel-to-mm maths is documented in `AI_KIT_UI_ANALYSIS.md`).
- Bridge the Windows vision detections to `/arm/target_pick` over the network: WSL and
  Windows share localhost, so a tiny Flask or ROS bridge can hand detections across.
- Build MoveIt 2 for the 280: `mycobot_ros2/mycobot_280/mycobot_280_moveit2` and
  `mycobot_280_moveit2_control` (currently COLCON_IGNOREd, Humble-era) are a starting point
  for planning with obstacles; they need `ros-jazzy-moveit` and the `mycobot_280` and
  `mycobot_interfaces` packages from the same folder.

## REA (reverse-engineering MCP) on Windows

Installed globally with the portable Node: `rea` 6.8.0. Registered for Claude Code as the
`rea` MCP server in `C:\Users\AiUser1\.claude.json` (backup at `.claude.json.rea.backup`)
and the `reverse-engineer-anything` skill in `C:\Users\AiUser1\.claude\skills`. Restart
Claude Code to load it. To refresh later:

```powershell
$env:Path = "$env:LOCALAPPDATA\Programs\node-portable\node-v26.13.0-win-x64;$env:Path"; rea setup --client claude_code --yes
```

REA's analyzers are aimed at binaries, APKs and JS bundles; for the plain-Python
`AI_KIT_UI` source it only produced a file inventory, so the analysis in
`AI_KIT_UI_ANALYSIS.md` was done by reading `main.py` directly.
