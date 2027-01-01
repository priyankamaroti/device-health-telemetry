-- Drain while on battery, and the hours a full charge would last at that rate.
-- Total points lost divided by total minutes. Averaging the per-reading rates
-- instead would be wrong when readings are not evenly spaced.
WITH steps AS (
    SELECT device_id, battery_pct, is_charging,
           LAG(battery_pct) OVER w AS previous_pct,
           LAG(is_charging) OVER w AS previous_charging,
           (julianday(recorded_at) - julianday(LAG(recorded_at) OVER w)) * 24 * 60 AS minutes
    FROM readings
    WINDOW w AS (PARTITION BY device_id ORDER BY recorded_at)
),
totals AS (
    SELECT device_id, SUM(previous_pct - battery_pct) AS lost, SUM(minutes) AS minutes
    FROM steps
    WHERE is_charging = 0 AND previous_charging = 0 AND minutes <= 10
    GROUP BY device_id
)
SELECT device_id,
       ROUND(minutes, 0)                                 AS minutes_on_battery,
       ROUND(lost / minutes, 3)                          AS drain_per_min,
       ROUND(100.0 / NULLIF(lost / minutes, 0) / 60, 1)  AS est_full_charge_hours
FROM totals
ORDER BY drain_per_min DESC;
