# Evaluation report

Frozen model `v1.0.0` / `catboost_tuned`. Scores below are recomputed from the Member 1 handover files. The sealed test labels were not opened.

## Metric definitions

- **MAE** is the primary metric: mean absolute error in minutes.
- **RMSE** penalises large misses more than MAE.
- **Mean residual** is mean(predicted − actual). A negative value means the quoted ETA is shorter than the delivery.
- **P90 absolute error** is the absolute error that 90% of orders fall within.
- **Under-prediction rate** is the share of orders with predicted time strictly below the actual time.
- **Improvement** is the drop in MAE relative to the training-median baseline.

Training recorded a validation MAE of 3.0012 minutes on unrounded predictions. This report recomputes 3.0012 minutes from the handover CSV, where predictions are rounded to 0.001 minutes. Use the recomputed figures when they are compared with the plots.

## Validation

75,000 validation orders.

| Model | MAE | RMSE | Mean residual | P90 abs error | Under-prediction | MAE cut vs baseline |
| --- | --- | --- | --- | --- | --- | --- |
| median_baseline | 14.3375 | 23.8036 | -5.0237 | 28.3200 | 0.5039 | — |
| linear_regression | 7.0576 | 12.2735 | -0.0199 | 14.1391 | 0.4748 | 7.2799 (50.78%) |
| catboost_tuned | 3.0012 | 4.0727 | -0.2337 | 6.0330 | 0.5034 | 11.3363 (79.07%) |

CatBoost MAE is 3.0012 minutes, 11.3363 minutes (79.07%) below the median baseline MAE of 14.3375. Mean residual is -0.2337 minutes and P90 absolute error is 6.0330 minutes. 50.3% of validation orders are under-predicted.

## Festival shift

25,000 festival-shift orders. Demand, traffic, prep overruns, and incidents are heavier than on ordinary days.

| Model | MAE | RMSE | Mean residual | P90 abs error | Under-prediction | MAE cut vs baseline |
| --- | --- | --- | --- | --- | --- | --- |
| median_baseline | 25.2698 | 38.8500 | -23.6833 | 54.6210 | 0.8581 | — |
| linear_regression | 8.1455 | 17.5809 | -3.5535 | 15.9861 | 0.5840 | 17.1243 (67.77%) |
| catboost_tuned | 4.4265 | 6.5962 | -3.1557 | 8.9491 | 0.7348 | 20.8433 (82.48%) |

CatBoost MAE moves from 3.0012 on validation to 4.4265 on the festival slice (+1.4253 minutes, +47.49%). The same model still beats the median baseline and linear regression on that slice. The loss is a change in operating conditions, which is why a model tuned only on ordinary days needs a festival check.

## What the model uses

A positive mean SHAP value is associated with a longer predicted delivery on this sample. These are associations inside the frozen model, not causes of a late order.

TreeSHAP on 1000 validation rows (seed 42). Mean absolute SHAP is the average minutes of prediction movement attributed to that feature.

| Feature | Mean |SHAP| (min) | Mean SHAP (min) |
| --- | --- | --- |
| distance_km | 10.5398 | 0.1836 |
| vehicle_type | 6.0221 | 0.0481 |
| prep_time_min | 4.5007 | 0.2449 |
| active_orders | 4.4388 | -0.2507 |
| traffic_level | 2.3311 | -0.0607 |
| weather | 2.0720 | 0.1965 |
| rider_rating | 0.8434 | 0.0248 |
| rider_avg_last_20 | 0.8274 | -0.0734 |
| is_peak_hour | 0.6805 | 0.0352 |
| is_festival | 0.2742 | -0.0541 |
| city_zone | 0.2376 | -0.0063 |
| distance_band | 0.2235 | 0.0161 |
| rider_completed_order_count | 0.1130 | 0.0148 |
| order_hour | 0.0107 | -0.0006 |
| zone_avg_prep_last_hour | 0.0105 | 0.0007 |
| day_of_week | 0.0041 | -0.0001 |
| is_weekend | 0.0000 | 0.0000 |

Permutation check: each column is shuffled and the rise in MAE is recorded. A larger rise means the model was using that column.

| Feature | MAE increase when shuffled (min) |
| --- | --- |
| distance_km | 12.4716 |
| vehicle_type | 6.0040 |
| prep_time_min | 3.9162 |
| active_orders | 3.8296 |
| traffic_level | 2.0462 |
| weather | 1.4253 |
| rider_avg_last_20 | 0.2213 |
| rider_rating | 0.2027 |
| distance_band | 0.1386 |
| is_peak_hour | 0.1002 |
| is_festival | 0.0862 |
| city_zone | 0.0607 |
| rider_completed_order_count | 0.0008 |
| is_weekend | 0.0000 |
| zone_avg_prep_last_hour | -0.0003 |
| order_hour | -0.0005 |
| day_of_week | -0.0015 |

## Reproduce

```powershell
python -m module_3_evaluation.run_evaluation
```

Inputs: `evaluation_handover/validation_predictions.csv`, `festival_predictions.csv`, the matching feature parquet files, and `artifacts/catboost_model.cbm` for SHAP. Plots (`mae_comparison.png`, `shap_mean_abs.png`, residual histograms, and operating-slice charts) and JSON summaries land in `module_3_evaluation/reports/`.
