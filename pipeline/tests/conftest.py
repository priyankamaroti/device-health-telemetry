from datetime import datetime, timedelta, timezone

import pytest

from telemetry import storage

START = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def db():
    connection = storage.connect(":memory:")
    yield connection
    connection.close()


@pytest.fixture
def make_row():
    """Build one good raw reading. Pass fields to override."""
    def _make(minute=0, **overrides):
        return {"device_id": "laptop-1", "recorded_at": (START + timedelta(minutes=minute)).isoformat(),
                "cpu_pct": 20.0, "memory_pct": 50.0, "disk_pct": 60.0,
                "battery_pct": 80.0, "is_charging": False, **overrides}
    return _make
