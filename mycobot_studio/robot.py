"""Thread-safe wrapper around pymycobot's MyCobot280 (myCobot 280 M5 over USB)."""
import threading
import time

import serial.tools.list_ports
from pymycobot import MyCobot280

# Basic-output pins on the M5 base that switch the AiKit suction pump. LOW = pump on.
PUMP_PINS = (2, 5)

# The only MyCobot280 methods the GUI and block programs may call.
ALLOWED = {
    "power_on", "power_off", "is_power_on", "release_all_servos", "focus_servo", "release_servo",
    "get_angles", "send_angle", "send_angles", "sync_send_angles",
    "get_coords", "send_coord", "send_coords", "sync_send_coords",
    "is_in_position", "is_moving", "jog_angle", "jog_coord", "jog_increment", "stop",
    "set_color", "set_basic_output", "get_basic_input", "set_digital_output", "get_digital_input",
    "set_gripper_value", "get_gripper_value", "set_gripper_state", "set_gripper_mode", "is_gripper_moving",
    "set_fresh_mode", "get_fresh_mode", "set_free_mode", "get_error_information", "clear_error_information",
    "get_encoders", "get_radians", "send_radians", "set_pwm_output",
    "get_joint_min_angle", "get_joint_max_angle", "get_basic_version", "get_robot_id",
}


class Robot:
    def __init__(self, log=print):
        self.mc = None
        self.port = None
        self.baud = 115200
        self.lock = threading.RLock()
        self.log = log
        self.last_error = ""

    @staticmethod
    def ports():
        return [{"device": p.device, "desc": p.description}
                for p in serial.tools.list_ports.comports()]

    @property
    def connected(self):
        return self.mc is not None

    def connect(self, port, baud=115200):
        with self.lock:
            self.disconnect()
            mc = MyCobot280(port, int(baud))
            time.sleep(0.3)
            angles = mc.get_angles()
            if not angles:
                try:
                    mc._serial_port.close()
                except Exception:
                    pass
                raise RuntimeError(f"No reply from the arm on {port}")
            self.mc, self.port, self.baud = mc, port, int(baud)
            self.log(f"Connected to {port} @ {baud}; angles {angles}")
            return angles

    def disconnect(self):
        with self.lock:
            if self.mc is None:
                return
            try:
                self.mc._serial_port.close()
            except Exception:
                pass
            self.mc = None
            self.log(f"Disconnected from {self.port}")

    def call(self, name, *args):
        if name not in ALLOWED:
            raise AttributeError(f"'{name}' is not an allowed robot command")
        with self.lock:
            if self.mc is None:
                raise RuntimeError("Robot is not connected")
            return getattr(self.mc, name)(*args)

    def read(self, name, retries=3):
        """get_* calls return None/-1 now and then on a busy line; retry a few times."""
        for _ in range(retries):
            val = self.call(name)
            if isinstance(val, list) and val:
                return val
            time.sleep(0.05)
        return None

    def pump_on(self):
        for pin in PUMP_PINS:
            self.call("set_basic_output", pin, 0)

    def pump_off(self):
        for pin in PUMP_PINS:
            self.call("set_basic_output", pin, 1)

    def wait_in_position(self, data, kind, timeout=12.0, stop_event=None, strict=False):
        """Block until the arm reports it reached `data` (kind 0 = angles, 1 = coords).

        This firmware rarely answers 1 to is_in_position for coordinates, so once the arm has
        had a moment to start, "not moving any more" also counts as arrived - unless `strict`,
        which trusts only is_in_position (use it where a premature return would be harmful).
        """
        start = time.time()
        end = start + timeout
        while time.time() < end:
            if stop_event is not None and stop_event.is_set():
                return False
            try:
                if self.call("is_in_position", data, kind) == 1:
                    time.sleep(0.1)
                    return True
                if not strict and time.time() - start > 1.0 and self.call("is_moving") == 0:
                    time.sleep(0.2)
                    return True
            except Exception as e:
                self.log(f"is_in_position failed: {e}")
                return False
            time.sleep(0.1)
        self.log("Timed out waiting for the arm to reach position")
        return False

    def status(self):
        st = {"connected": self.connected, "port": self.port, "baud": self.baud,
              "angles": None, "coords": None, "busy": False, "error": self.last_error}
        if not self.connected:
            return st
        if not self.lock.acquire(timeout=0.4):
            st["busy"] = True
            return st
        try:
            st["angles"] = self.read("get_angles", 1)
            st["coords"] = self.read("get_coords", 1)
            self.last_error = ""
            st["error"] = ""
        except Exception as e:
            self.last_error = str(e)
            st["error"] = self.last_error
        finally:
            self.lock.release()
        return st
