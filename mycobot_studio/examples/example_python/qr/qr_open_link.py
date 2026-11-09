"""QR - read a code and open it if it is a link (Python version of qr/qr_open_link.json).

Camera only, the arm does not move. Waits up to 15 s for a QR code in the camera; if its text
is an http(s):// or www. link it opens in the browser, otherwise it is just printed.

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/qr/qr_open_link.py
    py -3.13 examples/example_python/qr/qr_open_link.py --timeout 30
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # for studio.py
from studio import connect, open_link  # noqa: E402

mc, vision, HOME_POSE, args = connect(
    __doc__, extra=lambda ap: ap.add_argument("--timeout", type=float, default=15, help="seconds to wait (default 15)"))

print(f"show a QR code to the camera ({args.timeout:g} s)...")
text = vision.read_qr(args.timeout)
open_link(text)
print("done")
