"""Validate: split cleaned rows into ones to keep and ones to reject.

Rejected rows are kept with a reason. Dropping them silently would hide a
broken device.
"""
from datetime import datetime, timedelta, timezone

import pandas as pd

from .config import MAX_CLOCK_SKEW_SECONDS, OPTIONAL_SIGNALS, REQUIRED_SIGNALS


def validate(frame: pd.DataFrame, now: datetime | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (valid rows, rejected rows with a `reason` column)."""
    now = now or datetime.now(timezone.utc)
    latest_allowed = pd.Timestamp(now + timedelta(seconds=MAX_CLOCK_SKEW_SECONDS))
    reason = pd.Series(pd.NA, index=frame.index, dtype="string")

    def reject(mask: pd.Series, text: str) -> None:
        # The first rule that a row breaks is the one recorded.
        reason[mask.fillna(False) & reason.isna()] = text

    reject(frame["device_id"].isna(), "missing device_id")
    reject(frame["recorded_at"].isna(), "invalid timestamp")
    reject(frame["recorded_at"] > latest_allowed, "timestamp in the future")
    for column in REQUIRED_SIGNALS:
        reject(frame[column].isna(), f"missing {column}")
    for column in REQUIRED_SIGNALS + OPTIONAL_SIGNALS:
        value = frame[column]
        reject(value.notna() & ~value.between(0, 100), f"{column} out of range")
    # Look for duplicates among good rows only. Otherwise a bad reading would
    # push out a good one that has the same device and time.
    good = frame[reason.isna()]
    repeated = good.duplicated(["device_id", "recorded_at"])
    reject(repeated.reindex(frame.index, fill_value=False), "duplicate reading")

    rejected = frame[reason.notna()].assign(reason=reason[reason.notna()])
    return frame[reason.isna()].copy(), rejected
