"""Metric, slice, and report tests that do not need the 500k training run."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from module_3_evaluation.explainability import (
    explain_validation_sample,
    permutation_importance_mae,
    summarize_shap_matrix,
)
from module_3_evaluation.metrics import (
    evaluate_prediction_frame,
    improvement_over_baseline,
    load_predictions,
    regression_metrics,
)
from module_3_evaluation.residual_analysis import (
    residual_frame,
    summarize_residuals,
    write_comparison_and_residual_plots,
    write_importance_plot,
)
from module_3_evaluation.robustness import (
    attach_operating_columns,
    build_slice_report,
    festival_degradation,
    slice_metrics,
)
from module_3_evaluation.run_evaluation import run_evaluation


def test_regression_metrics_and_residual_sign() -> None:
    actual = np.array([10.0, 20.0])
    predicted = np.array([10.0, 10.0])
    metrics = regression_metrics(actual, predicted)
    assert metrics["mae"] == 5.0
    assert metrics["rmse"] == pytest.approx(7.0711, abs=1e-4)
    assert metrics["mean_residual"] == -5.0
    assert metrics["p90_abs_error"] == 9.0
    assert metrics["underprediction_rate"] == 0.5


def test_improvement_over_baseline() -> None:
    gain = improvement_over_baseline(model_mae=5.0, baseline_mae=10.0)
    assert gain == {"mae_reduction_min": 5.0, "mae_reduction_pct": 50.0}


def test_load_predictions_rejects_duplicate_orders(tmp_path: Path) -> None:
    path = tmp_path / "validation_predictions.csv"
    _prediction_frame().to_csv(path, index=False)
    loaded = load_predictions(path)
    assert list(loaded["order_id"]) == [1, 2, 3, 4]
    assert bool(loaded.loc[0, "is_festival"]) is False

    broken = _prediction_frame()
    broken.loc[0, "order_id"] = 2
    broken_path = tmp_path / "dup.csv"
    broken.to_csv(broken_path, index=False)
    with pytest.raises(ValueError, match="duplicate"):
        load_predictions(broken_path)


def test_slice_metrics_follow_traffic_order_and_flag_severe() -> None:
    frame = _prediction_frame()
    rows = slice_metrics(frame, "traffic_level")
    assert [row["level"] for row in rows] == ["Low", "Severe"]
    features = pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "is_peak_hour": [0, 1, 1, 0],
        "is_weekend": [0, 0, 1, 1],
        "vehicle_type": ["Scooter", "Bicycle", "Bicycle", "Scooter"],
        "city_zone": ["Urban", "Urban", "Suburban", "Suburban"],
        "distance_band": ["0-2km", "10km+", "10km+", "2-5km"],
        "active_orders": [0, 3, 4, 1],
        "rider_completed_order_count": [0, 12, 4, 8],
    })
    # Repeat the four-row pattern so the severe/bicycle cells clear the 100-row floor.
    predictions = pd.concat([_prediction_frame()] * 60, ignore_index=True)
    predictions["order_id"] = np.arange(1, len(predictions) + 1)
    repeated_features = pd.concat([features] * 60, ignore_index=True)
    repeated_features["order_id"] = predictions["order_id"]
    report = build_slice_report(attach_operating_columns(predictions, repeated_features), "validation")
    flagged = {(row["condition"], row["level"]) for row in report["unreliable_conditions"]}
    assert ("Traffic", "Severe") in flagged
    assert ("Vehicle", "Bicycle") in flagged
    peak_rows = next(entry["rows"] for entry in report["slices"] if entry["column"] == "peak_period")
    assert [row["level"] for row in peak_rows] == ["Off-peak", "Peak"]


def test_festival_degradation() -> None:
    validation = evaluate_prediction_frame(_prediction_frame(), "validation")
    festival = _prediction_frame()
    festival["model_min"] = festival["actual_min"] + 6
    festival["baseline_min"] = festival["actual_min"] + 20
    festival["linear_min"] = festival["actual_min"] + 10
    festival_summary = evaluate_prediction_frame(festival, "festival_shift")
    shift = festival_degradation(validation, festival_summary)["catboost_tuned"]
    assert shift["mae_increase_min"] > 0


def test_shap_summary_ranks_by_mean_absolute_value() -> None:
    matrix = np.array([[1.0, -3.0], [1.0, -1.0]])
    rows = summarize_shap_matrix(matrix, ["distance_km", "traffic_level"])
    assert rows[0]["feature"] == "traffic_level"
    assert rows[0]["mean_abs_shap"] == 2.0
    assert rows[1]["mean_shap"] == 1.0


def test_run_evaluation_writes_reports_without_model_binary(tmp_path: Path) -> None:
    handover = tmp_path / "handover"
    handover.mkdir()
    predictions = pd.concat([_prediction_frame()] * 30, ignore_index=True)
    predictions["order_id"] = np.arange(1, len(predictions) + 1)
    predictions.to_csv(handover / "validation_predictions.csv", index=False)
    festival = predictions.copy()
    festival["model_min"] = festival["model_min"] + 2
    festival["is_festival"] = True
    festival.to_csv(handover / "festival_predictions.csv", index=False)
    features = pd.DataFrame({
        "order_id": predictions["order_id"],
        "is_peak_hour": np.resize([0, 1], len(predictions)),
        "is_weekend": 0,
        "vehicle_type": "Scooter",
        "city_zone": "Urban",
        "distance_band": "2-5km",
        "active_orders": 1,
        "rider_completed_order_count": 5,
        "actual_delivery_time_min": predictions["actual_min"],
    })
    features.to_parquet(handover / "validation_features.parquet", index=False)
    features.to_parquet(handover / "festival_features.parquet", index=False)
    (handover / "model_metadata.json").write_text(
        json.dumps({
            "model_version": "v1.0.0",
            "selected_model": "catboost_tuned",
            "validation_comparison": {"catboost_tuned": {"mae": 1.25}},
        }),
        encoding="utf-8",
    )
    (handover / "feature_definitions.json").write_text(
        json.dumps({"all_model_features": ["distance_km"]}),
        encoding="utf-8",
    )

    output = tmp_path / "reports"
    docs = tmp_path / "docs"
    payload = run_evaluation(
        handover_dir=handover,
        artifact_dir=tmp_path / "missing_artifacts",
        output_dir=output,
        docs_dir=docs,
        shap_sample=10,
        seed=42,
    )

    assert payload["explainability"]["computed"] is False
    assert (output / "metrics.json").exists()
    assert (output / "plots" / "mae_comparison.png").exists()
    assert (output / "plots" / "residual_hist_validation.png").exists()
    assert "CatBoost" in (output / "recommendations.md").read_text(encoding="utf-8")
    assert "sealed test" in (docs / "evaluation.md").read_text(encoding="utf-8").lower()
    saved = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    assert saved["validation"]["models"]["catboost_tuned"]["mae"] == payload["validation"]["models"]["catboost_tuned"]["mae"]


def test_regression_metrics_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="shapes differ"):
        regression_metrics(np.array([1.0, 2.0]), np.array([1.0]))
    with pytest.raises(ValueError, match="empty"):
        regression_metrics(np.array([]), np.array([]))
    with pytest.raises(ValueError, match="finite"):
        regression_metrics(np.array([1.0, np.nan]), np.array([1.0, 1.0]))


def test_residual_summary_and_plots(tmp_path: Path) -> None:
    frame = _prediction_frame()
    detailed = residual_frame(frame)
    assert list(detailed["residual_min"]) == [1.0, 8.0, 10.0, -1.0]
    summary = summarize_residuals(frame)
    assert summary["mean_residual"] == 4.5
    assert summary["median_residual"] == 4.5
    assert summary["share_underpredicted"] == 0.25

    val_summary = evaluate_prediction_frame(frame, "validation")
    plots_dir = tmp_path / "plots"
    written = write_comparison_and_residual_plots(frame, frame, val_summary, val_summary, plots_dir)
    assert "mae_comparison.png" in written
    assert "residual_hist_festival.png" in written
    for name in written:
        assert (plots_dir / name).stat().st_size > 0

    imp_plot = write_importance_plot(
        [{"feature": "distance_km", "mean_abs_shap": 5.0}, {"feature": "weather", "mean_abs_shap": 1.2}],
        "mean_abs_shap",
        "Test importance",
        "imp.png",
        plots_dir,
    )
    assert imp_plot == "imp.png"
    assert (plots_dir / "imp.png").stat().st_size > 0


def test_permutation_importance_and_catboost_treeshap() -> None:
    from module_1_ml.data.generate_data import generate_orders
    from module_1_ml.features.preprocess import ALL_MODEL_FEATURES, add_order_features, compute_historical_features_leakage_free
    from module_1_ml.models.catboost_model import CatBoostDeliveryModel

    features = pd.DataFrame({
        "signal": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        "noise": [0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
    })
    actual = np.array([10.0, 20.0, 30.0, 40.0, 50.0, 60.0])
    perm = permutation_importance_mae(
        lambda df: df["signal"].to_numpy() * 10.0,
        features,
        actual,
        ["signal", "noise"],
        n_repeats=3,
        seed=7,
    )
    assert perm[0]["feature"] == "signal"
    assert perm[0]["mae_increase_min"] > 0.0
    assert perm[1]["mae_increase_min"] == 0.0

    raw = generate_orders(n_orders=120, seed=7)
    feat_df = add_order_features(compute_historical_features_leakage_free(raw))
    train_df = feat_df.iloc[:80].copy()
    val_df = feat_df.iloc[80:].copy()
    cb = CatBoostDeliveryModel(params={"depth": 3, "learning_rate": 0.15, "l2_leaf_reg": 3.0, "iterations": 25})
    cb.fit(train_df, train_df["actual_delivery_time_min"].to_numpy())

    explanation = explain_validation_sample(
        cb,
        val_df[["actual_delivery_time_min", *ALL_MODEL_FEATURES]].rename(
            columns={"actual_delivery_time_min": "actual_min"}
        ),
        list(ALL_MODEL_FEATURES),
        sample_size=20,
        seed=42,
        n_repeats=2,
    )
    assert explanation["computed"] is True
    assert explanation["sample_size"] == 20
    assert len(explanation["features"]) == len(ALL_MODEL_FEATURES)
    assert len(explanation["permutation"]) == len(ALL_MODEL_FEATURES)


def _prediction_frame() -> pd.DataFrame:
    return pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "actual_min": [30.0, 40.0, 50.0, 35.0],
        "baseline_min": [36.0, 36.0, 36.0, 36.0],
        "linear_min": [32.0, 44.0, 48.0, 34.0],
        "model_min": [31.0, 48.0, 60.0, 34.0],
        "traffic_level": ["Low", "Severe", "Severe", "Low"],
        "weather": ["Sunny", "Stormy", "Rainy", "Cloudy"],
        "is_festival": [False, True, True, False],
    })
