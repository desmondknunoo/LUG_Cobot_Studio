"""Example 6 - myCobot 320 M5 grab and drop with the electric gripper (no camera).

Python version of gripper_320_grab_and_drop.json. Follows the sample program that came with the
arm: move to the pick pose, open the gripper, close it to hold the object, carry it to the drop
pose and open the gripper again. Five times.

The gripper is opened and closed with the values of the selected model (the 320 uses
set_gripper_state(0, 100, 1) to open and (1, 100, 1) to close), so the same script also works on
the other gripper models.

Stop Studio first (it holds the serial port), then:

    py -3.13 examples/example_python/example_6_gripper_grab_and_drop.py --model mycobot320_m5
    py -3.13 examples/example_python/example_6_gripper_grab_and_drop.py --port SIMULATED   # dry run
"""
from studio import connect, sleep

mc, vision, HOME_POSE, args = connect(__doc__, camera=False, taught_on=("mycobot320_m5", "mycobot320_m5_camera"))

# ---- the four taught poses (J1..J6 in degrees) - change these for your table
PICK = [-80, 100, -100, 15, -80, 0]
DROP = [168, 115, -85, 15, -80, 0]
HOME = [168, 100, -100, 15, -80, 0]

print("myCobot 320 M5 - grab and drop with the electric gripper (5 times)")
for i in range(5):
    mc.send_angles(PICK, 70)
    sleep(1)
    mc.gripper_open()          # set_gripper_state(0, 100, 1): open
    sleep(5)
    mc.gripper_close()         # set_gripper_state(1, 100, 1): close, the object is held
    sleep(3)
    mc.send_angles(DROP, 70)
    sleep(3)
    mc.send_angles(HOME, 70)
    mc.gripper_open()          # let go
    sleep(5)
    mc.gripper_close()
    sleep(3)
print("done")
