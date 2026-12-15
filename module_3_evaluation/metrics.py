"""Statistical metrics for the frozen delivery-time predictions.

Residual is prediction minus actual. A negative residual means the quoted ETA
is shorter than the delivery that happened.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = [
    "order_id",
    "actual_min",
    "baseline_min",
    "linear_min",
    "model_min",
    "traffic_level",
    "weather",
    "is_festival",
]

MODEL_PREDICTION_COLUMNS = {
    "median_baseline": "baseline_min",
    "linear_regression": "linear_min",
    "catboost_tuned": "model_min",
}

SELECTED_MODEL = "catboost_tuned"


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """MAE, RMSE, mean residual, P90 absolute error, and under-prediction rate.

    Under-prediction rate is the share of orders whose prediction is strictly
    below the actual duration.
    """
    actual = np.asarray(y_true, dtype=np.float64)
    predicted = np.asarray(y_pred, dtype=np.float64)
    if actual.shape != predicted.shape:
        raise ValueError(
            f"actual and predicted shapes differ: {actual.shape} vs {predicted.shape}"
        )
    if actual.size == 0:
        raise ValueError("Cannot score an empty prediction set.")
    if not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise ValueError("Metrics require finite actual and predicted values.")

    residual = predicted - actual
    abs_error = np.abs(residual)
    return {
        "mae": round(float(np.mean(abs_error)), 4),
        "rmse": round(float(np.sqrt(np.mean(residual ** 2))), 4),
        "mean_residual": round(float(np.mean(residual)), 4),
        "p90_abs_error": round(float(np.percentile(abs_error, 90)), 4),
        "underprediction_rate": round(float(np.mean(predicted < actual)), 4),
    }


def improvement_over_baseline(model_mae: float, baseline_mae: float) -> dict[str, float]:
    """Minutes and percent of MAE removed relative to the median baseline."""
    if baseline_mae <= 0:
        raise ValueError("Baseline MAE must be positive to measure improvement.")
    reduction = float(baseline_mae) - float(model_mae)
    return {
        "mae_reduction_min": round(reduction, 4),
        "mae_reduction_pct": round(100.0 * reduction / float(baseline_mae), 2),
    }


def _coerce_bool(series: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(series):
        return series
    normalized = series.astype(str).str.strip().str.lower()
    if not normalized.isin(["1", "true", "t", "yes", "0", "false", "f", "no"]).all():
        raise ValueError("Invalid festival boolean")
    return normalized.isin(["1", "true", "t", "yes"])


def load_predictions(path: Path) -> pd.DataFrame:
    """Load a handover prediction CSV and check the evaluation contract."""
    frame = pd.read_csv(path)
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"{path} is missing columns: {missing}")
    if frame["order_id"].isna().any():
        raise ValueError(f"{path} contains null order_id values.")
    if frame["order_id"].duplicated().any():
        raise ValueError(f"{path} contains duplicate order_id values.")

    out = frame.loc[:, REQUIRED_COLUMNS].copy()
    for column in ("actual_min", "baseline_min", "linear_min", "model_min"):
        out[column] = pd.to_numeric(out[column], errors="coerce")
    if out[["actual_min", "baseline_min", "linear_min", "model_min"]].isna().any().any():
        raise ValueError(f"{path} contains non-numeric prediction or actual values.")
    if out.empty or not np.isfinite(out[["actual_min", "baseline_min", "linear_min", "model_min"]].to_numpy()).all():
        raise ValueError(f"{path} requires nonempty finite predictions and actual values.")
    out["is_festival"] = _coerce_bool(out["is_festival"])
    out["traffic_level"] = out["traffic_level"].astype(str)
    out["weather"] = out["weather"].astype(str)
    return out


def evaluate_prediction_frame(frame: pd.DataFrame, dataset_name: str) -> dict:
    """Score every handover model on one prediction table."""
    actual = frame["actual_min"].to_numpy()
    models: dict[str, dict[str, float]] = {}
    for name, column in MODEL_PREDICTION_COLUMNS.items():
        models[name] = regression_metrics(actual, frame[column].to_numpy())

    baseline_mae = models["median_baseline"]["mae"]
    improvement = {
        name: improvement_over_baseline(models[name]["mae"], baseline_mae)
        for name in ("linear_regression", "catboost_tuned")
    }
    return {
        "dataset": dataset_name,
        "n_rows": int(len(frame)),
        "models": models,
        "improvement_vs_baseline": improvement,
    }
