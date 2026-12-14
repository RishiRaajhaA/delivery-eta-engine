"""Festival-season distribution-shift dataset generator for Track B robustness evaluation."""

from __future__ import annotations

import argparse
from pathlib import Path

from module_1_ml.data.generate_data import generate_orders

DEFAULT_FESTIVAL_SEED = 101
DEFAULT_FESTIVAL_ORDERS = 25_000


def generate_festival_orders(
    n_orders: int = DEFAULT_FESTIVAL_ORDERS,
    seed: int = DEFAULT_FESTIVAL_SEED,
    start_date: str = "2026-01-01T00:00:00Z",
    num_days: int = 30,
):
    """Generate a shifted festival-season test slice after the main historical window."""
    df = generate_orders(
        n_orders=n_orders,
        seed=seed,
        start_date=start_date,
        num_days=num_days,
        festival_shift=True,
    )
    # Offset order_id above the 500k historical range to avoid primary-key collisions
    df["order_id"] = df["order_id"] + 1_000_000
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate shifted festival-season test slice.")
    parser.add_argument("--n-orders", type=int, default=DEFAULT_FESTIVAL_ORDERS)
    parser.add_argument("--seed", type=int, default=DEFAULT_FESTIVAL_SEED)
    parser.add_argument("--output", type=Path, default=Path("data/processed/festival_shift.parquet"))
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    df = generate_festival_orders(n_orders=args.n_orders, seed=args.seed)
    df.to_parquet(args.output, index=False)
    print(f"Generated {len(df):,} festival-shift orders -> {args.output}")


if __name__ == "__main__":
    main()
