CREATE INDEX IF NOT EXISTS orders_rider_history_idx
 ON orders(rider_id, order_timestamp DESC, order_id DESC)
 INCLUDE(completion_timestamp, actual_delivery_time_min)
 WHERE split <> 'sealed_test' AND actual_delivery_time_min IS NOT NULL;
CREATE INDEX IF NOT EXISTS orders_zone_known_inputs_idx
 ON orders(city_zone, order_timestamp) INCLUDE(prep_time_min, order_id);
