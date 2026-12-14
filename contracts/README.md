# Shared Contracts

This directory defines the frozen interfaces shared across **Member 1 (ML)**, **Member 2 (Backend & PostgreSQL)**, and **Member 3 (Evaluation & Reliability)**.

## Files
- [schema.json](schema.json): Raw `orders` wide table columns, PostgreSQL types, constraints, allowed enums, and the evaluation CSV schema.
- [feature_spec.json](feature_spec.json): Exact feature names, types, deterministic transformations, and leakage-free SQL historical definitions.

## Confirmed Shared Conventions
1. **Timestamps & Units:** Store all timestamps (`order_timestamp`, `completion_timestamp`) and compute historical features in **UTC** (`TIMESTAMPTZ`); convert to **`Asia/Kolkata`** for calendar ML features (`order_hour`, `day_of_week`, `is_weekend`, `is_peak_hour`). Delivery and preparation durations are measured in **minutes**.
2. **Prediction Timestamp & Strict Eligibility:** Prediction timestamp is the current order's `order_timestamp`. Historical outcomes are eligible only when `completion_timestamp < prediction_timestamp`.
3. **`rider_avg_last_20` Ordering:** Average `actual_delivery_time_min` of the rider's last 20 eligible completed orders, sorted by `order_timestamp DESC, order_id DESC`.
4. **`rider_completed_order_count` & `zone_avg_prep_last_hour`:** Completed count uses `completion_timestamp < prediction_timestamp` (`0` if none). Zone prep averages `prep_time_min` in the same `city_zone` placed in `[prediction_timestamp - 1 hour, prediction_timestamp)`.
5. **Missing Historical Averages:** SQL and live lookup return **`NULL`** (`NaN`) when no eligible history exists; Member 1 handles imputation **model-side fitted on training data only**.
6. **Wide Table First:** Maintain one wide `orders` table in PostgreSQL initially to simplify ML feature extraction.

## Module Interfaces
- **Member 2 → Member 1:** `export_training_features() -> pd.DataFrame` returning `order_id`, `split`, all features in `feature_spec.json`, and `actual_delivery_time_min` (with `test` split labels excluded from model fitting/tuning).
- **Member 2 Live Serving:** `get_live_features(order: dict) -> dict` returning `rider_avg_last_20`, `rider_completed_order_count`, and `zone_avg_prep_last_hour` with `NULL` (`None`/`NaN`) for unavailable averages and `0` for zero completed orders.
- **Member 1 → Member 2:** `predict_delivery_time(features: dict) -> float` handling local-time conversion, missing historical `NULL`s, and preprocessing internally.
- **Member 1 → Member 3:** Evaluation CSVs (`order_id, actual_min, baseline_min, linear_min, model_min, traffic_level, weather, is_festival`) plus Parquet feature tables and frozen model metadata.
