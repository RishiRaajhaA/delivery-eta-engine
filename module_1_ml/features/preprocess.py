"""Deterministic feature engineering, leakage-free historical reference features,
and train-only fitted preprocessing for Track B.
"""

from __future__ import annotations

import heapq
import json
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

FEATURE_SPEC_PATH = Path(__file__).resolve().parents[2] / "contracts" / "feature_spec.json"

LOCAL_TIMEZONE = "Asia/Kolkata"
PEAK_HOURS_LOCAL = {12, 13, 14, 19, 20, 21, 22}

NUMERIC_FEATURES = [
    "distance_km",
    "prep_time_min",
    "rider_rating",
    "active_orders",
    "order_hour",
    "day_of_week",
    "is_weekend",
    "is_peak_hour",
    "is_festival",
    "rider_avg_last_20",
    "rider_completed_order_count",
    "zone_avg_prep_last_hour",
]

CATEGORICAL_FEATURES = [
    "weather",
    "traffic_level",
    "vehicle_type",
    "city_zone",
    "distance_band",
]

ALL_MODEL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def load_feature_spec(path: Path = FEATURE_SPEC_PATH) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def assign_distance_band(distance_km: pd.Series) -> pd.Series:
    """Bucket distance_km into deterministic bands matching contracts/feature_spec.json."""
    bins = [-np.inf, 2.0, 5.0, 10.0, np.inf]
    labels = ["0-2km", "2-5km", "5-10km", "10km+"]
    return pd.cut(distance_km.astype(float), bins=bins, labels=labels, right=False).astype(str)


def add_order_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add Member 1's deterministic Asia/Kolkata local-time and distance-band features."""
    out = df.copy()
    ts_local = pd.to_datetime(out["order_timestamp"], format="ISO8601", utc=True).dt.tz_convert(LOCAL_TIMEZONE)

    out["order_hour"] = ts_local.dt.hour.astype(np.int64)
    out["day_of_week"] = ts_local.dt.dayofweek.astype(np.int64)
    out["is_weekend"] = (out["day_of_week"] >= 5).astype(np.int64)
    out["is_peak_hour"] = out["order_hour"].isin(PEAK_HOURS_LOCAL).astype(np.int64)
    out["distance_band"] = assign_distance_band(out["distance_km"])
    out["is_festival"] = out["is_festival"].astype(bool).astype(np.int64)
    return out


def compute_cold_start_stats(train_df: pd.DataFrame) -> dict:
    """Compute cold-start fallback statistics strictly from the training split."""
    zone_prep_medians = (
        train_df.groupby("city_zone")["prep_time_min"].median().to_dict()
    )
    return {
        "global_delivery_median": float(train_df["actual_delivery_time_min"].median()),
        "global_prep_median": float(train_df["prep_time_min"].median()),
        "zone_prep_medians": {str(k): float(v) for k, v in zone_prep_medians.items()},
        "rider_rating_median": float(train_df["rider_rating"].median()),
    }


def compute_historical_features_leakage_free(
    df: pd.DataFrame,
    cold_start_stats: dict | None = None,
    history_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Reference implementation of Member 2's leakage-free historical features.

    For each row at ``order_timestamp = t`` (UTC):
      - ``rider_avg_last_20``: mean ``actual_delivery_time_min`` over the rider's last 20
        eligible completed orders (``completion_timestamp < t``), sorted by
        ``order_timestamp DESC, order_id DESC``; ``NaN`` (``NULL``) when unavailable.
      - ``rider_completed_order_count``: count of the rider's completed orders where
        ``completion_timestamp < t``; ``0`` when unavailable.
      - ``zone_avg_prep_last_hour``: mean ``prep_time_min`` in the same ``city_zone`` for
        prior orders placed in ``[t - 1 hour, t)``; ``NaN`` (``NULL``) when unavailable.

    Unavailable historical averages remain ``NaN`` so model-side imputation fitted on
    training data only handles cold-start values identically in training and serving.
    """
    _ = cold_start_stats  # retained for signature compatibility; imputation is model-side

    work = df.copy()
    work["_is_target_row"] = True
    work["_orig_pos"] = np.arange(len(work), dtype=np.int64)

    if history_df is not None and not history_df.empty:
        hist = history_df.copy()
        hist["_is_target_row"] = False
        hist["_orig_pos"] = -1
        combined = pd.concat([hist, work], ignore_index=True)
    else:
        combined = work

    combined["_order_ns"] = pd.to_datetime(combined["order_timestamp"], format="ISO8601", utc=True).astype("int64")
    if "completion_timestamp" in combined.columns:
        comp_series = pd.to_datetime(combined["completion_timestamp"], format="ISO8601", utc=True)
        comp_ns = np.where(comp_series.isna(), np.iinfo(np.int64).max, comp_series.astype("int64"))
        combined["_comp_ns"] = comp_ns
    else:
        combined["_comp_ns"] = np.iinfo(np.int64).max

    combined = combined.sort_values(["_order_ns", "_is_target_row", "order_id"], kind="mergesort")

    n = len(combined)
    rider_avg_arr = np.empty(n, dtype=np.float64)
    rider_cnt_arr = np.empty(n, dtype=np.int64)
    zone_prep_arr = np.empty(n, dtype=np.float64)

    # Per-rider state:
    # - inflight min-heap of (comp_ns, order_ns, order_id, actual_delivery_time_min)
    # - top20 min-heap of (order_ns, order_id, actual_delivery_time_min) keeping top 20 by (order_timestamp DESC, order_id DESC)
    rider_inflight: dict[int, list[tuple[int, int, int, float]]] = defaultdict(list)
    rider_top20: dict[int, list[tuple[int, int, float]]] = defaultdict(list)
    rider_comp_total: dict[int, int] = defaultdict(int)

    # Per-zone state for [t - 1h, t): deque of (order_ns, prep_time_min) + pending same-ts buffer
    one_hour_ns = 3_600 * 1_000_000_000
    zone_window: dict[str, deque[tuple[int, float]]] = defaultdict(deque)
    zone_window_sum: dict[str, float] = defaultdict(float)
    pending_zone_flush: list[tuple[str, int, float]] = []
    last_order_ns: int | None = None

    order_ns_col = combined["_order_ns"].to_numpy()
    comp_ns_col = combined["_comp_ns"].to_numpy()
    order_id_col = combined["order_id"].to_numpy()
    rider_col = combined["rider_id"].to_numpy()
    zone_col = combined["city_zone"].to_numpy()
    prep_col = combined["prep_time_min"].to_numpy()
    actual_col = (
        combined["actual_delivery_time_min"].to_numpy()
        if "actual_delivery_time_min" in combined.columns
        else np.full(n, np.nan)
    )

    for i in range(n):
        t = int(order_ns_col[i])
        if last_order_ns is not None and t > last_order_ns and pending_zone_flush:
            for z_key, z_t, z_prep in pending_zone_flush:
                zone_window[z_key].append((z_t, z_prep))
                zone_window_sum[z_key] += z_prep
            pending_zone_flush.clear()
        last_order_ns = t

        r_id = int(rider_col[i])
        inflight = rider_inflight[r_id]
        top20 = rider_top20[r_id]
        while inflight and inflight[0][0] < t:
            _, orig_t, orig_oid, finished_val = heapq.heappop(inflight)
            rider_comp_total[r_id] += 1
            entry = (orig_t, orig_oid, finished_val)
            if len(top20) < 20:
                heapq.heappush(top20, entry)
            else:
                heapq.heappushpop(top20, entry)

        cnt = rider_comp_total[r_id]
        rider_cnt_arr[i] = cnt
        rider_avg_arr[i] = (sum(item[2] for item in top20) / len(top20)) if top20 else np.nan

        z = str(zone_col[i])
        z_dq = zone_window[z]
        cutoff = t - one_hour_ns
        while z_dq and z_dq[0][0] < cutoff:
            _, old_prep = z_dq.popleft()
            zone_window_sum[z] -= old_prep

        if z_dq:
            zone_prep_arr[i] = zone_window_sum[z] / len(z_dq)
        else:
            zone_prep_arr[i] = np.nan

        # Only historical rows with known outcomes update future rider history
        c_ns = int(comp_ns_col[i])
        act = actual_col[i]
        if not np.isnan(act) and c_ns < np.iinfo(np.int64).max:
            heapq.heappush(inflight, (c_ns, t, int(order_id_col[i]), float(act)))

        # Any order placed strictly before a future timestamp contributes its known prep_time_min
        if pd.notna(prep_col[i]):
            pending_zone_flush.append((z, t, float(prep_col[i])))

    combined["rider_avg_last_20"] = rider_avg_arr
    combined["rider_completed_order_count"] = rider_cnt_arr
    combined["zone_avg_prep_last_hour"] = zone_prep_arr

    target_rows = combined[combined["_is_target_row"]].sort_values("_orig_pos")
    return target_rows.drop(columns=["_is_target_row", "_orig_pos", "_order_ns", "_comp_ns"]).reset_index(drop=True)


def build_linear_preprocessor() -> ColumnTransformer:
    """Build scikit-learn ColumnTransformer for Linear Regression (fit on train only)."""
    numeric_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipe, NUMERIC_FEATURES),
            ("cat", categorical_pipe, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def prepare_catboost_frame(df: pd.DataFrame, train_medians: dict[str, float] | None = None) -> tuple[pd.DataFrame, dict[str, float]]:
    """Prepare typed feature DataFrame for CatBoost with train-only median imputation."""
    feat = df[ALL_MODEL_FEATURES].copy()
    medians: dict[str, float] = {}

    for col in NUMERIC_FEATURES:
        feat[col] = pd.to_numeric(feat[col], errors="coerce").astype(np.float64)
        if train_medians is None:
            med = float(feat[col].median())
            medians[col] = med
        else:
            med = float(train_medians[col])
        if feat[col].isna().any():
            feat[col] = feat[col].fillna(med)

    for col in CATEGORICAL_FEATURES:
        feat[col] = feat[col].fillna("Missing").astype(str)

    return feat, (train_medians if train_medians is not None else medians)
