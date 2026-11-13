"""Robot profiles: everything that differs between Elephant Robotics arms lives here.

A profile says which pymycobot class drives the arm, the serial defaults, how many joints and
coordinate axes it has (with limits), how its end effectors are switched, its named poses and,
only where it has been calibrated on real hardware, the AiKit pick-and-place geometry.

Joint and coordinate limits are copied from pymycobot 3.6.8 (`pymycobot/error.py`,
`calibration_parameters`), which also enforces them when a command is sent.

Users can add or override profiles by dropping JSON files into `<user data>/profiles/`
(see docs/ROBOT_PROFILES.md). A JSON file with the id of a built-in profile is merged over it.
"""
import copy
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_PROFILE_ID = "mycobot280_m5"

AXES_6 = ["X", "Y", "Z", "RX", "RY", "RZ"]
AXES_4 = ["X", "Y", "Z", "RZ"]

# AiKit geometry for the myCobot 280 M5, unchanged from the Studio 1.x vision module (tuned on this kit).
MYCOBOT280_M5_AIKIT = {
    "observe_pose": [0.61, 45.87, -92.37, -41.3, 2.02, 9.58],      # arm out of the camera's view
    "grab_pose": [18.8, -7.91, -54.49, -23.02, -0.79, -14.76],     # above the work area
    "tool_rpy": [179.87, -3.78, -62.75],                           # pump pointing straight down
    "approach_z": 170.6,                                            # safe height above the board (mm)
    "carry_pose": [None, -0.71, -54.49, -23.02, -0.79, None],      # J1 = +/-carry_side, J6 = current
    "carry_side": 50.0,
    "drop_coords": [                                                # sorting zones, indexed like the samples
        [132.2, -136.9, 200.8, -178.24, -3.72, -107.17],           # 0 = D
        [238.8, -124.1, 204.3, -169.69, -5.52, -96.52],            # 1 = C
        [115.8, 177.3, 210.6, 178.06, -0.92, -6.11],               # 2 = A
        [-6.9, 173.2, 201.5, 179.93, 0.63, 33.83],                 # 3 = B
    ],
}

M5_PUMP = {"type": "basic_output", "pins": [2, 5], "active_low": True,
           "label": "AiKit suction pump on base pins G2 + G5 (LOW = on)"}


# Electric gripper of the myCobot 320 M5, from the supplied COM4 gripper program.
MYCOBOT320_GRIPPER = {"type": "adaptive", "mode": 0, "gripper_type": 1,
                      "open": 0, "close": 1, "speed": 100, "value_control": False,
                      "label": "Electric gripper (0 = open, 1 = close)"}


@dataclass
class RobotProfile:
    id: str
    name: str
    driver: str                                   # pymycobot class name, or "ultraArm"
    default_baud: int = 115200
    baud_options: list = field(default_factory=lambda: [115200, 1000000])
    default_port: str = ""                        # "" = pick the first USB serial port
    port_hint: str = r"CH9102|CH340|CP210|USB|ACM"  # regex on the port description
    joint_count: int = 6
    angle_min: list = field(default_factory=list)
    angle_max: list = field(default_factory=list)
    coord_axes: list = field(default_factory=lambda: list(AXES_6))
    coord_min: list = field(default_factory=list)
    coord_max: list = field(default_factory=list)
    poses: dict = field(default_factory=dict)     # name -> joint angles; "zero" and "observe" always exist
    end_effectors: dict = field(default_factory=dict)
    default_tool: str = ""                        # "" = suction_pump if fitted, else gripper
    has_led: bool = True
    has_camera: bool = True
    aikit: dict = None                            # AiKit pick geometry; None = vision is detection-only
    verified: bool = False                        # True once Studio has been run on this model's hardware
    notes: str = ""

    # -------------------------------------------------------------- helpers
    @property
    def observe_pose(self):
        return list(self.poses.get("observe") or [0.0] * self.joint_count)

    @property
    def zero_pose(self):
        return [0.0] * self.joint_count

    @property
    def coord_count(self):
        return len(self.coord_axes)

    @property
    def supports_pump(self):
        return "suction_pump" in self.end_effectors

    @property
    def supports_gripper(self):
        return "gripper" in self.end_effectors

    @property
    def tool(self):
        """The end effector grip()/release() drive: `default_tool`, else pump if fitted, else gripper."""
        if self.default_tool:
            return self.default_tool
        if "suction_pump" in self.end_effectors:
            return "suction_pump"
        return "gripper" if "gripper" in self.end_effectors else ""

    def fit_angles(self, angles):
        """Trim or zero-pad a joint list to this arm's joint count (blocks always carry six values)."""
        a = [float(v) for v in angles][: self.joint_count]
        return a + [0.0] * (self.joint_count - len(a))

    def fit_coords(self, coords):
        c = [float(v) for v in coords]
        if self.coord_count == 4 and len(c) == 6:      # X Y Z RX RY RZ -> X Y Z RZ
            return [c[0], c[1], c[2], c[5]]
        c = c[: self.coord_count]
        return c + [0.0] * (self.coord_count - len(c))

    def out_of_limits(self, angles):
        """Joints (1-based) outside the profile's limits, as [(joint, value, min, max)]."""
        bad = []
        for i, v in enumerate(angles[: self.joint_count]):
            lo = self.angle_min[i] if i < len(self.angle_min) else None
            hi = self.angle_max[i] if i < len(self.angle_max) else None
            if lo is not None and hi is not None and not lo <= v <= hi:
                bad.append((i + 1, v, lo, hi))
        return bad

    def to_dict(self):
        d = asdict(self)
        d["observe_pose"] = self.observe_pose
        d["zero_pose"] = self.zero_pose
        d["supports_pump"] = self.supports_pump
        d["supports_gripper"] = self.supports_gripper
        d["supports_aikit_picking"] = self.aikit is not None
        d["tool"] = self.tool
        return d


def _builtin_profiles():
    return [
        RobotProfile(
            id="mycobot280_m5", name="myCobot 280 M5", driver="MyCobot280",
            default_baud=115200, baud_options=[115200, 1000000],
            angle_min=[-168, -135, -150, -145, -165, -180], angle_max=[168, 135, 150, 145, 165, 180],
            coord_min=[-350, -350, -70, -180, -180, -180], coord_max=[350, 350, 523.9, 180, 180, 180],
            poses={"zero": [0, 0, 0, 0, 0, 0], "observe": MYCOBOT280_M5_AIKIT["observe_pose"]},
            end_effectors={"suction_pump": M5_PUMP, "gripper": {"type": "adaptive", "label": "Adaptive gripper"}},
            aikit=copy.deepcopy(MYCOBOT280_M5_AIKIT), verified=True,
            notes="Default. USB (CH9102) at 115200 baud; AiKit poses tuned on a real kit.",
        ),
        RobotProfile(
            id="mycobot280_pi", name="myCobot 280 Pi / Jetson Nano", driver="MyCobot280",
            default_baud=1000000, baud_options=[1000000, 115200], default_port="/dev/ttyAMA0",
            port_hint=r"ttyAMA|ttyTHS|ttyS",
            angle_min=[-168, -135, -150, -145, -165, -180], angle_max=[168, 135, 150, 145, 165, 180],
            coord_min=[-350, -350, -70, -180, -180, -180], coord_max=[350, 350, 523.9, 180, 180, 180],
            poses={"zero": [0, 0, 0, 0, 0, 0], "observe": MYCOBOT280_M5_AIKIT["observe_pose"]},
            end_effectors={"suction_pump": {"type": "rpi_gpio", "pins": [20, 21], "active_low": True,
                                            "label": "AiKit suction pump on Pi GPIO 20 + 21 (LOW = on)"},
                           "gripper": {"type": "adaptive", "label": "Adaptive gripper"}},
            notes="Studio runs on the arm's own computer; internal UART /dev/ttyAMA0 at 1000000 baud.",
        ),
        RobotProfile(
            id="mycobot320_m5", name="myCobot 320 M5", driver="MyCobot320",
            default_baud=115200, baud_options=[115200],
            angle_min=[-168, -135, -145, -148, -168, -180], angle_max=[168, 135, 145, 148, 168, 180],
            coord_min=[-350, -350, -41, -180, -180, -180], coord_max=[350, 350, 523.9, 180, 180, 180],
            poses={"zero": [0, 0, 0, 0, 0, 0], "observe": [0, 0, 0, 0, 0, 0]},
            end_effectors={"gripper": copy.deepcopy(MYCOBOT320_GRIPPER)},
            has_camera=False,
            notes="Configured from the supplied COM4 gripper program. No suction pump or camera is fitted.",
        ),
        RobotProfile(
            id="mycobot320_m5_camera", name="myCobot 320 M5 + camera", driver="MyCobot320",
            default_baud=115200, baud_options=[115200],
            angle_min=[-168, -135, -145, -148, -168, -180], angle_max=[168, 135, 145, 148, 168, 180],
            coord_min=[-350, -350, -41, -180, -180, -180], coord_max=[350, 350, 523.9, 180, 180, 180],
            poses={"zero": [0, 0, 0, 0, 0, 0], "observe": [0, 0, 0, 0, 0, 0]},
            end_effectors={"gripper": copy.deepcopy(MYCOBOT320_GRIPPER)},
            has_camera=True,
            notes="The myCobot 320 M5 with its electric gripper and a USB camera. The camera, detection, "
                  "recognise() and QR reading work; picking needs AiKit poses taught for this arm "
                  "(see docs/ROBOT_PROFILES.md).",
        ),
        RobotProfile(
            id="mecharm270_m5", name="mechArm 270 M5", driver="MechArm270",
            default_baud=115200, baud_options=[115200],
            angle_min=[-165, -90, -180, -165, -115, -175], angle_max=[165, 90, 70, 165, 115, 175],
            coord_min=[-272, -272, -36, -180, -180, -180], coord_max=[272, 272, 408.9, 180, 180, 180],
            poses={"zero": [0, 0, 0, 0, 0, 0], "observe": [0, 0, 0, 0, 0, 0]},
            end_effectors={"suction_pump": M5_PUMP, "gripper": {"type": "adaptive", "label": "Adaptive gripper"}},
            notes="Same M5 base as the 280 M5. AiKit pick poses still need teaching for this arm.",
        ),
        RobotProfile(
            id="mypalletizer260_m5", name="myPalletizer 260 M5", driver="MyPalletizer260",
            default_baud=115200, baud_options=[115200],
            joint_count=4, angle_min=[-162, -2, -92, -180], angle_max=[162, 90, 60, 180],
            coord_axes=list(AXES_4), coord_min=[-260, -260, -15, -180], coord_max=[260, 260, 357.58, 180],
            poses={"zero": [0, 0, 0, 0], "observe": [0, 0, 0, 0]},
            end_effectors={"suction_pump": M5_PUMP, "gripper": {"type": "adaptive", "label": "Flat gripper"}},
            notes="4 joints, coordinates X Y Z RZ. Six-joint blocks are trimmed to the first four values.",
        ),
        RobotProfile(
            id="myarm300_pi", name="myArm 300 Pi", driver="MyArm",
            default_baud=115200, baud_options=[115200, 1000000], default_port="/dev/ttyAMA0",
            port_hint=r"ttyAMA|ttyS|USB|ACM",
            joint_count=7, angle_min=[-160, -70, -170, -113, -170, -115, -180],
            angle_max=[160, 115, 170, 75, 170, 115, 180],
            coord_min=[-310, -310, -140, -180, -180, -180], coord_max=[310, 310, 480, 180, 180, 180],
            poses={"zero": [0] * 7, "observe": [0] * 7},
            end_effectors={"gripper": {"type": "adaptive", "label": "Gripper"}},
            notes="7 joints; six-joint blocks leave J7 at 0.",
        ),
        RobotProfile(
            id="ultraarm_p340", name="ultraArm P340", driver="ultraArm",
            default_baud=115200, baud_options=[115200],
            joint_count=3, angle_min=[-150, -20, -5], angle_max=[170, 90, 110],
            coord_axes=["X", "Y", "Z"], coord_min=[-340, -340, 0], coord_max=[340, 340, 270.58],
            poses={"zero": [0, 0, 0], "observe": [0, 0, 0]},
            end_effectors={"gripper": {"type": "ultraarm", "open": 100, "close": 0, "speed": 500,
                                         "label": "Gripper (100 = open, 0 = closed)"}},
            has_led=False, has_camera=False,
            notes="Configured from the supplied COM9 gripper program (0 = full close, 100 = full open). "
                  "No suction pump or camera is fitted; runs go_zero() on connect.",
        ),
    ]


def _merge(base, override):
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_profiles(user_profiles_dir=None, log=print):
    """Built-in profiles, with JSON files from `user_profiles_dir` merged over / added to them."""
    profiles = {p.id: p for p in _builtin_profiles()}
    if user_profiles_dir:
        for path in sorted(Path(user_profiles_dir).glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                pid = data.get("id") or path.stem
                data["id"] = pid
                base = profiles[pid].to_dict() if pid in profiles else {}
                merged = _merge(base, data)
                allowed = RobotProfile.__dataclass_fields__.keys()
                profiles[pid] = RobotProfile(**{k: v for k, v in merged.items() if k in allowed})
            except Exception as e:  # a broken user file must not stop Studio from starting
                log(f"Ignoring robot profile {path.name}: {e}")
    return profiles


def get_profile(profile_id, profiles=None):
    profiles = profiles or load_profiles()
    if profile_id not in profiles:
        raise KeyError(f"Unknown robot model {profile_id!r}; known: {', '.join(profiles)}")
    return profiles[profile_id]
