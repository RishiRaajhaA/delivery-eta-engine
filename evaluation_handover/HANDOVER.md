# Evaluation Handover Package (Member 1 → Member 3)

## Package Contents
- `validation_features.parquet` — 75,000 validation rows with all model features (`contracts/feature_spec.json`) and `actual_delivery_time_min`.
- `validation_predictions.csv` — Evaluation CSV (`order_id, actual_min, baseline_min, linear_min, model_min, traffic_level, weather, is_festival`).
- `festival_features.parquet` — 25,000 festival-shift rows with model features and `actual_delivery_time_min`.
- `festival_predictions.csv` — Evaluation CSV on the festival-shift slice.
- `feature_definitions.json` & `model_metadata.json` — Frozen `v1.0.0` metadata, CatBoost tuning trials, and metrics summary.

## Frozen Model Loading & Inference
Artifacts are stored in `artifacts/` (`catboost_model.cbm`, `catboost_state.json`, `linear_regression.joblib`, `baseline.joblib`, `model_metadata.json`):

```python
from module_1_ml.inference.predict import predict_delivery_time
from module_1_ml.models.catboost_model import CatBoostDeliveryModel

model = CatBoostDeliveryModel.load("artifacts/catboost_model.cbm", "artifacts/catboost_state.json")
pred_min = predict_delivery_time(order_dict, model_type="catboost")
```

## Regeneration Command
```bash
python -m module_1_ml.models.train
```
*(Sealed test evaluation `--run-sealed-test` is reserved until final model freeze after Member 2 SQL integration.)*
