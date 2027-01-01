-- Times are UTC text in the form 2026-01-31T09:30:00Z, which sorts correctly
-- and works with SQLite's date functions.

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at      TEXT    NOT NULL,
    source          TEXT    NOT NULL,
    rows_in         INTEGER NOT NULL,
    rows_loaded     INTEGER NOT NULL,
    rows_rejected   INTEGER NOT NULL,
    rows_known      INTEGER NOT NULL,   -- already stored by an earlier run
    -- Every row that came in must be accounted for.
    CHECK (rows_in = rows_loaded + rows_rejected + rows_known)
);

CREATE TABLE IF NOT EXISTS devices (
    device_id     TEXT PRIMARY KEY,
    first_seen_at TEXT NOT NULL,
    last_seen_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS readings (
    device_id             TEXT NOT NULL REFERENCES devices(device_id),
    recorded_at           TEXT NOT NULL,
    cpu_pct               REAL NOT NULL CHECK (cpu_pct    BETWEEN 0 AND 100),
    memory_pct            REAL NOT NULL CHECK (memory_pct BETWEEN 0 AND 100),
    disk_pct              REAL NOT NULL CHECK (disk_pct   BETWEEN 0 AND 100),
    battery_pct           REAL          CHECK (battery_pct BETWEEN 0 AND 100),
    is_charging           INTEGER       CHECK (is_charging IN (0, 1)),
    battery_drain_per_min REAL,
    run_id                INTEGER NOT NULL REFERENCES pipeline_runs(run_id),
    published             INTEGER NOT NULL DEFAULT 0,   -- 1 once sent to Firestore
    -- One reading per device per moment. Loading a file twice changes nothing.
    PRIMARY KEY (device_id, recorded_at)
);

-- Lets the publisher find unsent rows without scanning the whole table.
CREATE INDEX IF NOT EXISTS idx_readings_unpublished
    ON readings (recorded_at) WHERE published = 0;

CREATE TABLE IF NOT EXISTS anomalies (
    device_id   TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    metric      TEXT NOT NULL,
    value       REAL NOT NULL,
    baseline    REAL NOT NULL,
    z_score     REAL NOT NULL,
    published   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (device_id, recorded_at, metric),
    FOREIGN KEY (device_id, recorded_at) REFERENCES readings (device_id, recorded_at)
);

CREATE TABLE IF NOT EXISTS rejected_readings (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id   INTEGER NOT NULL REFERENCES pipeline_runs(run_id),
    reason   TEXT NOT NULL,
    raw_json TEXT NOT NULL              -- the row exactly as it arrived
);
