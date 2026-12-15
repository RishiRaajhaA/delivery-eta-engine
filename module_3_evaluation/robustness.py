"""Error broken out by operating condition, including the festival shift."""

from __future__ import annotations

import pandas as pd

from module_3_evaluation.metrics import SELECTED_MODEL, regression_metrics

TRAFFIC_ORDER = ["Low", "Medium", "High", "Severe"]
WEATHER_ORDER = ["Sunny", "Cloudy", "Rainy", "Stormy"]
PEAK_ORDER = ["Off-peak", "Peak"]
ACTIVE_ORDER = ["0", "1", "2", "3+"]

# A slice is called out when it is at least this much worse than the dataset MAE
# and has enough orders to be an operating pattern rather than a handful of rows.
MAE_RATIO_FLAG = 1.15
P90_RATIO_FLAG = 1.25
UNDERPREDICTION_GAP_FLAG = 0.08
MIN_SLICE_ROWS = 100


def festival_degradation(validation: dict, festival: dict) -> dict[str, dict[str, float]]:
    """How much MAE rises on the festival-shift slice relative to validation."""
    result: dict[str, dict[str, float]] = {}
    for name, validation_metrics in validation["models"].items():
        festival_metrics = festival["models"][name]
        base = validation_metrics["mae"]
        shifted = festival_metrics["mae"]
        increase = shifted - base
        result[name] = {
            "validation_mae": base,
            "festival_mae": shifted,
            "mae_increase_min": round(increase, 4),
            "mae_increase_pct": round(100.0 * increase / base, 2) if base else 0.0,
        }
    return result


def attach_operating_columns(predictions: pd.DataFrame, features: pd.DataFrame | None) -> pd.DataFrame:
    """Add slice columns. Prediction CSV covers traffic, weather, and festival.

    Peak hour, vehicle, zone, distance, batch size, and rider history come from
    the feature table when Member 1 exported it.
    """
    frame = predictions.copy()
    frame["festival_flag"] = frame["is_festival"].map({True: "Festival", False: "Ordinary day"})
    if features is None:
        return frame

    keep = [
        column
        for column in (
            "order_id",
            "is_peak_hour",
            "is_weekend",
            "vehicle_type",
            "city_zone",
            "distance_band",
            "active_orders",
            "rider_completed_order_count",
        )
        if column in features.columns
    ]
    if "order_id" not in features or features["order_id"].isna().any() or features["order_id"].duplicated().any():
        raise ValueError("Feature order_id values must be unique and non-null")
    if set(frame["order_id"]) != set(features["order_id"]):
        raise ValueError("Prediction and feature order IDs differ")
    feature_keys = features.loc[:, keep]
    merged = frame.merge(feature_keys, on="order_id", how="left", validate="one_to_one")
    if "is_peak_hour" in merged.columns:
        peak = pd.to_numeric(merged["is_peak_hour"], errors="coerce").fillna(0).astype(int)
        merged["peak_period"] = peak.map(lambda value: "Peak" if value == 1 else "Off-peak")
    if "is_weekend" in merged.columns:
        weekend = pd.to_numeric(merged["is_weekend"], errors="coerce").fillna(0).astype(int)
        merged["week_part"] = weekend.map(lambda value: "Weekend" if value == 1 else "Weekday")
    if "active_orders" in merged.columns:
        merged["active_orders_band"] = _active_orders_band(merged["active_orders"])
    if "rider_completed_order_count" in merged.columns:
        history = pd.to_numeric(merged["rider_completed_order_count"], errors="coerce")
        merged["rider_history"] = history.map(
            lambda value: "Cold start (0 completed)" if value == 0 else "Has completed orders"
        )
    return merged


def slice_metrics(frame: pd.DataFrame, column: str, prediction_column: str = "model_min") -> list[dict]:
    """Selected-model metrics for each level of one column."""
    if column not in frame.columns:
        return []
    rows: list[dict] = []
    for level, part in frame.groupby(column, dropna=False):
        metrics = regression_metrics(part["actual_min"].to_numpy(), part[prediction_column].to_numpy())
        rows.append({"level": str(level), "n": int(len(part)), **metrics})
    return _sort_levels(column, rows)


def build_slice_report(frame: pd.DataFrame, dataset_name: str) -> dict:
    """Score the operating conditions this module is responsible for."""
    overall = regression_metrics(frame["actual_min"].to_numpy(), frame["model_min"].to_numpy())
    specs = [
        ("traffic_level", "Traffic"),
        ("weather", "Weather"),
        ("festival_flag", "Festival flag on this file"),
        ("peak_period", "Peak period"),
        ("week_part", "Week part"),
        ("vehicle_type", "Vehicle"),
        ("city_zone", "City zone"),
        ("distance_band", "Distance band"),
        ("active_orders_band", "Active orders already on the rider"),
        ("rider_history", "Rider history"),
    ]
    slices = []
    unreliable = []
    for column, label in specs:
        rows = slice_metrics(frame, column)
        if not rows:
            continue
        entry = {"column": column, "label": label, "rows": rows}
        slices.append(entry)
        for row in rows:
            reasons = _failure_reasons(row, overall)
            if reasons:
                unreliable.append({
                    "dataset": dataset_name,
                    "condition": label,
                    "level": row["level"],
                    "n": row["n"],
                    "mae": row["mae"],
                    "p90_abs_error": row["p90_abs_error"],
                    "mean_residual": row["mean_residual"],
                    "underprediction_rate": row["underprediction_rate"],
                    "reasons": reasons,
                })
    unreliable.sort(key=lambda item: item["mae"], reverse=True)
    return {
        "dataset": dataset_name,
        "model": SELECTED_MODEL,
        "overall": overall,
        "slices": slices,
        "unreliable_conditions": unreliable,
    }


def _active_orders_band(series: pd.Series) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce")
    labels = pd.Series("unknown", index=series.index, dtype="object")
    known = values.notna()
    integer_values = values[known].astype(int)
    band = integer_values.astype(str)
    band = band.where(integer_values < 3, "3+")
    labels.loc[known] = band
    return labels


def _sort_levels(column: str, rows: list[dict]) -> list[dict]:
    order_map = {
        "traffic_level": TRAFFIC_ORDER,
        "weather": WEATHER_ORDER,
        "peak_period": PEAK_ORDER,
        "active_orders_band": ACTIVE_ORDER,
        "distance_band": ["0-2km", "2-5km", "5-10km", "10km+"],
    }
    preferred = order_map.get(column)
    if not preferred:
        return sorted(rows, key=lambda row: row["level"])
    rank = {level: index for index, level in enumerate(preferred)}
    return sorted(rows, key=lambda row: (rank.get(row["level"], len(preferred)), row["level"]))


def _failure_reasons(row: dict, overall: dict) -> list[str]:
    if row["n"] < MIN_SLICE_ROWS:
        return []
    reasons = []
    mae_gap_pct = (MAE_RATIO_FLAG - 1.0) * 100.0
    p90_gap_pct = (P90_RATIO_FLAG - 1.0) * 100.0
    if overall["mae"] > 0 and row["mae"] >= overall["mae"] * MAE_RATIO_FLAG:
        reasons.append(
            f"MAE {row['mae']:.2f} min is at least {mae_gap_pct:.0f}% higher than the dataset MAE {overall['mae']:.2f} min"
        )
    if overall["p90_abs_error"] > 0 and row["p90_abs_error"] >= overall["p90_abs_error"] * P90_RATIO_FLAG:
        reasons.append(
            f"P90 absolute error {row['p90_abs_error']:.2f} min is at least {p90_gap_pct:.0f}% higher than the dataset P90"
        )
    if row["underprediction_rate"] >= overall["underprediction_rate"] + UNDERPREDICTION_GAP_FLAG:
        reasons.append(
            "Under-prediction is at least 8 percentage points more common than on the full dataset"
        )
    return reasons
