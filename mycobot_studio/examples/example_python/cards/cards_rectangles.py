"""Cards - pick every RECTANGLE card (Python version of cards/cards_rectangles.json).

Observe pose, then pick every flat rectangle card on the AiKit board with shape recognition
and drop it in the rectangle bin (circle -> D, square -> C, rectangle -> A, triangle -> B).

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/cards/cards_rectangles.py
    py -3.13 examples/example_python/cards/cards_rectangles.py --bin A
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # for studio.py
from studio import connect  # noqa: E402

mc, vision, HOME_POSE, args = connect(
    __doc__, extra=lambda ap: ap.add_argument("--bin", choices=["A", "B", "C", "D"], default=None,
                                              help="drop everything in this bin (default: the rectangle bin)"))

print("pick every RECTANGLE card, then stop")
mc.sync_send_angles(HOME_POSE, 40)                 # observe pose: arm out of the camera's view

n = vision.pick_all('shape', 'rectangle', args.bin)   # keeps going until nothing matching is seen for 6 s
print(f"picked {n} object(s)")

vision.stop()
mc.sync_send_angles(HOME_POSE, 40)
print("all done")
