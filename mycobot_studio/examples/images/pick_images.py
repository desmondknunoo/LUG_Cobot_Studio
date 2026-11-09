"""Picture cards: recognise each card (SIFT against mycobot_studio/resources/picture_cards), say its name, pick it into its bin. No GUI.

Stop the Studio server first (it holds COM3 and the camera).

    py -3.13 examples/images/pick_images.py                   # every card, announced in English (offline)
    py -3.13 examples/images/pick_images.py tomatoes          # only cards whose name contains "tomatoes"
    py -3.13 examples/images/pick_images.py --bin A           # all into bin A
    py -3.13 examples/images/pick_images.py --language tw     # announce in Twi via GhanaNLP (key set in the Speech panel)
    py -3.13 examples/images/pick_images.py --quiet           # no speech
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from mycobot_studio.tools import pick_all_objects as pick_all  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and not args[0].startswith("-"):
        args = ["--card", args[0]] + args[1:]
    sys.argv = [sys.argv[0], "--mode", "image"] + args
    pick_all.main()
