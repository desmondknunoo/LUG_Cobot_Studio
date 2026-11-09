"""Pick cubes one at a time in a given colour order, without the GUI.

Stop the Studio server first: only one program can hold the serial port and the camera.

    python -m mycobot_studio.tools.pick_in_order                 # pick the first coloured cube it sees
    python -m mycobot_studio.tools.pick_in_order yellow          # pick only yellow
    python -m mycobot_studio.tools.pick_in_order red green blue  # pick these, in this order
    python -m mycobot_studio.tools.pick_in_order --shape         # shape mode instead of colour
    python -m mycobot_studio.tools.pick_in_order --port COM5 --model mycobot280_m5 red
"""
import argparse

from mycobot_studio import app_paths
from mycobot_studio.robot import ArmConnection, DEFAULT_PROFILE_ID, get_profile, load_profiles
from mycobot_studio.tools.pick_all_objects import log


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="*")
    ap.add_argument("--shape", action="store_true")
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--model", default=DEFAULT_PROFILE_ID)
    args = ap.parse_args(argv)
    mode = "shape" if args.shape else "color"
    targets = args.targets or [None]

    from mycobot_studio.vision import Vision

    profiles = load_profiles(app_paths.user_subdir("profiles"), log)
    profile = get_profile(args.model, profiles)
    robot = ArmConnection(log, profile, profiles=profiles)
    robot.connect(args.port, profile.default_baud)
    vision = Vision(robot, log, app_paths.vision_config_path(profile.id))
    vision.open_camera()
    try:
        robot.call("sync_send_angles", profile.observe_pose, 40)
        for target in targets:
            what = f"{target} cube" if target else f"first object ({mode})"
            log(f"--- picking {what}")
            log("picked:", vision.pick_once(mode, timeout=120, target=target))
    finally:
        vision.stop()
        vision.close_camera()
        robot.disconnect()


if __name__ == "__main__":
    main()
