"""Switching end effectors the way each robot profile describes them."""


def set_suction_pump(connection, on):
    """Turn the profile's suction pump on or off through `connection.call` (thread-safe, whitelisted)."""
    spec = connection.profile.end_effectors.get("suction_pump")
    if not spec:
        raise RuntimeError(f"{connection.profile.name} has no suction pump configured in its profile")
    kind = spec.get("type", "basic_output")
    if kind == "basic_output":
        level = (0 if on else 1) if spec.get("active_low", True) else (1 if on else 0)
        for pin in spec.get("pins", []):
            connection.call("set_basic_output", pin, level)
    elif kind == "gpio_state":
        connection.call("set_gpio_state", spec["on"] if on else spec["off"])
    elif kind == "rpi_gpio":
        _rpi_gpio(spec, on)
    else:
        raise RuntimeError(f"Unknown suction pump type {kind!r} in profile {connection.profile.id}")


def set_gripper(connection, is_open, speed=None):
    """Open or close the profile's gripper with its native open/close values.

    `speed=None` uses the profile's gripper speed (70 when it does not specify one), so callers
    that do not care about speed get the value the arm's own sample programs use.
    """
    spec = connection.profile.end_effectors.get("gripper")
    if not spec:
        raise RuntimeError(f"{connection.profile.name} has no gripper configured in its profile")
    if "mode" in spec and not connection.gripper_configured:
        connection.call("set_gripper_mode", int(spec["mode"]))
        connection.gripper_configured = True
    speed = spec.get("speed", 70) if speed is None else speed
    value = int(spec.get("open" if is_open else "close", 0 if is_open else 1))
    gripper_type = spec.get("gripper_type")
    if gripper_type is None:
        connection.call("set_gripper_state", value, int(speed))
    else:
        connection.call("set_gripper_state", value, int(speed), int(gripper_type))


def _rpi_gpio(spec, on):
    try:
        import RPi.GPIO as GPIO  # only present on the Raspberry Pi editions
    except ImportError as e:
        raise RuntimeError("RPi.GPIO is not installed: the Pi pump pins can only be switched on the arm's Pi") from e
    GPIO.setmode(GPIO.BCM)
    level = (0 if on else 1) if spec.get("active_low", True) else (1 if on else 0)
    for pin in spec.get("pins", []):
        GPIO.setup(pin, GPIO.OUT)
        GPIO.output(pin, level)
