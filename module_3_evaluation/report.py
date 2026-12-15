"""Markdown reports for metrics, error analysis, and operations."""

from __future__ import annotations

import json
from pathlib import Path

from module_3_evaluation.metrics import SELECTED_MODEL


def render_evaluation_report(payload: dict, evidence_prefix: str = "../../docs/integration/evidence") -> str:
    validation = payload["validation"]
    selected = validation["models"][SELECTED_MODEL]
    baseline = validation["models"]["median_baseline"]
    gain = validation["improvement_vs_baseline"][SELECTED_MODEL]
    sealed_receipt_path = Path("docs/integration/evidence/sealed_evaluation.json")
    receipt = None
    if sealed_receipt_path.exists():
        candidate = json.loads(sealed_receipt_path.read_text(encoding="utf-8"))
        if payload.get("model_version") == candidate.get("model_version"):
            receipt = candidate
    sealed_note = (
        "This validation/festival report did not open sealed test labels; the separately authorized final held-out score is recorded below."
        if receipt is not None
        else "The sealed test labels were not opened."
    )
    lines = [
        "# Evaluation report",
        "",
        f"Frozen model `{payload['model_version']}` / `{payload['selected_model']}`. "
        "Scores below are recomputed from the Member 1 handover files. "
        + sealed_note,
        "",
        "## Metric definitions",
        "",
        "- **MAE** is the primary metric: mean absolute error in minutes.",
        "- **RMSE** penalises large misses more than MAE.",
        "- **Mean residual** is mean(predicted − actual). A negative value means the quoted ETA is shorter than the delivery.",
        "- **P90 absolute error** is the absolute error that 90% of orders fall within.",
        "- **Under-prediction rate** is the share of orders with predicted time strictly below the actual time.",
        "- **Improvement** is the drop in MAE relative to the training-median baseline.",
        "",
        _rounding_note(payload),
        "",
        "## Validation",
        "",
        f"{validation['n_rows']:,} validation orders.",
        "",
        _model_table(validation),
        "",
        (
            f"CatBoost MAE is {selected['mae']:.4f} minutes, "
            f"{gain['mae_reduction_min']:.4f} minutes ({gain['mae_reduction_pct']:.2f}%) "
            f"below the median baseline MAE of {baseline['mae']:.4f}. "
            f"Mean residual is {selected['mean_residual']:.4f} minutes and "
            f"P90 absolute error is {selected['p90_abs_error']:.4f} minutes. "
            f"{selected['underprediction_rate'] * 100:.1f}% of validation orders are under-predicted."
        ),
        "",
        "## Festival shift",
        "",
        _festival_section(payload),
        "",
        "## What the model uses",
        "",
        _explain_section(payload),
        "",
        "## Reproduce",
        "",
        "```powershell",
        "python -m module_3_evaluation.run_evaluation",
        "```",
        "",
        "Inputs: `evaluation_handover/validation_predictions.csv`, "
        "`festival_predictions.csv`, the matching feature parquet files, and "
        "`artifacts/catboost_model.cbm` for SHAP. "
        "Plots (`mae_comparison.png`, `shap_mean_abs.png`, residual histograms, and operating-slice charts) "
        "and JSON summaries land in `module_3_evaluation/reports/`.",
        "",
    ]
    if receipt is not None:
        lines.extend([
            "## Final sealed-test evaluation",
            "",
            (
                f"Final authorized held-out score: {receipt['sample_count']:,} orders, "
                f"baseline MAE {receipt['baseline_mae_min']:.4f} minutes (`{receipt['baseline_mae_min']:.10f}`), "
                f"CatBoost MAE {receipt['catboost_mae_min']:.4f} minutes (`{receipt['catboost_mae_min']:.10f}`), "
                f"improvement {receipt['improvement_over_baseline_pct']:.2f}% (`{receipt['improvement_over_baseline_pct']:.8f}%`). "
                "Model/predictions remain unchanged; labels were opened only by the separate guarded evaluator after a committed freeze, never for tuning. "
                f"See [sealed evaluation receipt]({evidence_prefix}/sealed_evaluation.json) and [pre-access freeze]({evidence_prefix}/sealed_evaluation_freeze.json). "
                "To reproduce without overwriting receipts after generating data: `python -m scripts.final_sealed_evaluation --reproduce`."
            ),
            "",
        ])
    return "\n".join(lines).rstrip() + "\n"


def render_error_analysis(payload: dict) -> str:
    validation = payload["validation"]["models"][SELECTED_MODEL]
    residual = payload["validation_residuals"]
    lines = [
        "# Error analysis",
        "",
        "This note describes where the frozen CatBoost ETA misses. "
        "It uses the validation handover and the festival-shift slice. "
        "It does not use the sealed test.",
        "",
        "## Residual shape on validation",
        "",
        (
            f"Mean residual {residual['mean_residual']:.4f} minutes, "
            f"median residual {residual['median_residual']:.4f} minutes. "
            f"{residual['share_underpredicted'] * 100:.1f}% of orders are quoted a time shorter than the outcome. "
            f"{residual['share_abs_error_over_10'] * 100:.1f}% miss by more than 10 minutes. "
            f"The 90th percentile absolute error is {validation['p90_abs_error']:.4f} minutes, "
            f"against an MAE of {validation['mae']:.4f}. The typical order is much closer than the tail."
        ),
        "",
        "Plots: `mae_comparison.png`, `residual_hist_validation.png`, `residual_vs_predicted_validation.png`.",
        "",
        "## Conditions with worse error",
        "",
        (
            "A condition is listed when it has at least 100 orders and its MAE is 15% or more above "
            "the dataset MAE, its P90 absolute error is 25% or more above the dataset P90, or its "
            "under-prediction rate is at least 8 percentage points higher."
        ),
        "",
        _unreliable_section(payload.get("validation_slices"), "Validation"),
        "",
        _slice_tables(payload.get("validation_slices")),
        "",
        "## Festival-shift errors",
        "",
        _festival_error_section(payload),
        "",
        _unreliable_section(payload.get("festival_slices"), "Festival shift"),
        "",
        _slice_tables(payload.get("festival_slices")),
        "",
    ]
    return "\n".join(lines).rstrip() + "\n"


def render_recommendations(payload: dict) -> str:
    validation = payload["validation"]
    selected = validation["models"][SELECTED_MODEL]
    baseline = validation["models"]["median_baseline"]
    gain = validation["improvement_vs_baseline"][SELECTED_MODEL]
    lines = [
        "# Operations recommendations",
        "",
        "Prepared for the dispatch team from the frozen CatBoost model "
        f"(`{payload['model_version']}`). Figures are minutes of delivery time.",
        "",
        "## Use the tuned model, and show the tail",
        "",
        (
            f"Quote the CatBoost ETA. On validation it is off by {selected['mae']:.2f} minutes on average, "
            f"compared with {baseline['mae']:.2f} minutes if the app quotes the historical median "
            f"({gain['mae_reduction_pct']:.1f}% lower MAE). "
            f"Linear regression sits in between at "
            f"{validation['models']['linear_regression']['mae']:.2f} minutes MAE, so it is a fallback "
            f"if CatBoost cannot be served, and it is a weaker customer promise."
        ),
        "",
        (
            f"The average hides a tail. One in ten validation orders is off by at least "
            f"{selected['p90_abs_error']:.2f} minutes, and "
            f"{selected['underprediction_rate'] * 100:.1f}% are promised a time that is too short. "
            "Show a window, not a single minute. A practical validation window is the point prediction "
            f"plus about {selected['p90_abs_error']:.1f} minutes on the late side when the order matches "
            "a high-error condition below."
        ),
        "",
        "## Festival season",
        "",
        _festival_recommendation(payload),
        "",
        "## Watch these operating conditions",
        "",
        _condition_recommendations(payload),
        "",
        "## How to read the driver list",
        "",
        _driver_recommendation(payload),
        "",
        "## Limits of this note",
        "",
        "The orders are synthetic, with relationships documented in DATA.md. "
        "A pattern here is a property of that generator and of this model. "
        "Confirm it on live orders before changing rider pay or restaurant SLAs. "
        "This review did not tune anything on the sealed test.",
        "",
    ]
    return "\n".join(lines).rstrip() + "\n"


def _rounding_note(payload: dict) -> str:
    recorded = (payload.get("training_metadata") or {}).get("validation_comparison", {})
    recorded_selected = recorded.get(SELECTED_MODEL) or {}
    if "mae" not in recorded_selected:
        return (
            "Handover predictions are stored to 0.001 minutes. "
            "Metrics here are computed from those rounded values."
        )
    recomputed = payload["validation"]["models"][SELECTED_MODEL]["mae"]
    return (
        f"Training recorded a validation MAE of {recorded_selected['mae']} minutes on unrounded predictions. "
        f"This report recomputes {recomputed} minutes from the handover CSV, where predictions are rounded "
        "to 0.001 minutes. Use the recomputed figures when they are compared with the plots."
    )


def _model_table(summary: dict) -> str:
    headers = ["Model", "MAE", "RMSE", "Mean residual", "P90 abs error", "Under-prediction", "MAE cut vs baseline"]
    rows = []
    for name, metrics in summary["models"].items():
        if name == "median_baseline":
            cut = "—"
        else:
            gain = summary["improvement_vs_baseline"][name]
            cut = f"{gain['mae_reduction_min']:.4f} ({gain['mae_reduction_pct']:.2f}%)"
        rows.append([
            name,
            f"{metrics['mae']:.4f}",
            f"{metrics['rmse']:.4f}",
            f"{metrics['mean_residual']:.4f}",
            f"{metrics['p90_abs_error']:.4f}",
            f"{metrics['underprediction_rate']:.4f}",
            cut,
        ])
    return _markdown_table(headers, rows)


def _festival_section(payload: dict) -> str:
    festival = payload.get("festival")
    degradation = payload.get("degradation")
    if not festival or not degradation:
        return "No festival-shift prediction file was in the handover, so this shift was not scored."
    shift = degradation[SELECTED_MODEL]
    return "\n".join([
        f"{festival['n_rows']:,} festival-shift orders. Demand, traffic, prep overruns, and incidents are heavier than on ordinary days.",
        "",
        _model_table(festival),
        "",
        (
            f"CatBoost MAE moves from {shift['validation_mae']:.4f} on validation to "
            f"{shift['festival_mae']:.4f} on the festival slice "
            f"({shift['mae_increase_min']:+.4f} minutes, {shift['mae_increase_pct']:+.2f}%). "
            "The same model still beats the median baseline and linear regression on that slice. "
            "The loss is a change in operating conditions, which is why a model tuned only on ordinary days needs a festival check."
        ),
    ])


def _explain_section(payload: dict) -> str:
    explain = payload.get("explainability") or {}
    if not explain.get("computed"):
        reason = explain.get("reason", "SHAP was not computed.")
        return reason
    lines = [
        explain["interpretation"],
        "",
        (
            f"TreeSHAP on {explain['sample_size']} validation rows (seed {explain['seed']}). "
            "Mean absolute SHAP is the average minutes of prediction movement attributed to that feature."
        ),
        "",
        _markdown_table(
            ["Feature", "Mean |SHAP| (min)", "Mean SHAP (min)"],
            [
                [row["feature"], f"{row['mean_abs_shap']:.4f}", f"{row['mean_shap']:.4f}"]
                for row in explain["features"]
            ],
        ),
        "",
        "Permutation check: each column is shuffled and the rise in MAE is recorded. A larger rise means the model was using that column.",
        "",
        _markdown_table(
            ["Feature", "MAE increase when shuffled (min)"],
            [
                [row["feature"], f"{row['mae_increase_min']:.4f}"]
                for row in explain.get("permutation", [])
            ],
        ),
    ]
    return "\n".join(lines)


def _unreliable_section(slice_report: dict | None, title: str) -> str:
    if not slice_report:
        return f"### {title}\n\nSlice features were not available."
    rows = slice_report.get("unreliable_conditions") or []
    if not rows:
        return (
            f"### {title}\n\n"
            "No slice with at least 100 orders crossed the error thresholds. "
            "Remaining risk is the overall tail rather than one operating pocket."
        )
    lines = [f"### {title}", ""]
    for row in rows:
        reason_text = "; ".join(row["reasons"])
        lines.append(
            f"- **{row['condition']}: {row['level']}** (n={row['n']}). "
            f"MAE {row['mae']:.2f} min, P90 {row['p90_abs_error']:.2f} min, "
            f"mean residual {row['mean_residual']:.2f} min, "
            f"under-prediction {row['underprediction_rate'] * 100:.1f}%. {reason_text}."
        )
    return "\n".join(lines)


def _slice_tables(slice_report: dict | None) -> str:
    if not slice_report:
        return ""
    blocks = []
    for entry in slice_report.get("slices", []):
        blocks.append(f"### {entry['label']}")
        blocks.append("")
        blocks.append(_markdown_table(
            ["Level", "Orders", "MAE", "RMSE", "Mean residual", "P90", "Under-prediction"],
            [
                [
                    row["level"],
                    row["n"],
                    f"{row['mae']:.4f}",
                    f"{row['rmse']:.4f}",
                    f"{row['mean_residual']:.4f}",
                    f"{row['p90_abs_error']:.4f}",
                    f"{row['underprediction_rate']:.4f}",
                ]
                for row in entry["rows"]
            ],
        ))
        blocks.append("")
    return "\n".join(blocks).rstrip()


def _festival_error_section(payload: dict) -> str:
    festival = payload.get("festival")
    degradation = payload.get("degradation")
    if not festival or not degradation:
        return "Festival predictions were not in the handover."
    shift = degradation[SELECTED_MODEL]
    selected = festival["models"][SELECTED_MODEL]
    return (
        f"Festival-shift MAE is {shift['festival_mae']:.4f} minutes "
        f"({shift['mae_increase_min']:+.4f} versus validation). "
        f"Mean residual on that slice is {selected['mean_residual']:.4f} minutes and "
        f"P90 absolute error is {selected['p90_abs_error']:.4f} minutes. "
        f"Under-prediction rate is {selected['underprediction_rate'] * 100:.1f}%."
    )


def _festival_recommendation(payload: dict) -> str:
    degradation = payload.get("degradation")
    festival = payload.get("festival")
    if not degradation or not festival:
        return "Festival predictions were not available, so no festival buffer is recommended from this run."
    shift = degradation[SELECTED_MODEL]
    selected = festival["models"][SELECTED_MODEL]
    extra = max(shift["mae_increase_min"], 0.0)
    return (
        f"On festival-shift orders the same frozen model is off by {shift['festival_mae']:.2f} minutes MAE, "
        f"{extra:.2f} minutes worse than its validation MAE of {shift['validation_mae']:.2f}. "
        f"Keep serving CatBoost. Widen the customer window by about {extra:.1f} minutes during festival weeks, "
        f"and treat {selected['p90_abs_error']:.1f} minutes as the late-side cushion for the noisiest festival orders. "
        "Staff the severe-traffic and storm slots first. Those are the cells where prep, batching, and incidents stack."
    )


def _condition_recommendations(payload: dict) -> str:
    rows = (payload.get("validation_slices") or {}).get("unreliable_conditions") or []
    festival_rows = (payload.get("festival_slices") or {}).get("unreliable_conditions") or []
    if not rows and not festival_rows:
        selected = payload["validation"]["models"][SELECTED_MODEL]
        return (
            "No large pocket of orders is much worse than the average. "
            f"Hold the promise to the overall P90 of {selected['p90_abs_error']:.2f} minutes "
            "rather than building a special rule for one traffic or weather cell."
        )
    lines = []
    for row in rows[:5]:
        magnitude = any(reason.startswith("MAE") or reason.startswith("P90") for reason in row["reasons"])
        if row["mean_residual"] < -0.5:
            direction = "The quote runs short, so customers wait past the promise."
        elif row["mean_residual"] > 0.5 and magnitude:
            direction = "The quote runs long, so the app looks slower than the trip actually is."
        elif magnitude:
            direction = "Average absolute error is higher here than on the full validation set."
        else:
            direction = "Average absolute error is not the problem; short quotes are more common in this cell."
        lines.append(
            f"- **{row['condition']}: {row['level']}.** MAE {row['mae']:.2f} minutes on {row['n']} validation orders. "
            f"{direction} For this cell, pad the displayed upper bound toward the slice P90 of {row['p90_abs_error']:.1f} minutes."
        )
    if festival_rows:
        for top in festival_rows[:3]:
            lines.append(
                f"- **Festival, {top['condition']}: {top['level']}.** "
                f"MAE {top['mae']:.2f} minutes (P90 {top['p90_abs_error']:.1f} min, n={top['n']}). "
                "Add buffer and dispatch capacity to this slice rather than applying a blanket delay to short urban trips."
            )
    return "\n".join(lines)


def _driver_recommendation(payload: dict) -> str:
    explain = payload.get("explainability") or {}
    if not explain.get("computed"):
        return (
            "The feature-driver list needs the saved CatBoost file (`artifacts/catboost_model.cbm`). "
            "Until that file is present, change staffing from the error tables above, which do not need the binary. "
            + explain.get("reason", "")
        ).strip()
    top = explain["features"][:5]
    names = ", ".join(f"{row['feature']} ({row['mean_abs_shap']:.2f} min)" for row in top)
    perm_top = (explain.get("permutation") or [{}])[0].get("feature", "n/a")
    return (
        f"On a {explain['sample_size']}-order validation sample, the prediction moves most with: {names}. "
        "A positive mean SHAP value lines up with a longer predicted ETA. "
        f"Shuffling features agrees that `{perm_top}` is among the inputs the model actually uses. "
        "Tell the operations team these are associations inside the model. "
        "They are not proof that changing one input by itself will cut lateness by that many minutes."
    )


def _markdown_table(headers: list[str], rows: list[list]) -> str:
    head = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join([head, rule, *body])
