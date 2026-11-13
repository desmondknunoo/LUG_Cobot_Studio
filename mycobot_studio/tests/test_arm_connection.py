"""The connection layer, with a fake pymycobot class standing in for the real arm."""
import pymycobot
import pytest

from mycobot_studio.robot import SIMULATED_PORT, ArmConnection, get_profile
from mycobot_studio.robot.simulated_arm import SimulatedArm


class FakeSerial:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def fake_class(record):
    class FakeArm(SimulatedArm):
        def __init__(self, port, baud):
            super().__init__(6, 6, port, baud)
            self._serial_port = FakeSerial()
            record.append((type(self).__name__, port, baud))
    return FakeArm


def test_280_m5_opens_mycobot280_on_com3_at_115200(monkeypatch, no_serial):
    opened = []
    monkeypatch.setattr(pymycobot, "MyCobot280", fake_class(opened))
    arm = ArmConnection(lambda *a: None)
    angles = arm.connect("COM3")
    assert opened == [("FakeArm", "COM3", 115200)]
    assert angles == [0.0] * 6
    assert arm.status()["model"] == "mycobot280_m5"
    serial_port = arm.mc._serial_port
    arm.disconnect()
    assert serial_port.closed and not arm.connected


def test_280_m5_pump_uses_pins_2_and_5_low_on():
    arm = ArmConnection(lambda *a: None)
    arm.connect(SIMULATED_PORT)
    arm.pump_on()
    assert arm.mc.outputs == {2: 0, 5: 0}
    arm.pump_off()
    assert arm.mc.outputs == {2: 1, 5: 1}


def test_profile_grippers_use_their_native_open_and_close_values():
    arm320 = ArmConnection(lambda *a: None, get_profile("mycobot320_m5"))
    arm320.connect(SIMULATED_PORT)
    arm320.gripper_open()
    arm320.gripper_close()
    assert ("set_gripper_mode", (0,)) in arm320.mc.calls      # transparent mode, sent once
    assert ("set_gripper_state", (0, 100, 1)) in arm320.mc.calls  # 320: 0 = open, adaptive gripper
    assert ("set_gripper_state", (1, 100, 1)) in arm320.mc.calls  # 320: 1 = close
    assert sum(c[0] == "set_gripper_mode" for c in arm320.mc.calls) == 1

    ultra = ArmConnection(lambda *a: None, get_profile("ultraarm_p340"))
    ultra.connect(SIMULATED_PORT)
    ultra.gripper_open()
    assert ultra.mc.calls[-1] == ("set_gripper_state", (100, 500))   # ultraArm: 100 = full open
    ultra.gripper_close()
    assert ultra.mc.calls[-1] == ("set_gripper_state", (0, 500))     # ultraArm: 0 = full close


def test_grip_and_release_follow_the_profile_tool():
    pump = ArmConnection(lambda *a: None)                      # 280 M5: pump
    pump.connect(SIMULATED_PORT)
    pump.grip()
    assert pump.mc.outputs == {2: 0, 5: 0}
    pump.release()
    assert pump.mc.outputs == {2: 1, 5: 1}

    gripper = ArmConnection(lambda *a: None, get_profile("mycobot320_m5"))
    gripper.connect(SIMULATED_PORT)
    gripper.call("grip")                                        # the same commands the GUI and blocks send
    assert gripper.mc.calls[-1] == ("set_gripper_state", (1, 100, 1))
    gripper.call("release")
    assert gripper.mc.calls[-1] == ("set_gripper_state", (0, 100, 1))


def test_tool_commands_need_a_connection():
    arm = ArmConnection(lambda *a: None, get_profile("ultraarm_p340"))
    with pytest.raises(RuntimeError, match="not connected"):
        arm.call("grip")
    with pytest.raises(RuntimeError, match="not connected"):
        arm.call("gripper_open")


def test_280_m5_six_value_lists_pass_through_unchanged():
    arm = ArmConnection(lambda *a: None)
    arm.connect(SIMULATED_PORT)
    arm.call("send_coords", [150, 0, 200, 180, 0, 0], 40, 1)
    assert arm.mc.calls[-1] == ("send_coords", ([150, 0, 200, 180, 0, 0], 40, 1))


def test_palletizer_gets_four_values_and_no_mode():
    arm = ArmConnection(lambda *a: None, get_profile("mypalletizer260_m5"))
    arm.connect(SIMULATED_PORT)
    arm.call("send_angles", [1, 2, 3, 4, 5, 6], 50)
    assert arm.mc.angles == [1, 2, 3, 4]
    arm.call("send_coords", [100, 0, 200, 180, 0, 45], 40, 1)
    assert arm.mc.calls[-1] == ("send_coords", ([100.0, 0.0, 200.0, 45.0], 40, None))


def test_whitelist_and_unsupported_calls():
    arm = ArmConnection(lambda *a: None)
    arm.connect(SIMULATED_PORT)
    with pytest.raises(AttributeError):
        arm.call("_serial_port")
    with pytest.raises(RuntimeError, match="not supported"):
        arm.call("get_robot_id")


def test_model_switch_disconnects():
    arm = ArmConnection(lambda *a: None)
    arm.connect(SIMULATED_PORT)
    arm.set_profile("mecharm270_m5")
    assert not arm.connected
    assert arm.profile.driver == "MechArm270"


def test_ports_list_offers_the_simulator():
    assert any(p["device"] == SIMULATED_PORT for p in ArmConnection.ports())


# --- what a real myCobot 320 M5 session showed: silent controller, busy port, renumbered port, unplug ---

class SilentArm(SimulatedArm):
    """Port opens, but the controller sends nothing back: pymycobot then returns -1."""
    def __init__(self, port, baud):
        super().__init__(6, 6, port, baud)
        self._serial_port = FakeSerial()

    def get_angles(self):
        return -1


def test_silent_controller_is_not_reported_as_connected():
    arm = ArmConnection(lambda *a: None, get_profile("mycobot320_m5"),
                        driver_factory=lambda prof, port, baud: SilentArm(port, baud))
    with pytest.raises(RuntimeError, match="did not answer.*Transponder"):
        arm.connect("COM4")
    assert not arm.connected
    assert "Transponder" in arm.status()["error"]


def test_first_lost_reply_is_retried():
    class SlowStart(SimulatedArm):
        reads = 0

        def get_angles(self):
            SlowStart.reads += 1
            return -1 if SlowStart.reads == 1 else super().get_angles()
    arm = ArmConnection(lambda *a: None, driver_factory=lambda prof, port, baud: SlowStart(6, 6, port, baud))
    assert arm.connect("COM4") == [0.0] * 6


def _refuse(message):
    def factory(prof, port, baud):
        raise Exception(message)
    return factory


def test_busy_port_says_another_program_holds_it(monkeypatch):
    monkeypatch.setattr(ArmConnection, "ports", staticmethod(lambda: [{"device": "COM4", "robot": True}]))
    arm = ArmConnection(lambda *a: None,
                        driver_factory=_refuse("could not open port 'COM4': PermissionError(13, 'Access is denied.')"))
    with pytest.raises(RuntimeError, match="in use by another program"):
        arm.connect("COM4")


def test_renumbered_port_falls_back_to_the_only_robot_port(monkeypatch):
    monkeypatch.setattr(ArmConnection, "ports", staticmethod(lambda: [
        {"device": "COM1", "robot": False}, {"device": "COM3", "robot": True}]))

    def factory(prof, port, baud):
        if port == "COM4":
            raise Exception("could not open port 'COM4': FileNotFoundError(2, 'The system cannot find the file')")
        return SimulatedArm(6, 6, port, baud)
    arm = ArmConnection(lambda *a: None, driver_factory=factory)
    arm.connect("COM4")
    assert arm.port == "COM3"


def test_missing_port_without_a_single_candidate_lists_what_exists(monkeypatch):
    monkeypatch.setattr(ArmConnection, "ports", staticmethod(lambda: [
        {"device": "COM1", "robot": False}, {"device": "COM5", "robot": True}, {"device": "COM6", "robot": True}]))
    arm = ArmConnection(lambda *a: None,
                        driver_factory=_refuse("could not open port 'COM4': FileNotFoundError(2, 'cannot find')"))
    with pytest.raises(RuntimeError, match="does not exist.*COM5, COM6"):
        arm.connect("COM4")


def test_unplugged_arm_drops_the_connection():
    class Unplugged(SimulatedArm):
        alive = True

        def get_angles(self):
            if not Unplugged.alive:
                raise PermissionError(13, "Access is denied.")
            return super().get_angles()
    arm = ArmConnection(lambda *a: None, driver_factory=lambda prof, port, baud: Unplugged(6, 6, port, baud))
    arm.connect("COM4")
    Unplugged.alive = False
    st = arm.status()
    assert not st["connected"] and not arm.connected
    assert "Lost the connection on COM4" in st["error"]
