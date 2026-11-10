"""A stand-in for a pymycobot arm that never touches a serial port.

Used by the tests, the packaging smoke test and the "Simulated arm" entry in the port list, so the
GUI and block programs can be tried without hardware (or while another program holds the port).
Moves complete instantly; every call is recorded in `calls`.
"""
import threading


class SimulatedArm:
    def __init__(self, joint_count=6, coord_count=6, port="SIMULATED", baudrate=115200):
        self.port, self.baudrate = port, baudrate
        self.joint_count, self.coord_count = joint_count, coord_count
        self.angles = [0.0] * joint_count
        self.coords = [150.0, 0.0, 200.0, 180.0, 0.0, 0.0][:coord_count] + [0.0] * max(0, coord_count - 6)
        self.outputs = {}
        self.gripper = 100
        self.color = (0, 0, 0)
        self.powered = True
        self.calls = []
        self._lock = threading.Lock()

    def _rec(self, name, *args):
        with self._lock:
            self.calls.append((name, args))

    # motion
    def get_angles(self):
        self._rec("get_angles")
        return list(self.angles)

    def get_coords(self):
        self._rec("get_coords")
        return list(self.coords)

    def send_angles(self, angles, speed, *_):
        self._rec("send_angles", list(angles), speed)
        self.angles = [float(a) for a in angles][: self.joint_count]

    def sync_send_angles(self, angles, speed, timeout=15):
        self.send_angles(angles, speed)

    def send_angle(self, joint, degree, speed):
        self._rec("send_angle", joint, degree, speed)
        self.angles[int(joint) - 1] = float(degree)

    def send_coords(self, coords, speed, mode=None):
        self._rec("send_coords", list(coords), speed, mode)
        self.coords = [float(c) for c in coords][: self.coord_count]

    def sync_send_coords(self, coords, speed, mode=0, timeout=15):
        self.send_coords(coords, speed, mode)

    def send_coord(self, axis, value, speed):
        self._rec("send_coord", axis, value, speed)
        self.coords[int(axis) - 1] = float(value)

    def jog_increment(self, joint, increment, speed):
        self._rec("jog_increment", joint, increment, speed)
        self.angles[int(joint) - 1] += float(increment)

    jog_increment_angle = jog_increment

    def jog_angle(self, joint, direction, speed):
        self._rec("jog_angle", joint, direction, speed)

    def jog_coord(self, axis, direction, speed):
        self._rec("jog_coord", axis, direction, speed)

    def is_in_position(self, data, kind=0):
        self._rec("is_in_position", list(data), kind)
        return 1

    def is_moving(self):
        return 0

    def stop(self):
        self._rec("stop")

    # power / servos
    def power_on(self):
        self._rec("power_on")
        self.powered = True

    def power_off(self):
        self._rec("power_off")
        self.powered = False

    def is_power_on(self):
        return 1 if self.powered else 0

    def release_all_servos(self, *_):
        self._rec("release_all_servos")

    def focus_servo(self, servo_id):
        self._rec("focus_servo", servo_id)

    # io / tools
    def set_basic_output(self, pin, value):
        self._rec("set_basic_output", pin, value)
        self.outputs[int(pin)] = int(value)

    def get_basic_input(self, pin):
        return 1

    def set_color(self, r=0, g=0, b=0):
        self._rec("set_color", r, g, b)
        self.color = (r, g, b)

    def set_gripper_state(self, flag, speed, *rest):
        self._rec("set_gripper_state", flag, speed, *rest)
        self.gripper = 0 if int(flag) else 100

    def set_gripper_value(self, value, speed, *_):
        self._rec("set_gripper_value", value, speed)
        self.gripper = int(value)

    def set_gripper_mode(self, mode):
        self._rec("set_gripper_mode", mode)

    def get_gripper_value(self, *_):
        return self.gripper

    def is_gripper_moving(self):
        return 0

    def set_fresh_mode(self, mode):
        self._rec("set_fresh_mode", mode)

    def get_error_information(self):
        return 0

    def clear_error_information(self):
        self._rec("clear_error_information")

    def get_basic_version(self):
        return "simulated"

    def close(self):
        self._rec("close")
