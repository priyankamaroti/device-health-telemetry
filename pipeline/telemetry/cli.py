"""Command line: python -m telemetry.cli <command>"""
import argparse
import json
import time
from pathlib import Path

import pandas as pd

from . import pipeline, storage
from .collect import load_file, read_this_device
from .config import DATA_DIR, DEFAULT_DB


def cmd_simulate(args, db):
    from .simulate import simulate, write_jsonl
    rows, labels = simulate(args.minutes, args.seed)
    write_jsonl(rows, DATA_DIR / "raw_readings.jsonl")
    write_jsonl(labels, DATA_DIR / "labels.jsonl")
    print(f"Wrote {len(rows)} readings with {len(labels)} injected faults to {DATA_DIR}")


def cmd_ingest(args, db):
    print(pipeline.run(db, load_file(args.file), source=Path(args.file).name))


def cmd_stream(args, db):
    client = None
    if args.publish:
        from .publish import connect_firestore
        client = connect_firestore()
    print(f"Reading this device every {args.interval}s. Press Ctrl+C to stop.")
    try:
        while True:
            reading = read_this_device(args.device)
            result = pipeline.run(db, [reading], source="live")
            flag = f"  ANOMALIES: {result.anomalies}" if result.anomalies else ""
            print(f"{reading['recorded_at'][11:19]}  cpu {reading['cpu_pct']:5.1f}  "
                  f"mem {reading['memory_pct']:5.1f}  disk {reading['disk_pct']:5.1f}  "
                  f"battery {reading['battery_pct']}{flag}")
            if client:
                _publish_or_warn(db, client)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")


def _publish_or_warn(db, client):
    from .publish import publish
    try:
        publish(db, client)
    except Exception as error:  # the network may be down; the rows stay queued
        print(f"  publish failed, will retry: {error}")


def cmd_publish(args, db):
    from .publish import connect_firestore, publish
    print(publish(db, connect_firestore(), args.limit))


def cmd_metrics(args, db):
    for name in [args.name] if args.name else storage.metric_names():
        print(f"\n== {name} ==")
        print(storage.run_metric(db, name).head(args.rows).to_string(index=False))


def cmd_evaluate(args, db):
    from .evaluate import compare_thresholds, score
    if args.thresholds:
        seeds = range(args.first_seed, args.first_seed + args.fleets)
        print(compare_thresholds(seeds=seeds).to_string(index=False))
        return
    labels = pd.DataFrame(load_file(DATA_DIR / "labels.jsonl"))
    anomalies = pd.read_sql_query("SELECT * FROM anomalies", db)
    print(json.dumps(score(anomalies, labels), indent=2))


def cmd_export_demo(args, db):
    """Write recent rows for the dashboard's demo mode, which needs no Firebase."""
    from .publish import anomaly_doc, reading_doc
    readings = db.execute(
        "SELECT * FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY device_id "
        "ORDER BY recorded_at DESC) AS n FROM readings) WHERE n <= ? ORDER BY recorded_at",
        (args.per_device,)).fetchall()
    start = min((r["recorded_at"] for r in readings), default="")
    anomalies = db.execute("SELECT * FROM anomalies WHERE recorded_at >= ? ORDER BY recorded_at",
                           (start,)).fetchall()
    Path(args.out).write_text(json.dumps({
        "readings": [reading_doc(r) for r in readings],
        "anomalies": [anomaly_doc(a) for a in anomalies]}), encoding="utf-8")
    print(f"Wrote {len(readings)} readings and {len(anomalies)} anomalies to {args.out}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="telemetry", description="Device health telemetry pipeline")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="SQLite file")
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser("simulate", help="create a fake fleet with known faults")
    p.add_argument("--minutes", type=int, default=720)
    p.add_argument("--seed", type=int, default=42)
    p.set_defaults(run=cmd_simulate)

    p = commands.add_parser("ingest", help="run a .jsonl or .csv file through the pipeline")
    p.add_argument("file")
    p.set_defaults(run=cmd_ingest)

    p = commands.add_parser("stream", help="collect live readings from this machine")
    p.add_argument("--interval", type=int, default=10, help="seconds between readings")
    p.add_argument("--device", help="name to report under (default: this computer's name)")
    p.add_argument("--publish", action="store_true", help="also send each reading to Firestore")
    p.set_defaults(run=cmd_stream)

    p = commands.add_parser("publish", help="send unsent rows to Firestore")
    p.add_argument("--limit", type=int, default=2000)
    p.set_defaults(run=cmd_publish)

    p = commands.add_parser("metrics", help="print the SQL metrics")
    p.add_argument("name", nargs="?", choices=storage.metric_names())
    p.add_argument("--rows", type=int, default=10)
    p.set_defaults(run=cmd_metrics)

    p = commands.add_parser("evaluate", help="score the detector against injected faults")
    p.add_argument("--thresholds", action="store_true", help="compare several thresholds")
    p.add_argument("--first-seed", type=int, default=0, help="first simulated fleet to use")
    p.add_argument("--fleets", type=int, default=5, help="how many simulated fleets to use")
    p.set_defaults(run=cmd_evaluate)

    p = commands.add_parser("export-demo", help="write data for the dashboard's demo mode")
    p.add_argument("--out", default=str(DATA_DIR.parent.parent / "dashboard/public/demo-data.json"))
    p.add_argument("--per-device", type=int, default=300)
    p.set_defaults(run=cmd_export_demo)

    args = parser.parse_args(argv)
    db = storage.connect(args.db)
    try:
        args.run(args, db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
