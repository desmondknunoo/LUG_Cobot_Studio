"""Generate the "pick all cubes" block programs for myCobot Studio.

    py -3.13 examples/make_pick_examples.py

Writes one Blockly workspace per case into examples/ and workspaces/:
  pick_all_red_x4, pick_all_blue_x4, pick_all_green_x4, pick_all_yellow_x4   (colour mode, one colour)
  pick_all_mixed_colour                                                       (colour mode, any colour)
  pick_all_mixed_shape                                                        (shape mode)
Each program: observe pose -> "AiKit: pick all ... cubes" -> print done. The bin dropdown on the
block ("by colour / shape", A, B, C, D) is what you change in Studio to pick the drop bin.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def text(s):
    return {"shadow": {"type": "text", "fields": {"TEXT": s}}}


def num(n):
    return {"shadow": {"type": "math_number", "fields": {"NUM": n}}}


def program(banner, pick_block, bin_=""):
    return {"blocks": {"languageVersion": 0, "blocks": [
        {"type": "text_print", "x": 40, "y": 40, "inputs": {"TEXT": text(banner)},
         "next": {"block": {"type": "mc_pose", "fields": {"POSE": "observe"}, "inputs": {"SPEED": num(40)},
         "next": {"block": pick_block | {
         "next": {"block": {"type": "vision_stop",
         "next": {"block": {"type": "mc_pose", "fields": {"POSE": "observe"}, "inputs": {"SPEED": num(40)},
         "next": {"block": {"type": "text_print", "inputs": {"TEXT": text("all done")}}}}}}}}}}}}]}}


def colour_block(colour, bin_=""):
    return {"type": "vision_pick_all", "fields": {"COLOUR": colour, "MODE": "color", "BIN": bin_, "DROP_LOWER_MM": 55}}


def shape_block(shape, bin_=""):
    return {"type": "vision_pick_all_shape", "fields": {"SHAPE": shape, "BIN": bin_}}


CASES = {
    "cubes": {   # coloured cubes, colour recognition
        "cubes_red_x4": program("pick every RED cube (put 4 on the board), then stop", colour_block("red")),
        "cubes_blue_x4": program("pick every BLUE cube (put 4 on the board), then stop", colour_block("blue")),
        "cubes_green_x4": program("pick every GREEN cube (put 4 on the board), then stop", colour_block("green")),
        "cubes_yellow_x4": program("pick every YELLOW cube (put 4 on the board), then stop", colour_block("yellow")),
        "cubes_mixed": program("mixed cubes, colour recognition: each colour goes to its own bin", colour_block("")),
    },
    "qr": {      # cubes carrying the kit's ArUco markers, binned by id
        "qr_id1": program("pick every QR cube with id 1, then stop", {"type": "vision_pick_all_qr", "fields": {"ID": "1", "BIN": ""}}),
        "qr_id2": program("pick every QR cube with id 2, then stop", {"type": "vision_pick_all_qr", "fields": {"ID": "2", "BIN": ""}}),
        "qr_id3": program("pick every QR cube with id 3, then stop", {"type": "vision_pick_all_qr", "fields": {"ID": "3", "BIN": ""}}),
        "qr_id4": program("pick every QR cube with id 4, then stop", {"type": "vision_pick_all_qr", "fields": {"ID": "4", "BIN": ""}}),
        "qr_mixed": program("mixed QR cubes: id 1 -> A, 2 -> B, 3 -> C, 4 -> D", {"type": "vision_pick_all_qr", "fields": {"ID": "", "BIN": ""}}),
        # camera only, the arm does not move: read a QR code and open it if it is a link
        "qr_open_link": {"blocks": {"languageVersion": 0, "blocks": [
            {"type": "text_print", "x": 40, "y": 40, "inputs": {"TEXT": text("show a QR code to the camera (15 s)...")},
             "next": {"block": {"type": "open_link", "inputs": {"TEXT": {"block": {"type": "vision_read_qr", "inputs": {"TIMEOUT": num(15)}}}},
             "next": {"block": {"type": "text_print", "inputs": {"TEXT": text("done")}}}}}}]}},
    },
    "images": {  # the kit's picture cards, recognised against models/cards; each pick is announced out loud
        "images_mixed": program("picture cards: recognise, say the name, pick into the card's bin", {"type": "vision_pick_all_image", "fields": {"NAME": "", "BIN": ""}}),
        "images_recognise_speak": {"blocks": {"languageVersion": 0, "blocks": [   # camera + voice only, the arm does not move
            {"type": "text_print", "x": 40, "y": 40, "inputs": {"TEXT": text("show a picture card to the camera...")},
             "next": {"block": {"type": "speech_say", "inputs": {"TEXT": {"block": {"type": "vision_recognise", "fields": {"MODE": "image"}, "inputs": {"TIMEOUT": num(20)}}}},
             "next": {"block": {"type": "text_print", "inputs": {"TEXT": text("done")}}}}}}]}},
        "images_speak_twi_then_pick": program("say the card name in Twi, then pick it (needs the GhanaNLP key)",
                                              {"type": "speech_language", "fields": {"LANG": "tw"},
                                               "next": {"block": {"type": "vision_pick_all_image", "fields": {"NAME": "", "BIN": ""}}}}),
    },
    "cards": {   # flat cards, shape recognition
        "cards_circles": program("pick every CIRCLE card, then stop", shape_block("circle")),
        "cards_squares": program("pick every SQUARE card, then stop", shape_block("square")),
        "cards_triangles": program("pick every TRIANGLE card, then stop", shape_block("triangle")),
        "cards_rectangles": program("pick every RECTANGLE card, then stop", shape_block("rectangle")),
        "cards_mixed": program("mixed cards, shape recognition: each shape goes to its own bin", shape_block("")),
    },
}

if __name__ == "__main__":
    for group, cases in CASES.items():
        for name, ws in cases.items():
            for path in (os.path.join(ROOT, "examples", group, name + ".json"),
                         os.path.join(ROOT, "workspaces", name + ".json")):
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(ws, f, indent=1)
            print("wrote", group + "/" + name)
