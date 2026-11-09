"""Example 5 - pick and place by joint angles (Python version of example_5_pick_by_joint_angles.json).

Pick-and-place from four taught joint poses only: no camera, no coordinates. Re-teach the
four poses below for your own setup (Studio's "+ current pose" button shows the live angles).

Stop Studio first (it holds the serial port), then:

    py -3.13 examples/example_python/example_5_pick_by_joint_angles.py
    py -3.13 examples/example_python/example_5_pick_by_joint_angles.py --port SIMULATED   # dry run
"""
from studio import connect, sleep

mc, vision, HOME_POSE, args = connect(__doc__, camera=False, taught_on="mycobot280_m5")

# ---- the four taught poses (J1..J6 in degrees) - change these for your table
PICK_HOVER = [20.12, -97.99, -127, 145, 7.64, 70.52]
PICK_DOWN = [20.12, -97.99, -145, 145, 7.64, 70.52]
DROP_HOVER = [65, -40, -150, 70, 0, 50]
DROP_DOWN = [65, -40, -150, 75, 0, 50]

print("pick and place by joint angles - re-teach the 4 poses with '+ current pose' for your own setup")
mc.set_color(0, 0, 255)
mc.sync_send_angles([0, 0, 0, 0, 0, 0], 30)        # zero pose

print("hover above the pick point")
mc.sync_send_angles(PICK_HOVER, 30)
print("down onto the cube")
mc.sync_send_angles(PICK_DOWN, 20)
mc.pump_on()
mc.set_color(0, 255, 0)
sleep(1.5)

print("lift (keeping J1/J6 from the pick)")
j1, j6 = mc.get_angle(1), mc.get_angle(6)          # read the live angles, like the block program
mc.sync_send_angles([j1, -97.99, -127, 145, 7.64, j6], 20)

print("hover above the drop point")
mc.sync_send_angles(DROP_HOVER, 30)
print("down")
mc.sync_send_angles(DROP_DOWN, 20)
mc.pump_off()
mc.set_color(255, 0, 0)
sleep(0.5)
mc.sync_send_angles(DROP_HOVER, 30)

mc.set_color(0, 0, 255)
mc.sync_send_angles([0, 0, 0, 0, 0, 0], 30)        # back to zero
print("done")
