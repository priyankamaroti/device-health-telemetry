-- Average and peak load per device per hour.
SELECT device_id,
       strftime('%Y-%m-%dT%H:00:00Z', recorded_at) AS hour,
       COUNT(*)                                    AS readings,
       ROUND(AVG(cpu_pct), 1)                      AS avg_cpu,
       MAX(cpu_pct)                                AS peak_cpu,
       ROUND(AVG(memory_pct), 1)                   AS avg_memory,
       MAX(memory_pct)                             AS peak_memory,
       MAX(disk_pct)                               AS peak_disk
FROM readings
GROUP BY device_id, hour
ORDER BY device_id, hour;
