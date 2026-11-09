"""Camera + voice only (the arm never moves): recognise the picture card in view and say its name.

Works with Studio running (uses its API) or on its own (opens the camera directly).

    py -3.13 examples/images/recognise_and_speak.py                # once, English
    py -3.13 examples/images/recognise_and_speak.py --loop         # keep going, says each new card once
    py -3.13 examples/images/recognise_and_speak.py --language tw  # Twi via GhanaNLP (key set in the Speech panel)
"""
import argparse
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

API = "http://127.0.0.1:8765/api"


def via_studio(timeout):
    try:
        with urllib.request.urlopen(f"{API}/recognise?mode=image&timeout={timeout}", timeout=timeout + 10) as r:
            return json.load(r).get("label", "")
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--language", default=None)
    ap.add_argument("--timeout", type=float, default=20)
    args = ap.parse_args()

    from mycobot_studio.speech import Speech
    speech = Speech(print)
    if args.language:
        speech.set_language(args.language)

    vision = None
    last = ""
    while True:
        label = via_studio(args.timeout)
        if label is None:                       # Studio not running: use the camera ourselves
            if vision is None:
                from mycobot_studio import app_paths
                from mycobot_studio.robot import ArmConnection
                from mycobot_studio.vision import Vision
                arm = ArmConnection(print)
                vision = Vision(arm, print, app_paths.vision_config_path(arm.profile.id))
                vision.open_camera()
            label = vision.recognise("image", args.timeout)
        if label and label != last:
            print("I see:", label)
            speech.say(label)
            last = label
        elif not label:
            print("nothing recognised")
        if not args.loop:
            break
        time.sleep(1.0)


if __name__ == "__main__":
    main()
