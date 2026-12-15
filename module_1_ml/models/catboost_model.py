"""CatBoost regression model with validation-based hyperparameter tuning."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor
from sklearn.metrics import mean_absolute_error

from module_1_ml.features.preprocess import (
    ALL_MODEL_FEATURES,
    CATEGORICAL_FEATURES,
    prepare_catboost_frame,
)

DEFAULT_CANDIDATE_CONFIGS = [
    {"depth": 6, "learning_rate": 0.08, "l2_leaf_reg": 3.0, "iterations": 900},
    {"depth": 8, "learning_rate": 0.06, "l2_leaf_reg": 5.0, "iterations": 1100},
    {"depth": 7, "learning_rate": 0.05, "l2_leaf_reg": 8.0, "iterations": 1200},
]


class CatBoostDeliveryModel:
    """CatBoostRegressor wrapper preserving train-only imputation and categorical schema."""

    def __init__(self, params: dict | None = None, random_seed: int = 42) -> None:
        self.random_seed = random_seed
        self.params = params or DEFAULT_CANDIDATE_CONFIGS[0]
        self.train_medians_: dict[str, float] | None = None
        self.best_params_: dict | None = None
        self.model: CatBoostRegressor | None = None

    def fit(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series | np.ndarray,
        X_val: pd.DataFrame | None = None,
        y_val: pd.Series | np.ndarray | None = None,
    ) -> "CatBoostDeliveryModel":
        train_feat, medians = prepare_catboost_frame(X_train)
        self.train_medians_ = medians

        y_tr = np.asarray(y_train, dtype=np.float64)
        cat_indices = [ALL_MODEL_FEATURES.index(c) for c in CATEGORICAL_FEATURES]

        eval_set = None
        if X_val is not None and y_val is not None:
            val_feat, _ = prepare_catboost_frame(X_val, train_medians=self.train_medians_)
            eval_set = (val_feat, np.asarray(y_val, dtype=np.float64))

        model = CatBoostRegressor(
            loss_function="MAE",
            eval_metric="MAE",
            random_seed=self.random_seed,
            verbose=200,
            early_stopping_rounds=60,
            **self.params,
        )
        model.fit(train_feat, y_tr, cat_features=cat_indices, eval_set=eval_set, use_best_model=eval_set is not None)
        self.model = model
        self.best_params_ = dict(self.params)
        return self

    def tune_and_fit(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series | np.ndarray,
        X_val: pd.DataFrame,
        y_val: pd.Series | np.ndarray,
        candidates: list[dict] | None = None,
    ) -> tuple["CatBoostDeliveryModel", list[dict]]:
        """Evaluate candidate configs on validation MAE and keep the best fitted model."""
        candidates = candidates or DEFAULT_CANDIDATE_CONFIGS
        train_feat, medians = prepare_catboost_frame(X_train)
        val_feat, _ = prepare_catboost_frame(X_val, train_medians=medians)
        y_tr = np.asarray(y_train, dtype=np.float64)
        y_va = np.asarray(y_val, dtype=np.float64)
        cat_indices = [ALL_MODEL_FEATURES.index(c) for c in CATEGORICAL_FEATURES]

        trials: list[dict] = []
        best_mae = float("inf")
        best_model: CatBoostRegressor | None = None
        best_cfg: dict | None = None

        for idx, cfg in enumerate(candidates, start=1):
            candidate_model = CatBoostRegressor(
                loss_function="MAE",
                eval_metric="MAE",
                random_seed=self.random_seed,
                verbose=False,
                early_stopping_rounds=60,
                **cfg,
            )
            candidate_model.fit(
                train_feat,
                y_tr,
                cat_features=cat_indices,
                eval_set=(val_feat, y_va),
                use_best_model=True,
            )
            val_preds = np.clip(candidate_model.predict(val_feat), 1.0, None)
            val_mae = float(mean_absolute_error(y_va, val_preds))
            trials.append({
                "trial": idx,
                "params": cfg,
                "best_iteration": int(candidate_model.get_best_iteration() or cfg["iterations"]),
                "val_mae": round(val_mae, 4),
            })
            if val_mae < best_mae:
                best_mae = val_mae
                best_model = candidate_model
                best_cfg = cfg

        self.train_medians_ = medians
        self.model = best_model
        self.best_params_ = best_cfg
        return self, trials

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if self.model is None or self.train_medians_ is None:
            raise RuntimeError("CatBoostDeliveryModel must be fitted or loaded before predict().")
        feat, _ = prepare_catboost_frame(X, train_medians=self.train_medians_)
        preds = self.model.predict(feat)
        return np.clip(preds, 1.0, None)

    def save(self, model_path: Path, state_path: Path) -> None:
        if self.model is None or self.train_medians_ is None:
            raise RuntimeError("No fitted CatBoost model to save.")
        model_path.parent.mkdir(parents=True, exist_ok=True)
        self.model.save_model(str(model_path))
        with state_path.open("w", encoding="utf-8") as f:
            json.dump(
                {
                    "train_medians": self.train_medians_,
                    "best_params": self.best_params_,
                    "feature_order": ALL_MODEL_FEATURES,
                    "categorical_features": CATEGORICAL_FEATURES,
                },
                f,
                indent=2,
            )

    @classmethod
    def load(cls, model_path: Path, state_path: Path) -> "CatBoostDeliveryModel":
        with state_path.open("r", encoding="utf-8") as f:
            state = json.load(f)
        if state.get('feature_order') != ALL_MODEL_FEATURES or state.get('categorical_features') != CATEGORICAL_FEATURES:
            raise ValueError('Saved preprocessing feature order differs from inference contract')
        inst = cls(params=state.get("best_params"))
        inst.train_medians_ = state["train_medians"]
        inst.best_params_ = state.get("best_params")
        cb = CatBoostRegressor()
        cb.load_model(str(model_path))
        inst.model = cb
        return inst
