-- Anomalies per 1,000 readings, so that devices with more data compare fairly.
-- Counts are made before joining: joining first would repeat readings that have
-- two anomalies and inflate the total.
WITH totals AS (
    SELECT device_id, COUNT(*) AS readings FROM readings GROUP BY device_id
),
found AS (
    SELECT device_id, metric, COUNT(*) AS anomalies, MAX(ABS(z_score)) AS worst_z
    FROM anomalies GROUP BY device_id, metric
)
SELECT t.device_id, f.metric, t.readings,
       COALESCE(f.anomalies, 0)                                  AS anomalies,
       ROUND(1000.0 * COALESCE(f.anomalies, 0) / t.readings, 2)  AS per_1000_readings,
       f.worst_z
FROM totals t
LEFT JOIN found f USING (device_id)
ORDER BY per_1000_readings DESC, t.device_id, f.metric;
