"""Cards - mixed shapes, each to its own bin (Python version of cards/cards_mixed.json).

Observe pose, then pick every flat card on the AiKit board whatever its shape; each shape
goes to its own bin (circle -> D, square -> C, rectangle -> A, triangle -> B).

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/cards/cards_mixed.py
    py -3.13 examples/example_python/cards/cards_mixed.py --bin A
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # for studio.py
from studio import connect  # noqa: E402

mc, vision, HOME_POSE, args = connect(
    __doc__, extra=lambda ap: ap.add_argument("--bin", choices=["A", "B", "C", "D"], default=None,
                                              help="drop everything in this bin (default: one bin per shape)"))

print("mixed cards, shape recognition: each shape goes to its own bin")
mc.sync_send_angles(HOME_POSE, 40)                 # observe pose: arm out of the camera's view

n = vision.pick_all('shape', None, args.bin)   # keeps going until nothing matching is seen for 6 s
print(f"picked {n} object(s)")

vision.stop()
mc.sync_send_angles(HOME_POSE, 40)
print("all done")
