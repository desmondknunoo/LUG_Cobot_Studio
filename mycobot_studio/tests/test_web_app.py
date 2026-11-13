"""The Flask API end to end with the simulated arm (no serial port, no camera)."""
import json

import pytest

from mycobot_studio import app_paths
from mycobot_studio.cli import import_settings
from mycobot_studio.server import StudioContext, create_app


@pytest.fixture
def client(no_serial):
    ctx = StudioContext(enable_speech=False)
    app = create_app(ctx)
    app.testing = True
    yield app.test_client(), ctx
    ctx.close()


def test_page_and_static(client):
    c, _ = client
    page = c.get("/").get_data(as_text=True)
    assert "studio_blocks.js" in page and 'id="model"' in page
    assert c.get("/static/vendor/blockly/blockly.min.js").status_code == 200
    assert c.get("/static/js/studio_app.js").status_code == 200


def test_profiles_and_model_dropdown_data(client):
    c, _ = client
    data = c.get("/api/profiles").get_json()
    ids = [p["id"] for p in data["profiles"]]
    assert data["current"] == "mycobot280_m5"
    for pid in ("mycobot280_m5", "mycobot320_m5", "mecharm270_m5", "mypalletizer260_m5"):
        assert pid in ids


def test_switch_model_persists_and_uses_own_vision_file(client, user_dir):
    c, ctx = client
    r = c.post("/api/profile", json={"id": "mecharm270_m5"})
    assert r.status_code == 200 and r.get_json()["driver"] == "MechArm270"
    assert json.loads((user_dir / "studio_settings.json").read_text())["model"] == "mecharm270_m5"
    assert ctx.vision.config_path.endswith("mecharm270_m5.json")
    assert c.post("/api/profile", json={"id": "nope"}).status_code == 400


def test_connect_jog_pose_and_pump(client):
    c, ctx = client
    assert c.post("/api/connect", json={"port": "SIMULATED"}).get_json()["ok"]
    c.post("/api/cmd", json={"name": "go_pose", "args": ["observe", 30]})
    assert ctx.arm.mc.angles == ctx.arm.profile.observe_pose
    c.post("/api/cmd", json={"name": "pump_on", "args": []})
    assert ctx.arm.mc.outputs == {2: 0, 5: 0}
    assert c.post("/api/cmd", json={"name": "__class__", "args": []}).status_code == 400


def test_gripper_only_model_has_no_camera_and_uses_its_gripper(client):
    c, ctx = client
    assert c.post("/api/profile", json={"id": "mycobot320_m5"}).get_json()["has_camera"] is False
    assert c.post("/api/connect", json={"port": "SIMULATED"}).get_json()["ok"]
    assert c.post("/api/camera/start", json={}).status_code == 400
    assert c.post("/api/vision/start", json={"mode": "color"}).status_code == 400
    assert c.get("/api/status").get_json()["vision"]["supported"] is False
    c.post("/api/cmd", json={"name": "gripper_close", "args": []})
    assert ("set_gripper_state", (1, 100, 1)) in ctx.arm.mc.calls


def test_320_with_camera_offers_vision_and_grips_with_its_gripper(client):
    c, ctx = client
    p = c.post("/api/profile", json={"id": "mycobot320_m5_camera"}).get_json()
    assert p["has_camera"] is True and p["tool"] == "gripper" and p["supports_aikit_picking"] is False
    assert ctx.vision.config_path.endswith("mycobot320_m5_camera.json")
    assert c.post("/api/connect", json={"port": "SIMULATED"}).get_json()["ok"]
    assert c.get("/api/status").get_json()["vision"]["supported"] is True
    c.post("/api/cmd", json={"name": "gripper_close", "args": []})
    assert ("set_gripper_state", (1, 100, 1)) in ctx.arm.mc.calls


def test_run_block_program(client):
    c, ctx = client
    c.post("/api/connect", json={"port": "SIMULATED"})
    c.post("/api/run", json={"code": "mc.sync_send_angles([1, 2, 3, 4, 5, 6], 50)\nprint('done', HOME_POSE[0])"})
    ctx.runner.wait(5)
    msgs = [e["msg"] for e in c.get("/api/log?since=0").get_json()]
    assert "done 0.61" in msgs
    assert ctx.arm.mc.angles == [1, 2, 3, 4, 5, 6]


def test_programs_examples_are_read_only_user_programs_are_not(client, user_dir):
    c, _ = client
    names = c.get("/api/workspaces").get_json()
    assert "cubes_red_x4" in names and "tutorial_A_manual_pick_place" in names
    assert c.delete("/api/workspaces/cubes_red_x4").status_code == 403
    c.put("/api/workspaces/my prog", json={"blocks": {}})
    assert (user_dir / "programs" / "my prog.json").exists()
    assert "my prog" in c.get("/api/workspaces").get_json()
    assert c.delete("/api/workspaces/my prog").get_json()["ok"]
    assert "my prog" not in c.get("/api/workspaces").get_json()


def test_gripper_example_programs_carry_their_coordinates(client):
    """The move blocks must hold real values: Blockly ignores a bare number in an input."""
    c, _ = client
    ws = c.get("/api/workspaces/gripper_ultraarm_grab_and_drop").get_json()
    text = json.dumps(ws)
    assert '"NUM": 340' in text and '"NUM": -340' in text
    ws320 = c.get("/api/workspaces/gripper_320_grab_and_drop").get_json()
    assert '"NUM": -80' in json.dumps(ws320)


def test_first_run_seeds_280_vision_defaults(client, user_dir):
    c, _ = client
    cfg = c.get("/api/vision/config").get_json()
    assert (user_dir / "vision" / "mycobot280_m5.json").exists()
    assert cfg["modes"]["color"]["pick_z"] == 117


def test_import_settings_from_studio_1(tmp_path, user_dir):
    old = tmp_path / "old"
    (old / "workspaces").mkdir(parents=True)
    (old / "vision_config.json").write_text(json.dumps({"camera_index": 1, "modes": {}}))
    (old / "speech.json").write_text(json.dumps({"language": "tw"}))
    (old / "workspaces" / "mine.json").write_text("{}")
    shipped = app_paths.EXAMPLE_PROGRAMS_DIR / "cubes_red_x4.json"
    (old / "workspaces" / "cubes_red_x4.json").write_bytes(shipped.read_bytes())
    import_settings(old, log=lambda *a: None)
    assert json.loads((user_dir / "vision" / "mycobot280_m5.json").read_text())["camera_index"] == 1
    assert json.loads((user_dir / "speech.json").read_text())["language"] == "tw"
    assert (user_dir / "programs" / "mine.json").exists()
    assert not (user_dir / "programs" / "cubes_red_x4.json").exists()      # identical to the shipped example
