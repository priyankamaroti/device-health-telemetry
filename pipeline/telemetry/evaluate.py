"""Score the detector against the faults that the simulator injected."""
import pandas as pd

KEY = ["device_id", "recorded_at", "metric"]


def score(anomalies: pd.DataFrame, labels: pd.DataFrame) -> dict:
    found = set(anomalies[KEY].itertuples(index=False, name=None))
    actual = set(labels[KEY].itertuples(index=False, name=None))
    hits = len(found & actual)
    return {
        "injected": len(actual),
        "flagged": len(found),
        "caught": hits,
        "missed": len(actual - found),
        "false_alarms": len(found - actual),
        "precision": round(hits / len(found), 3) if found else 0.0,
        "recall": round(hits / len(actual), 3) if actual else 0.0,
    }


def compare_thresholds(thresholds=(2.5, 3.0, 3.5, 4.0, 5.0, 6.0), seeds=range(5)) -> pd.DataFrame:
    """Try several thresholds on several simulated fleets and total the results."""
    from .anomaly import detect
    from .clean import clean
    from .simulate import simulate
    from .transform import add_battery_drain
    from .validate import validate

    fleets = []
    for seed in seeds:
        rows, labels = simulate(seed=seed)
        frame = add_battery_drain(validate(clean(rows))[0])
        fleets.append((seed, frame, pd.DataFrame(labels)))

    results = []
    for threshold in thresholds:
        found, actual = [], []
        for seed, frame, labels in fleets:
            hits = detect(frame, threshold)
            hits["recorded_at"] = hits["recorded_at"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            # The seed keeps the same device in two fleets apart.
            found.append(hits.assign(device_id=f"{seed}/" + hits["device_id"]))
            actual.append(labels.assign(device_id=f"{seed}/" + labels["device_id"]))
        results.append({"threshold": threshold, **score(pd.concat(found), pd.concat(actual))})
    return pd.DataFrame(results)
