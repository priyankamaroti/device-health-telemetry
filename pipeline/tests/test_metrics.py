import pytest

from telemetry import pipeline, storage


def metric(db, name):
    return storage.run_metric(db, name).to_dict("records")


def test_hourly_usage(db, make_row):
    pipeline.run(db, [make_row(0, cpu_pct=10), make_row(30, cpu_pct=30), make_row(60, cpu_pct=50)], "t")
    rows = metric(db, "hourly_usage")
    assert [(r["readings"], r["avg_cpu"], r["peak_cpu"]) for r in rows] == [(2, 20, 30), (1, 50, 50)]


def test_latest_status_returns_the_newest_row_per_device(db, make_row):
    pipeline.run(db, [make_row(5, cpu_pct=55), make_row(1, cpu_pct=11),
                      make_row(2, device_id="other", cpu_pct=22)], "t")
    assert {r["device_id"]: r["cpu_pct"] for r in metric(db, "latest_status")} == \
        {"laptop-1": 55, "other": 22}


def test_anomaly_rate_counts_each_reading_once(db, make_row):
    # The last reading is anomalous in two metrics but is still one reading.
    rows = [make_row(i) for i in range(20)] + [make_row(20, cpu_pct=95, memory_pct=99)]
    pipeline.run(db, rows, "t")
    result = metric(db, "anomaly_rate")
    assert {r["metric"] for r in result} == {"cpu_pct", "memory_pct"}
    assert all(r["readings"] == 21 and r["anomalies"] == 1 for r in result)


def test_battery_drain_weights_by_time(db, make_row):
    # 1 point in 1 minute, then 1 point in 9 minutes: 2 points in 10 minutes.
    pipeline.run(db, [make_row(0, battery_pct=80), make_row(1, battery_pct=79),
                      make_row(10, battery_pct=78)], "t")
    assert metric(db, "battery_drain")[0]["drain_per_min"] == pytest.approx(0.2)


def test_reporting_gaps(db, make_row):
    pipeline.run(db, [make_row(0), make_row(1), make_row(21)], "t")
    assert [r["gap_minutes"] for r in metric(db, "reporting_gaps")] == [20]


def test_data_quality_share(db, make_row):
    pipeline.run(db, [make_row(0), make_row(1), make_row(2), make_row(3, cpu_pct=999)], "t")
    assert metric(db, "data_quality") == [
        {"reason": "cpu_pct out of range", "rejected_rows": 1, "pct_of_rows_in": 25.0}]


def test_unknown_metric_is_refused(db):
    with pytest.raises(ValueError):
        storage.run_metric(db, "../schema")
