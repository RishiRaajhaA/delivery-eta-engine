-- Same contract 1.0 as features.sql, using event prefixes for bulk counts/zones.
-- Query points precede changes at identical instants: availability is STRICT <.
WITH base AS MATERIALIZED (
 SELECT * FROM orders WHERE split IN ('train','validation')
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
 SELECT city_zone,at,
   sum(sum(prep_delta)) OVER w AS prep_sum,
   sum(sum(count_delta)) OVER w AS prep_count
 FROM zone_changes GROUP BY city_zone,at
 WINDOW w AS (PARTITION BY city_zone ORDER BY at
              ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
), rider_changes AS (
 SELECT rider_id,order_timestamp AS at,0::bigint AS completed_delta FROM base
 UNION ALL
 SELECT rider_id,completion_timestamp AS at,1::bigint FROM base
 WHERE actual_delivery_time_min IS NOT NULL AND completion_timestamp IS NOT NULL
), rider_timeline AS (
 SELECT rider_id,at,sum(sum(completed_delta)) OVER (
   PARTITION BY rider_id ORDER BY at ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
 ) AS completed_count
 FROM rider_changes GROUP BY rider_id,at
)
SELECT {input_columns},o.split,o.actual_delivery_time_min,
       rider.rider_avg_last_20,
       coalesce(r.completed_count,0)::bigint AS rider_completed_order_count,
       (trim_scale(z.prep_sum) / nullif(z.prep_count,0))::double precision AS zone_avg_prep_last_hour
FROM base o
JOIN zone_timeline z ON z.city_zone=o.city_zone AND z.at=o.order_timestamp
JOIN rider_timeline r ON r.rider_id=o.rider_id AND r.at=o.order_timestamp
CROSS JOIN LATERAL (
 SELECT (trim_scale(sum(eligible.actual_delivery_time_min::numeric)) /
          nullif(count(*),0))::double precision AS rider_avg_last_20
 FROM (
  SELECT h.actual_delivery_time_min FROM orders h
  WHERE h.rider_id=o.rider_id AND h.order_timestamp<o.order_timestamp
    AND h.completion_timestamp<o.order_timestamp AND h.order_id<>o.order_id
    AND h.actual_delivery_time_min IS NOT NULL AND h.split<>'sealed_test'
  ORDER BY h.order_timestamp DESC,h.order_id DESC LIMIT 20
 ) eligible
) rider
ORDER BY o.order_timestamp,o.order_id
