"""Naive baseline model predicting the training-set median delivery time."""

from __future__ import annotations

import numpy as np
import pandas as pd


class MedianBaselineModel:
    """Predicts the constant median delivery time observed on the training split."""

    def __init__(self) -> None:
        self.median_delivery_min_: float | None = None

    def fit(self, y_train: pd.Series | np.ndarray) -> "MedianBaselineModel":
        values = np.asarray(y_train, dtype=np.float64)
        if values.size == 0:
            raise ValueError("Cannot fit MedianBaselineModel on empty targets.")
        self.median_delivery_min_ = float(np.median(values))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if self.median_delivery_min_ is None:
            raise RuntimeError("MedianBaselineModel must be fitted before calling predict().")
        return np.full(len(X), self.median_delivery_min_, dtype=np.float64)
