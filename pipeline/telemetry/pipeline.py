"""Run one batch through every stage: clean, validate, transform, detect, store."""
import sqlite3
from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from . import storage
from .anomaly import detect
from .clean import clean
from .config import WINDOW
from .transform import add_battery_drain
from .validate import validate


@dataclass
class RunResult:
    run_id: int
    rows_in: int
    loaded: int
    rejected: int
    known: int
    anomalies: int


def run(db: sqlite3.Connection, rows: list[dict], source: str,
        now: datetime | None = None) -> RunResult:
    if not rows:
        raise ValueError("No rows to process")
    valid, rejected = validate(clean(rows), now)
    rejects = [(r.reason, rows[i]) for i, r in rejected.iterrows()]

    device_ids = sorted(valid["device_id"].unique())
    known = set()
    if not valid.empty:
        known = storage.known_keys(db, device_ids, storage.to_text(valid["recorded_at"].min()),
                                   storage.to_text(valid["recorded_at"].max()))
    is_known = pd.Series(
        [(d, storage.to_text(t)) in known for d, t in zip(valid["device_id"], valid["recorded_at"])],
        index=valid.index, dtype=bool)
    fresh = valid[~is_known]

    if fresh.empty:
        readings = add_battery_drain(fresh)
        anomalies = detect(readings)
    else:
        # Live batches hold one reading, so the rolling window has to come from
        # the database. Without this, streaming could never detect anything.
        history = _recent_history(db, fresh)
        combined = add_battery_drain(
            pd.concat([history, fresh]) if not history.empty else fresh)
        new_keys = set(zip(fresh["device_id"], fresh["recorded_at"]))
        readings = _only(combined, new_keys)
        anomalies = _only(detect(combined), new_keys)

    run_id = storage.save_run(db, source, len(rows), readings, anomalies, rejects,
                              int(is_known.sum()))
    return RunResult(run_id, len(rows), len(readings), len(rejects),
                     int(is_known.sum()), len(anomalies))


def _recent_history(db: sqlite3.Connection, fresh: pd.DataFrame) -> pd.DataFrame:
    """Load enough earlier readings to fill the rolling window of each device."""
    starts = []
    for device_id, times in fresh.groupby("device_id")["recorded_at"]:
        # Battery drain is empty while charging, so look well past WINDOW rows.
        row = db.execute(
            "SELECT recorded_at FROM readings WHERE device_id = ? AND recorded_at < ? "
            "ORDER BY recorded_at DESC LIMIT 1 OFFSET ?",
            (device_id, storage.to_text(times.min()), WINDOW * 10)).fetchone()
        starts.append(row["recorded_at"] if row else "")
    frame = storage.load_history(db, sorted(fresh["device_id"].unique()), min(starts))
    return frame.drop(columns="battery_drain_per_min")


def _only(frame: pd.DataFrame, keys: set) -> pd.DataFrame:
    mask = [key in keys for key in zip(frame["device_id"], frame["recorded_at"])]
    return frame[pd.Series(mask, index=frame.index, dtype=bool)].reset_index(drop=True)
