"""Picture cards - recognise, say the name, pick into the card's bin (Python version of images/images_mixed.json).

Observe pose, then pick every picture card on the board (recognised against models/cards);
each pick is announced out loud and the card goes to its own bin.

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/images/images_mixed.py
    py -3.13 examples/example_python/images/images_mixed.py --bin A
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # for studio.py
from studio import connect  # noqa: E402

mc, vision, HOME_POSE, args = connect(
    __doc__, extra=lambda ap: ap.add_argument("--bin", choices=["A", "B", "C", "D"], default=None,
                                              help="drop everything in this bin (default: the card's own bin)"))

print("picture cards: recognise, say the name, pick into the card's bin")
mc.sync_send_angles(HOME_POSE, 40)                 # observe pose: arm out of the camera's view

n = vision.pick_all('image', None, args.bin)   # keeps going until nothing matching is seen for 6 s
print(f"picked {n} object(s)")

vision.stop()
mc.sync_send_angles(HOME_POSE, 40)
print("all done")
