import pandas as pd
import pytest

from telemetry.clean import clean


def test_fixes_formatting(make_row):
    row = clean([make_row(device_id="  LAPTOP-1 ", cpu_pct="45.2%", is_charging="True")]).iloc[0]
    assert row["device_id"] == "laptop-1"
    assert row["cpu_pct"] == 45.2
    assert row["is_charging"] is True


def test_converts_offsets_to_utc(make_row):
    row = clean([make_row(recorded_at="2026-01-01T14:30:00+05:30")]).iloc[0]
    assert row["recorded_at"] == pd.Timestamp("2026-01-01T09:00:00Z")


@pytest.mark.parametrize("field, bad", [
    ("cpu_pct", "high"), ("recorded_at", "not-a-date"), ("device_id", "   "), ("is_charging", "maybe"),
])
def test_unfixable_values_become_missing(make_row, field, bad):
    assert pd.isna(clean([make_row(**{field: bad})]).iloc[0][field])


def test_out_of_range_values_are_left_for_validation(make_row):
    assert clean([make_row(cpu_pct=250)]).iloc[0]["cpu_pct"] == 250


def test_absent_column_becomes_missing(make_row):
    row = make_row()
    del row["battery_pct"]
    assert pd.isna(clean([row]).iloc[0]["battery_pct"])
