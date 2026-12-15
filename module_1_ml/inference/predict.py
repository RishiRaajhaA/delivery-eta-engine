"""Stable inference interface shared with Member 2's FastAPI service."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from module_1_ml.features.preprocess import ALL_MODEL_FEATURES, add_order_features
from module_1_ml.models.catboost_model import CatBoostDeliveryModel

DEFAULT_ARTIFACT_DIR = Path(os.getenv("MODEL_ARTIFACT_DIR", "artifacts"))


@lru_cache(maxsize=4)
def _load_metadata(artifact_dir_str: str) -> dict:
    meta_path = Path(artifact_dir_str) / "model_metadata.json"
    if not meta_path.exists():
        return {}
    with meta_path.open("r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=4)
def _load_catboost(artifact_dir_str: str) -> CatBoostDeliveryModel:
    art_dir = Path(artifact_dir_str)
    return CatBoostDeliveryModel.load(
        model_path=art_dir / "catboost_model.cbm",
        state_path=art_dir / "catboost_state.json",
    )


@lru_cache(maxsize=4)
def _load_baseline(artifact_dir_str: str):
    return joblib.load(Path(artifact_dir_str) / "baseline.joblib")


@lru_cache(maxsize=4)
def _load_linear(artifact_dir_str: str):
    return joblib.load(Path(artifact_dir_str) / "linear_regression.joblib")


def clear_model_cache() -> None:
    _load_metadata.cache_clear()
    _load_catboost.cache_clear()
    _load_baseline.cache_clear()
    _load_linear.cache_clear()


ALLOWED_CATEGORIES = {
    "weather": {"Sunny", "Cloudy", "Rainy", "Stormy"},
    "traffic_level": {"Low", "Medium", "High", "Severe"},
    "vehicle_type": {"Bicycle", "Scooter", "Motorcycle"},
    "city_zone": {"Urban", "Suburban", "SemiUrban"},
}


def _validate_inference_inputs(row: dict) -> None:
    missing = [
        k for k in ("distance_km", "prep_time_min", "active_orders", *ALLOWED_CATEGORIES.keys())
        if k not in row or row[k] is None or (isinstance(row[k], float) and np.isnan(row[k]))
    ]
    if missing:
        raise ValueError(f"Missing required inference fields: {missing}")

    for key in ("distance_km", "prep_time_min", "active_orders"):
        value = row[key]
        if isinstance(value, (bool, np.bool_)) or not np.isfinite(float(value)):
            raise ValueError(f"{key} must be a finite numeric measurement")
    if float(row["active_orders"]) != int(row["active_orders"]):
        raise ValueError("active_orders must be an integer")
    if float(row["distance_km"]) <= 0.0:
        raise ValueError("distance_km must be > 0.")
    if float(row["prep_time_min"]) < 1.0:
        raise ValueError("prep_time_min must be >= 1.0.")
    if int(row["active_orders"]) < 0:
        raise ValueError("active_orders must be >= 0.")

    for field, allowed in ALLOWED_CATEGORIES.items():
        val = str(row[field])
        if val not in allowed:
            raise ValueError(f"Invalid {field}='{val}'. Expected one of {sorted(allowed)}.")


def _prepare_single_row(features: dict) -> pd.DataFrame:
    row = dict(features)
    _validate_inference_inputs(row)

    if "order_hour" not in row or "distance_band" not in row:
        if "order_timestamp" not in row:
            raise ValueError("features must include order_timestamp or precomputed time features.")
        if "is_festival" not in row:
            row["is_festival"] = False
        df = pd.DataFrame([row])
        df = add_order_features(df)
    else:
        df = pd.DataFrame([row])

    # Unavailable historical averages stay NaN so train-fitted model imputation applies consistently
    if "rider_avg_last_20" not in df.columns or df.loc[0, "rider_avg_last_20"] is None:
        df["rider_avg_last_20"] = np.nan
    if "rider_completed_order_count" not in df.columns or pd.isna(df.loc[0, "rider_completed_order_count"]):
        df["rider_completed_order_count"] = 0
    if "zone_avg_prep_last_hour" not in df.columns or df.loc[0, "zone_avg_prep_last_hour"] is None:
        df["zone_avg_prep_last_hour"] = np.nan

    df["is_festival"] = df["is_festival"].astype(bool).astype(np.int64)
    missing = [col for col in ALL_MODEL_FEATURES if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required inference features: {missing}")
    return df


def predict_delivery_time(
    features: dict,
    artifact_dir: Path | str | None = None,
    model_type: str = "catboost",
) -> float:
    """Predict delivery duration in minutes for a single order feature dict."""
    art_dir = str(Path(artifact_dir) if artifact_dir is not None else Path(os.getenv("MODEL_ARTIFACT_DIR", str(DEFAULT_ARTIFACT_DIR))))
    df = _prepare_single_row(features)

    if model_type == "catboost":
        model = _load_catboost(art_dir)
        pred = float(model.predict(df)[0])
    elif model_type == "linear":
        model = _load_linear(art_dir)
        pred = float(model.predict(df)[0])
    elif model_type == "baseline":
        model = _load_baseline(art_dir)
        pred = float(model.predict(df)[0])
    else:
        raise ValueError(f"Unsupported model_type '{model_type}'. Expected 'catboost', 'linear', or 'baseline'.")

    return round(max(1.0, pred), 3)
