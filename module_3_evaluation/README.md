# Member 3 — Performance and reliability

Owner: VIGNESVARAN.

This module scores the frozen model. It does not retrain it, does not change Member 1 features, and does not read sealed test labels.

## What it produces

From `evaluation_handover/`:

- MAE, RMSE, mean residual (predicted − actual), 90th-percentile absolute error, and improvement over the median baseline
- The same scores on the festival-shift slice, plus the degradation versus validation
- Residual and model-comparison plots
- Error by traffic, weather, peak period, vehicle, zone, distance, active orders, and rider cold start
- TreeSHAP and permutation importance on a 1,000-row validation sample when `artifacts/catboost_model.cbm` is present
- An evaluation report, an error analysis, and a one-page operations note

## Run

From the repository root, after Member 1 has exported the handover:

```powershell
python -m module_3_evaluation.run_evaluation
```

```powershell
python -m pytest module_3_evaluation/tests -v
```

Reports are written to `module_3_evaluation/reports/` and copied to `docs/evaluation.md`, `docs/error_analysis.md`, and `docs/recommendations.md`.

SHAP uses CatBoost TreeSHAP (`ShapValues`) on the saved model. The `shap` package is not required. If the `.cbm` file is missing, metrics and slice tables still run and the report says the driver list was skipped.

## Handover this module expects

| File | Role |
|---|---|
| `evaluation_handover/validation_predictions.csv` | `order_id`, `actual_min`, `baseline_min`, `linear_min`, `model_min`, `traffic_level`, `weather`, `is_festival` |
| `evaluation_handover/festival_predictions.csv` | Same columns on the festival-shift slice |
| `evaluation_handover/validation_features.parquet` | Model features plus `order_id` for peak, vehicle, and distance slices |
| `evaluation_handover/festival_features.parquet` | Same columns for the festival slice |
| `evaluation_handover/model_metadata.json` | Frozen version and the training-time metrics, shown beside the recomputed ones |
| `artifacts/catboost_model.cbm` | Frozen model, used only for SHAP and permutation importance |

Prediction files are rounded to 0.001 minutes, so recomputed MAE can differ in the fourth decimal from `model_metadata.json`. The report states both.

## Reading the residual

Residual = predicted minutes − actual minutes. Negative means the customer was promised a shorter wait than they got.
