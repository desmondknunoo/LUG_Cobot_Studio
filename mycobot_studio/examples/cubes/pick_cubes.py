"""Cubes, colour recognition: pick every cube on the board, each colour to its bin. No GUI.

Stop the Studio server first (it holds COM3 and the camera).

    py -3.13 examples/cubes/pick_cubes.py                  # any colour, each to its own bin
    py -3.13 examples/cubes/pick_cubes.py red              # only red cubes (e.g. 4 red on the board)
    py -3.13 examples/cubes/pick_cubes.py blue --bin A     # only blue, all dropped in bin A
    py -3.13 examples/cubes/pick_cubes.py --max 4          # stop after 4 picks
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from mycobot_studio.tools import pick_all_objects as pick_all  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and not args[0].startswith("-"):
        args = ["--colour", args[0]] + args[1:]
    sys.argv = [sys.argv[0], "--mode", "color"] + args
    pick_all.main()
