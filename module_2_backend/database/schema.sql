CREATE TABLE IF NOT EXISTS schema_migrations (
 name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS orders (
 order_id bigint PRIMARY KEY CHECK(order_id > 0),
 rider_id bigint NOT NULL CHECK(rider_id > 0),
 restaurant_id bigint NOT NULL CHECK(restaurant_id > 0),
 order_timestamp timestamptz NOT NULL CHECK(isfinite(order_timestamp)),
 completion_timestamp timestamptz CHECK(isfinite(completion_timestamp)),
 distance_km double precision CHECK(distance_km >= 0 AND distance_km < 'Infinity'::float8),
 prep_time_min double precision CHECK(prep_time_min >= 0 AND prep_time_min < 'Infinity'::float8),
 weather text CHECK(weather IN ('Sunny','Cloudy','Rainy','Stormy')),
 traffic_level text CHECK(traffic_level IN ('Low','Medium','High','Severe')),
 rider_rating double precision CHECK(rider_rating BETWEEN 0 AND 5),
 active_orders integer CHECK(active_orders >= 0),
 vehicle_type text CHECK(vehicle_type IN ('Bicycle','Scooter','Motorcycle')),
 city_zone text NOT NULL CHECK(city_zone IN ('Urban','Suburban','SemiUrban')),
 is_festival boolean NOT NULL,
 actual_delivery_time_min double precision CHECK(actual_delivery_time_min > 0 AND actual_delivery_time_min < 'Infinity'::float8),
 split text NOT NULL CHECK(split IN ('train','validation','sealed_test')),
 CHECK(completion_timestamp IS NULL OR completion_timestamp > order_timestamp),
 CHECK(actual_delivery_time_min IS NULL OR completion_timestamp IS NOT NULL),
 CHECK(split <> 'sealed_test' OR (actual_delivery_time_min IS NULL AND completion_timestamp IS NULL))
);
