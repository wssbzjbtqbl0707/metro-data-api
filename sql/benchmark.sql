-- MySQL 8 查询性能验证
-- 执行前把日期和站点 ID 替换成真实值。

EXPLAIN ANALYZE
SELECT station_id, ts, entries
FROM ridership_hourly
WHERE station_id = '100'
  AND ts >= '2025-03-01 00:00:00'
  AND ts <  '2025-04-01 00:00:00'
ORDER BY ts;

EXPLAIN ANALYZE
SELECT day, SUM(entries) AS total_entries
FROM ridership_hourly
WHERE day BETWEEN '2025-03-01' AND '2025-03-31'
GROUP BY day
ORDER BY day;

-- 查看索引
SHOW INDEX FROM ridership_hourly;
