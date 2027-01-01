from datetime import timedelta

import pytest

from telemetry.clean import clean
from telemetry.validate import validate
from tests.conftest import START


def check(rows):
    return validate(clean(rows), now=START + timedelta(hours=1))


@pytest.mark.parametrize("override, reason", [
    ({"device_id": ""}, "missing device_id"),
    ({"recorded_at": "junk"}, "invalid timestamp"),
    ({"recorded_at": "2030-01-01T00:00:00Z"}, "timestamp in the future"),
    ({"memory_pct": None}, "missing memory_pct"),
    ({"cpu_pct": 250}, "cpu_pct out of range"),
    ({"cpu_pct": -5}, "cpu_pct out of range"),
    ({"battery_pct": 101}, "battery_pct out of range"),
])
def test_bad_rows_are_rejected_with_a_reason(make_row, override, reason):
    valid, rejected = check([make_row(**override)])
    assert valid.empty
    assert list(rejected["reason"]) == [reason]


@pytest.mark.parametrize("value", [0, 100])
def test_limits_are_allowed(make_row, value):
    assert len(check([make_row(cpu_pct=value)])[0]) == 1


def test_missing_battery_is_allowed(make_row):
    assert len(check([make_row(battery_pct=None, is_charging=None)])[0]) == 1


def test_first_copy_of_a_duplicate_is_kept(make_row):
    valid, rejected = check([make_row(), make_row(), make_row(minute=1)])
    assert len(valid) == 2
    assert list(rejected["reason"]) == ["duplicate reading"]


def test_bad_row_does_not_push_out_a_good_one_with_the_same_key(make_row):
    """A rejected reading followed by a good one at the same time loses the good one
    unless duplicates are judged among valid rows only."""
    valid, rejected = check([make_row(cpu_pct=250), make_row(cpu_pct=25)])
    assert list(valid["cpu_pct"]) == [25]
    assert list(rejected["reason"]) == ["cpu_pct out of range"]
