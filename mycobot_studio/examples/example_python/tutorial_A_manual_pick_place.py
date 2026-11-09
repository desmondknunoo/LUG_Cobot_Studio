"""Tutorial A - manual pick and place (Python version of tutorial_A_manual_pick_place.json).

Three cycles: pick at the board centre (X 160 / Y 0) and drop at X 115.8 / Y 177.3, all by
coordinates with the suction pump, no camera. Put a cube back on the centre between cycles.
See docs/SUCTION_PUMP_TUTORIAL.md.

Stop Studio first (it holds the serial port), then:

    py -3.13 examples/example_python/tutorial_A_manual_pick_place.py
    py -3.13 examples/example_python/tutorial_A_manual_pick_place.py --cycles 1
    py -3.13 examples/example_python/tutorial_A_manual_pick_place.py --port SIMULATED   # dry run
"""
from studio import connect, sleep

mc, vision, HOME_POSE, args = connect(
    __doc__, camera=False, taught_on="mycobot280_m5",
    extra=lambda ap: ap.add_argument("--cycles", type=int, default=3, help="how many pick/place cycles (default 3)"))

APPROACH = [18.8, -7.91, -54.49, -23.02, -0.79, -14.76]    # joint pose above the board
PICK = (160, 0, 179.87, -3.78, -62.75)                      # x, y, rx, ry, rz
PLACE = (115.8, 177.3, 178.06, -0.92, -6.11)
PICK_SAFE_Z, PICK_Z = 170.6, 100
PLACE_SAFE_Z, PLACE_Z = 210.6, 130


def coords(spot, z):
    x, y, rx, ry, rz = spot
    return [x, y, z, rx, ry, rz]


print("manual pick and place")
mc.sync_send_angles(HOME_POSE, 40)                          # observe pose

for cycle in range(args.cycles):
    print("cycle start")
    mc.sync_send_angles(APPROACH, 30)
    mc.sync_send_coords(coords(PICK, PICK_SAFE_Z), 40, 1)
    mc.sync_send_coords(coords(PICK, PICK_Z), 40, 1)
    mc.pump_on()
    sleep(1.5)
    mc.sync_send_coords(coords(PICK, PICK_SAFE_Z), 40, 1)
    mc.sync_send_coords(coords(PLACE, PLACE_SAFE_Z), 40, 1)
    mc.sync_send_coords(coords(PLACE, PLACE_Z), 40, 1)
    mc.pump_off()
    sleep(0.5)
    mc.sync_send_coords(coords(PLACE, PLACE_SAFE_Z), 40, 1)

mc.sync_send_angles(HOME_POSE, 40)
print("done")
