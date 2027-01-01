"""Transform: derive the metrics that the raw signals do not give directly."""
import pandas as pd

from .config import MAX_DRAIN_GAP_MINUTES


def add_battery_drain(frame: pd.DataFrame) -> pd.DataFrame:
    """Add battery_drain_per_min: points lost per minute since the last reading.

    Battery level falls steadily in normal use, so its own z-score says little.
    The rate of fall is what should stay steady. It is left empty while
    charging, after a long gap, and for the first reading of a device.

    Most batteries report whole percents. Reading every 10 seconds, a normal
    1 point step would look like 6 points per minute, so the time is never taken
    as less than one minute.
    """
    frame = frame.sort_values(["device_id", "recorded_at"]).reset_index(drop=True)
    by_device = frame.groupby("device_id", sort=False)
    minutes = by_device["recorded_at"].diff().dt.total_seconds() / 60
    drop = -by_device["battery_pct"].diff()

    on_battery = frame["is_charging"].eq(False)
    was_on_battery = by_device["is_charging"].shift().eq(False)
    usable = on_battery & was_on_battery & (minutes > 0) & (minutes <= MAX_DRAIN_GAP_MINUTES)
    frame["battery_drain_per_min"] = (drop / minutes.clip(lower=1)).where(usable).round(4)
    return frame
