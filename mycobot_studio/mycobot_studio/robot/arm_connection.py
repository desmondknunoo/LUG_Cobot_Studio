"""Thread-safe connection to one Elephant Robotics arm, driven by a RobotProfile.

For the default myCobot 280 M5 profile this does exactly what Studio 1.x's robot.py did:
`MyCobot280(port, 115200)`, a 0.3 s settle, `get_angles()` as the liveness check, the same
whitelist of callable methods and the same in-position wait.
"""
import threading
import time

from mycobot_studio.robot.end_effectors import set_gripper, set_suction_pump
from mycobot_studio.robot.robot_profiles import DEFAULT_PROFILE_ID, get_profile, load_profiles
from mycobot_studio.robot.simulated_arm import SimulatedArm

SIMULATED_PORT = "SIMULATED"

# USB-serial chips on Elephant Robotics controllers: WCH CH340/CH9102 (M5Stack Basic), Silicon Labs
# CP210x, FTDI. Used to spot the arm when Windows gives it a new COM number after a replug.
ROBOT_USB_VIDS = {0x1A86, 0x10C4, 0x0403}

# A port opened fine but the controller never answered: almost always power or the screen's mode.
NO_REPLY_HINT = ("Check that the arm's power supply is on (USB alone only powers the screen) and that the "
                 "controller screen is set to Transponder > USB UART.")


def _replied(value):
    """pymycobot returns -1 (or None) when the controller sends nothing back; a real reply is a list."""
    return isinstance(value, list) and len(value) > 0


def explain_port_error(port, err, available=()):
    """Turn a pyserial open failure into something a student can act on."""
    text = str(err)
    if "Access is denied" in text or "PermissionError" in text or "Permission denied" in text or "busy" in text:
        return (f"{port} is in use by another program (another Studio window, a Python script, "
                f"a VS Code debug session or myStudio). Close it and connect again.")
    if "FileNotFoundError" in text or "cannot find" in text or "No such file" in text:
        others = ", ".join(p for p in available if p != port)
        return (f"{port} does not exist. The arm may have moved to another COM port after a replug"
                + (f"; ports found now: {others}." if others else "; no serial ports were found."))
    return f"Could not open {port}: {text}"

# Tool commands resolved from the profile (pump or gripper) instead of a driver method.
TOOL_COMMANDS = {"pump_on", "pump_off", "grip", "release", "gripper_open", "gripper_close"}

# The only driver methods the GUI and block programs may call.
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
    "set_gpio_state",
}


def create_driver(profile, port, baud):
    """Open the real arm (or the simulator) for `profile`."""
    if port == SIMULATED_PORT:
        return SimulatedArm(profile.joint_count, profile.coord_count, port, baud)
    if profile.driver == "ultraArm":
        from mycobot_studio.robot.ultraarm_adapter import UltraArmAdapter
        return UltraArmAdapter(port, baud)
    import pymycobot
    cls = getattr(pymycobot, profile.driver, None)
    if cls is None:
        raise RuntimeError(f"pymycobot {getattr(pymycobot, '__version__', '?')} has no class {profile.driver}")
    return cls(port, int(baud))


def _is_port_lost(err):
    """pyserial errors that mean the device is gone, not that one reply was garbled."""
    return type(err).__name__ in ("SerialException", "PortNotOpenError") or isinstance(err, (PermissionError, OSError))


def close_driver(mc):
    try:
        if getattr(mc, "_serial_port", None) is not None:
            mc._serial_port.close()
        elif hasattr(mc, "close"):
            mc.close()
    except Exception:
        pass


class ArmConnection:
    def __init__(self, log=print, profile=None, driver_factory=create_driver, profiles=None):
        self.profiles = profiles or load_profiles()
        self.profile = profile or get_profile(DEFAULT_PROFILE_ID, self.profiles)
        self.driver_factory = driver_factory
        self.mc = None
        self.port = None
        self.baud = self.profile.default_baud
        self.lock = threading.RLock()
        self.log = log
        self.last_error = ""
        self.gripper_configured = False

    # ------------------------------------------------------------ ports / model
    @staticmethod
    def ports():
        import serial.tools.list_ports
        found = [{"device": p.device, "desc": p.description, "robot": getattr(p, "vid", None) in ROBOT_USB_VIDS}
                 for p in serial.tools.list_ports.comports()]
        found.append({"device": SIMULATED_PORT, "desc": "Simulated arm (no hardware)", "robot": False})
        return found

    @classmethod
    def robot_ports(cls):
        """Serial ports whose USB chip matches an Elephant Robotics controller."""
        return [p["device"] for p in cls.ports() if p.get("robot")]

    def set_profile(self, profile_id):
        """Switch robot model. Disconnects first: a port opened for one model is not reused for another."""
        profile = get_profile(profile_id, self.profiles)
        with self.lock:
            if self.mc is not None and profile.id != self.profile.id:
                self.disconnect()
            self.profile = profile
            self.baud = profile.default_baud
        self.log(f"Robot model: {profile.name}")
        return profile

    @property
    def connected(self):
        return self.mc is not None

    def connect(self, port, baud=None):
        if not isinstance(port, str) or not port.strip():
            raise ValueError("Select a serial port before connecting.")
        baud = int(baud or self.profile.default_baud)
        with self.lock:
            self.disconnect()
            mc, port = self._open(port, baud)
            angles = None
            for attempt in range(3):            # the first read after opening the port is sometimes lost
                time.sleep(0.3 if port != SIMULATED_PORT else 0)
                angles = mc.get_angles()
                if _replied(angles):
                    break
            if not _replied(angles):
                close_driver(mc)
                self.last_error = f"{port} opened but the {self.profile.name} did not answer. {NO_REPLY_HINT}"
                raise RuntimeError(self.last_error)
            self.last_error = ""
            self.mc, self.port, self.baud = mc, port, baud
            self.gripper_configured = False
            self.log(f"Connected to {self.profile.name} on {port} @ {baud}; angles {angles}")
            return angles

    def _open(self, port, baud):
        """Open `port`; if it vanished and exactly one robot-like USB port exists, use that one instead."""
        try:
            return self.driver_factory(self.profile, port, baud), port
        except Exception as e:
            if port == SIMULATED_PORT:
                raise
            try:
                candidates = self.robot_ports()
                available = [p["device"] for p in self.ports() if p["device"] != SIMULATED_PORT]
            except Exception:
                candidates, available = [], []
            missing = port not in available
            if missing and len(candidates) == 1:
                new_port = candidates[0]
                self.log(f"{port} is gone; the arm's USB chip is now on {new_port}, connecting there")
                try:
                    return self.driver_factory(self.profile, new_port, baud), new_port
                except Exception as e2:
                    e, port = e2, new_port
            self.last_error = explain_port_error(port, e, available)
            raise RuntimeError(self.last_error) from e

    def disconnect(self):
        with self.lock:
            if self.mc is None:
                return
            close_driver(self.mc)
            self.mc = None
            self.gripper_configured = False
            self.log(f"Disconnected from {self.port}")

    # ------------------------------------------------------------ commands
    def _adapt(self, name, args):
        """Fit joint / coordinate lists to this model (blocks always produce six values)."""
        p = self.profile
        args = list(args)
        if not args:
            return args
        if name in ("send_angles", "sync_send_angles", "send_radians") and len(args[0]) != p.joint_count:
            args[0] = p.fit_angles(args[0])
        elif name in ("send_coords", "sync_send_coords") and len(args[0]) != p.coord_count:
            args[0] = p.fit_coords(args[0])
        elif name == "is_in_position" and len(args) > 1:
            want = p.coord_count if int(args[1]) == 1 else p.joint_count
            if len(args[0]) != want:
                args[0] = p.fit_coords(args[0]) if int(args[1]) == 1 else p.fit_angles(args[0])
        if name in ("send_coords", "sync_send_coords") and p.driver == "MyPalletizer260":
            args = args[:2]            # no linear/angular mode argument on the 4-axis palletizer
        return args

    def call(self, name, *args):
        if name in TOOL_COMMANDS:
            with self.lock:
                if self.mc is None:
                    raise RuntimeError("Robot is not connected")
                return getattr(self, name)(*args)
        if name not in ALLOWED:
            raise AttributeError(f"'{name}' is not an allowed robot command")
        with self.lock:
            if self.mc is None:
                raise RuntimeError("Robot is not connected")
            fn = getattr(self.mc, name, None)
            if fn is None:
                raise RuntimeError(f"'{name}' is not supported by the {self.profile.name}")
            return fn(*self._adapt(name, args))

    def read(self, name, retries=3):
        """get_* calls return None/-1 now and then on a busy line; retry a few times."""
        for _ in range(retries):
            val = self.call(name)
            if isinstance(val, list) and val:
                return val
            time.sleep(0.05)
        return None

    def pump_on(self):
        set_suction_pump(self, True)

    def pump_off(self):
        set_suction_pump(self, False)

    def gripper_open(self, speed=None):
        set_gripper(self, True, speed)

    def gripper_close(self, speed=None):
        set_gripper(self, False, speed)

    def grip(self):
        """Close the active tool: pump on for pump models, gripper close otherwise."""
        if self.profile.tool == "suction_pump":
            self.pump_on()
        else:
            self.gripper_close()

    def release(self):
        """Open the active tool: pump off for pump models, gripper open otherwise."""
        if self.profile.tool == "suction_pump":
            self.pump_off()
        else:
            self.gripper_open()

    def wait_in_position(self, data, kind, timeout=12.0, stop_event=None, strict=False):
        """Block until the arm reports it reached `data` (kind 0 = angles, 1 = coords).

        This firmware rarely answers 1 to is_in_position for coordinates, so once the arm has
        had a moment to start, "not moving any more" also counts as arrived in non-strict mode.
        Strict Cartesian moves can also be confirmed by a stopped arm reporting XYZ within 3 mm.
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
                if time.time() - start > 1.0 and (not strict or kind == 1):
                    if self.call("is_moving") == 0:
                        if not strict:
                            time.sleep(0.2)
                            return True
                        coords = self.read("get_coords", retries=1)
                        if coords and len(coords) >= 3:
                            distance_squared = sum((actual - target) ** 2 for actual, target in zip(coords[:3], data[:3]))
                            if distance_squared <= 9:
                                return True
            except Exception as e:
                self.log(f"is_in_position failed: {e}")
                return False
            time.sleep(0.1)
        self.log("Timed out waiting for the arm to reach position")
        return False

    def status(self):
        st = {"connected": self.connected, "port": self.port, "baud": self.baud, "model": self.profile.id,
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
            if _is_port_lost(e):
                # USB unplugged, cable moved or the controller restarted: the handle is dead, so drop it
                # instead of reporting "connected" with no angles forever.
                port = self.port
                self.disconnect()
                self.last_error = (f"Lost the connection on {port} (USB unplugged or the controller "
                                   f"restarted). Connect again; the port number may have changed.")
                st.update(connected=False, angles=None, coords=None)
            else:
                self.last_error = str(e)
            st["error"] = self.last_error
        finally:
            self.lock.release()
        return st


# Studio 1.x name, kept so old scripts that did `from robot import Robot` keep working via the shim.
Robot = ArmConnection
