"""Associations between features and the frozen CatBoost prediction.

TreeSHAP values come from the saved CatBoost model. They describe how this
model moves its prediction on a validation sample. They are not causes of lateness.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from module_3_evaluation.metrics import regression_metrics


def summarize_shap_matrix(shap_values: np.ndarray, feature_names: list[str]) -> list[dict]:
    """Rank features by mean absolute SHAP on an (n_rows, n_features) matrix."""
    values = np.asarray(shap_values, dtype=np.float64)
    if values.ndim != 2:
        raise ValueError("SHAP matrix must be two-dimensional.")
    if values.shape[1] != len(feature_names):
        raise ValueError(
            f"SHAP column count {values.shape[1]} does not match {len(feature_names)} features."
        )
    rows = []
    for index, name in enumerate(feature_names):
        column = values[:, index]
        rows.append({
            "feature": name,
            "mean_abs_shap": round(float(np.mean(np.abs(column))), 4),
            "mean_shap": round(float(np.mean(column)), 4),
        })
    rows.sort(key=lambda row: row["mean_abs_shap"], reverse=True)
    return rows


def permutation_importance_mae(
    predict_fn,
    features: pd.DataFrame,
    actual: np.ndarray,
    columns: list[str],
    n_repeats: int = 3,
    seed: int = 42,
) -> list[dict]:
    """Increase in MAE after shuffling each column. Higher means the model uses it more."""
    baseline_pred = np.asarray(predict_fn(features), dtype=np.float64)
    baseline_mae = regression_metrics(actual, baseline_pred)["mae"]
    rng = np.random.default_rng(seed)
    rows = []
    for column in columns:
        increases = []
        original = features[column].to_numpy().copy()
        for _ in range(n_repeats):
            shuffled = features.copy()
            shuffled[column] = rng.permutation(original)
            shuffled_mae = regression_metrics(actual, np.asarray(predict_fn(shuffled), dtype=np.float64))["mae"]
            increases.append(shuffled_mae - baseline_mae)
        rows.append({
            "feature": column,
            "baseline_mae": baseline_mae,
            "mae_increase_min": round(float(np.mean(increases)), 4),
        })
    rows.sort(key=lambda row: row["mae_increase_min"], reverse=True)
    return rows


def load_catboost_model(artifact_dir: Path):
    """Load the frozen CatBoost artifact. Returns None when the binary is absent."""
    model_path = artifact_dir / "catboost_model.cbm"
    state_path = artifact_dir / "catboost_state.json"
    if not model_path.exists() or not state_path.exists():
        return None
    from module_1_ml.models.catboost_model import CatBoostDeliveryModel

    return CatBoostDeliveryModel.load(model_path, state_path)


def explain_validation_sample(
    model,
    frame: pd.DataFrame,
    feature_names: list[str],
    sample_size: int = 1000,
    seed: int = 42,
    n_repeats: int = 3,
) -> dict:
    """TreeSHAP plus permutation MAE on one representative validation sample.

    `frame` must contain the model features and `actual_min`. Sampling keeps
    each feature row tied to its own actual duration.
    """
    from catboost import Pool

    from module_1_ml.features.preprocess import (
        CATEGORICAL_FEATURES,
        prepare_catboost_frame,
    )

    if len(frame) == 0:
        raise ValueError("Explainability needs at least one validation row.")
    missing = [column for column in [*feature_names, "actual_min"] if column not in frame.columns]
    if missing:
        raise ValueError(f"Explainability frame is missing columns: {missing}")

    sample_n = min(sample_size, len(frame))
    sample = frame.loc[:, [*feature_names, "actual_min"]].sample(n=sample_n, random_state=seed)
    feature_frame = sample.loc[:, feature_names].reset_index(drop=True)
    sample_actual = sample["actual_min"].to_numpy(dtype=np.float64)
    prepared, _ = prepare_catboost_frame(feature_frame, train_medians=model.train_medians_)
    cat_indices = [feature_names.index(name) for name in CATEGORICAL_FEATURES if name in feature_names]
    pool = Pool(prepared, cat_features=cat_indices)
    raw_shap = np.asarray(model.model.get_feature_importance(data=pool, type="ShapValues"), dtype=np.float64)
    # CatBoost appends the expected-value column. Feature attributions are the leading columns.
    feature_shap = raw_shap[:, : len(feature_names)]
    shap_rows = summarize_shap_matrix(feature_shap, feature_names)

    def _predict(features: pd.DataFrame) -> np.ndarray:
        return model.predict(features)

    permutation_rows = permutation_importance_mae(
        _predict,
        feature_frame,
        sample_actual,
        feature_names,
        n_repeats=n_repeats,
        seed=seed,
    )
    return {
        "computed": True,
        "method": "CatBoost TreeSHAP (ShapValues) plus permutation MAE",
        "sample_size": int(sample_n),
        "seed": int(seed),
        "features": shap_rows,
        "permutation": permutation_rows,
        "interpretation": (
            "A positive mean SHAP value is associated with a longer predicted delivery "
            "on this sample. These are associations inside the frozen model, not causes "
            "of a late order."
        ),
    }
