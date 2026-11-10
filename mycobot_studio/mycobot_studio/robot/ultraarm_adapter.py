"""Gives pymycobot's ultraArm (G-code based) the method names the rest of Studio uses."""
import time


class UltraArmAdapter:
    def __init__(self, port, baudrate=115200):
        from pymycobot import ultraArm
        self._arm = ultraArm(port, int(baudrate))
        self._serial_port = getattr(self._arm, "_serial_port", None)
        self._arm.go_zero()          # the ultraArm must home after power-up before it accepts moves

    def get_angles(self):
        return self._arm.get_angles_info()

    def get_coords(self):
        return self._arm.get_coords_info()

    def send_angles(self, angles, speed, *_):
        self._arm.set_angles(list(angles), int(speed))

    def sync_send_angles(self, angles, speed, timeout=15):
        self.send_angles(angles, speed)
        self._wait(timeout)

    def send_angle(self, joint, degree, speed):
        self._arm.set_angle(int(joint), degree, int(speed))

    def send_coords(self, coords, speed, mode=None):
        self._arm.set_coords(list(coords), int(speed))

    def sync_send_coords(self, coords, speed, mode=0, timeout=15):
        self.send_coords(coords, speed)
        self._wait(timeout)

    def send_coord(self, axis, value, speed):
        self._arm.set_coord(int(axis), value, int(speed))

    def jog_increment(self, joint, increment, speed):
        cur = self.get_angles() or []
        if len(cur) >= int(joint):
            self._arm.set_angle(int(joint), cur[int(joint) - 1] + float(increment), int(speed))

    def is_moving(self):
        return 0 if self._arm.is_moving_end() == 1 else 1

    def is_in_position(self, data, kind=0):
        return 1 if self._arm.is_moving_end() == 1 else 0

    def _wait(self, timeout):
        end = time.time() + timeout
        while time.time() < end and self._arm.is_moving_end() != 1:
            time.sleep(0.1)

    def stop(self):
        self._arm.set_jog_stop()

    def power_on(self):
        self._arm.power_on()

    def release_all_servos(self, *_):
        self._arm.release_all_servos()

    def set_gpio_state(self, state):
        self._arm.set_gpio_state(int(state))

    def set_gripper_state(self, flag, speed, *_):
        self._arm.set_gripper_state(int(flag), int(speed))

    def set_gripper_value(self, value, speed, *_):
        # ultraArm: 0 = full close, 100 = full open, so the raw value maps straight through.
        self._arm.set_gripper_state(int(value), int(speed))

    def close(self):
        self._arm.close()
