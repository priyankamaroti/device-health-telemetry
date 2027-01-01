"""Ingest: take a reading from this machine with psutil, or load a file."""
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import psutil


def read_this_device(device_id: str | None = None) -> dict:
    """Take one reading of the machine the pipeline is running on."""
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    return {
        "device_id": device_id or platform.node() or "this-device",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        # interval=1 measures CPU over one second. interval=None would return a
        # meaningless 0.0 on the first call.
        "cpu_pct": psutil.cpu_percent(interval=1),
        "memory_pct": psutil.virtual_memory().percent,
        # The home folder, not "/". On a Mac, "/" is a small system volume, so
        # measuring it leaves out the user's own files.
        "disk_pct": psutil.disk_usage(str(Path.home())).percent,
        "battery_pct": battery.percent if battery else None,
        "is_charging": battery.power_plugged if battery else None,
    }


def load_file(path: str | Path) -> list[dict]:
    """Load raw readings from .jsonl (one JSON object per line) or .csv."""
    path = Path(path)
    if path.suffix == ".jsonl":
        with path.open(encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    if path.suffix == ".csv":
        # dtype=str: cleaning decides what each value means, not the CSV reader.
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
        return frame.to_dict("records")
    raise ValueError(f"Unsupported file type: {path.suffix} (use .jsonl or .csv)")
