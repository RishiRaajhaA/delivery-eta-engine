-- Restore known-input eligibility; never expose sealed outcome columns.
-- Replace only this module's legacy partial index; retain all table data.
DO $$
BEGIN
 IF to_regclass('orders_zone_time_idx') IS NOT NULL THEN
  DROP INDEX orders_zone_time_idx;
  CREATE INDEX IF NOT EXISTS orders_zone_known_inputs_idx
   ON orders(city_zone,order_timestamp) INCLUDE(prep_time_min,order_id);
 END IF;
END $$;
