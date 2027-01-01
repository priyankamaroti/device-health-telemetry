"""Store: every read and write of the SQLite database."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .config import SIGNALS, SQL_DIR

READING_COLUMNS = ["device_id", "recorded_at", *SIGNALS, "is_charging", "battery_drain_per_min"]


def connect(path: str | Path) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")  # SQLite leaves these off by default
    db.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
    return db


def to_text(when) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def load_history(db: sqlite3.Connection, device_ids: list[str], since: str) -> pd.DataFrame:
    """Load the readings of these devices from `since` onwards."""
    marks = ",".join("?" * len(device_ids))
    frame = pd.read_sql_query(
        f"SELECT {', '.join(READING_COLUMNS)} FROM readings "
        f"WHERE device_id IN ({marks}) AND recorded_at >= ?",
        db, params=[*device_ids, since])
    frame["recorded_at"] = pd.to_datetime(frame["recorded_at"], utc=True)
    frame["is_charging"] = frame["is_charging"].map({1: True, 0: False}).astype("object")
    for column in [*SIGNALS, "battery_drain_per_min"]:
        frame[column] = frame[column].astype("float64")  # all-NULL loads as object
    return frame


def known_keys(db: sqlite3.Connection, device_ids: list[str], first: str,
               last: str) -> set[tuple[str, str]]:
    """Return the stored (device, time) pairs between two times."""
    marks = ",".join("?" * len(device_ids))
    rows = db.execute(
        f"SELECT device_id, recorded_at FROM readings WHERE device_id IN ({marks}) "
        "AND recorded_at BETWEEN ? AND ?", [*device_ids, first, last])
    return {(r["device_id"], r["recorded_at"]) for r in rows}


def save_run(db: sqlite3.Connection, source: str, rows_in: int, readings: pd.DataFrame,
             anomalies: pd.DataFrame, rejected: list[tuple[str, dict]], rows_known: int) -> int:
    """Write one batch in a single transaction: all of it is stored, or none."""
    with db:
        run_id = db.execute(
            "INSERT INTO pipeline_runs (started_at, source, rows_in, rows_loaded, rows_rejected, "
            "rows_known) VALUES (?, ?, ?, ?, ?, ?)",
            (to_text(datetime.now(timezone.utc)), source, rows_in, len(readings),
             len(rejected), rows_known)).lastrowid
        for device_id, times in readings.groupby("device_id")["recorded_at"]:
            db.execute(
                "INSERT INTO devices VALUES (?, ?, ?) ON CONFLICT (device_id) DO UPDATE SET "
                "first_seen_at = MIN(first_seen_at, excluded.first_seen_at), "
                "last_seen_at = MAX(last_seen_at, excluded.last_seen_at)",
                (device_id, to_text(times.min()), to_text(times.max())))
        db.executemany(
            f"INSERT INTO readings ({', '.join(READING_COLUMNS)}, run_id) "
            f"VALUES ({', '.join('?' * len(READING_COLUMNS))}, ?)",
            [(*row, run_id) for row in _plain_rows(readings, READING_COLUMNS)])
        db.executemany(
            "INSERT INTO anomalies (device_id, recorded_at, metric, value, baseline, z_score) "
            "VALUES (?, ?, ?, ?, ?, ?)", _plain_rows(anomalies, list(anomalies.columns)))
        db.executemany(
            "INSERT INTO rejected_readings (run_id, reason, raw_json) VALUES (?, ?, ?)",
            [(run_id, reason, json.dumps(raw, default=str)) for reason, raw in rejected])
    return run_id


def _plain_rows(frame: pd.DataFrame, columns: list[str]) -> list[tuple]:
    """Turn pandas values into ones sqlite3 accepts (NaN -> None, Timestamp -> text)."""
    def plain(value):
        if pd.isna(value):
            return None
        if isinstance(value, pd.Timestamp):
            return to_text(value)
        return int(value) if isinstance(value, bool) else value
    return [tuple(plain(v) for v in row)
            for row in frame[columns].itertuples(index=False, name=None)]


def metric_names() -> list[str]:
    return sorted(p.stem for p in (SQL_DIR / "metrics").glob("*.sql"))


def run_metric(db: sqlite3.Connection, name: str) -> pd.DataFrame:
    if name not in metric_names():
        raise ValueError(f"Unknown metric '{name}'. Choose from: {', '.join(metric_names())}")
    return pd.read_sql_query(
        (SQL_DIR / "metrics" / f"{name}.sql").read_text(encoding="utf-8"), db)
