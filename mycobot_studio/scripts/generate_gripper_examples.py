"""Generate the gripper-only block programs for myCobot Studio.

    python scripts/generate_gripper_examples.py

Writes one Blockly workspace per robot into mycobot_studio/resources/example_programs/ (shipped
with the app) and into workspaces/ (the source run):
  gripper_320_grab_and_drop      (myCobot 320 M5: electric gripper, no camera)
  gripper_ultraarm_grab_and_drop (ultraArm P340: gripper, no camera)

Both programs follow the sample programs that came with the arms: move to the pick pose, close the
gripper, carry to the drop pose, open the gripper, repeat. The gripper blocks use the open/close
values of the selected robot model (320: 0 = open, 1 = close; ultraArm: 100 = open, 0 = closed).
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PACKAGE_OUT = os.path.join(ROOT, "mycobot_studio", "resources", "example_programs")
SOURCE_OUT = os.path.join(ROOT, "workspaces")


def text(s):
    return {"shadow": {"type": "text", "fields": {"TEXT": s}}}


def num(n):
    return {"shadow": {"type": "math_number", "fields": {"NUM": n}}}


def angles(joints, speed):
    """A 'move joints' block with six joint angles."""
    values = {f"J{i + 1}": num(v) for i, v in enumerate(joints)}
    return {"type": "mc_send_angles", "fields": {"WAIT": "TRUE"},
            "inputs": dict(values, SPEED=num(speed))}


def coords(x, y, z, speed, mode="1"):
    """A 'move to coordinates' block. Six values, trimmed to the model's axis count."""
    values = dict(zip(("X", "Y", "Z", "RX", "RY", "RZ"), (x, y, z, 180, 0, 0)))
    return {"type": "mc_send_coords", "fields": {"MODE": mode, "WAIT": "TRUE"},
            "inputs": dict({k: num(v) for k, v in values.items()}, SPEED=num(speed))}


def gripper(open_, speed):
    """A 'gripper open/close' block. The speed is the model's own gripper speed."""
    return {"type": "mc_gripper_state", "fields": {"STATE": "0" if open_ else "1"},
            "inputs": {"SPEED": num(speed)}}


def wait(seconds):
    return {"type": "wait_seconds", "inputs": {"SEC": num(seconds)}}


def chain(*blocks):
    """Link blocks into one 'next' chain and return the first."""
    for a, b in zip(blocks, blocks[1:]):
        a["next"] = {"block": b}
    return blocks[0]


def repeat(body, times=5):
    return {"type": "controls_repeat_ext", "inputs": {"TIMES": num(times), "DO": {"block": body}}}


def program(first):
    return {"blocks": {"languageVersion": 0, "blocks": [first]}}


# --------------------------------------------------------------- myCobot 320 M5
# From the supplied COM4 program: open the gripper over the object, close it to hold,
# move to the drop pose, open the gripper again.
M320_GRAB = angles([-80, 100, -100, 15, -80, 0], 70)
M320_DROP = angles([168, 115, -85, 15, -80, 0], 70)
M320_HOME = angles([168, 100, -100, 15, -80, 0], 70)

gripper_320_grab_and_drop = program(chain(
    {"type": "text_print", "x": 40, "y": 40,
     "inputs": {"TEXT": text("myCobot 320 M5 - grab and drop with the electric gripper (5 times)")}},
    repeat(chain(
        M320_GRAB,
        gripper(True, 100),          # set_gripper_state(0, 100, 1): open
        wait(5),
        gripper(False, 100),         # set_gripper_state(1, 100, 1): close
        wait(3),
        M320_DROP,
        wait(3),
        M320_HOME,
        gripper(True, 100),
        wait(5),
        gripper(False, 100),
        wait(3),
    )),
    {"type": "text_print", "inputs": {"TEXT": text("done")}},
))

# --------------------------------------------------------------- ultraArm P340
# From the supplied COM9 program: close the gripper over the object, move to the drop
# coordinates, open the gripper.
ULTRA_GRAB = coords(-340, 0, 0, 200)
ULTRA_DROP = coords(0, 340, 0, 200)

gripper_ultraarm_grab_and_drop = program(chain(
    {"type": "text_print", "x": 40, "y": 40,
     "inputs": {"TEXT": text("ultraArm P340 - grab and drop with the gripper (5 times)")}},
    repeat(chain(
        wait(4),
        gripper(False, 500),         # set_gripper_state(0, 500): full close
        wait(1),
        ULTRA_DROP,
        wait(1),
        gripper(True, 500),          # set_gripper_state(100, 500): full open
        wait(3),
        ULTRA_GRAB,
    )),
    {"type": "text_print", "inputs": {"TEXT": text("done")}},
))

PROGRAMS = {
    "gripper_320_grab_and_drop": gripper_320_grab_and_drop,
    "gripper_ultraarm_grab_and_drop": gripper_ultraarm_grab_and_drop,
}

if __name__ == "__main__":
    for name, ws in PROGRAMS.items():
        for out in (PACKAGE_OUT, SOURCE_OUT):
            os.makedirs(out, exist_ok=True)
            path = os.path.join(out, name + ".json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(ws, f, indent=1)
            print("wrote", path)
