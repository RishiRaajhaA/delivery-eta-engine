"""Reproducible entry point for Member 3 evaluation.

Reads the prepared handover, writes metrics, plots, and the operations note.
Does not train a model and does not read sealed test labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from pathlib import Path

import pandas as pd
import numpy as np

from module_3_evaluation.explainability import explain_validation_sample, load_catboost_model
from module_3_evaluation.metrics import evaluate_prediction_frame, load_predictions
from module_3_evaluation.report import (
    render_error_analysis,
    render_evaluation_report,
    render_recommendations,
)
from module_3_evaluation.residual_analysis import (
    summarize_residuals,
    write_comparison_and_residual_plots,
    write_importance_plot,
    write_slice_plot,
)
from module_3_evaluation.robustness import (
    attach_operating_columns,
    build_slice_report,
    festival_degradation,
)

logger = logging.getLogger("module_3_evaluation")

DEFAULT_HANDOVER = Path("evaluation_handover")
DEFAULT_ARTIFACTS = Path("artifacts")
DEFAULT_OUTPUT = Path("module_3_evaluation") / "reports"
DEFAULT_DOCS = Path("docs")


def run_evaluation(
    handover_dir: Path = DEFAULT_HANDOVER,
    artifact_dir: Path = DEFAULT_ARTIFACTS,
    output_dir: Path = DEFAULT_OUTPUT,
    docs_dir: Path | None = DEFAULT_DOCS,
    shap_sample: int = 1000,
    permutation_repeats: int = 3,
    seed: int = 42,
) -> dict:
    """Score the frozen handover and write the report bundle."""
    validation_path = handover_dir / "validation_predictions.csv"
    if not validation_path.exists():
        raise FileNotFoundError(
            f"Missing {validation_path}. Generate it with `python -m module_1_ml.models.train` "
            "after the seeded split exists. This module does not rebuild raw orders."
        )

    validation = load_predictions(validation_path)
    festival_path = handover_dir / "festival_predictions.csv"
    festival = load_predictions(festival_path) if festival_path.exists() else None
    validation_features = _read_parquet(handover_dir / "validation_features.parquet")
    festival_features = _read_parquet(handover_dir / "festival_features.parquet")
    metadata = _read_json(handover_dir / "model_metadata.json")
    feature_defs = _read_json(handover_dir / "feature_definitions.json")
    provenance = verify_model_predictions(artifact_dir, metadata, validation, validation_features)
    if festival is not None:
        verify_model_predictions(artifact_dir, metadata, festival, festival_features)

    validation_summary = evaluate_prediction_frame(validation, "validation")
    festival_summary = evaluate_prediction_frame(festival, "festival_shift") if festival is not None else None
    degradation = (
        festival_degradation(validation_summary, festival_summary) if festival_summary is not None else None
    )
    validation_slices = build_slice_report(
        attach_operating_columns(validation, validation_features),
        "validation",
    )
    festival_slices = None
    if festival is not None:
        festival_slices = build_slice_report(
            attach_operating_columns(festival, festival_features),
            "festival_shift",
        )

    explainability = _explain(
        artifact_dir=artifact_dir,
        validation=validation,
        validation_features=validation_features,
        feature_defs=feature_defs,
        shap_sample=shap_sample,
        permutation_repeats=permutation_repeats,
        seed=seed,
    )

    payload = {
        "model_version": (metadata or {}).get("model_version", "unknown"),
        "selected_model": (metadata or {}).get("selected_model", "catboost_tuned"),
        "seed": seed,
        "validation": validation_summary,
        "festival": festival_summary,
        "degradation": degradation,
        "validation_residuals": summarize_residuals(validation),
        "validation_slices": validation_slices,
        "festival_slices": festival_slices,
        "explainability": explainability,
        "training_metadata": metadata,
        "provenance": provenance,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    plots_dir = output_dir / "plots"
    plot_names = write_comparison_and_residual_plots(
        validation,
        festival,
        validation_summary,
        festival_summary,
        plots_dir,
    )
    plot_names.extend(_slice_plots(validation_slices, plots_dir, "validation"))
    if festival_slices is not None:
        plot_names.extend(_slice_plots(festival_slices, plots_dir, "festival"))
    importance = write_importance_plot(
        explainability.get("features") or [],
        "mean_abs_shap",
        "Mean absolute SHAP on the validation sample",
        "shap_mean_abs.png",
        plots_dir,
    )
    if importance:
        plot_names.append(importance)
    payload["plots"] = plot_names

    _write_json(output_dir / "metrics.json", {
        "model_version": payload["model_version"],
        "selected_model": payload["selected_model"],
        "validation": validation_summary,
        "festival": festival_summary,
        "degradation": degradation,
        "validation_residuals": payload["validation_residuals"],
        "provenance": provenance,
    })
    _write_json(output_dir / "robustness.json", {
        "validation": validation_slices,
        "festival": festival_slices,
    })
    _write_json(output_dir / "explainability.json", explainability)
    (output_dir / "evaluation_report.md").write_text(
        render_evaluation_report(payload, evidence_prefix="../../docs/integration/evidence"), encoding="utf-8"
    )
    (output_dir / "error_analysis.md").write_text(render_error_analysis(payload), encoding="utf-8")
    (output_dir / "recommendations.md").write_text(render_recommendations(payload), encoding="utf-8")

    if docs_dir is not None:
        docs_dir.mkdir(parents=True, exist_ok=True)
        provenance = (
            "Generated by `python -m module_3_evaluation.run_evaluation`. "
            "Regenerate this file from the handover rather than editing numbers by hand.\n\n"
        )
        (docs_dir / "evaluation.md").write_text(
            provenance + render_evaluation_report(payload, evidence_prefix="integration/evidence"), encoding="utf-8"
        )
        (docs_dir / "error_analysis.md").write_text(provenance + render_error_analysis(payload), encoding="utf-8")
        (docs_dir / "recommendations.md").write_text(provenance + render_recommendations(payload), encoding="utf-8")

    selected = validation_summary["models"]["catboost_tuned"]
    logger.info(
        "Validation CatBoost MAE %.4f min on %s orders. Reports written to %s",
        selected["mae"],
        validation_summary["n_rows"],
        output_dir,
    )
    return payload


def verify_model_predictions(artifact_dir, metadata, predictions, features):
    """Bind report claims to the actual binary and ID-aligned rounded predictions."""
    binary = artifact_dir / 'catboost_model.cbm'
    if not binary.exists():
        return {'verified': False, 'reason': 'Model binary absent; supplied predictions only'}
    original = _read_json(artifact_dir / 'model_metadata.json')
    if not metadata or not original or metadata != original:
        raise ValueError('Artifact and handover model metadata differ')
    if metadata.get('selected_model') != 'catboost_tuned':
        raise ValueError('Unsupported selected model')
    if features is None or features.order_id.isna().any() or features.order_id.duplicated().any():
        raise ValueError('Unique non-null feature IDs required for model verification')
    if set(features.order_id) != set(predictions.order_id):
        raise ValueError('Prediction and feature order IDs differ')
    aligned = features.set_index('order_id').loc[predictions.order_id].reset_index()
    if 'actual_delivery_time_min' not in aligned or not np.array_equal(
            aligned.actual_delivery_time_min.to_numpy(), predictions.actual_min.to_numpy()):
        raise ValueError('Prediction ground truth differs from prepared features')
    model = load_catboost_model(artifact_dir)
    if model is None:
        raise ValueError('Model state is missing')
    if not np.allclose(model.predict(aligned), predictions.model_min, atol=0.000501, rtol=0):
        raise ValueError('Saved model predictions differ from handover')
    files = ['catboost_model.cbm', 'catboost_state.json', 'model_metadata.json']
    return {'verified': True, 'model_version': metadata['model_version'],
            'rows': len(predictions), 'artifact_sha256': {
                name: hashlib.sha256((artifact_dir / name).read_bytes()).hexdigest() for name in files}}


def _explain(
    artifact_dir: Path,
    validation: pd.DataFrame,
    validation_features: pd.DataFrame | None,
    feature_defs: dict | None,
    shap_sample: int,
    permutation_repeats: int,
    seed: int,
) -> dict:
    model = load_catboost_model(artifact_dir)
    if model is None:
        return {
            "computed": False,
            "reason": (
                "SHAP was skipped because `artifacts/catboost_model.cbm` or "
                "`artifacts/catboost_state.json` is missing. "
                "Run `python -m module_1_ml.models.train` to export the frozen model. "
                "Metrics and slice tables do not need that file."
            ),
        }
    if validation_features is None:
        return {
            "computed": False,
            "reason": "SHAP was skipped because validation_features.parquet is missing.",
        }
    feature_names = list((feature_defs or {}).get("all_model_features") or [])
    if not feature_names:
        from module_1_ml.features.preprocess import ALL_MODEL_FEATURES

        feature_names = list(ALL_MODEL_FEATURES)
    missing = [column for column in feature_names if column not in validation_features.columns]
    if missing:
        return {
            "computed": False,
            "reason": f"SHAP was skipped because validation features lack columns: {missing}",
        }

    joined = validation.loc[:, ["order_id", "actual_min"]].merge(
        validation_features.loc[:, ["order_id", *feature_names]],
        on="order_id",
        how="inner",
    )
    logger.info("Computing TreeSHAP and permutation importance on %s validation rows.", min(shap_sample, len(joined)))
    return explain_validation_sample(
        model,
        joined,
        feature_names,
        sample_size=shap_sample,
        seed=seed,
        n_repeats=permutation_repeats,
    )


def _slice_plots(slice_report: dict, plots_dir: Path, prefix: str) -> list[str]:
    wanted = {
        "traffic_level": "Traffic",
        "weather": "Weather",
        "peak_period": "Peak period",
    }
    saved = []
    for entry in slice_report.get("slices", []):
        if entry["column"] not in wanted:
            continue
        name = write_slice_plot(
            entry["rows"],
            f"{prefix}: CatBoost MAE by {entry['label'].lower()}",
            f"{prefix}_{entry['column']}_mae.png",
            plots_dir,
        )
        if name:
            saved.append(name)
    return saved


def _read_parquet(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        logger.info("Optional handover file absent: %s", path)
        return None
    return pd.read_parquet(path)


def _read_json(path: Path) -> dict | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _write_json(path: Path, payload: dict) -> None:
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Evaluate the frozen delivery-time model.")
    parser.add_argument("--handover-dir", type=Path, default=DEFAULT_HANDOVER)
    parser.add_argument("--artifact-dir", type=Path, default=DEFAULT_ARTIFACTS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--docs-dir", type=Path, default=DEFAULT_DOCS)
    parser.add_argument("--shap-sample", type=int, default=1000)
    parser.add_argument("--permutation-repeats", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    run_evaluation(
        handover_dir=args.handover_dir,
        artifact_dir=args.artifact_dir,
        output_dir=args.output_dir,
        docs_dir=args.docs_dir,
        shap_sample=args.shap_sample,
        permutation_repeats=args.permutation_repeats,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
