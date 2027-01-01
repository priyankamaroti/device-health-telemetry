import json
from datetime import timedelta

import pandas as pd
import pytest

from telemetry import pipeline
from telemetry.simulate import simulate
from tests.conftest import START


def table(db, sql):
    return pd.read_sql_query(sql, db)


def test_every_row_is_accounted_for(db, make_row):
    rows = [make_row(0), make_row(0), make_row(1, cpu_pct=250), make_row(2)]
    result = pipeline.run(db, rows, "test")
    assert (result.rows_in, result.loaded, result.rejected, result.known) == (4, 2, 2, 0)


def test_running_twice_changes_nothing(db, make_row):
    rows = [make_row(i) for i in range(5)]
    pipeline.run(db, rows, "test")
    second = pipeline.run(db, rows, "test")
    assert (second.loaded, second.known) == (0, 5)
    assert db.execute("SELECT COUNT(*) FROM readings").fetchone()[0] == 5


def test_rejected_row_keeps_its_original_values(db, make_row):
    pipeline.run(db, [make_row(cpu_pct="250%")], "test")
    row = db.execute("SELECT * FROM rejected_readings").fetchone()
    assert row["reason"] == "cpu_pct out of range"
    assert json.loads(row["raw_json"])["cpu_pct"] == "250%"


def test_device_without_battery(db, make_row):
    pipeline.run(db, [make_row(i, battery_pct=None, is_charging=None) for i in range(3)], "test")
    assert db.execute("SELECT COUNT(*) FROM readings WHERE battery_pct IS NULL").fetchone()[0] == 3


def test_empty_batch_is_an_error(db):
    with pytest.raises(ValueError):
        pipeline.run(db, [], "test")


def test_streaming_gives_the_same_result_as_one_batch(db):
    """One reading at a time must find the same anomalies as the whole file at once."""
    from telemetry import storage
    rows, _ = simulate(minutes=150, seed=3, end=START + timedelta(minutes=150))
    now = START + timedelta(hours=3)
    pipeline.run(db, rows, "batch", now)

    live = storage.connect(":memory:")
    for row in rows:
        pipeline.run(live, [row], "stream", now)

    for sql in ("SELECT device_id, recorded_at, cpu_pct, battery_drain_per_min FROM readings "
                "ORDER BY 1, 2",
                "SELECT device_id, recorded_at, metric, z_score FROM anomalies ORDER BY 1, 2, 3"):
        expected = table(db, sql)
        assert not expected.empty
        pd.testing.assert_frame_equal(table(live, sql), expected)
