import pandas as pd
import pytest

from telemetry.anomaly import detect, rolling_z_scores
from telemetry.clean import clean
from telemetry.transform import add_battery_drain


def frame(make_row, cpu_values, **fields):
    rows = [make_row(i, cpu_pct=v, **fields) for i, v in enumerate(cpu_values)]
    return add_battery_drain(clean(rows))


def test_z_score_matches_a_hand_calculation():
    # The earlier values 10, 20, 30 have mean 20 and sample std 10. (50 - 20) / 10 = 3.
    scores = rolling_z_scores(pd.Series([10.0, 20.0, 30.0, 50.0]), 0.1, window=3, min_periods=3)
    assert scores["baseline"].iloc[3] == pytest.approx(20)
    assert scores["z_score"].iloc[3] == pytest.approx(3)


def test_spike_is_flagged(make_row):
    result = detect(frame(make_row, [20, 22] * 10 + [90]))
    assert list(result["metric"]) == ["cpu_pct"]
    assert result["value"].iloc[0] == 90


def test_sudden_drop_is_flagged_too(make_row):
    assert detect(frame(make_row, [80, 82] * 10 + [5]))["z_score"].iloc[0] < 0


def test_small_wobble_on_a_flat_signal_is_not_flagged(make_row):
    assert detect(frame(make_row, [20.0] * 20 + [20.5])).empty


def test_no_verdict_before_enough_history(make_row):
    assert detect(frame(make_row, [20] * 5 + [95])).empty


def test_devices_have_separate_baselines(make_row):
    quiet = frame(make_row, [10] * 20)
    busy = frame(make_row, [90] * 20, device_id="server")
    assert detect(pd.concat([quiet, busy])).empty
