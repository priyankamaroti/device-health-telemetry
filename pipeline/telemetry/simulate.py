"""Generate a fleet of fake devices with known faults.

Real anomalies are rare and unlabelled, so there is no way to tell from live data
whether the detector works. The simulator injects faults at known times and
writes them to a labels file, which `evaluate.py` scores the detector against.

It also dirties some rows the way real agents do: duplicates, "45.2%" strings,
missing values, impossible values and broken timestamps.
"""
import json
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


@dataclass
class Device:
    device_id: str
    cpu: float
    memory: float
    disk: float
    battery: float | None
    drain_per_min: float = 0.25
    charging: bool = False


def _fleet() -> list[Device]:
    return [
        Device("laptop-hyd-01", cpu=22, memory=48, disk=61, battery=96),
        Device("laptop-hyd-02", cpu=30, memory=57, disk=44, battery=72, drain_per_min=0.3),
        Device("laptop-blr-01", cpu=18, memory=41, disk=78, battery=88, drain_per_min=0.2),
        Device("desktop-hyd-01", cpu=35, memory=62, disk=55, battery=None),
        Device("tablet-del-01", cpu=14, memory=52, disk=33, battery=64, drain_per_min=0.15),
    ]


# fault -> (metric it should show up in, largest size of the jump).
# Each fault is 25% to 100% of that size, so some are hard to tell from noise.
FAULTS = {
    "cpu_spike": ("cpu_pct", 50.0),
    "memory_leak_jump": ("memory_pct", 25.0),
    "disk_fill": ("disk_pct", 12.0),
    "battery_drop": ("battery_drain_per_min", 6.0),
}


def simulate(minutes: int = 720, seed: int = 42, faults_per_device: int = 6,
             end: datetime | None = None, dirty: bool = True) -> tuple[list[dict], list[dict]]:
    """Return (raw readings, labels), one reading per device per minute."""
    rng = random.Random(seed)
    end = (end or datetime.now(timezone.utc)).replace(second=0, microsecond=0)
    start = end - timedelta(minutes=minutes - 1)
    rows: list[dict] = []
    labels: list[dict] = []

    for device in _fleet():
        kinds = [k for k in FAULTS if device.battery is not None or k != "battery_drop"]
        # Keep faults out of the warm-up period and apart from one another.
        slots = list(range(45, minutes - 1, 50))
        fault_at = {t + rng.randint(0, 10): rng.choice(kinds)
                    for t in rng.sample(slots, min(faults_per_device, len(slots)))}
        cpu_wander = 0.0

        for minute in range(minutes):
            now = start + timedelta(minutes=minute)
            # CPU load drifts: each value leans on the previous one.
            cpu_wander = 0.7 * cpu_wander + rng.gauss(0, 3)
            cpu = device.cpu + cpu_wander
            memory = device.memory + rng.gauss(0, 1.2)
            device.disk += 0.002
            disk = device.disk

            if device.battery is not None:
                if device.battery <= 20:
                    device.charging = True
                elif device.battery >= 98:
                    device.charging = False
                change = 1.0 if device.charging else -device.drain_per_min
                device.battery += change + rng.gauss(0, 0.03)

            fault = fault_at.get(minute)
            if fault == "battery_drop" and (device.charging or device.battery < 30):
                fault = "cpu_spike"  # a drop is invisible while charging
            if fault:
                metric, size = FAULTS[fault]
                size *= rng.uniform(0.25, 1.0)
                if fault == "cpu_spike":
                    cpu += size
                elif fault == "memory_leak_jump":
                    memory += size
                elif fault == "disk_fill":
                    disk += size
                else:
                    device.battery -= size
                labels.append({"device_id": device.device_id, "metric": metric,
                               "recorded_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                               "fault": fault, "size": round(size, 2)})

            clamp = lambda v: round(min(100.0, max(0.0, v)), 2)  # noqa: E731
            row = {
                "device_id": device.device_id,
                "recorded_at": now.isoformat(),
                "cpu_pct": clamp(cpu),
                "memory_pct": clamp(memory),
                "disk_pct": clamp(disk),
                "battery_pct": None if device.battery is None else clamp(device.battery),
                "is_charging": None if device.battery is None else device.charging,
            }
            # Never dirty a labelled row, or the score would mix two problems.
            rows.extend(_dirty(row, rng) if dirty and not fault else [row])
    return rows, labels


def _dirty(row: dict, rng: random.Random) -> list[dict]:
    roll = rng.random()
    if roll < 0.010:                                   # sent twice
        return [row, dict(row)]
    if roll < 0.020:                                   # fixable formatting
        return [{**row, "cpu_pct": f"{row['cpu_pct']}%",
                 "device_id": f" {row['device_id'].upper()} "}]
    if roll < 0.025:                                   # lost value
        return [{**row, "memory_pct": None}]
    if roll < 0.030:                                   # impossible value
        return [{**row, "cpu_pct": rng.choice([-5, 250])}]
    if roll < 0.033:                                   # broken clock
        return [{**row, "recorded_at": "not-a-date"}]
    return [row]


def write_jsonl(rows: list[dict], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
