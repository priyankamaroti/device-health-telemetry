-- Places where a device went quiet for more than 5 minutes.
WITH steps AS (
    SELECT device_id,
           LAG(recorded_at) OVER (PARTITION BY device_id ORDER BY recorded_at) AS previous_at,
           recorded_at
    FROM readings
)
SELECT device_id, previous_at, recorded_at AS resumed_at,
       ROUND((julianday(recorded_at) - julianday(previous_at)) * 24 * 60, 1) AS gap_minutes
FROM steps
WHERE previous_at IS NOT NULL
  AND (julianday(recorded_at) - julianday(previous_at)) * 24 * 60 > 5
ORDER BY gap_minutes DESC;
