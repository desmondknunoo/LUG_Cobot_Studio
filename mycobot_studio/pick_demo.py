"""Pick cubes with the AiKit camera + suction pump, without the GUI.

Uses the same robot/vision code and the same calibration (vision_config.json) as myCobot Studio.
Stop the Studio server first: only one program can hold COM3 and the camera.

    py -3.13 pick_demo.py                 # pick the first coloured cube it sees
    py -3.13 pick_demo.py yellow          # pick only yellow
    py -3.13 pick_demo.py red green blue  # pick these, in this order
    py -3.13 pick_demo.py --shape         # shape mode instead of colour
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from robot import Robot
from vision import Vision, HOME_POSE

PORT = "COM3"
HERE = os.path.dirname(os.path.abspath(__file__))


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def main(argv):
    mode = "shape" if "--shape" in argv else "color"
    targets = [a for a in argv if not a.startswith("--")] or [None]

    robot = Robot(log)
    robot.connect(PORT)
    vision = Vision(robot, log, os.path.join(HERE, "vision_config.json"))
    vision.open_camera()
    try:
        robot.call("sync_send_angles", HOME_POSE, 40)      # observe pose: arm out of the camera's view
        for target in targets:
            what = f"{target} cube" if target else f"first object ({mode})"
            log(f"--- picking {what}")
            result = vision.pick_once(mode, timeout=120, target=target)
            log("picked:", result)
    finally:
        vision.stop()
        vision.close_camera()
        robot.disconnect()


if __name__ == "__main__":
    main(sys.argv[1:])
