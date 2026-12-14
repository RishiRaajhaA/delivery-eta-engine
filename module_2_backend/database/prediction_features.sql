-- Label-free request export, contract 1.0; history is the same serving table.
WITH requests AS MATERIALIZED (
 SELECT * FROM orders WHERE split='sealed_test'
 AND (%(order_ids)s::bigint[] IS NULL OR order_id=ANY(%(order_ids)s::bigint[]))
), zone_changes AS (
 SELECT city_zone,order_timestamp AS at,
        sum(coalesce(prep_time_min::numeric,0)) AS prep_delta,
        count(prep_time_min) AS count_delta
 FROM orders GROUP BY city_zone,order_timestamp
 UNION ALL
 SELECT city_zone,order_timestamp + interval '1 hour' AS at,
        -sum(coalesce(prep_time_min::numeric,0)), -count(prep_time_min)
 FROM orders GROUP BY city_zone,order_timestamp
), zone_timeline AS (
 SELECT city_zone,at,sum(sum(prep_delta)) OVER w AS prep_sum,
        sum(sum(count_delta)) OVER w AS prep_count
 FROM zone_changes GROUP BY city_zone,at
 WINDOW w AS (PARTITION BY city_zone ORDER BY at
              ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
), rider_changes AS (
 SELECT rider_id,order_timestamp AS at,0::bigint AS completed_delta FROM requests
 UNION ALL
 SELECT rider_id,completion_timestamp AS at,1::bigint FROM orders
 WHERE split<>'sealed_test' AND actual_delivery_time_min IS NOT NULL
 AND completion_timestamp IS NOT NULL
), rider_timeline AS (
 SELECT rider_id,at,sum(sum(completed_delta)) OVER (
   PARTITION BY rider_id ORDER BY at
   ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
 ) AS completed_count
 FROM rider_changes GROUP BY rider_id,at
)
SELECT {input_columns},rider.rider_avg_last_20,
       coalesce(r.completed_count,0)::bigint AS rider_completed_order_count,
       (trim_scale(z.prep_sum)/nullif(z.prep_count,0))::double precision AS zone_avg_prep_last_hour
FROM requests o
JOIN zone_timeline z ON z.city_zone=o.city_zone AND z.at=o.order_timestamp
JOIN rider_timeline r ON r.rider_id=o.rider_id AND r.at=o.order_timestamp
CROSS JOIN LATERAL (
 SELECT (trim_scale(sum(h.actual_delivery_time_min::numeric))/nullif(count(*),0))::double precision
 AS rider_avg_last_20
 FROM (
  SELECT actual_delivery_time_min FROM orders
  WHERE rider_id=o.rider_id AND order_timestamp<o.order_timestamp
  AND completion_timestamp<o.order_timestamp AND order_id<>o.order_id
  AND split<>'sealed_test' AND actual_delivery_time_min IS NOT NULL
  ORDER BY order_timestamp DESC,order_id DESC LIMIT 20
 ) h
) rider
ORDER BY o.order_timestamp,o.order_id
