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
