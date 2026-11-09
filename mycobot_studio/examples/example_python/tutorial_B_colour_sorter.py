"""Tutorial B - colour sorter (Python version of tutorial_B_colour_sorter.json).

Observe pose, then four colour-recognition picks with the AiKit camera; each cube is dropped
in the bin for its colour and its label is printed. Put cubes on the AiKit board first.
See docs/SUCTION_PUMP_TUTORIAL.md.

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/tutorial_B_colour_sorter.py
    py -3.13 examples/example_python/tutorial_B_colour_sorter.py --cubes 6
"""
from studio import connect, sleep

mc, vision, HOME_POSE, args = connect(
    __doc__, extra=lambda ap: ap.add_argument("--cubes", type=int, default=4, help="how many picks (default 4)"))

print("colour sorter - put cubes on the AiKit board")
mc.sync_send_angles(HOME_POSE, 40)                 # observe pose: arm out of the camera's view

for _ in range(args.cubes):
    vision.pick("color")                           # calibrate -> detect -> pick -> drop in its bin
    print("picked:", vision.last_label())
    sleep(1)

vision.stop()
mc.sync_send_angles(HOME_POSE, 40)
print("all cubes sorted")
