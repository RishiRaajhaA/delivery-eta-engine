SELECT rider.rider_avg_last_20, rider.rider_completed_order_count,
       zone.zone_avg_prep_last_hour
FROM (
 SELECT (trim_scale(sum(actual_delivery_time_min::numeric) FILTER (WHERE rn <= 20)) /
          nullif(count(*) FILTER (WHERE rn <= 20),0))::double precision AS rider_avg_last_20,
        count(*) AS rider_completed_order_count
 FROM (
  SELECT actual_delivery_time_min,
    row_number() OVER (ORDER BY order_timestamp DESC, order_id DESC
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS rn
  FROM orders
  WHERE rider_id = %(rider_id)s AND order_timestamp < %(order_timestamp)s
    AND order_id <> %(order_id)s AND completion_timestamp < %(order_timestamp)s
    AND actual_delivery_time_min IS NOT NULL AND split <> 'sealed_test'
 ) eligible
) rider
CROSS JOIN (
 SELECT (trim_scale(sum(prep_time_min::numeric)) /
          nullif(count(prep_time_min),0))::double precision AS zone_avg_prep_last_hour
 FROM orders
 WHERE city_zone = %(city_zone)s AND order_timestamp >= %(order_timestamp)s::timestamptz - interval '1 hour'
   AND order_timestamp < %(order_timestamp)s AND order_id <> %(order_id)s
) zone;
