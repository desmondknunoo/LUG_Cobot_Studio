"""Colour detection rules, on synthetic images. No camera, arm or config file is touched."""
import cv2
import numpy as np
import pytest

from mycobot_studio.vision.aikit_vision import HSV, Vision, colour_ranges


@pytest.fixture
def vision():
    """A calibrated Vision without running __init__: 1 px = 1 mm, image centre = ArUco centre."""
    v = Vision.__new__(Vision)
    v.cfg = {"modes": {"color": {"camera_x": 135, "camera_y": 20}}}
    v.mode, v.target = "color", None
    v.c_x = v.c_y = 200.0
    v.ratio = 1.0
    v.crop_x0 = v.crop_y0 = 0
    v.skip_spots = []
    return v


def frame(*cubes):
    """400x400 grey board with (centre_x, centre_y, side, bgr) squares on it."""
    img = np.full((400, 400, 3), 128, np.uint8)
    for cx, cy, side, bgr in cubes:
        h = side // 2
        cv2.rectangle(img, (cx - h, cy - h), (cx + h, cy + h), bgr, -1)
    return img


def hue_bgr(hue):
    """A fully saturated BGR colour with the given OpenCV hue (0..179)."""
    return tuple(int(c) for c in cv2.cvtColor(np.uint8([[[hue, 230, 220]]]), cv2.COLOR_HSV2BGR)[0, 0])


def test_yellow_and_green_ranges_do_not_overlap():
    (y_lo, y_hi), (g_lo, g_hi) = HSV["yellow"], HSV["green"]
    assert y_hi[0] < g_lo[0]


@pytest.mark.parametrize("hue,expected", [(25, "yellow"), (30, "yellow"), (45, "green"), (60, "green"), (80, "green")])
def test_cube_hue_gets_the_right_colour(vision, hue, expected):
    res = vision.color_detect(frame((200, 200, 60, hue_bgr(hue))))
    assert res is not None and res[2] == expected


# A camera whose white balance turns yellow green-ish and red pinkish (measured on the 320's USB camera).
CAMERA_320 = {"yellow": [[25, 40, 190], [50, 255, 255]],
              "red": [[[0, 20, 120], [10, 255, 255]], [[135, 20, 120], [179, 255, 255]]],
              "green": [[65, 130, 30], [95, 255, 255]],
              "blue": [[97, 150, 80], [125, 255, 255]]}


def hsv_bgr(h, s, v):
    return tuple(int(c) for c in cv2.cvtColor(np.uint8([[[h, s, v]]]), cv2.COLOR_HSV2BGR)[0, 0])


@pytest.mark.parametrize("hsv,expected", [((38, 105, 237), "yellow"), ((163, 66, 190), "red"),
                                          ((141, 33, 225), "red"), ((5, 150, 200), "red"),
                                          ((87, 255, 90), "green"), ((101, 255, 240), "blue")])
def test_camera_colour_table_from_the_vision_config(vision, hsv, expected):
    vision.cfg["hsv"] = CAMERA_320
    res = vision.color_detect(frame((200, 200, 80, hsv_bgr(*hsv))))
    assert res is not None and res[2] == expected


def test_the_default_table_misreads_that_camera(vision):
    """Why the 320 needs its own table: its yellow lands in the default green range."""
    assert vision.color_detect(frame((200, 200, 80, hsv_bgr(38, 105, 237))))[2] == "green"


def test_pale_table_and_dark_shadow_are_not_cubes(vision):
    vision.cfg["hsv"] = CAMERA_320
    img = frame((200, 200, 120, hsv_bgr(100, 53, 208)),   # bluish-grey wood
                (80, 80, 60, hsv_bgr(85, 61, 60)))         # dark teal shadow
    assert vision.color_detect(img) is None


def test_adjacent_cubes_get_their_own_boxes(vision):
    vision.cfg["hsv"] = CAMERA_320
    vision.target = "green"
    img = frame((160, 200, 80, hsv_bgr(38, 105, 237)), (240, 200, 80, hsv_bgr(87, 255, 90)))
    x, _, label, _ = vision.color_detect(img)
    assert label == "green" and abs(x - 240) < 3


def test_bad_colour_tables_are_refused(vision, tmp_path):
    with pytest.raises(ValueError):
        colour_ranges({"purple": [[0, 0, 0], [10, 255, 255]]})
    with pytest.raises(ValueError):
        colour_ranges({"red": [[20, 0, 0], [10, 255, 255]]})
    assert list(colour_ranges(None)) == list(HSV)


def test_skipped_cube_is_passed_over_for_the_next_one(vision):
    yellow = hue_bgr(28)
    img = frame((120, 200, 80, yellow), (300, 200, 60, yellow))       # the big one is the stuck one
    big_x, big_y = vision.get_position(120, 200, "color")
    vision.skip_spots.append((big_x, big_y, "yellow"))
    res = vision.color_detect(img)
    assert res is not None and abs(res[0] - 300) < 2


def test_only_skipped_cubes_left_means_nothing_found(vision):
    img = frame((120, 200, 80, hue_bgr(28)))
    vision.skip_spots.append((*vision.get_position(120, 200, "color"), "yellow"))
    assert vision.color_detect(img) is None


def test_skip_spot_only_applies_to_its_own_colour(vision):
    img = frame((120, 200, 80, hue_bgr(60)))                            # green cube where a yellow was skipped
    vision.skip_spots.append((*vision.get_position(120, 200, "color"), "yellow"))
    res = vision.color_detect(img)
    assert res is not None and res[2] == "green"


def test_cube_that_beats_every_retry_is_skipped_not_retried_forever(vision):
    import threading

    calls = []

    class FakeArm:
        def call(self, name, *a):
            calls.append(name)

        def wait_in_position(self, *a, **k):
            return True

        def pump_off(self):
            pass

        def release(self):
            pass

    vision.robot = FakeArm()
    vision.pick_stop, vision.pick_done = threading.Event(), threading.Event()
    vision.picks, vision.auto = 0, True
    vision.speaker = None
    vision._geometry = lambda: {"observe_pose": [0, 0, 0, 0, 0, 0]}
    vision._grasp = lambda *a, **k: None
    vision._detect_now = lambda label, mode, near=None: (150.0, 30.0, 0.0, 0.0)   # never moves: every grab misses
    vision.log = lambda msg: None

    vision._pick_job(150.0, 30.0, 0, "yellow", "color")

    assert vision.picks == 0
    assert vision.skip_spots == [(150.0, 30.0, "yellow")]
    assert calls[-1] == "send_angles"                     # back to the observe pose
    assert vision._skipped(155.0, 32.0, "yellow") and not vision._skipped(155.0, 32.0, "red")


def test_grab_check_looks_at_the_cube_nearest_the_pick_spot(vision):
    red = (0, 0, 220)
    img = frame((100, 100, 90, red), (300, 300, 60, red))               # larger red cube far from the pick
    vision.target = "red"
    near = vision.get_position(300, 300, "color")
    res = vision.color_detect(img, near=near)
    assert res is not None and abs(res[0] - 300) < 2 and abs(res[1] - 300) < 2
