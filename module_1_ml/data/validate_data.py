"""Schema and domain validation for Track B delivery order datasets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "contracts" / "schema.json"


def load_schema(schema_path: Path = SCHEMA_PATH) -> dict:
    with schema_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def validate_orders_df(df: pd.DataFrame, schema_path: Path = SCHEMA_PATH) -> list[str]:
    """Validate an orders DataFrame against contracts/schema.json.

    Returns a list of human-readable error strings (empty list means valid).
    """
    schema = load_schema(schema_path)
    errors: list[str] = []

    expected_cols = [col["name"] for col in schema["raw_columns"]]
    missing_cols = [c for c in expected_cols if c not in df.columns]
    if missing_cols:
        errors.append(f"Missing required columns: {missing_cols}")
        return errors

    if df.empty:
        errors.append("Dataset is empty.")
        return errors

    if not df["order_id"].is_unique:
        errors.append("order_id contains duplicate values.")

    for col_spec in schema["raw_columns"]:
        name = col_spec["name"]
        series = df[name]

        if not col_spec.get("nullable", True) and series.isna().any():
            errors.append(f"Column '{name}' contains {int(series.isna().sum())} null values.")

        allowed = col_spec.get("allowed_values")
        if allowed is not None:
            bad = set(series.dropna().unique()) - set(allowed)
            if bad:
                errors.append(f"Column '{name}' has invalid categories: {sorted(bad)}")

        if "min_exclusive" in col_spec:
            invalid_count = int((series.dropna() <= col_spec["min_exclusive"]).sum())
            if invalid_count:
                errors.append(f"Column '{name}' has {invalid_count} values <= {col_spec['min_exclusive']}.")

        if "min_inclusive" in col_spec:
            invalid_count = int((series.dropna() < col_spec["min_inclusive"]).sum())
            if invalid_count:
                errors.append(f"Column '{name}' has {invalid_count} values < {col_spec['min_inclusive']}.")

        if "max_inclusive" in col_spec:
            invalid_count = int((series.dropna() > col_spec["max_inclusive"]).sum())
            if invalid_count:
                errors.append(f"Column '{name}' has {invalid_count} values > {col_spec['max_inclusive']}.")

    order_ts = pd.to_datetime(df["order_timestamp"], format="ISO8601", utc=True)
    comp_ts = pd.to_datetime(df["completion_timestamp"], format="ISO8601", utc=True)
    if not order_ts.is_monotonic_increasing:
        errors.append("order_timestamp must be sorted in chronological (non-decreasing) order.")
    if (comp_ts <= order_ts).any():
        errors.append("completion_timestamp must be strictly greater than order_timestamp for all rows.")

    return errors


def assert_valid_orders(df: pd.DataFrame, schema_path: Path = SCHEMA_PATH) -> None:
    errors = validate_orders_df(df, schema_path=schema_path)
    if errors:
        raise ValueError("Order dataset validation failed:\n- " + "\n- ".join(errors))


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate orders dataset against contracts/schema.json.")
    parser.add_argument("--input", type=Path, default=Path("data/raw/orders.parquet"))
    args = parser.parse_args()

    df = pd.read_csv(args.input) if args.input.suffix == ".csv" else pd.read_parquet(args.input)
    assert_valid_orders(df)
    print(f"Validation passed for {len(df):,} rows in {args.input}")


if __name__ == "__main__":
    main()
