# Track B: Food Delivery Time Prediction — Team Execution Plan

**Repository:** `https://github.com/RishiRaajhaA/delivery-eta-engine`  
**Track:** Track B — Food Delivery Time Prediction (Classical ML)  
**Team:** 3 Members (Member 1: Predictive Intelligence · Member 2: Infrastructure & Serving · Member 3: Performance & Reliability)  
**Primary Metric:** Mean Absolute Error (MAE) in minutes on sealed test set vs. naive baseline  
**Hard Deadlines:** Repo from starter template + form submitted by **10:15** · Code freeze on `main` at **18:00**

---

## 1. Non-Negotiable Rules & Grading Guardrails

1. **Work Level-by-Level:** Finish Level 1 before Level 2, and Level 2 before Level 3.
2. **Individual GitHub Accountability:** Every member commits from their **own GitHub account** throughout the day and can explain, debug, and modify every line they committed.
3. **Seal the Test Set Before Modeling:** Chronological split (70% train / 15% val / 15% sealed test) + seed + manifest must be committed **before** any model fitting. Never tune on the sealed test set.
4. **Zero Leakage (SQL & Python):** Historical features at `order_timestamp` must only use orders whose **outcomes were already completed** before that timestamp (`completion_timestamp < current.order_timestamp`) and must exclude the current and future rows.
5. **No Unused Indexes / Unverified Docs:** Every claimed index or partition requires before/after `EXPLAIN ANALYZE` evidence on the 500,000-row table. Every claim in `docs/` and `README.md` must match actual code in the repo.
6. **One-Command Reproducibility:** Fresh clone → setup → generate/seed DB → train/evaluate → start API → run tests must work cleanly from `README.md` (`Makefile` / `docker compose`).
7. **Keep `main` Always Runnable:** Merge small PRs into `main` at each milestone rather than one risky merge at 17:30.

---

## 2. Repository Structure

```text
delivery-eta-engine/
├── contracts/                 # Shared schema, feature definitions, and interface contracts
├── module_1_ml/               # Member 1: Data gen, split, preprocessing, models, inference
│   ├── data/                  # generate_data.py, generate_festival_data.py, validate_data.py, split_data.py
│   ├── features/              # preprocess.py
│   ├── models/                # baseline.py, linear_regression.py, catboost_model.py, train.py
│   ├── inference/             # predict.py
│   └── tests/                 # test_preprocessing.py, test_prediction.py
├── module_2_backend/          # Member 2: PostgreSQL, SQL features, benchmarks, FastAPI
│   ├── database/              # schema.sql, indexes.sql, features.sql, migration_add_field.sql, connection.py, load_data.py, benchmark.sql
│   ├── services/              # feature_service.py, prediction_service.py
│   ├── api/                   # main.py, routes.py, schemas.py
│   └── tests/                 # test_database.py, test_features.py, test_api.py
├── module_3_evaluation/       # Member 3: Metrics, residuals, SHAP, festival robustness, reports
│   ├── metrics.py
│   ├── residual_analysis.py
│   ├── explainability.py
│   ├── robustness.py
│   ├── run_evaluation.py
│   ├── reports/
│   └── tests/test_metrics.py
├── docs/                      # architecture.md, data_model.md, api_reference.md, evaluation.md,
│                              # error_analysis.md, recommendations.md, runbook.md, limitations.md
├── artifacts/                 # Git-ignored (or small reproducible model artifacts as configured)
├── data/                      # Git-ignored generated CSV/Parquet files (scripts recreate them)
├── evaluation_handover/       # Handover files + metadata for Member 3
├── README.md
├── DATA.md
├── AI_USAGE.md
├── predictions.csv            # Final sealed-test predictions in exact starter template format
├── requirements.txt           # Pinned Python 3.11 dependencies
├── docker-compose.yml         # PostgreSQL (+ optional app service)
├── Makefile                   # One-command setup, data, db, train, test, serve, evaluate
├── .env.example               # No secrets committed
└── .gitignore
```

---

## 3. Shared Contracts (Lock First at 10:15)

### 3.1 Raw Data Schema (`500,000` Historical Orders)
| Column | Type / Values | Notes |
|---|---|---|
| `order_id` | `BIGINT` (PK) | Unique order identifier |
| `rider_id` | `INTEGER` | Rider identifier |
| `restaurant_id` | `INTEGER` | Restaurant identifier |
| `order_timestamp` | `TIMESTAMPTZ` (UTC) | Prediction time |
| `completion_timestamp` | `TIMESTAMPTZ` (UTC) | Historical outcome timestamp (`> order_timestamp`) |
| `distance_km` | `FLOAT` | Restaurant-to-customer distance (`> 0`) |
| `prep_time_min` | `FLOAT` | Restaurant preparation estimate available at order time |
| `weather` | `Sunny \| Cloudy \| Rainy \| Stormy` | Weather condition |
| `traffic_level` | `Low \| Medium \| High \| Severe` | Traffic congestion |
| `rider_rating` | `FLOAT` | Rider rating (allow realistic missing/noisy values to handle cleanly) |
| `active_orders` | `INTEGER` | Active orders held by rider at order time (`>= 0`) |
| `vehicle_type` | `Bicycle \| Scooter \| Motorcycle` | Rider vehicle |
| `city_zone` | `Urban \| Suburban \| SemiUrban` | City zone |
| `is_festival` | `BOOLEAN` | Known at prediction time |
| `actual_delivery_time_min` | `FLOAT` | **Target** — never an inference input |

### 3.2 Feature Ownership & Leakage Rules
- **Member 1 (Order-level & deterministic features — computed identically in training & inference):**
  - `order_hour` (agree on timezone conversion, e.g., UTC → IST `Asia/Kolkata`, and lock in `contracts/`)
  - `day_of_week` (`0–6`)
  - `is_weekend` (`bool`)
  - `is_peak_hour` (e.g., lunch `12–14`, dinner `19–22` local time)
  - `distance_band` (e.g., `0-2km`, `2-5km`, `5-10km`, `10km+`)
- **Member 2 (Historical SQL / Live-lookup features):**
  - `rider_avg_last_20`: Mean `actual_delivery_time_min` over rider's last 20 **completed** orders (`completion_timestamp < current.order_timestamp`). Cold-start fallback = training-set global median/mean documented in `contracts/`.
  - `rider_completed_order_count`: Count of rider's completed orders prior to `current.order_timestamp`.
  - `zone_avg_prep_last_hour`: Mean `prep_time_min` in `city_zone` over the preceding 1 hour (`order_timestamp` in `[t - 1h, t)`). Cold-start fallback = zone or global training default.
  - *Note:* Also include explicit SQL window syntax (`ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING`) on completed orders / documented parity between SQL batch export and `get_live_features()` so offline and online values match bit-for-bit.

### 3.3 Core Function & API Interfaces
- `export_training_features() -> pd.DataFrame`: Returns `order_id`, `split` (`train` / `val` / `test`), all features, and `actual_delivery_time_min` (with `test` labels excluded from training/tuning pipelines).
- `get_live_features(order: dict) -> dict`: Queries PostgreSQL with parameterized SQL for historical rider/zone features as of `order_timestamp`.
- `predict_delivery_time(features: dict) -> float`: Loads frozen model + preprocessing pipeline and returns predicted minutes.
- **Evaluation CSV Schema:** `order_id, actual_min, baseline_min, linear_min, model_min, traffic_level, weather, is_festival`.
- **FastAPI Endpoints:**
  - `POST /predict` → `{ "predicted_delivery_time_min": float, "model_version": str, "status": "ok" }`
  - `POST /predict/batch` (optional)
  - `GET /health` → service & DB readiness
  - `GET /version` → `{ "git_sha": str, "model_version": str }`
  - `GET /docs` → OpenAPI UI

---

## 4. Member 1 Step-by-Step Implementation Plan (Your Queue)

Since you are **Member 1 (Predictive Intelligence)**, your code is on the critical path for both Member 2 and Member 3. Unblock them early with contracts + a small sample first, then scale to 500k rows.

### Phase 0: Repo & Starter Template Alignment (Before / At 10:15)
1. Inspect the starter template (check exact `predictions.csv` format, starter scripts, or required doc headers).
2. Create `requirements.txt` (pinned versions for `pandas`, `numpy`, `scikit-learn`, `catboost`, `psycopg[binary]`, `fastapi`, `uvicorn`, `pydantic`, `shap`, `matplotlib`, `pytest`, `pyarrow`).
3. Create `.env.example`, `.gitignore` (exclude `data/*.csv`, `data/*.parquet`, `artifacts/*.cbm`, `.env`), and `contracts/schema.json` + `contracts/feature_spec.json`.
4. Commit & push initial project skeleton to `main`.

### Phase 1: Data Generation, Validation & Sealed Split (Level 1 — Target: 11:30)
1. **`module_1_ml/data/generate_data.py`** (seeded, CLI-runnable):
   - Generate **500,000 orders** across ~6–12 months of realistic chronological timestamps.
   - Build **realistic, nonlinear relationships** (do NOT make it trivially linear):
     - Base prep time + distance/vehicle-speed interaction (e.g., `Bicycle` slower on long distances; `Motorcycle` better on long distances).
     - Nonlinear multipliers for `traffic_level` × `is_peak_hour` and `weather` (`Rainy`/`Stormy` compounding distance & bicycle/scooter speed).
     - Rider capacity penalty (`active_orders` > 1 adding handoff/detour delay) and `rider_rating` variance.
     - Zone congestion differences (`Urban` vs `Suburban` vs `SemiUrban`).
     - Realistic imperfections: ~2–5% missing `rider_rating` or noisy `prep_time_min`, occasional outlier delays (heavy-tailed lognormal/gamma noise) so error analysis has real substance.
   - Generate `completion_timestamp = order_timestamp + actual_delivery_time_min`.
   - Also output a **1,000-row sample CSV** immediately so Member 2 can test `load_data.py` & `schema.sql` and Member 3 can test `module_3_evaluation` without waiting!
2. **`module_1_ml/data/validate_data.py`**:
   - Assert schema types, allowed enum values, `distance_km > 0`, `actual_delivery_time_min > prep_time_min`, and `completion_timestamp > order_timestamp`.
3. **`module_1_ml/data/split_data.py`**:
   - Sort chronologically by `order_timestamp`: **70% train (350k) / 15% val (75k) / 15% sealed test (75k)**.
   - Save split manifest (`split_manifest.json` with date cutoffs, row counts, seed, and SHA-256 checksums) and **commit the split script + manifest immediately** before any training!
4. **`module_1_ml/data/generate_festival_data.py`** (for Track B kickoff shift requirement):
   - Generate a shifted festival-season test slice (e.g., 25,000 orders with higher order density, elevated `active_orders`, shifted `traffic_level` distribution, higher `prep_time_min`, and stronger peak congestion). Document all shift assumptions in `DATA.md`.

### Phase 2: Baseline & Preprocessing Pipeline (Level 1 Finish — Target: 12:30)
1. **`module_1_ml/features/preprocess.py`**:
   - Deterministic order-level feature builders (`order_hour`, `day_of_week`, `is_weekend`, `is_peak_hour`, `distance_band`).
   - Scikit-learn `ColumnTransformer` / custom transformer fit **only on `train`**: median imputation for missing numeric values (using train medians), safe unknown-category handling (`OneHotEncoder(handle_unknown="ignore")` for Linear Regression, native categorical/numeric handling for CatBoost).
2. **`module_1_ml/models/baseline.py`**:
   - Training-set median predictor (and optional zone-median check for comparison, reporting pure naive median MAE clearly).
3. **`module_1_ml/models/linear_regression.py`**:
   - Ridge / LinearRegression pipeline on `train`, evaluated on `val` (MAE, RMSE).
4. **`module_1_ml/inference/predict.py`**:
   - Implement `predict_delivery_time(features: dict) -> float` with baseline fallback first so Member 2 can wire `POST /predict` early.
5. **`module_1_ml/tests/test_preprocessing.py` & `test_prediction.py`**:
   - Verify missing-value handling, deterministic time features, no test-label access during `fit()`, and stable `predict_delivery_time()` output type/bounds.

### Phase 3: SQL-Feature Training, CatBoost & Tuning (Level 2 — Target: 14:45)
1. Pull `export_training_features()` from Member 2 (PostgreSQL SQL window features merged with order features). Verify zero NaNs/leakage and exact column order matching `contracts/feature_spec.json`.
2. **`module_1_ml/models/catboost_model.py` & `train.py`**:
   - Train CatBoostRegressor on `train` (using `val` for early stopping and hyperparameter tuning: `depth`, `learning_rate`, `l2_leaf_reg`, `loss_function='MAE'`).
   - Compare Validation MAE across:
     1. Naive Baseline (train median)
     2. Linear Regression
     3. CatBoost (untuned vs. tuned)
   - Log comparison table for `README.md` / `docs/evaluation.md`.
3. **Freeze the Model (`v1.0.0`):**
   - Save frozen model artifact + fitted preprocessor + `model_metadata.json` + `feature_definitions.json`.
   - Export handover package into `evaluation_handover/` (`validation_features.parquet`, `validation_predictions.csv`, `festival_features.parquet`, `festival_predictions.csv`) for Member 3.

### Phase 4: Sealed Test Predictions & Final Docs (Level 3 — Target: 16:45)
1. **Run ONCE after model freeze:** Generate predictions on the sealed test set (`15%`, 75k rows) and write root `predictions.csv` in the exact starter template format. Record final Sealed Test MAE vs. Naive Baseline MAE (do **not** re-tune afterward).
2. Write **`DATA.md`** (generation formula/relationships, messy cases, 500k size, fields, known gaps/biases, chronological split & festival-shift design).
3. Contribute your sections to **`README.md`** and **`AI_USAGE.md`** (record at least 1 real AI mistake you caught and fixed).

---

## 5. Parallel Work Plan for Members 2 & 3 (Zero Idle Time)

### Member 2 — Infrastructure & Serving (`module_2_backend/`)
- **10:30–12:30 (Level 1):** Docker Compose + PostgreSQL 15/16 setup; `schema.sql` with PKs, FKs/check constraints (justify wide `orders` table vs. normalized tables in `docs/data_model.md`); bulk `COPY` loader (`load_data.py`) tested on Member 1's 1k sample, then 500k rows; basic `GET /health`, `GET /version`, `POST /predict` wired to baseline predictor.
- **12:30–14:30 (Level 2):** Write `features.sql` with explicit preceding-only window/as-of queries (`rider_avg_last_20`, `rider_completed_order_count`, `zone_avg_prep_last_hour`), `export_training_features()`, and matching `get_live_features()`. Test cold-start defaults and offline-vs-online parity in `test_features.py`.
- **14:30–16:45 (Level 3 + Kickoff Data-Layer Change):**
  - Implement `indexes.sql` (composite B-tree on `(city_zone, order_timestamp)`, `(rider_id, completion_timestamp)`, and/or BRIN on `order_timestamp`) + run `benchmark.sql` capturing **before/after `EXPLAIN ANALYZE`** on 500k rows.
  - Implement monthly **range partitioning** strategy + `EXPLAIN ANALYZE` showing partition pruning for a festival-season query.
  - **Kickoff "All tracks" requirement:** Add a clean schema/query migration (e.g., `migration_add_field.sql` adding `promised_eta_min` or `weather_alert_flag` + a new operational query pattern) showing the schema and indexes adapt **without rewriting** the table/app.
  - Swap in Member 1's frozen CatBoost `predict_delivery_time()`, verify input validation & error handling, run `test_database.py`, `test_features.py`, `test_api.py`, and document `docs/architecture.md`, `docs/data_model.md`, `docs/api_reference.md`, `docs/runbook.md`.

### Member 3 — Performance & Reliability (`module_3_evaluation/`)
*(Active from 10:30 — do NOT wait for 15:00 handover to start committing!)*
- **10:30–12:30 (Level 1 — Build on Contract + Sample Data):**
  - Build `metrics.py` (MAE, RMSE, mean residual, P90 absolute error, % improvement over baseline) and `tests/test_metrics.py`.
  - Build `residual_analysis.py`, `explainability.py` (SHAP TreeExplainer on ~1,000 validation rows with permutation importance fallback), and `robustness.py` (slice errors by `traffic_level`, `weather`, `is_peak_hour`, `is_festival`) using a mock/sample CSV matching the Evaluation CSV contract.
  - Draft templates for `docs/evaluation.md`, `docs/error_analysis.md`, `docs/recommendations.md`, and `docs/limitations.md`.
- **14:45–16:45 (Level 3 — Run on Frozen Handover):**
  - Execute `python -m module_3_evaluation.run_evaluation` on Member 1's frozen validation & festival-shift outputs.
  - Quantify festival-shift degradation, extract top delay drivers (plain-language causal-careful explanations), generate plots, and write the **1-page operational recommendations** for the ops team.
  - Also evaluate final sealed-test results once generated (without triggering any re-tuning).

---

## 6. Day-of Checkpoints & Release Checklist (Target: Everything on `main` by 17:15)

| Time | Checkpoint | Owner(s) | Done Criteria |
|---|---|---|---|
| **10:15** | Kickoff & Repo Setup | All | Starter template cloned/initialized, form submitted, `contracts/` & `requirements.txt` on `main` |
| **11:30** | Data & Schema Ready | M1, M2 | 500k orders generated, split sealed & committed, DB schema + loader verified |
| **12:30** | **Level 1 Complete** | All | Baseline MAE logged, API `/health` + `/predict` (baseline) running, M3 eval pipeline passing on sample |
| **14:45** | **Level 2 Complete** | M1, M2 | Leakage-free SQL features exported, LR vs CatBoost tuned & compared, frozen model handed over |
| **16:45** | **Level 3 Complete** | All | `predictions.csv` committed, `EXPLAIN ANALYZE` + partitioning + schema change proved, SHAP + 1-page ops recs + `docs/` complete |
| **17:15** | **Fresh-Clone Audit** | All | Fresh directory clone → follow `README.md` one-command setup → `pytest` passes → API serves `/health`, `/version`, `/predict` → `AI_USAGE.md` has 3 verified AI mistakes |
| **18:00** | **Code Freeze** | All | Final commit pushed to `main` before 18:00; verify repo is public / shared with ValueHealth reviewers |
