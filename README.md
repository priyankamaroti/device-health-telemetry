# Device Health Telemetry

**[Open the live demo](https://device-health-a145e.web.app/)**

A Python pipeline that collects CPU, memory, disk and battery readings, cleans and
checks them, stores them in SQL, and flags unusual values. An Ionic and Angular
dashboard shows the results live through Firebase Firestore.

![Dashboard](docs/dashboard.png)

*Live readings from my MacBook. The public demo replays simulated devices, so it works at any time.*

```
 psutil / .jsonl / .csv
        |
   clean -> validate -> transform -> detect -> SQLite -> Firestore -> Angular dashboard
                |                              (source    (live copy)  (onSnapshot)
         rejected_readings                      of truth)
         (kept with a reason)
```

## Run it

You need Python 3.10+ and Node.js 20.19+ or 22.12+.

**Pipeline** (Mac and Linux)

```bash
cd pipeline
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows, use `python -m venv .venv` and then `.venv\Scripts\activate`.

Then run any of these:

| Command | What it does |
|---|---|
| `python -m pytest` | Runs the 50 tests |
| `python -m telemetry.cli --db data/macbook.db stream --device my-macbook` | Records this computer |
| `python -m telemetry.cli --db data/macbook.db metrics` | Shows the SQL metrics |
| `python -m telemetry.cli simulate` | Creates 5 fake devices with known faults |
| `python -m telemetry.cli ingest data/raw_readings.jsonl` | Loads the fake data |
| `python -m telemetry.cli evaluate` | Scores detection against the known faults |

Keep real readings in their own file with `--db`, so simulated rows are never published.

**Dashboard** (starts in demo mode, which needs no Firebase account)

```bash
cd dashboard
npm install
npm start
```

Open http://localhost:4200. Run the 13 tests with `npm test -- --watch=false`.

## Connect it to Firebase

1. Create a project at https://console.firebase.google.com and add a Firestore database.
2. In **Project settings > Your apps**, add a web app. Copy its config into
   `dashboard/src/environments/environment.ts` and set `dataSource` to `'firestore'`.
3. In **Project settings > Service accounts**, generate a private key. Keep the file
   **outside this folder**. It gives full access, so never commit it.
4. Publish the security rules. From the project root:
   ```bash
   npx firebase-tools login
   npx firebase-tools use --add
   npx firebase-tools deploy --only firestore:rules
   ```
5. Stream from your computer:
   ```bash
   export GOOGLE_APPLICATION_CREDENTIALS=/path/to/key.json
   python -m telemetry.cli --db data/macbook.db stream --device my-macbook --publish
   ```
   In Windows PowerShell, the first line is `$env:GOOGLE_APPLICATION_CREDENTIALS="C:\path\to\key.json"`.

To put the dashboard online, run `npm run build` in `dashboard`, then
`npx firebase-tools deploy --only hosting` from the project root.

Each reading costs two Firestore writes, so one device at the default 10 second
interval makes about 17,000 writes a day. Check that against the
[current free quota](https://firebase.google.com/pricing).

## How detection works

For each device and metric, a value is compared with the 30 readings before it:

    z = (value - mean of the previous 30) / standard deviation of the previous 30

- **The current value is left out of its own baseline.** Otherwise a spike raises the
  mean and standard deviation and partly hides itself.
- **The standard deviation has a minimum.** On a flat signal it is almost zero, and a
  tiny wobble would look enormous.
- **Battery is judged by how fast it drains, not by its level.** A falling level is normal.
- **Live readings use history from the database.** A test checks that streaming one
  reading at a time finds exactly the same anomalies as loading the whole file.

### Choosing the threshold

The simulator injects faults of varying size at known times, so detection can be
scored. Five simulated fleets, 150 faults
(`python -m telemetry.cli evaluate --thresholds`):

| abs(z) threshold | Caught | Missed | False alarms | Precision | Recall |
|---|---|---|---|---|---|
| 3 | 148 | 2 | 252 | 37% | 99% |
| 4 | 145 | 5 | 21 | 87% | 97% |
| **5** | **144** | **6** | **5** | **97%** | **96%** |
| 6 | 140 | 10 | 1 | 99% | 93% |

The textbook value of 3 raised a false alarm for most of its flags. It assumes
independent, normally distributed values and a well known standard deviation. Here CPU
load drifts, and the deviation is estimated from only 30 readings.

On ten fleets that were not used to choose it (`--first-seed 100 --fleets 10`), a
threshold of 5 gave **98% precision and 93% recall** over 300 faults.

**These are results on simulated data.** Real laptops have burstier CPU load, so expect
more false alarms there.

## SQL metrics

| File in `pipeline/sql/metrics` | Answers | Uses |
|---|---|---|
| `latest_status` | How is each device now? | `ROW_NUMBER`, `LEFT JOIN` |
| `hourly_usage` | When is load highest? | `GROUP BY` on the hour |
| `anomaly_rate` | Which device misbehaves most? | CTEs that count before joining |
| `battery_drain` | How long does a charge last? | `LAG`, time-weighted average |
| `reporting_gaps` | When did a device go quiet? | `LAG` |
| `data_quality` | Why are rows rejected? | Subquery for the share |

## Known limits

- A slow change, such as a gradual memory leak, moves the baseline with it and is not
  flagged. A fixed limit or a longer window would be needed.
- After a spike, the spike itself sits in the next 30 baselines and makes detection less
  sensitive for a while. Median and MAD would resist this better.
- A reading that arrives late is stored and scored, but later readings are not rescored.
- SQLite allows one writer at a time. Many devices would need PostgreSQL and a queue.
- Firestore data is public to read under the supplied rules. Add sign-in for real use.
- Old rows are never deleted.
