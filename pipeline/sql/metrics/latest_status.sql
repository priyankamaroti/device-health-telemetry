-- The newest reading of each device, with its anomalies in the hour before it.
WITH ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (PARTITION BY device_id ORDER BY recorded_at DESC) AS position
    FROM readings r
)
SELECT l.device_id, l.recorded_at, l.cpu_pct, l.memory_pct, l.disk_pct, l.battery_pct,
       COUNT(a.metric) AS anomalies_last_hour
FROM ranked l
LEFT JOIN anomalies a
       ON a.device_id = l.device_id
      AND a.recorded_at > strftime('%Y-%m-%dT%H:%M:%SZ', l.recorded_at, '-1 hour')
WHERE l.position = 1
GROUP BY l.device_id
ORDER BY anomalies_last_hour DESC, l.device_id;
