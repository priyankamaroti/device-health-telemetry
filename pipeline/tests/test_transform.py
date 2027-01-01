import pandas as pd
import pytest

from telemetry.clean import clean
from telemetry.transform import add_battery_drain


def drain(rows):
    return list(add_battery_drain(clean(rows))["battery_drain_per_min"])


def test_drain_is_points_lost_per_minute(make_row):
    result = drain([make_row(0, battery_pct=80), make_row(2, battery_pct=79)])
    assert pd.isna(result[0])
    assert result[1] == pytest.approx(0.5)


def test_whole_percent_step_between_quick_readings_is_not_inflated(make_row):
    rows = [make_row(0, battery_pct=80), make_row(10 / 60, battery_pct=79)]
    assert drain(rows)[1] == pytest.approx(1.0)  # not 6.0


@pytest.mark.parametrize("second", [
    {"minute": 1, "is_charging": True},   # charging
    {"minute": 11},                       # gap too long
    {"minute": 1, "device_id": "other"},  # a different device
])
def test_drain_is_empty_when_it_has_no_meaning(make_row, second):
    assert all(pd.isna(v) for v in drain([make_row(0), make_row(**second)]))
