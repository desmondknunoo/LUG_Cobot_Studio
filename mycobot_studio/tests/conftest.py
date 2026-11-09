"""Shared fixtures. No test opens a serial port or a camera: arms are simulated or faked."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mycobot_studio import app_paths  # noqa: E402


@pytest.fixture(autouse=True)
def user_dir(tmp_path):
    """Every test gets its own empty user data folder."""
    app_paths.set_user_data_dir(tmp_path / "userdata")
    yield tmp_path / "userdata"
    app_paths.set_user_data_dir(None)


@pytest.fixture
def no_serial(monkeypatch):
    """Fail loudly if anything tries to open a real serial port."""
    import serial

    def refuse(*a, **k):
        raise AssertionError("a test tried to open a real serial port")
    monkeypatch.setattr(serial, "Serial", refuse)
