"""Detect: flag values far from a device's own recent behaviour.

    z = (value - mean of the previous WINDOW values) / their standard deviation
"""
import pandas as pd

from .config import MIN_PERIODS, MONITORED_METRICS, WINDOW, Z_THRESHOLD

ANOMALY_COLUMNS = ["device_id", "recorded_at", "metric", "value", "baseline", "z_score"]


def rolling_z_scores(values: pd.Series, min_std: float, window: int = WINDOW,
                     min_periods: int = MIN_PERIODS) -> pd.DataFrame:
    """Return the baseline mean and z-score for each value of one series."""
    # shift(1) keeps the current value out of its own baseline. If it were
    # included, a spike would raise the mean and std and partly hide itself.
    rolling = values.shift(1).rolling(window, min_periods=min_periods)
    mean = rolling.mean()
    std = rolling.std().clip(lower=min_std)
    return pd.DataFrame({"baseline": mean, "z_score": (values - mean) / std})


def detect(frame: pd.DataFrame, threshold: float = Z_THRESHOLD,
           window: int = WINDOW) -> pd.DataFrame:
    """Return one row per (device, time, metric) whose |z| reaches the threshold."""
    found = []
    ordered = frame.sort_values(["device_id", "recorded_at"])
    for device_id, readings in ordered.groupby("device_id"):
        for metric, min_std in MONITORED_METRICS.items():
            # Drop gaps first, so the window counts real values only.
            series = readings.set_index("recorded_at")[metric].dropna()
            scores = rolling_z_scores(series, min_std, window)
            hits = scores[scores["z_score"].abs() >= threshold]
            for when, row in hits.iterrows():
                found.append((device_id, when, metric, float(series[when]),
                              round(row["baseline"], 3), round(row["z_score"], 2)))
    return pd.DataFrame(found, columns=ANOMALY_COLUMNS)
