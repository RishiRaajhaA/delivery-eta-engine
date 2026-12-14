"""Seeded synthetic food delivery order generator for Track B.

Generates 500,000 realistic, chronologically ordered historical orders with
nonlinear interactions, latent rider/restaurant effects, heavy-tailed noise,
and realistic missingness (~3% missing rider_rating), plus a 1,000-row sample
for rapid integration testing across Member 2 and Member 3.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_SEED = 42
DEFAULT_NUM_ORDERS = 500_000
DEFAULT_SAMPLE_SIZE = 1_000

WEATHERS = np.array(["Sunny", "Cloudy", "Rainy", "Stormy"])
TRAFFIC_LEVELS = np.array(["Low", "Medium", "High", "Severe"])
VEHICLES = np.array(["Bicycle", "Scooter", "Motorcycle"])
ZONES = np.array(["Urban", "Suburban", "SemiUrban"])


def _generate_timestamps(rng: np.random.Generator, n_orders: int, start: str, days: int) -> pd.DatetimeIndex:
    """Generate chronologically sorted UTC timestamps whose Asia/Kolkata hours follow lunch/dinner peaks."""
    # Hour weights over 24h Asia/Kolkata local time: quieter 01-06, lunch peak 12-14, dinner peak 19-22
    hour_weights = np.array([
        0.35, 0.20, 0.15, 0.12, 0.12, 0.18,
        0.35, 0.65, 0.90, 1.00, 1.15, 1.55,
        2.10, 2.20, 1.75, 1.25, 1.15, 1.40,
        1.85, 2.45, 2.60, 2.25, 1.50, 0.80,
    ])
    hour_probs = hour_weights / hour_weights.sum()

    day_offsets = rng.integers(0, days, size=n_orders)
    local_hours = rng.choice(24, size=n_orders, p=hour_probs)
    minutes = rng.integers(0, 60, size=n_orders)
    seconds = rng.integers(0, 60, size=n_orders)

    base_local_ts = pd.Timestamp(start, tz="UTC").tz_convert("Asia/Kolkata").normalize()
    local_ts = base_local_ts + pd.to_timedelta(
        day_offsets.astype(np.int64) * 86_400
        + local_hours.astype(np.int64) * 3_600
        + minutes.astype(np.int64) * 60
        + seconds.astype(np.int64),
        unit="s",
    )
    utc_ts = local_ts.tz_convert("UTC").sort_values()
    return utc_ts


def generate_orders(
    n_orders: int = DEFAULT_NUM_ORDERS,
    seed: int = DEFAULT_SEED,
    start_date: str = "2025-01-01T00:00:00Z",
    num_days: int = 365,
    festival_shift: bool = False,
) -> pd.DataFrame:
    """Generate a realistic synthetic delivery dataset matching contracts/schema.json.

    When ``festival_shift=True``, shifts demand, traffic severity, restaurant prep
    times, and active order batching to simulate a festival-season distribution shift.
    """
    rng = np.random.default_rng(seed)

    timestamps = _generate_timestamps(rng, n_orders, start_date, num_days)
    local_ts = timestamps.tz_convert("Asia/Kolkata")
    order_hours = local_ts.hour.to_numpy()
    day_of_week = local_ts.dayofweek.to_numpy()
    is_weekend = (day_of_week >= 5)
    is_peak = np.isin(order_hours, [12, 13, 14, 19, 20, 21, 22])

    # Latent entities: 2,000 riders and 500 restaurants
    n_riders = 2_000
    n_restaurants = 500

    # Rider latent skill (negative = faster) and true rating
    rider_speed_bias = rng.normal(loc=0.0, scale=2.4, size=n_riders)
    rider_base_rating = np.clip(4.65 - 0.06 * rider_speed_bias + rng.normal(0, 0.22, n_riders), 2.5, 5.0)
    rider_primary_vehicle = rng.choice([0, 1, 2], size=n_riders, p=[0.20, 0.45, 0.35])

    # Restaurant latent prep base (minutes) and fixed zone
    rest_zone_idx = rng.choice([0, 1, 2], size=n_restaurants, p=[0.52, 0.30, 0.18])
    rest_base_prep = rng.uniform(7.0, 22.0, size=n_restaurants)

    # Assign orders to restaurants & riders
    restaurant_ids = rng.integers(1, n_restaurants + 1, size=n_orders)
    rider_ids = rng.integers(1, n_riders + 1, size=n_orders)
    rest_idx = restaurant_ids - 1
    rider_idx = rider_ids - 1

    zone_idx = rest_zone_idx[rest_idx]
    city_zone = ZONES[zone_idx]

    # Vehicle correlated with rider preference (with occasional vehicle switch)
    switch_mask = rng.random(n_orders) < 0.08
    veh_idx = np.where(switch_mask, rng.integers(0, 3, size=n_orders), rider_primary_vehicle[rider_idx])
    vehicle_type = VEHICLES[veh_idx]

    # Distance depends on city zone
    zone_dist_scale = np.array([2.7, 4.6, 6.4])[zone_idx]
    distance_km = np.round(np.clip(rng.gamma(shape=2.1, scale=zone_dist_scale / 2.1), 0.4, 22.0), 2)

    # Festival flag: ~6% sporadic festival/holiday days in normal history, 100% in festival_shift
    if festival_shift:
        is_festival = np.ones(n_orders, dtype=bool)
    else:
        day_numbers = (timestamps - timestamps[0]).days.to_numpy()
        festival_days = set(rng.choice(num_days, size=max(1, int(num_days * 0.06)), replace=False).tolist())
        is_festival = np.isin(day_numbers, list(festival_days))

    # Weather with mild day-level persistence
    day_numbers = (timestamps - timestamps[0]).days.to_numpy()
    unique_days = day_numbers.max() + 1
    day_weather_regime = rng.choice([0, 1, 2, 3], size=unique_days, p=[0.52, 0.25, 0.17, 0.06])
    weather_idx = day_weather_regime[day_numbers]
    # Small order-level weather variation
    w_jitter = rng.random(n_orders) < 0.15
    weather_idx = np.where(w_jitter, rng.choice([0, 1, 2, 3], size=n_orders, p=[0.45, 0.30, 0.18, 0.07]), weather_idx)
    weather = WEATHERS[weather_idx]

    # Traffic level driven by peak hour, zone, weather, and festival
    traffic_score = (
        0.55 * is_peak.astype(float)
        + 0.25 * is_weekend.astype(float)
        + np.array([0.45, 0.15, -0.10])[zone_idx]
        + np.array([0.0, 0.15, 0.55, 0.95])[weather_idx]
        + (0.70 if festival_shift else 0.45) * is_festival.astype(float)
        + rng.normal(0.0, 0.55, size=n_orders)
    )
    traffic_idx = np.digitize(traffic_score, bins=[0.35, 1.05, 1.75])
    traffic_level = TRAFFIC_LEVELS[traffic_idx]

    # Zone-hour prep surge so zone_avg_prep_last_hour captures real restaurant load
    hour_bucket = ((timestamps - timestamps[0]).total_seconds() // 3600).astype(np.int64)
    max_bucket = int(hour_bucket.max()) + 1
    zone_hour_surge = rng.normal(loc=0.0, scale=2.2, size=(3, max_bucket))
    order_zone_surge = zone_hour_surge[zone_idx, hour_bucket]

    # Estimated prep time available at prediction time
    festival_prep_bump = np.where(is_festival, 4.5 if festival_shift else 3.0, 0.0)
    prep_time_min = np.round(
        np.clip(
            rest_base_prep[rest_idx]
            + 2.5 * is_peak.astype(float)
            + festival_prep_bump
            + order_zone_surge
            + rng.normal(0.0, 1.8, size=n_orders),
            3.0,
            60.0,
        ),
        1,
    )

    # Active orders rider holds (higher during peak & festival)
    batch_lambda = (
        0.45
        + 0.65 * is_peak.astype(float)
        + np.where(is_festival, 0.85 if festival_shift else 0.45, 0.0)
        + 0.20 * (traffic_idx >= 2).astype(float)
    )
    active_orders = np.clip(rng.poisson(lam=batch_lambda), 0, 5).astype(np.int64)

    # Rider rating with ~3% missingness (realistic messy sensor/profile case)
    rider_rating = np.round(
        np.clip(rider_base_rating[rider_idx] + rng.normal(0.0, 0.06, size=n_orders), 1.0, 5.0),
        2,
    )
    missing_rating_mask = rng.random(n_orders) < 0.03
    rider_rating = rider_rating.astype(object)
    rider_rating[missing_rating_mask] = np.nan

    # --- Nonlinear Data-Generating Process for actual_delivery_time_min ---
    # 1. Realized kitchen prep = prep estimate + unmeasured kitchen overrun during peaks/festivals
    unobserved_kitchen_overrun = (
        1.2 * is_peak.astype(float)
        + np.where(is_festival, 3.2 if festival_shift else 1.8, 0.0)
        + rng.normal(0.0, 2.0, size=n_orders)
    )
    realized_prep = np.maximum(2.0, prep_time_min + unobserved_kitchen_overrun)

    # 2. Travel speed & distance nonlinearity by vehicle
    # Effective min/km increases with traffic, weather, and nonlinear distance penalty for bicycles
    base_min_per_km = np.array([3.6, 2.4, 2.0])[veh_idx]
    distance_component = np.where(
        veh_idx == 0,
        base_min_per_km * np.power(distance_km, 1.25),  # bicycle fatigues on longer trips
        base_min_per_km * distance_km,
    )
    # Urban parking overhead for motorcycles on very short trips
    short_urban_overhead = np.where((veh_idx == 2) & (zone_idx == 0) & (distance_km < 2.0), 1.8, 0.0)

    traffic_mult = np.array([1.00, 1.18, 1.44, 1.78])[traffic_idx]
    weather_mult = np.array([1.00, 1.05, 1.24, 1.50])[weather_idx]
    # Rain/storm hits bicycles hardest
    bike_weather_penalty = np.where((veh_idx == 0) & (weather_idx >= 2), 1.18, 1.0)
    festival_traffic_mult = np.where(is_festival, 1.16 if festival_shift else 1.08, 1.0)

    travel_time = (
        distance_component * traffic_mult * weather_mult * bike_weather_penalty * festival_traffic_mult
        + short_urban_overhead
    )

    # 3. Superlinear multi-order batching penalty + pickup/dropoff handoff time
    handoff_time = np.array([2.5, 3.2, 3.8])[zone_idx]  # Urban apartments add handoff delay
    batching_penalty = 2.8 * active_orders + 1.15 * np.square(active_orders)

    # 4. Latent rider speed effect + heavy-tailed incident noise
    rider_effect = rider_speed_bias[rider_idx]
    base_noise = rng.normal(0.0, 2.2, size=n_orders)
    # ~2.5% operational incidents (parking, restaurant delay, address confusion)
    incident_mask = rng.random(n_orders) < (0.045 if festival_shift else 0.025)
    incident_delay = np.where(incident_mask, rng.gamma(shape=2.5, scale=4.5, size=n_orders), 0.0)

    raw_delivery = realized_prep + travel_time + handoff_time + batching_penalty + rider_effect + base_noise + incident_delay
    actual_delivery_time_min = np.round(np.maximum(prep_time_min + 2.0, raw_delivery), 2)

    completion_timestamp = timestamps + pd.to_timedelta(actual_delivery_time_min, unit="m")

    df = pd.DataFrame({
        "order_id": np.arange(1, n_orders + 1, dtype=np.int64),
        "rider_id": rider_ids.astype(np.int64),
        "restaurant_id": restaurant_ids.astype(np.int64),
        "order_timestamp": timestamps,
        "completion_timestamp": completion_timestamp,
        "distance_km": distance_km.astype(np.float64),
        "prep_time_min": prep_time_min.astype(np.float64),
        "weather": weather,
        "traffic_level": traffic_level,
        "rider_rating": pd.to_numeric(rider_rating, errors="coerce").astype(np.float64),
        "active_orders": active_orders,
        "vehicle_type": vehicle_type,
        "city_zone": city_zone,
        "is_festival": is_festival,
        "actual_delivery_time_min": actual_delivery_time_min.astype(np.float64),
    })
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic Track B food delivery orders.")
    parser.add_argument("--n-orders", type=int, default=DEFAULT_NUM_ORDERS, help="Number of historical orders.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Random seed.")
    parser.add_argument("--output", type=Path, default=Path("data/raw/orders.parquet"), help="Output Parquet/CSV path.")
    parser.add_argument(
        "--sample-output",
        type=Path,
        default=Path("data/sample_orders_1k.csv"),
        help="Optional 1k sample CSV output for fast integration testing.",
    )
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    df = generate_orders(n_orders=args.n_orders, seed=args.seed)

    if args.output.suffix == ".csv":
        df.to_csv(args.output, index=False)
    else:
        df.to_parquet(args.output, index=False)
    print(f"Generated {len(df):,} orders -> {args.output}")

    if args.sample_output:
        args.sample_output.parent.mkdir(parents=True, exist_ok=True)
        df.head(DEFAULT_SAMPLE_SIZE).to_csv(args.sample_output, index=False)
        print(f"Wrote {min(DEFAULT_SAMPLE_SIZE, len(df)):,} sample orders -> {args.sample_output}")


if __name__ == "__main__":
    main()
