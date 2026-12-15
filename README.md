# Delivery ETA Engine (`delivery-eta-engine`)

Food delivery duration prediction system for **ValueHealth AI · Track B (Food Delivery Time Prediction)**.

> **Current Repository Scope:** Member 1 (`RishiRaajhaA`) — predictive intelligence (`contracts/`, `module_1_ml/`, `DATA.md`, `evaluation_handover/`). Member 3 (VIGNESVARAN) — evaluation, explainability, and the operations note (`module_3_evaluation/`, `docs/evaluation.md`, `docs/error_analysis.md`, `docs/recommendations.md`). Infrastructure, PostgreSQL, and the API (Member 2) are still to be merged.

---

## 1. Member 1 Scope & Ownership (`RishiRaajhaA`)

| Component | Path | Responsibility |
|---|---|---|
| Shared Data & Feature Contracts | [contracts/](contracts/README.md) | Raw `orders` schema ([schema.json](contracts/schema.json)), feature rules ([feature_spec.json](contracts/feature_spec.json)), and sealed chronological split manifest ([split_manifest.json](contracts/split_manifest.json)) |
| Synthetic Data & Validation | [module_1_ml/data/](module_1_ml/data/generate_data.py) | Seeded 500,000-row order generator (`generate_data.py`), 1,000-row integration sample, schema/temporal validator (`validate_data.py`), 70/15/15 sealed splitter (`split_data.py`), and 25,000-row festival-shift generator (`generate_festival_data.py`) |
| Feature Engineering & Preprocessing | [module_1_ml/features/preprocess.py](module_1_ml/features/preprocess.py) | `Asia/Kolkata` local calendar features, `distance_band`, leakage-free UTC historical reference features (`completion_timestamp < order_timestamp`, `rider_avg_last_20` sorted by `order_timestamp DESC, order_id DESC`), and train-only imputers/encoders |
| Model Training & Selection | [module_1_ml/models/](module_1_ml/models/train.py) | Median baseline (`baseline.py`), Ridge Linear Regression (`linear_regression.py`), tuned CatBoost Regressor (`catboost_model.py`), and handover exporter (`train.py`) |
| Inference Contract | [module_1_ml/inference/predict.py](module_1_ml/inference/predict.py) | Stable `predict_delivery_time(features, model_type="catboost")` entrypoint with input validation and train-only cold-start imputation |
| Automated Tests | [module_1_ml/tests/](module_1_ml/tests/test_preprocessing.py) | Unit tests for schema validation, chronological splitting, `Asia/Kolkata` features, strict `<` leakage prevention, tie-breaking, and inference contracts |
| Data & Handover Docs | [DATA.md](DATA.md), [evaluation_handover/HANDOVER.md](evaluation_handover/HANDOVER.md) | Synthetic generation assumptions, messy cases, split documentation, and Member 3 handover usage |

---

## 2. Approach & Key Design Choices

1. **Realistic Nonlinear Data Generation ([DATA.md](DATA.md)):**
   - 500,000 chronologically ordered UTC orders across 2,000 riders and 500 restaurants with lunch/dinner surges (`Asia/Kolkata`), `Bicycle` superlinear distance penalties, `Traffic × Weather × Vehicle` interactions, superlinear `active_orders` batching delay, ~3% missing `rider_rating`, unobserved prep overruns, and right-skewed incident noise.
   - Separate 25,000-row **festival-shift** evaluation slice (`is_festival=True` with higher congestion, prep overruns, batching, and incident rates).
2. **Leakage-Free Chronological Split:**
   - Strict chronological **70% train (350,000) / 15% val (75,000) / 15% sealed test (75,000)** split committed in [contracts/split_manifest.json](contracts/split_manifest.json) (`seed=42`) before modeling.
   - Sealed test labels (`test_labels_sealed.parquet`) are isolated from `test_inputs.parquet` and excluded from all training and tuning steps.
3. **Strict Historical Context Rules:**
   - Stored timestamps and historical feature windows use **UTC**; calendar features (`order_hour`, `day_of_week`, `is_weekend`, `is_peak_hour`) convert to **`Asia/Kolkata`**.
   - `rider_avg_last_20` averages the rider's last 20 completed orders (`completion_timestamp < prediction_timestamp`) sorted by `order_timestamp DESC, order_id DESC`.
   - `zone_avg_prep_last_hour` averages `prep_time_min` in the same `city_zone` over `[prediction_timestamp - 1 hour, prediction_timestamp)`.
   - Unavailable historical averages stay `NULL`/`NaN` and are imputed model-side using **training-split medians only**.

---

## 3. How to Run (Fresh Clone)

### Setup (Python 3.10+)
```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
*(On Linux/macOS: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.)*

### Generate Data, Validate, and Seal Split
```powershell
.\.venv\Scripts\python.exe -m module_1_ml.data.generate_data
.\.venv\Scripts\python.exe -m module_1_ml.data.validate_data
.\.venv\Scripts\python.exe -m module_1_ml.data.split_data
.\.venv\Scripts\python.exe -m module_1_ml.data.generate_festival_data
```

### Train, Tune, and Export Handover Artifacts
```powershell
.\.venv\Scripts\python.exe -m module_1_ml.models.train
```
*(Once Member 2's PostgreSQL feature export is ready, pass `--sql-features-path <export_path>`. Run `--run-sealed-test` only once after final model freeze.)*

### Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest module_1_ml/tests -v
```
Current status: **7/7 tests passing**.

---

## 4. Validation & Festival-Shift Results (`v1.0.0`)

Recorded in [artifacts/model_metadata.json](artifacts/model_metadata.json) (`train=350,000`, `val=75,000`, `festival_shift=25,000`; `feature_source=python_leakage_free_reference`):

| Model | Val MAE (min) | Val RMSE (min) | Val P90 Abs Error (min) | Festival Shift MAE (min) |
|---|---:|---:|---:|---:|
| `median_baseline` | 14.3375 | 23.8036 | 28.3200 | 25.2698 |
| `linear_regression` (`Ridge(alpha=1.0)`) | 7.0576 | 12.2735 | 14.1391 | 8.1455 |
| `catboost_tuned` (Trial 2: `depth=8`, `lr=0.06`, `l2_leaf_reg=5.0`, `best_iteration=334`) | **3.0012** | **4.0727** | **6.0331** | **4.4265** |

---

## 5. Inference Interface (For Member 2 API Integration)

```python
from module_1_ml.inference.predict import predict_delivery_time

eta_minutes = predict_delivery_time(
    {
        "order_timestamp": "2025-10-01T14:00:00Z",
        "distance_km": 4.5,
        "prep_time_min": 15.0,
        "weather": "Rainy",
        "traffic_level": "High",
        "rider_rating": None,
        "active_orders": 2,
        "vehicle_type": "Scooter",
        "city_zone": "Urban",
        "is_festival": False,
        "rider_avg_last_20": None,
        "rider_completed_order_count": 0,
        "zone_avg_prep_last_hour": None,
    },
    model_type="catboost",  # also supports "baseline" and "linear"
)
```

---

## 6. Member 3 — Evaluation (`VIGNESVARAN`)

Independent check of the frozen `v1.0.0` CatBoost model. This module does not retrain and does not open sealed test labels.

| Output | Path |
|---|---|
| Metrics, residual plots, SHAP, robustness | [module_3_evaluation/](module_3_evaluation/README.md) |
| Evaluation report | [docs/evaluation.md](docs/evaluation.md) |
| Error analysis | [docs/error_analysis.md](docs/error_analysis.md) |
| Operations recommendations | [docs/recommendations.md](docs/recommendations.md) |

Requires the handover CSVs and parquet files from `python -m module_1_ml.models.train` (those files are gitignored and recreated by that command). SHAP also needs `artifacts/catboost_model.cbm`.

```powershell
.\.venv\Scripts\python.exe -m module_3_evaluation.run_evaluation
.\.venv\Scripts\python.exe -m pytest module_3_evaluation/tests -v
```

Primary metric is validation MAE in minutes, reported next to the median baseline. Residual is predicted minus actual. Festival-shift degradation is scored on `festival_predictions.csv`. TreeSHAP is CatBoost `ShapValues` on 1,000 validation rows; permutation MAE is the check that the model uses those columns. Associations are not presented as causes.
