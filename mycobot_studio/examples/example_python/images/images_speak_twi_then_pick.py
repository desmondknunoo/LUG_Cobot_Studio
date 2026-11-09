"""Picture cards - announce in Twi, then pick (Python version of images/images_speak_twi_then_pick.json).

Switches the speech language to Twi (GhanaNLP; paste the free key in Studio's Speech panel first),
then picks every picture card on the board, saying each card's name in Twi before the pick.

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/images/images_speak_twi_then_pick.py
    py -3.13 examples/example_python/images/images_speak_twi_then_pick.py --language ee   # Ewe
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # for studio.py
from studio import connect, set_language  # noqa: E402

mc, vision, HOME_POSE, args = connect(
    __doc__, extra=lambda ap: (ap.add_argument("--language", default="tw", help="tw / ee / gaa / dag / ha (default tw)"),
                               ap.add_argument("--bin", choices=["A", "B", "C", "D"], default=None,
                                               help="drop everything in this bin (default: the card's own bin)")))

print("say the card name in Twi, then pick it (needs the GhanaNLP key)")
mc.sync_send_angles(HOME_POSE, 40)                 # observe pose: arm out of the camera's view

set_language(args.language)
n = vision.pick_all("image", None, args.bin)       # each pick is announced in the chosen language
print(f"picked {n} card(s)")

vision.stop()
mc.sync_send_angles(HOME_POSE, 40)
print("all done")
