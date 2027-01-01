"""Settings shared by every pipeline stage."""
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = PIPELINE_DIR / "sql"
DATA_DIR = PIPELINE_DIR / "data"
DEFAULT_DB = DATA_DIR / "telemetry.db"

# The signals that every reading must have, and the one it may lack.
REQUIRED_SIGNALS = ["cpu_pct", "memory_pct", "disk_pct"]
OPTIONAL_SIGNALS = ["battery_pct"]  # desktops have no battery
SIGNALS = REQUIRED_SIGNALS + OPTIONAL_SIGNALS

# A reading stamped further ahead than this is treated as a broken clock.
MAX_CLOCK_SKEW_SECONDS = 300

# Rolling z-score detection.
WINDOW = 30        # how many earlier readings form the baseline
MIN_PERIODS = 10   # no verdict until this many earlier readings exist
Z_THRESHOLD = 5.0  # chosen by measurement: see README, "Choosing the threshold"

# metric -> smallest standard deviation used as the divisor. Without a floor, a
# flat signal (std near 0) would turn a 0.1 point wobble into a huge z-score.
MONITORED_METRICS = {
    "cpu_pct": 2.0,
    "memory_pct": 1.0,
    "disk_pct": 0.5,
    "battery_drain_per_min": 0.3,  # high, because real batteries report whole percents
}

# Drain is only meaningful between readings that are reasonably close together.
MAX_DRAIN_GAP_MINUTES = 10
