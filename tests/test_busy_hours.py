"""TikTok sweeps slow down during the configured WIB busy hours."""
import os
import sys
import types
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cogs import tracking  # noqa: E402


def factor(cfg, hour):
    fake = types.SimpleNamespace(bot=types.SimpleNamespace(cfg=cfg))
    return tracking.Tracking._busy_factor(fake, datetime(2026, 12, 5, hour, 30, tzinfo=tracking.WIB))


def test_busy_hours():
    assert factor({}, 12) == 1.0
    assert factor({}, 13) == 2.0
    assert factor({}, 15) == 2.0
    assert factor({}, 16) == 1.0  # end hour is exclusive
    assert factor({"tiktok_busy_hours_wib": [0, 0]}, 13) == 1.0  # disabled
    assert factor({"tiktok_busy_slowdown": 3}, 14) == 3.0


if __name__ == "__main__":
    test_busy_hours()
    print("RESULT: ALL PASS")
