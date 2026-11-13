"""Research mode: per-attempt CSV rows and the retry / learning switches. No camera or arm is used."""
import csv
import threading

import pytest

from mycobot_studio.research_log import FIELDS, research_settings
from mycobot_studio.vision.aikit_vision import ZONE_NAMES, Vision


class FakeArm:
    def call(self, *a, **k):
        pass

    def wait_in_position(self, *a, **k):
        return True

    def pump_off(self):
        pass

    def release(self):
        pass


@pytest.fixture
def vision(tmp_path):
    v = Vision.__new__(Vision)
    v.config_path = str(tmp_path / "vision.json")
    v.cfg = v._load_config()
    v.robot = FakeArm()
    v.pick_stop, v.pick_done = threading.Event(), threading.Event()
    v.picks, v.auto, v.mode = 0, False, None
    v.skip_spots = []
    v.speaker = None
    v._fit = None
    v._geometry = lambda: {"observe_pose": [0, 0, 0, 0, 0, 0]}
    v._grasp = lambda *a, **k: None
    v._place = lambda zone: True
    v._announce = lambda *a: None
    v.save_config = lambda new: v.cfg      # keep learned points in memory only
    v.log = lambda msg: None
    return v


def rows(vision):
    path = vision.config_path.replace("vision.json", "research_trials.csv")
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def research(vision, **kw):
    vision.cfg["research"] = research_settings({"research": dict(enabled=True, condition="C2", run_id="r1", **kw)})


def test_off_by_default_and_writes_nothing(vision, tmp_path):
    assert research_settings(vision.cfg)["enabled"] is False
    vision._detect_now = lambda label, mode, near=None: None          # picked first time
    vision._pick_job(150.0, 30.0, 0, "red", "color", uv=(10.0, 20.0))
    assert vision.picks == 1
    assert not (tmp_path / "research_trials.csv").exists()


def test_every_missed_attempt_is_a_row_and_the_last_is_gave_up(vision):
    research(vision, max_attempts=3)
    vision._detect_now = lambda label, mode, near=None: (150.0, 30.0, 0.0, 0.0)   # never moves
    vision._pick_job(150.0, 30.0, 1, "red", "color", uv=(10.0, 20.0))
    r = rows(vision)
    assert list(r[0].keys()) == FIELDS
    assert [x["result"] for x in r] == ["missed", "missed", "gave_up"]
    assert [x["attempt_idx"] for x in r] == ["0", "1", "2"]
    assert r[1]["offset_dx"] == "6" and r[1]["target_x"] == "156.00"
    assert r[0]["check_seen"] == "1" and r[0]["check_dist_mm"] == "0.00"
    assert {x["condition"] for x in r} == {"C2"} and {x["run_id"] for x in r} == {"r1"}
    assert r[0]["bin"] == ZONE_NAMES[1] and r[0]["ground_truth"] == ""
    assert vision.skip_spots == [(150.0, 30.0, "red")]


def test_max_attempts_one_means_no_retries(vision):
    research(vision, max_attempts=1)
    vision._detect_now = lambda label, mode, near=None: (150.0, 30.0, 0.0, 0.0)
    vision._pick_job(150.0, 30.0, 0, "red", "color")
    assert [x["result"] for x in rows(vision)] == ["gave_up"]


def test_success_after_a_retry_is_logged_and_learned(vision):
    research(vision)
    seen = iter([(150.0, 30.0, 5.0, 5.0), None])                      # miss, then gone
    vision._detect_now = lambda label, mode, near=None: next(seen)
    vision._pick_job(150.0, 30.0, 0, "red", "color", uv=(10.0, 20.0))
    r = rows(vision)
    assert [x["result"] for x in r] == ["missed", "picked"]
    assert r[1]["check_seen"] == "0" and r[1]["check_dist_mm"] == ""
    assert len(vision.cfg["calib"]) == 1 and vision.picks == 1


def test_learning_off_stores_no_points_and_ignores_the_fit(vision):
    research(vision, learning=False)
    vision.cfg["calib"] = [{"u": u, "v": v, "X": 100 + u, "Y": v} for u in (-40, 0, 40) for v in (-40, 0, 40)]
    assert vision._affine() is None
    vision._detect_now = lambda label, mode, near=None: None
    vision._pick_job(150.0, 30.0, 0, "red", "color", uv=(10.0, 20.0))
    assert len(vision.cfg["calib"]) == 9
    assert rows(vision)[0]["fit_active"] == "0"


def test_learning_switch_is_ignored_while_research_mode_is_off(vision):
    vision.cfg["research"] = research_settings({"research": {"enabled": False, "learning": False}})
    vision.cfg["calib"] = [{"u": u, "v": v, "X": 100 + u, "Y": v} for u in (-40, 0, 40) for v in (-40, 0, 40)]
    assert vision._affine() is not None


def test_research_settings_are_saved_merged_and_reloaded(tmp_path):
    v = Vision.__new__(Vision)
    v.config_path = str(tmp_path / "vision.json")
    v.cfg = v._load_config()
    v._fit = None
    v.save_config({"research": {"enabled": True, "condition": "C1", "max_attempts": "5"}})
    v.save_config({"research": {"run_id": "day2"}})
    s = v._load_config()["research"]
    assert (s["enabled"], s["condition"], s["run_id"], s["max_attempts"], s["learning"]) == (True, "C1", "day2", 5, True)
