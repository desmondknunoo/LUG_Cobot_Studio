"""QR (ArUco-marker) cubes: pick every marker cube on the board, binned by id. No GUI.

Stop the Studio server first (it holds COM3 and the camera).

    py -3.13 examples/qr/pick_qr.py                 # any id: 1 -> A, 2 -> B, 3 -> C, 4 -> D
    py -3.13 examples/qr/pick_qr.py 2               # only cubes with marker id 2
    py -3.13 examples/qr/pick_qr.py 3 --bin D       # only id 3, all dropped in bin D
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from mycobot_studio.tools import pick_all_objects as pick_all  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and not args[0].startswith("-"):
        args = ["--id", args[0]] + args[1:]
    sys.argv = [sys.argv[0], "--mode", "qr"] + args
    pick_all.main()
