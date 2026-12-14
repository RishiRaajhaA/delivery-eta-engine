"""End-to-end training, validation model selection, handover export, and sealed scoring."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from module_1_ml.features.preprocess import (
    ALL_MODEL_FEATURES,
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    add_order_features,
    compute_cold_start_stats,
    compute_historical_features_leakage_free,
)
from module_1_ml.models.baseline import MedianBaselineModel
from module_1_ml.models.catboost_model import CatBoostDeliveryModel
from module_1_ml.models.linear_regression import LinearDeliveryModel

MODEL_VERSION = "v1.0.0"


def _evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    abs_err = np.abs(y_true - y_pred)
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(root_mean_squared_error(y_true, y_pred)), 4),
        "p90_abs_error": round(float(np.percentile(abs_err, 90)), 4),
    }


def _build_eval_csv(
    df: pd.DataFrame,
    baseline_pred: np.ndarray,
    linear_pred: np.ndarray,
    model_pred: np.ndarray,
) -> pd.DataFrame:
    return pd.DataFrame({
        "order_id": df["order_id"].to_numpy(),
        "actual_min": df["actual_delivery_time_min"].to_numpy(),
        "baseline_min": np.round(baseline_pred, 3),
        "linear_min": np.round(linear_pred, 3),
        "model_min": np.round(model_pred, 3),
        "traffic_level": df["traffic_level"].to_numpy(),
        "weather": df["weather"].to_numpy(),
        "is_festival": df["is_festival"].astype(bool).to_numpy(),
    })


def _prepare_splits_with_features(
    processed_dir: Path,
    sql_features_path: Path | None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame | None, dict]:
    train_raw = pd.read_parquet(processed_dir / "train.parquet")
    val_raw = pd.read_parquet(processed_dir / "val.parquet")
    festival_path = processed_dir / "festival_shift.parquet"
    festival_raw = pd.read_parquet(festival_path) if festival_path.exists() else None

    cold_start = compute_cold_start_stats(train_raw)

    if sql_features_path is not None:
        sql_df = (
            pd.read_csv(sql_features_path)
            if sql_features_path.suffix == ".csv"
            else pd.read_parquet(sql_features_path)
        )
        req_cols = {"order_id", "rider_avg_last_20", "rider_completed_order_count", "zone_avg_prep_last_hour"}
        missing = req_cols - set(sql_df.columns)
        if missing:
            raise ValueError(f"SQL feature export missing required columns: {sorted(missing)}")
        hist_cols = list(req_cols)
        train_feat = add_order_features(train_raw.merge(sql_df[hist_cols], on="order_id", how="left"))
        val_feat = add_order_features(val_raw.merge(sql_df[hist_cols], on="order_id", how="left"))
        # Preserve NULL/NaN for unavailable historical averages (imputed model-side on train only);
        # zero-fill completed order count for cold-start riders.
        for part in (train_feat, val_feat):
            part["rider_completed_order_count"] = part["rider_completed_order_count"].fillna(0).astype(np.int64)
    else:
        train_feat = add_order_features(
            compute_historical_features_leakage_free(train_raw, cold_start_stats=cold_start)
        )
        val_feat = add_order_features(
            compute_historical_features_leakage_free(val_raw, cold_start_stats=cold_start, history_df=train_raw)
        )

    festival_feat = None
    if festival_raw is not None:
        hist_train_val = pd.concat([train_raw, val_raw], ignore_index=True)
        festival_feat = add_order_features(
            compute_historical_features_leakage_free(
                festival_raw,
                cold_start_stats=cold_start,
                history_df=hist_train_val,
            )
        )

    return train_feat, val_feat, festival_feat, cold_start


def main() -> None:
    parser = argparse.ArgumentParser(description="Train Track B models and export handover artifacts.")
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--artifact-dir", type=Path, default=Path("artifacts"))
    parser.add_argument("--handover-dir", type=Path, default=Path("evaluation_handover"))
    parser.add_argument("--sql-features-path", type=Path, default=None, help="Optional Member 2 SQL feature export.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--run-sealed-test",
        action="store_true",
        help="Generate predictions.csv on sealed test set (run ONLY after model selection is frozen).",
    )
    parser.add_argument("--predictions-out", type=Path, default=Path("predictions.csv"))
    args = parser.parse_args()

    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    args.handover_dir.mkdir(parents=True, exist_ok=True)

    train_df, val_df, festival_df, cold_start = _prepare_splits_with_features(
        args.processed_dir, args.sql_features_path
    )

    y_train = train_df["actual_delivery_time_min"].to_numpy()
    y_val = val_df["actual_delivery_time_min"].to_numpy()

    # 1. Naive Median Baseline
    baseline = MedianBaselineModel().fit(y_train)
    val_base_pred = baseline.predict(val_df)
    val_base_metrics = _evaluate_predictions(y_val, val_base_pred)

    # 2. Linear Regression (Ridge)
    linear = LinearDeliveryModel(alpha=1.0).fit(train_df, y_train)
    val_lin_pred = linear.predict(val_df)
    val_lin_metrics = _evaluate_predictions(y_val, val_lin_pred)

    # 3. CatBoost Regressor (tuned on validation MAE)
    catboost_model, trials = CatBoostDeliveryModel(random_seed=args.seed).tune_and_fit(
        train_df, y_train, val_df, y_val
    )
    val_cb_pred = catboost_model.predict(val_df)
    val_cb_metrics = _evaluate_predictions(y_val, val_cb_pred)

    # Save frozen artifacts
    joblib.dump(baseline, args.artifact_dir / "baseline.joblib")
    joblib.dump(linear, args.artifact_dir / "linear_regression.joblib")
    catboost_model.save(
        model_path=args.artifact_dir / "catboost_model.cbm",
        state_path=args.artifact_dir / "catboost_state.json",
    )

    feature_defs = {
        "model_version": MODEL_VERSION,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "all_model_features": ALL_MODEL_FEATURES,
    }
    with (args.artifact_dir / "feature_definitions.json").open("w", encoding="utf-8") as f:
        json.dump(feature_defs, f, indent=2)

    comparison = {
        "median_baseline": val_base_metrics,
        "linear_regression": val_lin_metrics,
        "catboost_tuned": val_cb_metrics,
    }

    metadata = {
        "model_version": MODEL_VERSION,
        "selected_model": "catboost_tuned",
        "seed": args.seed,
        "feature_source": str(args.sql_features_path) if args.sql_features_path else "python_leakage_free_reference",
        "train_rows": int(len(train_df)),
        "val_rows": int(len(val_df)),
        "cold_start_stats": cold_start,
        "catboost_tuning_trials": trials,
        "validation_comparison": comparison,
    }

    # Export Member 3 handover files (validation + festival)
    val_df[["order_id", *ALL_MODEL_FEATURES, "actual_delivery_time_min"]].to_parquet(
        args.handover_dir / "validation_features.parquet", index=False
    )
    _build_eval_csv(val_df, val_base_pred, val_lin_pred, val_cb_pred).to_csv(
        args.handover_dir / "validation_predictions.csv", index=False
    )

    if festival_df is not None:
        y_fest = festival_df["actual_delivery_time_min"].to_numpy()
        fest_base_pred = baseline.predict(festival_df)
        fest_lin_pred = linear.predict(festival_df)
        fest_cb_pred = catboost_model.predict(festival_df)
        metadata["festival_shift_comparison"] = {
            "median_baseline": _evaluate_predictions(y_fest, fest_base_pred),
            "linear_regression": _evaluate_predictions(y_fest, fest_lin_pred),
            "catboost_tuned": _evaluate_predictions(y_fest, fest_cb_pred),
        }
        festival_df[["order_id", *ALL_MODEL_FEATURES, "actual_delivery_time_min"]].to_parquet(
            args.handover_dir / "festival_features.parquet", index=False
        )
        _build_eval_csv(festival_df, fest_base_pred, fest_lin_pred, fest_cb_pred).to_csv(
            args.handover_dir / "festival_predictions.csv", index=False
        )

    # Optional one-shot sealed test evaluation after freeze
    if args.run_sealed_test:
        test_inputs = pd.read_parquet(args.processed_dir / "test_inputs.parquet")
        test_labels = pd.read_parquet(args.processed_dir / "test_labels_sealed.parquet")

        if args.sql_features_path is not None:
            sql_df = (
                pd.read_csv(args.sql_features_path)
                if args.sql_features_path.suffix == ".csv"
                else pd.read_parquet(args.sql_features_path)
            )
            hist_cols = ["order_id", "rider_avg_last_20", "rider_completed_order_count", "zone_avg_prep_last_hour"]
            merged = test_inputs.merge(sql_df[hist_cols], on="order_id", how="left")
            if merged["rider_completed_order_count"].notna().any():
                merged["rider_completed_order_count"] = merged["rider_completed_order_count"].fillna(0).astype(np.int64)
                test_feat = add_order_features(merged)
            else:
                train_raw = pd.read_parquet(args.processed_dir / "train.parquet")
                val_raw = pd.read_parquet(args.processed_dir / "val.parquet")
                hist_train_val = pd.concat([train_raw, val_raw], ignore_index=True)
                test_feat = add_order_features(
                    compute_historical_features_leakage_free(
                        test_inputs, cold_start_stats=cold_start, history_df=hist_train_val
                    )
                )
        else:
            train_raw = pd.read_parquet(args.processed_dir / "train.parquet")
            val_raw = pd.read_parquet(args.processed_dir / "val.parquet")
            hist_train_val = pd.concat([train_raw, val_raw], ignore_index=True)
            test_feat = add_order_features(
                compute_historical_features_leakage_free(
                    test_inputs,
                    cold_start_stats=cold_start,
                    history_df=hist_train_val,
                )
            )
        test_base_pred = baseline.predict(test_feat)
        test_lin_pred = linear.predict(test_feat)
        test_cb_pred = catboost_model.predict(test_feat)

        pred_df = pd.DataFrame({
            "order_id": test_feat["order_id"].to_numpy(),
            "predicted_delivery_time_min": np.round(test_cb_pred, 3),
        })
        pred_df.to_csv(args.predictions_out, index=False)

        merged_test = test_feat.merge(test_labels, on="order_id", how="inner")
        y_test = merged_test["actual_delivery_time_min"].to_numpy()
        metadata["sealed_test_comparison"] = {
            "median_baseline": _evaluate_predictions(y_test, test_base_pred),
            "linear_regression": _evaluate_predictions(y_test, test_lin_pred),
            "catboost_tuned": _evaluate_predictions(y_test, test_cb_pred),
        }

    with (args.artifact_dir / "model_metadata.json").open("w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    with (args.handover_dir / "model_metadata.json").open("w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    with (args.handover_dir / "feature_definitions.json").open("w", encoding="utf-8") as f:
        json.dump(feature_defs, f, indent=2)

    print("Validation Comparison:", json.dumps(comparison, indent=2))
    if "festival_shift_comparison" in metadata:
        print("Festival Shift Comparison:", json.dumps(metadata["festival_shift_comparison"], indent=2))
    if "sealed_test_comparison" in metadata:
        print("Sealed Test Comparison:", json.dumps(metadata["sealed_test_comparison"], indent=2))


if __name__ == "__main__":
    main()
