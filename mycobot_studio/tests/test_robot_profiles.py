import json

import pytest

from mycobot_studio.robot.robot_profiles import (DEFAULT_PROFILE_ID, MYCOBOT280_M5_AIKIT, get_profile,
                                                 load_profiles)

REQUIRED = ["mycobot280_m5", "mycobot320_m5", "mecharm270_m5", "mypalletizer260_m5"]


def test_default_is_280_m5():
    p = get_profile(DEFAULT_PROFILE_ID)
    assert p.id == "mycobot280_m5"
    assert p.driver == "MyCobot280"
    assert p.default_baud == 115200
    assert p.end_effectors["suction_pump"]["pins"] == [2, 5]
    assert p.observe_pose == [0.61, 45.87, -92.37, -41.3, 2.02, 9.58]
    assert p.aikit == MYCOBOT280_M5_AIKIT
    assert p.verified


@pytest.mark.parametrize("pid", REQUIRED)
def test_required_profiles_exist_and_are_consistent(pid):
    p = get_profile(pid)
    assert len(p.angle_min) == len(p.angle_max) == p.joint_count
    assert len(p.coord_min) == len(p.coord_max) == p.coord_count
    assert all(lo < hi for lo, hi in zip(p.angle_min, p.angle_max))
    assert len(p.observe_pose) == p.joint_count
    assert not p.out_of_limits(p.observe_pose)


def test_every_driver_class_exists_in_pymycobot():
    import pymycobot
    for p in load_profiles().values():
        assert hasattr(pymycobot, p.driver), p.driver


def test_fit_angles_and_coords_for_palletizer():
    p = get_profile("mypalletizer260_m5")
    assert p.fit_angles([1, 2, 3, 4, 5, 6]) == [1, 2, 3, 4]
    assert p.fit_coords([100, 0, 200, 180, 0, 45]) == [100, 0, 200, 45]
    assert get_profile("myarm300_pi").fit_angles([1, 2, 3, 4, 5, 6]) == [1, 2, 3, 4, 5, 6, 0]


def test_out_of_limits_reports_joint():
    p = get_profile("mycobot280_m5")
    assert p.out_of_limits([0, 0, 0, 0, 0, 0]) == []
    assert p.out_of_limits([200, 0, 0, 0, 0, 0]) == [(1, 200, -168, 168)]


def test_user_json_overrides_and_adds(tmp_path):
    (tmp_path / "mycobot320_m5.json").write_text(json.dumps(
        {"end_effectors": {"suction_pump": {"pins": [3, 4]}}, "verified": True}))
    (tmp_path / "my_custom.json").write_text(json.dumps(
        {"name": "Custom", "driver": "MyCobot280", "angle_min": [-1] * 6, "angle_max": [1] * 6}))
    (tmp_path / "broken.json").write_text("{not json")
    msgs = []
    profiles = load_profiles(tmp_path, msgs.append)
    p320 = profiles["mycobot320_m5"]
    assert p320.end_effectors["suction_pump"]["pins"] == [3, 4]
    assert p320.end_effectors["suction_pump"]["type"] == "basic_output"     # merged, not replaced
    assert p320.verified
    assert profiles["my_custom"].name == "Custom"
    assert any("broken.json" in m for m in msgs)
