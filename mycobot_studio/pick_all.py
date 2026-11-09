"""Pick every cube on the AiKit board with the camera + suction pump, without the GUI.

Same robot/vision code and the same calibration (vision_config.json) as myCobot Studio.
Stop the Studio server first: only one program can hold COM3 and the camera.

    py -3.13 pick_all.py                        # any colour, each colour to its own bin
    py -3.13 pick_all.py --colour red           # only red cubes (e.g. 4 red on the board)
    py -3.13 pick_all.py --colour blue --bin A  # only blue, all dropped in bin A
    py -3.13 pick_all.py --mode shape           # shape recognition (flat cards), any shape
    py -3.13 pick_all.py --shape triangle       # only triangle cards
    py -3.13 pick_all.py --shape circle --bin B # only circles, all dropped in bin B
    py -3.13 pick_all.py --max 4                # stop after 4 picks

It keeps going until no matching cube has been seen for --idle seconds (default 6).
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from robot import Robot
from vision import Vision, HOME_POSE

HERE = os.path.dirname(os.path.abspath(__file__))


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--mode", choices=["color", "shape", "qr", "image"], default="color")
    ap.add_argument("--card", default=None, help="image mode (picture cards): pick only cards whose name contains this; implies --mode image")
    ap.add_argument("--language", default=None, help="speech language for the announcements: en (offline) or tw/ee/gaa/dag/ha (GhanaNLP)")
    ap.add_argument("--quiet", action="store_true", help="do not announce picks out loud")
    ap.add_argument("--id", choices=["1", "2", "3", "4"], default=None,
                    help="qr mode only (ArUco-marker cubes): pick just this id; implies --mode qr")
    ap.add_argument("--colour", choices=["red", "green", "blue", "yellow", "cyan"], default=None,
                    help="colour mode only: pick just this colour")
    ap.add_argument("--shape", choices=["circle", "square", "triangle", "rectangle"], default=None,
                    help="shape mode only (flat cards): pick just this shape; implies --mode shape")
    ap.add_argument("--bin", choices=["A", "B", "C", "D"], default=None, help="drop everything in this bin")
    ap.add_argument("--max", type=int, default=50, help="stop after this many picks")
    ap.add_argument("--idle", type=float, default=6.0, help="seconds without a cube before stopping")
    args = ap.parse_args()
    if args.shape:
        args.mode = "shape"
    if args.id:
        args.mode = "qr"
    if args.card:
        args.mode = "image"
    target = {"shape": args.shape, "qr": args.id, "image": args.card}.get(args.mode, args.colour)

    robot = Robot(log)
    robot.connect(args.port)
    vision = Vision(robot, log, os.path.join(HERE, "vision_config.json"))
    if not args.quiet:
        from speech import Speech
        vision.speaker = Speech(log, os.path.join(HERE, "speech.json"))
        if args.language:
            vision.speaker.set_language(args.language)
    vision.open_camera()
    try:
        robot.call("sync_send_angles", HOME_POSE, 40)        # observe pose: arm out of the camera's view
        n = vision.pick_all(args.mode, target=target, bin=args.bin, idle=args.idle, max_picks=args.max)
        log(f"finished: {n} cube(s) picked")
    finally:
        vision.stop()
        vision.close_camera()
        robot.disconnect()


if __name__ == "__main__":
    main()
