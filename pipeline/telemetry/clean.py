"""Clean: fix formatting without changing what a value means.

Anything that cannot be fixed safely becomes missing, and validation then
decides whether the row can be kept. Cleaning never invents a value.
"""
import pandas as pd

from .config import SIGNALS

COLUMNS = ["device_id", "recorded_at", *SIGNALS, "is_charging"]
_TRUE = {"true", "1", "yes"}
_FALSE = {"false", "0", "no"}


def clean(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows).reindex(columns=COLUMNS)

    device = frame["device_id"].astype("string").str.strip().str.lower()
    frame["device_id"] = device.mask(device == "")

    # utc=True converts every offset to UTC; errors="coerce" gives NaT for junk.
    frame["recorded_at"] = pd.to_datetime(
        frame["recorded_at"], utc=True, errors="coerce", format="ISO8601"
    ).dt.floor("s")

    for column in SIGNALS:
        text = frame[column].astype("string").str.strip().str.rstrip("%")
        frame[column] = pd.to_numeric(text, errors="coerce").astype("float64")

    frame["is_charging"] = frame["is_charging"].map(_to_bool).astype("object")
    return frame


def _to_bool(value) -> bool | None:
    text = str(value).strip().lower()
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    return None
