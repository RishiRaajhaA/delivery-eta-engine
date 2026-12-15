"""Residual summaries and comparison plots for the frozen predictions."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from module_3_evaluation.metrics import MODEL_PREDICTION_COLUMNS, SELECTED_MODEL


def residual_frame(frame: pd.DataFrame, prediction_column: str = "model_min") -> pd.DataFrame:
    """Attach residual and absolute error for one prediction column."""
    out = frame.copy()
    out["residual_min"] = out[prediction_column] - out["actual_min"]
    out["abs_error_min"] = out["residual_min"].abs()
    return out


def summarize_residuals(frame: pd.DataFrame, prediction_column: str = "model_min") -> dict[str, float]:
    """Compact residual description used by the written report."""
    residuals = (frame[prediction_column] - frame["actual_min"]).to_numpy(dtype=np.float64)
    abs_error = np.abs(residuals)
    return {
        "mean_residual": round(float(np.mean(residuals)), 4),
        "median_residual": round(float(np.median(residuals)), 4),
        "p90_abs_error": round(float(np.percentile(abs_error, 90)), 4),
        "share_underpredicted": round(float(np.mean(residuals < 0)), 4),
        "share_abs_error_over_10": round(float(np.mean(abs_error > 10)), 4),
    }


def _use_agg_backend() -> None:
    import matplotlib

    matplotlib.use("Agg", force=True)


def write_comparison_and_residual_plots(
    validation: pd.DataFrame,
    festival: pd.DataFrame | None,
    validation_summary: dict,
    festival_summary: dict | None,
    plots_dir: Path,
) -> list[str]:
    """Write the model-comparison and residual figures. Returns saved file names."""
    _use_agg_backend()
    import matplotlib.pyplot as plt

    plots_dir.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []

    saved.append(_plot_mae_comparison(plt, validation_summary, festival_summary, plots_dir))
    saved.append(
        _plot_residual_hist(plt, validation, plots_dir, "residual_hist_validation.png", "Validation")
    )
    saved.append(
        _plot_residual_vs_predicted(
            plt, validation, plots_dir, "residual_vs_predicted_validation.png", "Validation"
        )
    )
    if festival is not None and len(festival):
        saved.append(
            _plot_residual_hist(plt, festival, plots_dir, "residual_hist_festival.png", "Festival shift")
        )
    return saved


def write_slice_plot(
    slice_rows: list[dict],
    title: str,
    filename: str,
    plots_dir: Path,
) -> str | None:
    """Bar chart of selected-model MAE by one operating condition."""
    if not slice_rows:
        return None
    _use_agg_backend()
    import matplotlib.pyplot as plt

    plots_dir.mkdir(parents=True, exist_ok=True)
    labels = [str(row["level"]) for row in slice_rows]
    maes = [row["mae"] for row in slice_rows]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.bar(labels, maes, color="#d97706")
    ax.set_ylabel("MAE (minutes)")
    ax.set_title(title)
    ax.tick_params(axis="x", rotation=20)
    fig.tight_layout()
    path = plots_dir / filename
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return filename


def write_importance_plot(rows: list[dict], value_key: str, title: str, filename: str, plots_dir: Path) -> str | None:
    """Horizontal bar chart of feature importance, largest value at the top."""
    if not rows:
        return None
    _use_agg_backend()
    import matplotlib.pyplot as plt

    ordered = sorted(rows, key=lambda row: row[value_key])
    labels = [row["feature"] for row in ordered]
    values = [row[value_key] for row in ordered]
    fig, ax = plt.subplots(figsize=(8, 5.2))
    ax.barh(labels, values, color="#1d4ed8")
    ax.set_xlabel(value_key.replace("_", " "))
    ax.set_title(title)
    fig.tight_layout()
    path = plots_dir / filename
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return filename


def _plot_mae_comparison(plt, validation_summary: dict, festival_summary: dict | None, plots_dir: Path) -> str:
    names = list(MODEL_PREDICTION_COLUMNS)
    display = {
        "median_baseline": "Median baseline",
        "linear_regression": "Linear regression",
        "catboost_tuned": "CatBoost",
    }
    x = np.arange(len(names))
    width = 0.36 if festival_summary else 0.5
    fig, ax = plt.subplots(figsize=(8, 4.4))
    val_mae = [validation_summary["models"][name]["mae"] for name in names]
    ax.bar(x - (width / 2 if festival_summary else 0), val_mae, width, label="Validation", color="#1d4ed8")
    if festival_summary:
        fest_mae = [festival_summary["models"][name]["mae"] for name in names]
        ax.bar(x + width / 2, fest_mae, width, label="Festival shift", color="#b45309")
    ax.set_xticks(x)
    ax.set_xticklabels([display[name] for name in names])
    ax.set_ylabel("MAE (minutes)")
    ax.set_title("Delivery-time error by model")
    ax.legend()
    fig.tight_layout()
    filename = "mae_comparison.png"
    fig.savefig(plots_dir / filename, dpi=120)
    plt.close(fig)
    return filename


def _plot_residual_hist(plt, frame: pd.DataFrame, plots_dir: Path, filename: str, dataset_label: str) -> str:
    residuals = (frame["model_min"] - frame["actual_min"]).to_numpy(dtype=np.float64)
    fig, ax = plt.subplots(figsize=(8, 4.4))
    ax.hist(residuals, bins=40, color="#1d4ed8", edgecolor="white")
    ax.axvline(0.0, color="#111827", linewidth=1.2)
    ax.set_xlabel("Residual (predicted − actual), minutes")
    ax.set_ylabel("Orders")
    ax.set_title(f"{dataset_label} residuals for {SELECTED_MODEL}")
    fig.tight_layout()
    fig.savefig(plots_dir / filename, dpi=120)
    plt.close(fig)
    return filename


def _plot_residual_vs_predicted(plt, frame: pd.DataFrame, plots_dir: Path, filename: str, dataset_label: str) -> str:
    predicted = frame["model_min"].to_numpy(dtype=np.float64)
    residual = predicted - frame["actual_min"].to_numpy(dtype=np.float64)
    fig, ax = plt.subplots(figsize=(8, 4.4))
    if len(frame) > 4000:
        rng = np.random.default_rng(42)
        index = rng.choice(len(frame), size=4000, replace=False)
        predicted = predicted[index]
        residual = residual[index]
    ax.scatter(predicted, residual, s=8, alpha=0.35, color="#1d4ed8", linewidths=0)
    ax.axhline(0.0, color="#111827", linewidth=1.0)
    ax.set_xlabel("Predicted delivery time (minutes)")
    ax.set_ylabel("Residual (predicted − actual), minutes")
    ax.set_title(f"{dataset_label}: residual against prediction")
    fig.tight_layout()
    fig.savefig(plots_dir / filename, dpi=120)
    plt.close(fig)
    return filename
