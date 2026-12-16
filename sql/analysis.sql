-- Run against build/cinema.db
SELECT engine,status,count(*) AS total FROM decision GROUP BY engine,status;
SELECT engine, count(*) AS accepted, sum(demand) AS expected_viewers,
       sum(capacity) AS seats, round(100.0*sum(demand)/sum(capacity),2) AS forecast_pct
FROM schedule GROUP BY engine;
SELECT * FROM schedule WHERE engine='python' ORDER BY day,hall,start;
-- Independent check for collisions. Expect zero rows.
SELECT a.engine,a.id,b.id FROM schedule a JOIN schedule b
ON a.engine=b.engine AND a.hall=b.hall AND a.day=b.day AND a.id<b.id
WHERE a.start<b.free AND b.start<a.free;
