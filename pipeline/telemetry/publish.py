"""Publish: send stored readings and anomalies to Firestore for the dashboard.

    devices/{deviceId}                        newest reading, for the device list
    devices/{deviceId}/readings/{recordedAt}  history, for the charts
    anomalies/{deviceId_recordedAt_metric}    flagged values

SQLite is written first and each row carries a `published` flag. If Firestore is
unreachable, rows stay unsent and go out next time. Document ids come from the
data, so sending a row twice overwrites it instead of duplicating it.
"""
import os
import sqlite3

BATCH_LIMIT = 400


def connect_firestore():
    """Use the emulator if FIRESTORE_EMULATOR_HOST is set, else a service account."""
    import firebase_admin
    from firebase_admin import firestore

    if not firebase_admin._apps:
        if os.getenv("FIRESTORE_EMULATOR_HOST"):
            from google.auth.credentials import AnonymousCredentials
            from google.cloud import firestore as gcloud_firestore
            return gcloud_firestore.Client(
                project=os.getenv("FIREBASE_PROJECT_ID", "demo-device-health"),
                credentials=AnonymousCredentials())
        if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
            raise RuntimeError(
                "Set GOOGLE_APPLICATION_CREDENTIALS to your service account JSON file, "
                "or FIRESTORE_EMULATOR_HOST to use the emulator.")
        firebase_admin.initialize_app()
    return firestore.client()


def publish(db: sqlite3.Connection, client, limit: int = 2000) -> dict:
    """Send the newest `limit` unsent readings and all unsent anomalies."""
    readings = db.execute(
        "SELECT * FROM (SELECT * FROM readings WHERE published = 0 "
        "ORDER BY recorded_at DESC LIMIT ?) ORDER BY recorded_at", (limit,)).fetchall()
    anomalies = db.execute("SELECT * FROM anomalies WHERE published = 0").fetchall()

    writes = [(client.collection("devices").document(r["device_id"])
               .collection("readings").document(r["recorded_at"]), reading_doc(r))
              for r in readings]
    writes += [(client.collection("anomalies").document(
                f"{a['device_id']}_{a['recorded_at']}_{a['metric']}"), anomaly_doc(a))
               for a in anomalies]
    # The stored newest row, not the newest in this batch, so that late data
    # cannot move a device's status backwards.
    for device_id in sorted({r["device_id"] for r in readings}):
        latest = db.execute("SELECT * FROM readings WHERE device_id = ? "
                            "ORDER BY recorded_at DESC LIMIT 1", (device_id,)).fetchone()
        writes.append((client.collection("devices").document(device_id), reading_doc(latest)))

    for start in range(0, len(writes), BATCH_LIMIT):
        batch = client.batch()
        for ref, doc in writes[start:start + BATCH_LIMIT]:
            batch.set(ref, doc)
        batch.commit()

    # Mark as sent only after every commit succeeded.
    with db:
        db.executemany("UPDATE readings SET published = 1 WHERE device_id = ? AND recorded_at = ?",
                       [(r["device_id"], r["recorded_at"]) for r in readings])
        db.executemany("UPDATE anomalies SET published = 1 WHERE device_id = ? "
                       "AND recorded_at = ? AND metric = ?",
                       [(a["device_id"], a["recorded_at"], a["metric"]) for a in anomalies])
    return {"readings": len(readings), "anomalies": len(anomalies), "writes": len(writes)}


def reading_doc(row) -> dict:
    return {
        "deviceId": row["device_id"],
        "recordedAt": row["recorded_at"],
        "cpu": row["cpu_pct"],
        "memory": row["memory_pct"],
        "disk": row["disk_pct"],
        "battery": row["battery_pct"],
        "isCharging": None if row["is_charging"] is None else bool(row["is_charging"]),
        "batteryDrain": row["battery_drain_per_min"],
    }


def anomaly_doc(row) -> dict:
    return {
        "deviceId": row["device_id"],
        "recordedAt": row["recorded_at"],
        "metric": row["metric"],
        "value": row["value"],
        "baseline": row["baseline"],
        "zScore": row["z_score"],
    }
