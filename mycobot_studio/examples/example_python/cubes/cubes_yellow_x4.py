"""Cubes - pick every YELLOW cube (Python version of cubes/cubes_yellow_x4.json).

Observe pose, then pick every yellow cube on the AiKit board with colour recognition
and drop it in the yellow bin. 'x4' just means put four yellow cubes on the board.

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/cubes/cubes_yellow_x4.py
    py -3.13 examples/example_python/cubes/cubes_yellow_x4.py --bin A
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # for studio.py
from studio import connect  # noqa: E402

mc, vision, HOME_POSE, args = connect(
    __doc__, extra=lambda ap: ap.add_argument("--bin", choices=["A", "B", "C", "D"], default=None,
                                              help="drop everything in this bin (default: the yellow bin)"))

print("pick every YELLOW cube (put 4 on the board), then stop")
mc.sync_send_angles(HOME_POSE, 40)                 # observe pose: arm out of the camera's view

n = vision.pick_all('color', 'yellow', args.bin)   # keeps going until nothing matching is seen for 6 s
print(f"picked {n} object(s)")

vision.stop()
mc.sync_send_angles(HOME_POSE, 40)
print("all done")
