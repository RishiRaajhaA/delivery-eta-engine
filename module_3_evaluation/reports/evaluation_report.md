# Evaluation report

Frozen model `v1.0.0-integration.1` / `catboost_tuned`. Scores below are recomputed from the Member 1 handover files. This validation/festival report did not open sealed test labels; the separately authorized final held-out score is recorded below.

## Metric definitions

- **MAE** is the primary metric: mean absolute error in minutes.
- **RMSE** penalises large misses more than MAE.
- **Mean residual** is mean(predicted − actual). A negative value means the quoted ETA is shorter than the delivery.
- **P90 absolute error** is the absolute error that 90% of orders fall within.
- **Under-prediction rate** is the share of orders with predicted time strictly below the actual time.
- **Improvement** is the drop in MAE relative to the training-median baseline.

Training recorded a validation MAE of 3.0025 minutes on unrounded predictions. This report recomputes 3.0025 minutes from the handover CSV, where predictions are rounded to 0.001 minutes. Use the recomputed figures when they are compared with the plots.

## Validation

75,000 validation orders.

| Model | MAE | RMSE | Mean residual | P90 abs error | Under-prediction | MAE cut vs baseline |
| --- | --- | --- | --- | --- | --- | --- |
| median_baseline | 14.3375 | 23.8036 | -5.0237 | 28.3200 | 0.5039 | — |
| linear_regression | 7.0576 | 12.2735 | -0.0199 | 14.1391 | 0.4748 | 7.2799 (50.78%) |
| catboost_tuned | 3.0025 | 4.0827 | -0.1989 | 6.0440 | 0.4996 | 11.3350 (79.06%) |

CatBoost MAE is 3.0025 minutes, 11.3350 minutes (79.06%) below the median baseline MAE of 14.3375. Mean residual is -0.1989 minutes and P90 absolute error is 6.0440 minutes. 50.0% of validation orders are under-predicted.

## Festival shift

25,000 festival-shift orders. Demand, traffic, prep overruns, and incidents are heavier than on ordinary days.

| Model | MAE | RMSE | Mean residual | P90 abs error | Under-prediction | MAE cut vs baseline |
| --- | --- | --- | --- | --- | --- | --- |
| median_baseline | 25.2698 | 38.8500 | -23.6833 | 54.6210 | 0.8581 | — |
| linear_regression | 8.2466 | 17.7451 | -4.0456 | 16.0112 | 0.6101 | 17.0232 (67.37%) |
| catboost_tuned | 4.6529 | 6.8372 | -3.5108 | 9.4140 | 0.7566 | 20.6169 (81.59%) |

CatBoost MAE moves from 3.0025 on validation to 4.6529 on the festival slice (+1.6504 minutes, +54.97%). The same model still beats the median baseline and linear regression on that slice. The loss is a change in operating conditions, which is why a model tuned only on ordinary days needs a festival check.

## What the model uses

A positive mean SHAP value is associated with a longer predicted delivery on this sample. These are associations inside the frozen model, not causes of a late order.

TreeSHAP on 1000 validation rows (seed 42). Mean absolute SHAP is the average minutes of prediction movement attributed to that feature.

| Feature | Mean |SHAP| (min) | Mean SHAP (min) |
| --- | --- | --- |
| distance_km | 10.3900 | 0.2428 |
| vehicle_type | 6.1583 | 0.0219 |
| prep_time_min | 4.5111 | 0.2249 |
| active_orders | 4.4367 | -0.2409 |
| traffic_level | 2.4186 | -0.0246 |
| weather | 2.1412 | 0.1995 |
| rider_rating | 0.8482 | 0.0282 |
| rider_avg_last_20 | 0.8416 | -0.0723 |
| is_peak_hour | 0.6771 | 0.0345 |
| distance_band | 0.3542 | -0.0443 |
| city_zone | 0.2899 | 0.0118 |
| is_festival | 0.2792 | -0.0544 |
| rider_completed_order_count | 0.0672 | 0.0500 |
| order_hour | 0.0068 | -0.0004 |
| zone_avg_prep_last_hour | 0.0051 | -0.0000 |
| day_of_week | 0.0029 | -0.0002 |
| is_weekend | 0.0005 | 0.0000 |

Permutation check: each column is shuffled and the rise in MAE is recorded. A larger rise means the model was using that column.

| Feature | MAE increase when shuffled (min) |
| --- | --- |
| distance_km | 12.1930 |
| vehicle_type | 6.0441 |
| prep_time_min | 3.9356 |
| active_orders | 3.8210 |
| traffic_level | 2.0561 |
| weather | 1.4569 |
| distance_band | 0.3265 |
| rider_rating | 0.2231 |
| rider_avg_last_20 | 0.2217 |
| is_peak_hour | 0.1244 |
| is_festival | 0.0898 |
| city_zone | 0.0673 |
| rider_completed_order_count | 0.0012 |
| is_weekend | 0.0000 |
| day_of_week | -0.0009 |
| order_hour | -0.0012 |
| zone_avg_prep_last_hour | -0.0012 |

## Reproduce

```powershell
python -m module_3_evaluation.run_evaluation
```

Inputs: `evaluation_handover/validation_predictions.csv`, `festival_predictions.csv`, the matching feature parquet files, and `artifacts/catboost_model.cbm` for SHAP. Plots (`mae_comparison.png`, `shap_mean_abs.png`, residual histograms, and operating-slice charts) and JSON summaries land in `module_3_evaluation/reports/`.

## Final sealed-test evaluation

Final authorized held-out score: 75,000 orders, baseline MAE 13.5573 minutes (`13.5572969333`), CatBoost MAE 3.0049 minutes (`3.0048943867`), improvement 77.84% (`77.83559362%`). Model/predictions remain unchanged; labels were opened only by the separate guarded evaluator after a committed freeze, never for tuning. See [sealed evaluation receipt](../../docs/integration/evidence/sealed_evaluation.json) and [pre-access freeze](../../docs/integration/evidence/sealed_evaluation_freeze.json). To reproduce without overwriting receipts after generating data: `python -m scripts.final_sealed_evaluation --reproduce`.
