# Member 1 integration handover

SQL contract 1.0 retains full-precision historical means. SQL is the **proposed** authoritative source for final training and serving, pending Member 1 agreement. No Member 1 source has been edited and no model has been trained here. Historical audits under docs/audit describe the former standalone checkout; current readiness evidence is under this directory.

## Files ready locally

* `data/member1_training_features.csv`: 425,000 nonsealed rows (350,000 train, 75,000 validation), raw inputs + history + split + target.
* `data/member1_sealed_features.csv`: 75,000 sealed prediction inputs, raw inputs + history only. No target, completion or split column. Keep this file separate from training/tuning; final scoring is after freeze.
* `contracts/feature_definitions.json`: agreed eligibility/boundaries/nulls, version 1.0.
* `module_2_backend/database/features.sql`: live as-of query.
* `module_2_backend/database/export_features.sql`: training event-prefix query.
* `module_2_backend/database/prediction_features.sql`: label-free sealed/festival query.
* `export_provenance.json`: actual CSV SHA-256 values, row counts, split counts, SQL/contract/source fingerprints. CSVs are ignored; this manifest is versioned.

All published split ID hashes/counts/timestamp bounds were reverified before projection. The existing seed-42 source was reused; this integration step did not regenerate or re-evaluate labels. The project database is `delivery_eta_project`, distinct from the untouched six-row `delivery_eta` demo. `.env.project` is local/ignored and selects unavailable model mode.

## Interfaces

```python
from module_2_backend.services.feature_service import (
    export_training_features, export_prediction_features, get_live_features,
)
training = export_training_features()
sealed_inputs = export_prediction_features()
festival_inputs = export_prediction_features(order_ids=festival_ids)
historical = get_live_features(order_dict)
```

Prediction receives the 13 `api.schemas.Order` inputs plus `rider_avg_last_20`, `rider_completed_order_count`, `zone_avg_prep_last_hour`. `module_1_ml.inference.predict.predict_delivery_time(features: dict) -> float` owns local-time features and fitted preprocessing. Return a positive finite numeric scalar. Map pandas NaN to None for JSON replay. Historical averages stay null; count is zero at cold start. No target/completion is an inference input.

## Reproduce data and exports

Run from repository root. Python commands below use a prepared, reconciled environment; they do not imply the root Member 1 requirements and backend lock can both be installed unchanged. Isolated Python 3.11 commands are in RUNTIME_PROPOSAL.md. Do not overwrite root `.env.example` or root requirements: their final reconciliation needs agreement.

```powershell
python -m module_1_ml.data.generate_data --n-orders 500000 --seed 42 --output data/audit/project_raw.csv --sample-output data/audit/project_sample.csv
python -m module_1_ml.data.validate_data --input data/audit/project_raw.csv
python -m module_2_backend.scripts.prepare_serving_data data/audit/project_raw.csv contracts/split_manifest.json data/audit/project
```

The projection verifies published membership, then removes sealed completion/target values **before** database loading. Keep raw generated labels in evaluation-only storage; never give the raw sealed labels to training. The canonical manifest is `order_id,split`, using `train/validation/sealed_test`.

With an existing admin/demo connection configured, create a new database without resetting the demo:

```powershell
python -m module_2_backend.scripts.create_project_database delivery_eta_project
```

Prepare an ignored `.env.project` with the existing cluster host/port/user/password, `POSTGRES_DB=delivery_eta_project`, blank `DATABASE_URL`, `MODEL_MODE=unavailable`. It is already prepared locally. For a fresh local cluster use `module_2_backend/backend.env.example` and the backend setup script; do not reuse Member 1's placeholder DATABASE_URL.

```powershell
$env:MODULE2_ENV_FILE = '.env.project'
# Clear stale DATABASE_URL/POSTGRES_DB shell overrides before selecting this env file.
python -m module_2_backend.database.connection
python -m module_2_backend.database.apply_indexes
python -m module_2_backend.database.load_data data/audit/project/orders_backend.csv data/audit/project/membership.csv
python -m module_2_backend.scripts.export_handover data/audit/project/orders_backend.csv data/audit/project/membership.csv docs/integration/export_provenance.json
```

The load CLI commits and then VACUUM ANALYZEs. Programmatic callers must commit before `python -m module_2_backend.database.maintenance`. Repeated identical ingestion is a no-op. Existing demo rows have incompatible chronology: do not mix them into this database.

## Festival contract reuse

Generate Member 1's festival data unchanged, convert Parquet to CSV in the prepared environment, then project every festival row to label-free sealed storage:

```powershell
python -m module_1_ml.data.generate_festival_data --n-orders 25000 --seed 101 --output data/audit/festival.parquet
python -c "import pandas as pd; pd.read_parquet('data/audit/festival.parquet').to_csv('data/audit/festival.csv',index=False)"
python -m module_2_backend.scripts.prepare_serving_data data/audit/festival.csv contracts/split_manifest.json data/audit/festival --all-sealed
python -m module_2_backend.database.load_data data/audit/festival/orders_backend.csv data/audit/festival/membership.csv
python -m module_2_backend.services.feature_service data/festival_prediction_features.csv --prediction-inputs --ids-csv data/audit/festival/request_ids.csv
```

The all-sealed path creates **no labels**. It uses the same live/bulk historical contract, main-history context, and earlier festival prep estimates, never festival outcomes. The ID selector retains all history while selecting only festival output rows. A combined sealed/festival parity regression passes. The full 25,000-row festival workflow has not been executed here; no festival metrics are claimed.

## Precision and training/scoring action

Member 1's current reference rounds both means to 3 decimals; SQL does not. The earlier 425,000-row comparison found 217,022 rider-average and 338,503 zone-average differences, with matching nulls/counts. Confirm SQL as authoritative and train/freeze using the SQL training export. Its existing `--sql-features-path` option can consume that CSV without backend edits to Member 1 code.

The current Member 1 train.py independently computes festival features and falls back to the rounded reference for sealed scoring when the supplied SQL CSV has no sealed rows. **Do not concatenate sealed inputs into training to work around this.** Member 1 must approve/use a separate scoring path that joins label-free sealed/festival SQL features by order_id after freeze. That source change is not authorized or performed by Member 2.

## Required frozen package and readiness

Provide `catboost_model.cbm`, matching `catboost_state.json`, `model_metadata.json`, feature spec, artifact SHA-256 manifest and final training lock/Python/platform provenance. Baseline and linear comparison packages require `baseline.joblib` and `linear_regression.joblib`. Provide representative frozen offline predictions, including missing-value/cold-start/boundary cases.

`MODEL_MODE=member1` now requires a verified binding and an explicit artifact directory. Original metadata is preserved. `services/model_binding.py` copies the supplied model version and derives feature order from the supplied spec, checks it against fitted state, verifies externally supplied hashes and contract hash, then startup forces an initialization prediction. It never fabricates versions or hashes. Attestation is supplied by Member 1 and is not an authenticated signature or proof of modeling conduct.

Binding attestation must contain:

* `historical_feature_contract: "1.0"`, `historical_precision: "full"`, `historical_source: "sql"` — only after agreement and a matching model freeze.
* `feature_contract_sha256` computed from the agreed JSON.
* `artifact_sha256`: actual SHA-256 map covering at least the three CatBoost package files above; relative paths only.
* `initialization_input`: all 13 raw order inputs + all 3 historical features from a label-free validation case; no outcomes.

The adapter rejects the current metadata's `python_leakage_free_reference` source, missing/tampered artifacts, version/state/contract mismatch and failed lazy initialization. It does not certify prediction parity. See RUNTIME_PROPOSAL.md for invocation and remaining gates.

## Nullable input discrepancy — proposal, not a shared-policy change

Backend supports nullable distance/prep/categorical/active-order values and distance/prep zero. Member 1 currently requires distance>0, prep>=1, active_orders and several categories nonnull. Missing rider rating is model-imputed. Preserve the shared backend envelope for now: real-model rejection remains clear 422. Proposed final policy is to document model-required fields in a versioned model input policy and agree whether to tighten API validation or expand train-fitted preprocessing. Do not silently fill unknown categories/numeric inputs with invented values. Agreement and real missing-value parity remain BLOCKED.

## Remaining agreement

Confirm SQL full precision, final frozen artifact runtime and nullable policy. Supply the package/provenance/parity cases, then rerun real-model initialization, offline/API parity and fresh-clone verification under Python 3.11. No main merge or push has been performed.
