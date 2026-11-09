"""Robot side: profiles for each Elephant Robotics model, the serial connection and the simulator."""
from mycobot_studio.robot.arm_connection import SIMULATED_PORT, ArmConnection
from mycobot_studio.robot.robot_profiles import DEFAULT_PROFILE_ID, RobotProfile, get_profile, load_profiles

__all__ = ["ArmConnection", "SIMULATED_PORT", "DEFAULT_PROFILE_ID", "RobotProfile", "get_profile", "load_profiles"]
