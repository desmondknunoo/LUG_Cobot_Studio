import json

import pytest

from mycobot_studio.robot.robot_profiles import (DEFAULT_PROFILE_ID, MYCOBOT280_M5_AIKIT, get_profile,
                                                 load_profiles)

REQUIRED = ["mycobot280_m5", "mycobot320_m5", "mycobot320_m5_camera", "mecharm270_m5", "mypalletizer260_m5"]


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


def test_gripper_only_profiles_do_not_offer_camera_or_pump():
    for pid in ("mycobot320_m5", "ultraarm_p340"):
        p = get_profile(pid)
        assert p.supports_gripper
        assert not p.supports_pump
        assert not p.has_camera
        assert p.tool == "gripper"


def test_320_with_camera_has_the_camera_and_the_320_gripper():
    cam, plain = get_profile("mycobot320_m5_camera"), get_profile("mycobot320_m5")
    assert cam.has_camera and not plain.has_camera
    assert cam.driver == plain.driver == "MyCobot320"
    assert cam.end_effectors == plain.end_effectors
    assert cam.end_effectors["gripper"] is not plain.end_effectors["gripper"]   # overrides stay separate
    assert (cam.angle_min, cam.angle_max) == (plain.angle_min, plain.angle_max)
    assert (cam.coord_min, cam.coord_max) == (plain.coord_min, plain.coord_max)
    assert cam.tool == "gripper" and not cam.supports_pump
    assert cam.aikit is None and not cam.verified    # picking waits for poses taught on a real arm


def test_pump_profiles_use_the_pump_as_their_tool():
    for pid in ("mycobot280_m5", "mecharm270_m5", "mypalletizer260_m5"):
        assert get_profile(pid).tool == "suction_pump"


def test_gripper_profiles_keep_their_native_open_and_close_values():
    p320 = get_profile("mycobot320_m5").end_effectors["gripper"]
    assert (p320["open"], p320["close"], p320["speed"]) == (0, 1, 100)
    ultra = get_profile("ultraarm_p340").end_effectors["gripper"]
    assert (ultra["open"], ultra["close"], ultra["speed"]) == (100, 0, 500)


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
        {"end_effectors": {"gripper": {"speed": 42},
                           "suction_pump": {"type": "basic_output", "pins": [3, 4]}}, "verified": True}))
    (tmp_path / "my_custom.json").write_text(json.dumps(
        {"name": "Custom", "driver": "MyCobot280", "angle_min": [-1] * 6, "angle_max": [1] * 6}))
    (tmp_path / "broken.json").write_text("{not json")
    msgs = []
    profiles = load_profiles(tmp_path, msgs.append)
    p320 = profiles["mycobot320_m5"]
    assert p320.end_effectors["suction_pump"]["pins"] == [3, 4]       # a pump can be added back
    assert p320.end_effectors["gripper"]["speed"] == 42                # overridden
    assert p320.end_effectors["gripper"]["open"] == 0                  # merged, not replaced
    assert p320.end_effectors["gripper"]["close"] == 1
    assert p320.verified
    assert profiles["my_custom"].name == "Custom"
    assert any("broken.json" in m for m in msgs)
