"""Flat cards, shape recognition: pick every card on the board, each shape to its bin. No GUI.

Stop the Studio server first (it holds COM3 and the camera).

    py -3.13 examples/cards/pick_cards.py                     # any shape: circle->D square->C rectangle->A triangle->B
    py -3.13 examples/cards/pick_cards.py triangle            # only triangle cards
    py -3.13 examples/cards/pick_cards.py circle --bin B      # only circles, all dropped in bin B
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from mycobot_studio.tools import pick_all_objects as pick_all  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and not args[0].startswith("-"):
        args = ["--shape", args[0]] + args[1:]
    sys.argv = [sys.argv[0], "--mode", "shape"] + args
    pick_all.main()
