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
