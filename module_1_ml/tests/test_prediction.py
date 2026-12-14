"""Tests for model training, persistence, and predict_delivery_time contract."""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np

from module_1_ml.data.generate_data import generate_orders
from module_1_ml.features.preprocess import (
    add_order_features,
    compute_cold_start_stats,
    compute_historical_features_leakage_free,
)
from module_1_ml.inference.predict import clear_model_cache, predict_delivery_time
from module_1_ml.models.baseline import MedianBaselineModel
from module_1_ml.models.catboost_model import CatBoostDeliveryModel
from module_1_ml.models.linear_regression import LinearDeliveryModel


def test_models_and_inference_contract_roundtrip(tmp_path: Path) -> None:
    df = generate_orders(n_orders=400, seed=123)
    train_raw = df.iloc[:300].copy()
    val_raw = df.iloc[300:].copy()

    cold_start = compute_cold_start_stats(train_raw)
    train_feat = add_order_features(compute_historical_features_leakage_free(train_raw, cold_start))
    val_feat = add_order_features(compute_historical_features_leakage_free(val_raw, cold_start, history_df=train_raw))

    y_train = train_feat["actual_delivery_time_min"].to_numpy()
    y_val = val_feat["actual_delivery_time_min"].to_numpy()

    base = MedianBaselineModel().fit(y_train)
    lin = LinearDeliveryModel().fit(train_feat, y_train)
    cb = CatBoostDeliveryModel(params={"depth": 4, "learning_rate": 0.1, "l2_leaf_reg": 3.0, "iterations": 60})
    cb.fit(train_feat, y_train, val_feat, y_val)

    joblib.dump(base, tmp_path / "baseline.joblib")
    joblib.dump(lin, tmp_path / "linear_regression.joblib")
    cb.save(tmp_path / "catboost_model.cbm", tmp_path / "catboost_state.json")

    import json
    with (tmp_path / "model_metadata.json").open("w", encoding="utf-8") as f:
        json.dump({"cold_start_stats": cold_start}, f)

    clear_model_cache()

    sample_order = {
        "order_timestamp": "2025-08-15T19:30:00Z",
        "distance_km": 4.2,
        "prep_time_min": 14.0,
        "weather": "Rainy",
        "traffic_level": "High",
        "rider_rating": np.nan,  # verify missing numeric handling
        "active_orders": 2,
        "vehicle_type": "Scooter",
        "city_zone": "Urban",
        "is_festival": False,
        # intentionally omit historical fields to verify cold-start fallback
    }

    for model_type in ("baseline", "linear", "catboost"):
        pred = predict_delivery_time(sample_order, artifact_dir=tmp_path, model_type=model_type)
        assert isinstance(pred, float)
        assert pred >= 1.0

    import pytest
    bad_dist = {**sample_order, "distance_km": -1.0}
    with pytest.raises(ValueError, match="distance_km"):
        predict_delivery_time(bad_dist, artifact_dir=tmp_path, model_type="catboost")

    bad_weather = {**sample_order, "weather": "Blizzard"}
    with pytest.raises(ValueError, match="weather"):
        predict_delivery_time(bad_weather, artifact_dir=tmp_path, model_type="catboost")

    clear_model_cache()
