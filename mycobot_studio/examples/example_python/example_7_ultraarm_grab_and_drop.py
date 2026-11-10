"""Example 7 - ultraArm P340 grab and drop with the gripper (no camera).

Python version of gripper_ultraarm_grab_and_drop.json. Follows the sample program that came with
the arm: close the gripper over the object, carry it to the drop coordinates and open it again.
Five times.

The ultraArm's gripper is 0 = full close and 100 = full open, so the model profile tells Studio
which value means what; the script uses the same gripper_open / gripper_close calls as the others.

Stop Studio first (it holds the serial port), then:

    py -3.13 examples/example_python/example_7_ultraarm_grab_and_drop.py --model ultraarm_p340
    py -3.13 examples/example_python/example_7_ultraarm_grab_and_drop.py --port SIMULATED   # dry run
"""
from studio import connect, sleep

mc, vision, HOME_POSE, args = connect(__doc__, camera=False, taught_on="ultraarm_p340")

# ---- the two taught spots (X Y Z in mm) - change these for your table
PICK = [-340, 0, 0]
DROP = [0, 340, 0]

print("ultraArm P340 - grab and drop with the gripper (5 times)")
for i in range(5):
    sleep(4)
    mc.gripper_close()         # set_gripper_state(0, 500): full close, the object is held
    sleep(1)
    mc.send_coords(DROP, 200)
    sleep(1)
    mc.gripper_open()          # set_gripper_state(100, 500): full open, let go
    sleep(3)
    mc.send_coords(PICK, 200)
print("done")
