"""Tests for data validation, chronological splitting, and leakage-free features."""

from __future__ import annotations

import pandas as pd
import pytest

from module_1_ml.data.generate_data import generate_orders
from module_1_ml.data.split_data import chronological_split
from module_1_ml.data.validate_data import validate_orders_df
from module_1_ml.features.preprocess import (
    add_order_features,
    compute_cold_start_stats,
    compute_historical_features_leakage_free,
)


def test_generated_orders_pass_schema_validation() -> None:
    df = generate_orders(n_orders=500, seed=7)
    errors = validate_orders_df(df)
    assert errors == []
    assert len(df) == 500


def test_chronological_split_has_no_overlap_and_min_test_share() -> None:
    df = generate_orders(n_orders=200, seed=11)
    train_df, val_df, test_df = chronological_split(df)

    assert len(train_df) + len(val_df) + len(test_df) == 200
    assert len(test_df) >= 30  # >= 15%
    assert train_df["order_timestamp"].max() <= val_df["order_timestamp"].min()
    assert val_df["order_timestamp"].max() <= test_df["order_timestamp"].min()


def test_order_features_asia_kolkata_and_distance_bands() -> None:
    df = pd.DataFrame([
        {
            "order_id": 1,
            "order_timestamp": "2025-05-03T07:45:00Z",  # Saturday 13:15 Asia/Kolkata -> weekend, peak
            "distance_km": 1.5,
            "is_festival": False,
        },
        {
            "order_id": 2,
            "order_timestamp": "2025-05-05T03:30:00Z",  # Monday 09:00 Asia/Kolkata -> weekday, off-peak
            "distance_km": 11.2,
            "is_festival": True,
        },
    ])
    out = add_order_features(df)

    assert list(out["order_hour"]) == [13, 9]
    assert list(out["day_of_week"]) == [5, 0]
    assert list(out["is_weekend"]) == [1, 0]
    assert list(out["is_peak_hour"]) == [1, 0]
    assert list(out["distance_band"]) == ["0-2km", "10km+"]
    assert list(out["is_festival"]) == [0, 1]


def test_historical_features_exclude_inflight_and_future_orders() -> None:
    # Order 1 finishes at 10:40; Order 2 placed at 10:20 (while Order 1 is still in-flight!)
    # Order 3 placed at 10:45 (after Order 1 finished, while Order 2 is still in-flight!)
    df = pd.DataFrame([
        {
            "order_id": 1,
            "rider_id": 99,
            "restaurant_id": 1,
            "order_timestamp": pd.Timestamp("2025-01-01T10:00:00Z"),
            "completion_timestamp": pd.Timestamp("2025-01-01T10:40:00Z"),
            "distance_km": 3.0,
            "prep_time_min": 12.0,
            "weather": "Sunny",
            "traffic_level": "Low",
            "rider_rating": 4.8,
            "active_orders": 0,
            "vehicle_type": "Scooter",
            "city_zone": "Urban",
            "is_festival": False,
            "actual_delivery_time_min": 40.0,
        },
        {
            "order_id": 2,
            "rider_id": 99,
            "restaurant_id": 1,
            "order_timestamp": pd.Timestamp("2025-01-01T10:20:00Z"),
            "completion_timestamp": pd.Timestamp("2025-01-01T10:50:00Z"),
            "distance_km": 2.0,
            "prep_time_min": 18.0,
            "weather": "Sunny",
            "traffic_level": "Low",
            "rider_rating": 4.8,
            "active_orders": 1,
            "vehicle_type": "Scooter",
            "city_zone": "Urban",
            "is_festival": False,
            "actual_delivery_time_min": 30.0,
        },
        {
            "order_id": 3,
            "rider_id": 99,
            "restaurant_id": 1,
            "order_timestamp": pd.Timestamp("2025-01-01T10:45:00Z"),
            "completion_timestamp": pd.Timestamp("2025-01-01T11:10:00Z"),
            "distance_km": 4.0,
            "prep_time_min": 15.0,
            "weather": "Sunny",
            "traffic_level": "Low",
            "rider_rating": 4.8,
            "active_orders": 1,
            "vehicle_type": "Scooter",
            "city_zone": "Urban",
            "is_festival": False,
            "actual_delivery_time_min": 25.0,
        },
    ])
    cold_start = {
        "global_delivery_median": 28.0,
        "global_prep_median": 14.0,
        "zone_prep_medians": {"Urban": 14.0},
        "rider_rating_median": 4.7,
    }
    out = compute_historical_features_leakage_free(df, cold_start_stats=cold_start)

    # Order 1: cold start -> NULL/NaN historical averages, 0 completed orders
    assert out.loc[0, "rider_completed_order_count"] == 0
    assert pd.isna(out.loc[0, "rider_avg_last_20"])
    assert pd.isna(out.loc[0, "zone_avg_prep_last_hour"])

    # Order 2 at 10:20: Order 1 finishes at 10:40, so NOT completed yet -> still NULL/0 for rider!
    # Zone prep sees Order 1's prep_time_min (12.0) placed at 10:00.
    assert out.loc[1, "rider_completed_order_count"] == 0
    assert pd.isna(out.loc[1, "rider_avg_last_20"])
    assert out.loc[1, "zone_avg_prep_last_hour"] == pytest.approx(12.0)

    # Order 3 at 10:45: Order 1 finished at 10:40 (visible: 40.0), Order 2 finishes at 10:50 (still in-flight!)
    # Zone prep sees Order 1 (12.0) and Order 2 (18.0) -> 15.0.
    assert out.loc[2, "rider_completed_order_count"] == 1
    assert out.loc[2, "rider_avg_last_20"] == pytest.approx(40.0)
    assert out.loc[2, "zone_avg_prep_last_hour"] == pytest.approx(15.0)


def test_strict_timestamp_comparisons_prevent_simultaneous_leakage() -> None:
    # Simultaneous orders at exact same timestamp (10:30:00Z) and exact boundary completion_timestamp == 10:30:00Z
    same_ts = pd.Timestamp("2025-01-01T10:30:00Z")
    df = pd.DataFrame([
        {
            "order_id": 10,
            "rider_id": 5,
            "restaurant_id": 1,
            "order_timestamp": pd.Timestamp("2025-01-01T10:00:00Z"),
            "completion_timestamp": same_ts,  # finishes AT 10:30:00Z -> must NOT leak at 10:30:00Z (< strict)
            "distance_km": 2.0,
            "prep_time_min": 10.0,
            "weather": "Sunny",
            "traffic_level": "Low",
            "rider_rating": 4.5,
            "active_orders": 0,
            "vehicle_type": "Scooter",
            "city_zone": "Suburban",
            "is_festival": False,
            "actual_delivery_time_min": 30.0,
        },
        {
            "order_id": 11,
            "rider_id": 5,
            "restaurant_id": 2,
            "order_timestamp": same_ts,
            "completion_timestamp": pd.Timestamp("2025-01-01T10:55:00Z"),
            "distance_km": 2.5,
            "prep_time_min": 20.0,
            "weather": "Sunny",
            "traffic_level": "Low",
            "rider_rating": 4.5,
            "active_orders": 0,
            "vehicle_type": "Scooter",
            "city_zone": "Suburban",
            "is_festival": False,
            "actual_delivery_time_min": 25.0,
        },
        {
            "order_id": 12,
            "rider_id": 6,
            "restaurant_id": 3,
            "order_timestamp": same_ts,  # simultaneous with order 11 -> must NOT see order 11's prep_time_min (20.0)
            "completion_timestamp": pd.Timestamp("2025-01-01T11:00:00Z"),
            "distance_km": 3.0,
            "prep_time_min": 24.0,
            "weather": "Sunny",
            "traffic_level": "Low",
            "rider_rating": 4.5,
            "active_orders": 0,
            "vehicle_type": "Scooter",
            "city_zone": "Suburban",
            "is_festival": False,
            "actual_delivery_time_min": 30.0,
        },
    ])
    out = compute_historical_features_leakage_free(df)

    # Order 11 at 10:30:00Z: order 10 completed AT 10:30:00Z (not strictly <) -> rider count 0, NaN avg
    assert out.loc[1, "rider_completed_order_count"] == 0
    assert pd.isna(out.loc[1, "rider_avg_last_20"])
    # Order 11 & 12 only see order 10 (10.0), not each other
    assert out.loc[1, "zone_avg_prep_last_hour"] == pytest.approx(10.0)
    assert out.loc[2, "zone_avg_prep_last_hour"] == pytest.approx(10.0)


def test_rider_avg_last_20_sorts_by_order_timestamp_desc_order_id_desc() -> None:
    # Build 22 completed orders for rider 7:
    # - Order 22 placed earliest (00:59) but finishes last (02:00, actual=61.0) -> evicted by order_timestamp
    # - Order 1 (actual=500.0) and Order 2 (actual=10.0) BOTH placed at 01:00 -> tie-breaker keeps order_id=2, evicts order_id=1!
    # - Orders 3..21 placed at 01:01..01:19 (19 orders, actual=10.0 each, except order 20=30.0)
    # Top 20 by (order_timestamp DESC, order_id DESC) = Order 2 (10.0) + Orders 3..21 (18*10.0 + 30.0) -> mean = 220/20 = 11.0
    rows = []
    base = pd.Timestamp("2025-01-01T01:00:00Z")
    rows.append({
        "order_id": 22,
        "rider_id": 7,
        "restaurant_id": 1,
        "order_timestamp": base - pd.Timedelta(minutes=1),
        "completion_timestamp": base + pd.Timedelta(hours=1),
        "distance_km": 2.0,
        "prep_time_min": 10.0,
        "weather": "Sunny",
        "traffic_level": "Low",
        "rider_rating": 4.8,
        "active_orders": 1,
        "vehicle_type": "Scooter",
        "city_zone": "Urban",
        "is_festival": False,
        "actual_delivery_time_min": 61.0,
    })
    for oid, val in ((1, 500.0), (2, 10.0)):
        rows.append({
            "order_id": oid,
            "rider_id": 7,
            "restaurant_id": 1,
            "order_timestamp": base,
            "completion_timestamp": base + pd.Timedelta(minutes=10),
            "distance_km": 2.0,
            "prep_time_min": 10.0,
            "weather": "Sunny",
            "traffic_level": "Low",
            "rider_rating": 4.8,
            "active_orders": 0,
            "vehicle_type": "Scooter",
            "city_zone": "Urban",
            "is_festival": False,
            "actual_delivery_time_min": val,
        })
    for k in range(3, 22):
        ts = base + pd.Timedelta(minutes=k - 2)
        rows.append({
            "order_id": k,
            "rider_id": 7,
            "restaurant_id": 1,
            "order_timestamp": ts,
            "completion_timestamp": ts + pd.Timedelta(minutes=12),
            "distance_km": 2.0,
            "prep_time_min": 10.0,
            "weather": "Sunny",
            "traffic_level": "Low",
            "rider_rating": 4.8,
            "active_orders": 0,
            "vehicle_type": "Scooter",
            "city_zone": "Urban",
            "is_festival": False,
            "actual_delivery_time_min": 30.0 if k == 20 else 10.0,
        })
    rows.append({
        "order_id": 999,
        "rider_id": 7,
        "restaurant_id": 1,
        "order_timestamp": base + pd.Timedelta(hours=1, minutes=30),
        "completion_timestamp": base + pd.Timedelta(hours=1, minutes=50),
        "distance_km": 2.0,
        "prep_time_min": 10.0,
        "weather": "Sunny",
        "traffic_level": "Low",
        "rider_rating": 4.8,
        "active_orders": 0,
        "vehicle_type": "Scooter",
        "city_zone": "Urban",
        "is_festival": False,
        "actual_delivery_time_min": 20.0,
    })

    df = pd.DataFrame(rows).sort_values(["order_timestamp", "order_id"]).reset_index(drop=True)
    out = compute_historical_features_leakage_free(df)
    target_row = out[out["order_id"] == 999].iloc[0]
    assert target_row["rider_completed_order_count"] == 22
    assert target_row["rider_avg_last_20"] == pytest.approx(11.0)
