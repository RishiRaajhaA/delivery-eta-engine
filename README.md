# Delivery ETA Engine — ValueHealth Track B

Predict food delivery duration in minutes from order inputs and earlier history. PostgreSQL supplies matching historical features to CatBoost and FastAPI; independent evaluation measures accuracy, explains drivers and tests festival degradation.

**Technical verification is complete. Submission status: Ready on `main` (see [readiness](docs/integration/FINAL_READINESS_REPORT.md) for external/administrative confirmations).** See [official traceability](docs/integration/REQUIREMENTS_TRACEABILITY.md), [compatibility](docs/integration/COMPATIBILITY_MATRIX.md), and [tests](docs/integration/TEST_RESULTS.md). No cloud deployment is claimed.

## Verified results

Recreated model `v1.0.0-integration.1`: `seed=42`, original selected `depth=8`, `learning_rate=0.06`, `L2=5`, maximum 1,100 iterations, existing 60-round early stopping. Original binaries were absent; the user approved recreation with corrected SQL features. No new parameter search or original-model equivalence is claimed.

| Dataset | Rows | Baseline MAE | Ridge MAE | CatBoost MAE |
|---|---:|---:|---:|---:|
| Validation | 75000 | 14.3375 | 7.0576 | 3.0025 |
| Festival shift | 25000 | 25.2698 | 8.2466 | 4.6529 |
| Sealed later test | 75000 | 13.5573 | Not evaluated | 3.0049 |

MAE is in minutes. Validation baseline improvement: 79.06%; festival degradation: 54.97%. One user-authorized final sealed evaluation completed after committing the freeze receipt: baseline improvement 77.84%. Labels remain local/ignored; no fitting, tuning, or prediction changes followed scoring. `predictions.csv` contains 75,000 positive finite predictions (`order_id,predicted_delivery_time_min`) matched to the committed ID hash.

[Evaluation](docs/evaluation.md), [error analysis](docs/error_analysis.md), [operations recommendations](docs/recommendations.md), [checksums](artifacts/freeze.json), [real HTTP parity](docs/integration/evidence/end_to_end.json).

## Fresh clone setup

Prerequisites: Python 3.10+, Git, Docker with Linux containers, memory for 425,000-row DataFrames and disk for database copies. Windows Python 3.10.11 is verified; exact clean-run scope is in the evidence. The official requirement allows Python 3.10 or later. No cloud key is needed.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

This creates a pinned venv, creates ignored `.env` with a random local password if absent, starts PostgreSQL 16.8 on loopback `55433` in the dedicated `valuehealth-final` compose project, generates/validates/seals data, loads input-only serving data, exports SQL features, loads committed frozen models, regenerates handovers/submission predictions, writes reports/SHAP, checks a real HTTP server and runs tests. It does not retrain or open sealed labels. Pass `-UseExistingDatabase` for an already configured dedicated database. Existing volumes/credentials are preserved.

Linux/macOS: create/activate a venv, install `requirements.txt`, configure `.env` from `.env.example`, start `docker compose -p valuehealth-final up -d --wait postgres`, then `python -m scripts.run_project`. A complete fresh Linux integration run is not claimed.

Start the API after setup:

```powershell
.\.venv\Scripts\python.exe -m uvicorn module_2_backend.api.main:app --host 127.0.0.1 --port 8000
```

`/docs` provides OpenAPI, `/health` checks database/model readiness, `/version` returns model version and actual Git commit SHA.

```powershell
$body = '{"order_id":900001,"rider_id":1,"restaurant_id":1,"order_timestamp":"2026-02-01T12:00:00Z","distance_km":5,"prep_time_min":12,"weather":"Sunny","traffic_level":"Low","rider_rating":4.5,"active_orders":1,"vehicle_type":"Scooter","city_zone":"Urban","is_festival":false}'
Invoke-RestMethod http://127.0.0.1:8000/predict -Method Post -ContentType 'application/json' -Body $body
```

Response: `predicted_delivery_time_min`, `model_version`, `status`. Invalid requests return 422; missing model/database returns 503. Missing rating/history uses train-fitted imputation; missing required direct-inference measurements or unsupported categories produce clear errors. Nullable storage fields do not guarantee every incomplete row can be scored.

## Approach and architecture

`generator → sealed chronological split → PostgreSQL → SQL features → models → API/evaluation → reports`.

500,000 synthetic orders across 2,000 riders and 500 restaurants use the original pre-fit seed/manifest and 70/15/15 split. Independent 25,000-order festival data increases congestion, batching and incidents. [DATA.md](DATA.md) describes nonlinear relationships, noise and missing cases; results describe generated assumptions, not actual customer deployment accuracy.

A wide PostgreSQL order snapshot supports exports and rider/zone as-of lookups without speculative dimensions. Keys/checks constrain identities, categories, quantities and timestamps; serving storage prohibits sealed outcomes. Validated atomic COPY enforces schema, membership, chronology and source hashes. Exact repeat loading is idempotent. [Data model and partition design](docs/data_model.md).

UTC controls history; Asia/Kolkata controls calendar/peak features. Rider means/counts require earlier creation and strictly earlier completion, never sealed outcomes. Last 20 eligible rows use deterministic time/ID order. Zone prep uses known estimates in `[t-1 hour, t)`, including earlier sealed inputs, never outcomes. SQL filters eligibility before ranking and uses explicit frames. Means retain full precision; unavailable averages stay null for train-only imputation.

Ridge fits train-only scaling/one-hot encoding. CatBoost uses train-only medians, native categories and fixed feature order. Original metadata records three tuning candidates; recreation uses its selected configuration and original early stopping. Festival evaluation now uses serving-compatible label-free SQL. SHA256 binds model, preprocessing, metadata and serving identity. The small 1.4 MB model plus baseline/Ridge binaries are committed; generated raw data and handovers remain ignored and reproducible.

Two covering B-tree paths match rider-history and zone/hour queries. [Plans before/after](docs/integration/evidence/history_query_plans.json) use actual 500,000 history plus 25,000 festival inputs in a disposable copy, with cache effects documented. Monthly range partitioning is a design only; no physical pruning or NoSQL cache is claimed. Direct SQL favors freshness/consistency at the cost of lookup work.

## Structure and verification

| Path | Purpose |
|---|---|
| `contracts/`, `DATA.md` | Schema, features, seed/split and data assumptions |
| `module_1_ml/` | Generation, preprocessing, baseline/Ridge/CatBoost, inference |
| `module_2_backend/` | Database/load/index/migrations, SQL features, API |
| `module_3_evaluation/` | Statistics, residuals, slices, explanations, reports |
| `artifacts/` | Small frozen inference package, hashes, serving binding |
| `evaluation_handover/` | Generated validation/festival inputs |
| `scripts/`, `tests/` | Integrated workflow, HTTP smoke checks, regressions |
| `docs/integration/` | Six current integration reports and evidence |

```powershell
.\.venv\Scripts\python.exe -m pytest module_1_ml/tests module_2_backend/tests module_3_evaluation/tests tests -q
.\.venv\Scripts\python.exe -m scripts.verify_integration
.\.venv\Scripts\python.exe -m module_3_evaluation.run_evaluation
```

Tests require a PostgreSQL account allowed to create/drop private UUID schemas; they preserve project tables. HTTP verification owns/stops its server. [Runbook](docs/runbook.md), [architecture](docs/architecture.md), [API](docs/api.md), [limitations](docs/limitations.md).

Explicit recreation changes frozen artifacts; normal setup/serving/evaluation does not fit models:

```powershell
.\.venv\Scripts\python.exe -m module_1_ml.models.train --sql-features-path data/integration/training_features.parquet --festival-sql-features-path data/integration/festival_features.parquet --fixed-params config/selected_model.json --model-version v1.0.0-integration.1
.\.venv\Scripts\python.exe -m scripts.freeze_model
.\.venv\Scripts\python.exe -m scripts.export_predictions
.\.venv\Scripts\python.exe -m scripts.predict_sealed
```

The old `--run-sealed-test` training flag refuses execution. Final scoring was performed once using `python -m scripts.final_sealed_evaluation --evaluate` after a committed `--freeze` receipt. Judges can reproduce and verify the exact held-out score on a fresh clone (after regenerating data/splits) without overwriting the original receipts:

```powershell
.\.venv\Scripts\python.exe -m scripts.final_sealed_evaluation --reproduce
```

Read the [aggregate sealed score](docs/integration/evidence/sealed_evaluation.json) and [pre-access freeze](docs/integration/evidence/sealed_evaluation_freeze.json); do not retrain, tune, or modify frozen predictions based on test results.

## Contributions

| Contributor | Preserved implementation |
|---|---|
| RishiRaajhaA / Member1 | Contracts, generator/split, features, training, inference, ML documentation |
| Karthikeya Gutta / Member2 | PostgreSQL/load/migrations, SQL exports, API, tests, earlier readiness evidence |
| K A VIGNESVARAN / Member3 | Metrics, residuals/slices, TreeSHAP/permutation, plots/reports, tests |
| Codex Integration | Authorized local integration, fixes, approved recreation, cross-module execution and current docs |

Member histories are intact. Original README snapshots: [Member1](docs/member1_original_readme.md), [Member3](docs/member3_original_readme.md). Earlier audits retain historical scope; current integration reports supersede stale compatibility claims. [AI usage](AI_USAGE.md).
