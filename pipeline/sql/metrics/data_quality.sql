-- Why rows were rejected, and what share of all incoming rows each reason is.
SELECT reason,
       COUNT(*) AS rejected_rows,
       ROUND(100.0 * COUNT(*) / (SELECT SUM(rows_in) FROM pipeline_runs), 2) AS pct_of_rows_in
FROM rejected_readings
GROUP BY reason
ORDER BY rejected_rows DESC, reason;
