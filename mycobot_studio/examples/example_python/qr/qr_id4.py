"""QR cubes - pick every cube with id 4 (Python version of qr/qr_id4.json).

Observe pose, then pick every cube carrying the kit's ArUco marker id 4 and drop it in
its bin (1 -> A, 2 -> B, 3 -> C, 4 -> D).

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/qr/qr_id4.py
    py -3.13 examples/example_python/qr/qr_id4.py --bin A
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # for studio.py
from studio import connect  # noqa: E402

mc, vision, HOME_POSE, args = connect(
    __doc__, extra=lambda ap: ap.add_argument("--bin", choices=["A", "B", "C", "D"], default=None,
                                              help="drop everything in this bin (default: bin D)"))

print("pick every QR cube with id 4, then stop")
mc.sync_send_angles(HOME_POSE, 40)                 # observe pose: arm out of the camera's view

n = vision.pick_all('qr', '4', args.bin)   # keeps going until nothing matching is seen for 6 s
print(f"picked {n} object(s)")

vision.stop()
mc.sync_send_angles(HOME_POSE, 40)
print("all done")
