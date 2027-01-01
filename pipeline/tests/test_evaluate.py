from telemetry import pipeline
from telemetry.evaluate import score
from telemetry.simulate import simulate
import pandas as pd


def test_score_counts():
    row = lambda m: {"device_id": "a", "recorded_at": "t", "metric": m}  # noqa: E731
    result = score(pd.DataFrame([row("cpu"), row("disk")]), pd.DataFrame([row("cpu"), row("mem")]))
    assert (result["caught"], result["missed"], result["false_alarms"]) == (1, 1, 1)
    assert (result["precision"], result["recall"]) == (0.5, 0.5)


def test_detector_quality_does_not_slip(db):
    """Guards against a change that quietly makes detection worse."""
    rows, labels = simulate(seed=7)
    pipeline.run(db, rows, "t")
    result = score(pd.read_sql_query("SELECT * FROM anomalies", db), pd.DataFrame(labels))
    assert result["recall"] >= 0.8
    assert result["precision"] >= 0.75
