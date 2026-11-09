"""Example 3 - pick and drop left (Python version of example_3_pick_and_drop_left.json).

Picks a cube at X 160 / Y 0 (the board centre) with the suction pump and drops it 60 mm
to the left (Y 60). No camera: put one cube on the board centre first.

Stop Studio first (it holds the serial port), then:

    py -3.13 examples/example_python/example_3_pick_and_drop_left.py
    py -3.13 examples/example_python/example_3_pick_and_drop_left.py --port SIMULATED   # dry run
"""
from studio import connect, sleep

mc, vision, HOME_POSE, args = connect(__doc__, camera=False, taught_on="mycobot280_m5")

# Tool orientation used for every coordinate move (pump pointing straight down).
RX, RY, RZ = 179.87, -3.78, -62.75
SAFE_Z, PICK_Z, DROP_Z = 170.6, 100, 110
APPROACH = [18.8, -7.91, -54.49, -23.02, -0.79, -14.76]   # joint pose above the board
RETREAT = [18.8, -0.71, -54.49, -23.02, -0.79, -14.76]

print("pick at X160 Y0 and drop 60 mm to the left - put a cube on the board centre")
mc.sync_send_angles(HOME_POSE, 40)                          # observe pose
mc.sync_send_angles(APPROACH, 30)

# pick
mc.sync_send_coords([160, 0, SAFE_Z, RX, RY, RZ], 40, 1)   # hover over the cube
mc.sync_send_coords([160, 0, PICK_Z, RX, RY, RZ], 40, 1)   # down onto it
mc.pump_on()
sleep(1.5)
mc.sync_send_coords([160, 0, SAFE_Z, RX, RY, RZ], 40, 1)   # lift

# drop 60 mm to the left
mc.sync_send_coords([160, 60, SAFE_Z, RX, RY, RZ], 40, 1)
mc.sync_send_coords([160, 60, DROP_Z, RX, RY, RZ], 40, 1)
mc.pump_off()
sleep(0.5)
mc.sync_send_coords([160, 60, SAFE_Z, RX, RY, RZ], 40, 1)

mc.sync_send_angles(RETREAT, 30)
mc.sync_send_angles(HOME_POSE, 40)
print("done")
