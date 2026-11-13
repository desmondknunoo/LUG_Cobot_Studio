"""Pick every object on the AiKit board with the camera + suction pump, without the GUI.

Same robot / vision code and the same per-model calibration as myCobot Studio.
Stop the Studio server first: only one program can hold the serial port and the camera.

    python -m mycobot_studio.tools.pick_all_objects                        # any colour, each colour to its own bin
    python -m mycobot_studio.tools.pick_all_objects --colour red           # only red cubes
    python -m mycobot_studio.tools.pick_all_objects --colour blue --bin A  # only blue, all dropped in bin A
    python -m mycobot_studio.tools.pick_all_objects --shape triangle       # only triangle cards
    python -m mycobot_studio.tools.pick_all_objects --id 2 --bin D         # QR / ArUco cube id 2
    python -m mycobot_studio.tools.pick_all_objects --card tomatoes        # picture cards
    python -m mycobot_studio.tools.pick_all_objects --max 4                # stop after 4 picks
    python -m mycobot_studio.tools.pick_all_objects --port SIMULATED       # dry check without hardware

It keeps going until no matching object has been seen for --idle seconds (default 6).
"""
import argparse
import time

from mycobot_studio import app_paths
from mycobot_studio.robot import ArmConnection, DEFAULT_PROFILE_ID, get_profile, load_profiles


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--model", default=DEFAULT_PROFILE_ID, help="robot model id (mycobot-studio --list-models)")
    ap.add_argument("--baud", type=int, default=None, help="default: the model's baud rate")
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
    ap.add_argument("--drop-lower-mm", type=int, choices=range(56), metavar="0–55",
                    help="millimetres to lower into the bin before release (default: robot profile)")
    ap.add_argument("--max", type=int, default=50, help="stop after this many picks")
    ap.add_argument("--idle", type=float, default=6.0, help="seconds without an object before stopping")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.shape:
        args.mode = "shape"
    if args.id:
        args.mode = "qr"
    if args.card:
        args.mode = "image"
    target = {"shape": args.shape, "qr": args.id, "image": args.card}.get(args.mode, args.colour)

    from mycobot_studio.vision import Vision

    profiles = load_profiles(app_paths.user_subdir("profiles"), log)
    profile = get_profile(args.model, profiles)
    robot = ArmConnection(log, profile, profiles=profiles)
    robot.connect(args.port, args.baud or profile.default_baud)
    vision = Vision(robot, log, app_paths.vision_config_path(profile.id))
    if not args.quiet:
        from mycobot_studio.speech import Speech
        vision.speaker = Speech(log)
        if args.language:
            vision.speaker.set_language(args.language)
    vision.open_camera()
    try:
        robot.call("sync_send_angles", profile.observe_pose, 40)     # observe pose: arm out of the camera's view
        n = vision.pick_all(args.mode, target=target, bin=args.bin, idle=args.idle, max_picks=args.max,
                            drop_lower_mm=args.drop_lower_mm)
        log(f"finished: {n} object(s) picked")
    finally:
        vision.stop()
        vision.close_camera()
        robot.disconnect()


if __name__ == "__main__":
    main()
