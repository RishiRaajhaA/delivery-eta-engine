"""Linear Regression baseline pipeline with train-only preprocessing."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline

from module_1_ml.features.preprocess import ALL_MODEL_FEATURES, build_linear_preprocessor


class LinearDeliveryModel:
    """Regularized linear regression pipeline for delivery duration prediction."""

    def __init__(self, alpha: float = 1.0) -> None:
        self.alpha = alpha
        self.pipeline = Pipeline(
            steps=[
                ("preprocessor", build_linear_preprocessor()),
                ("regressor", Ridge(alpha=alpha)),
            ]
        )

    def fit(self, X_train: pd.DataFrame, y_train: pd.Series | np.ndarray) -> "LinearDeliveryModel":
        self.pipeline.fit(X_train[ALL_MODEL_FEATURES], np.asarray(y_train, dtype=np.float64))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        preds = self.pipeline.predict(X[ALL_MODEL_FEATURES])
        return np.clip(preds, 1.0, None)
