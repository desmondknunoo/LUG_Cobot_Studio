"""Picture cards - recognise and speak (Python version of images/images_recognise_speak.json).

Camera + voice only, the arm does not move. Waits up to 20 s for a picture card in the camera
and says its name out loud (English via Piper, offline).

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/images/images_recognise_speak.py
    py -3.13 examples/example_python/images/images_recognise_speak.py --timeout 30
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # for studio.py
from studio import connect, say  # noqa: E402

mc, vision, HOME_POSE, args = connect(
    __doc__, extra=lambda ap: ap.add_argument("--timeout", type=float, default=20, help="seconds to wait (default 20)"))

print("show a picture card to the camera...")
label = vision.recognise("image", args.timeout)
print("I see:", label or "nothing")
say(label)
print("done")
