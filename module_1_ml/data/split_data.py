"""Sealed chronological train/validation/test splitter for Track B.

Splits the validated historical dataset strictly in chronological order
(70% train / 15% val / 15% sealed test), writes separate sealed test labels,
and saves a reproducible split manifest under contracts/split_manifest.json.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import json
from pathlib import Path

import pandas as pd

from module_1_ml.data.validate_data import assert_valid_orders

DEFAULT_MANIFEST_PATH = Path("contracts/split_manifest.json")


def chronological_split(
    df: pd.DataFrame,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return chronologically ordered (train_df, val_df, test_df) without shuffling."""
    if not (0.0 < train_ratio < 1.0 and 0.0 < val_ratio < 1.0 and train_ratio + val_ratio < 1.0):
        raise ValueError("train_ratio and val_ratio must be positive and sum to < 1.0.")

    ordered = df.sort_values(["order_timestamp", "order_id"], kind="mergesort").reset_index(drop=True)
    n = len(ordered)
    train_end = int(n * train_ratio)
    val_end = train_end + int(n * val_ratio)

    train_df = ordered.iloc[:train_end].copy()
    val_df = ordered.iloc[train_end:val_end].copy()
    test_df = ordered.iloc[val_end:].copy()

    if len(test_df) < math.ceil(0.15 * n):
        raise ValueError("Sealed test set must contain at least 15% of rows.")
    if not len(train_df) or not len(val_df) or not len(test_df):
        raise ValueError("All three splits must be nonempty")
    times = [pd.to_datetime(part.order_timestamp, format='ISO8601', utc=True) for part in (train_df, val_df, test_df)]
    if times[0].max() >= times[1].min() or times[1].max() >= times[2].min():
        raise ValueError("A timestamp cannot straddle chronological split boundaries")
    if ordered.order_id.isna().any() or ordered.order_id.duplicated().any():
        raise ValueError("Order IDs must be unique and non-null")
    return train_df, val_df, test_df


def _hash_order_ids(df: pd.DataFrame) -> str:
    raw = df["order_id"].to_numpy().tobytes()
    return hashlib.sha256(raw).hexdigest()


def build_split_manifest(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    seed: int,
) -> dict:
    def _summary(part: pd.DataFrame) -> dict:
        ts = pd.to_datetime(part["order_timestamp"], format="ISO8601", utc=True)
        return {
            "rows": int(len(part)),
            "min_order_id": int(part["order_id"].min()),
            "max_order_id": int(part["order_id"].max()),
            "min_order_timestamp": ts.min().isoformat(),
            "max_order_timestamp": ts.max().isoformat(),
            "order_ids_sha256": _hash_order_ids(part),
        }

    return {
        "seed": seed,
        "split_method": "chronological_70_15_15",
        "total_rows": int(len(train_df) + len(val_df) + len(test_df)),
        "splits": {
            "train": _summary(train_df),
            "val": _summary(val_df),
            "test_sealed": _summary(test_df),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Create sealed chronological split and manifest.")
    parser.add_argument("--input", type=Path, default=Path("data/raw/orders.parquet"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    df = pd.read_parquet(args.input)
    assert_valid_orders(df)

    train_df, val_df, test_df = chronological_split(df)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)

    train_df.to_parquet(args.output_dir / "train.parquet", index=False)
    val_df.to_parquet(args.output_dir / "val.parquet", index=False)

    # Seal test labels away from feature inputs so modeling pipelines cannot touch them
    test_inputs = test_df.drop(columns=["actual_delivery_time_min", "completion_timestamp"])
    test_labels = test_df[["order_id", "actual_delivery_time_min", "completion_timestamp"]]
    test_inputs.to_parquet(args.output_dir / "test_inputs.parquet", index=False)
    test_labels.to_parquet(args.output_dir / "test_labels_sealed.parquet", index=False)

    manifest = build_split_manifest(train_df, val_df, test_df, seed=args.seed)
    with args.manifest.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(
        f"Sealed split written -> train={len(train_df):,}, val={len(val_df):,}, "
        f"test_sealed={len(test_df):,} | manifest={args.manifest}"
    )


if __name__ == "__main__":
    main()
