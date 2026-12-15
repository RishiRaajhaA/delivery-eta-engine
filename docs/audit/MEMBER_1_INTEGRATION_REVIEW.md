# Member 1 integration review at the fetched commit

The final read-only remote check found new commits that were not present at the initial clone. This changes dependency availability; earlier statements that all Member 1 inputs were unavailable are historical and superseded here.

Inspected `feature/ml-pipeline` at **b52ec95908073331b9faacccd0fc46c5aa7453fa** and `main` at **18ddbf105fd1233f6aeb3828f49cb0b10895ac9e**. Only fetch/show operations were used; neither branch was merged or checked out over this workspace. An ignored snapshot was used to invoke the provided data scripts. Member 1's code was not modified, models were not trained, and no reported model metrics were independently accepted.

## Newly available and actually checked

* `data/sample_orders_1k.csv`, source/schema/feature/split contracts, generator/validator/splitter, preprocessing/inference source, model metadata/state JSON, dependency pins and DATA.md now exist remotely.
* Learned `catboost_model.cbm`, `baseline.joblib` and `linear_regression.joblib` binaries are absent from the inspected trees. Model metadata/state JSON alone is not a usable trained model.
* The unchanged generator was invoked with 500,000 orders/seed 42 in a separate Python 3.10.11 environment containing the published data-generation pins NumPy 2.2.6/Pandas 2.3.3. Member 1's validator passed all 500,000 rows.
* All 1,000 supplied sample rows matched the regenerated raw data exactly. Train/validation/sealed counts, all three published ID hashes and all timestamp bounds matched the published JSON split manifest. This verifies reproducibility of this snapshot; it does not certify the timing of past model fitting or unseen artifacts.
* Split names were explicitly projected from `train/val/test_sealed` to `train/validation/sealed_test`, preserving IDs/timestamps/membership. Sealed completion/target cells were removed before backend ingestion. No sealed-label evaluation was run.
* The real backend loader ingested the projected 500,000 rows in **11.9463s**, and its exact rerun returned already_loaded. Zero sealed outcomes entered the private database.
* After commit and VACUUM ANALYZE, the SQL export plan took **13.6427s**; the full DataFrame returned **425,000 rows in 14.2209s**, with zero sealed rows. Its CSV is available locally at ignored `data/member1_training_features.csv` (56,459,088 bytes), for Member 1's final SQL-based training.
* Covering indexes were used on the regenerated project history: the warmed validation probe took **43.900/43.636/46.078ms before** and **0.148/0.153/0.147ms after** indexing. These are three samples for one probe, not a p95/SLA certification.

Evidence: [data/runtime/hash provenance](evidence/member1_data_provenance.json), [actual backend plans/export and feature comparison](evidence/member1_backend_integration.json), [remote contracts/dependency comparison](evidence/member1_remote_contracts.json).

## Confirmed cross-module feature mismatch — FAIL

The provided `compute_historical_features_leakage_free` function rounds both historical averages to three decimals. Its train.py defaults to that Python reference path, and the provided metadata declares `feature_source=python_leakage_free_reference`. The inference preparation function does not round incoming SQL historical values to that same precision.

The exact provided pure reference function was executed on the 425,000 nonsealed rows, with no model fitting. Comparison against SQL export found:

| Feature | Pairs differing by more than 1e-9 | Maximum absolute difference | Null mismatch |
| --- | ---: | ---: | ---: |
| rider_avg_last_20 | 217,022 | approximately 0.0005 | 0 |
| rider_completed_order_count | 0 | 0 | 0 |
| zone_avg_prep_last_hour | 338,503 | approximately 0.0005 | 0 |

These are **feature differences**, not measured prediction errors. Even small feature changes can cross model thresholds; no prediction parity claim is made without the actual binaries. The approved backend contract was retained. Recommended resolution is for Member 1 to use its existing `--sql-features-path data/member1_training_features.csv` training option and freeze a new artifact/metadata package using those SQL features, then perform the real parity gate. Alternatively, changing precision must be an explicit shared-contract decision. Member 2 did not retrain or silently change Member 1's source.

An additional mismatch was traced to an AI-added blanket sealed-row exclusion in the generated backend contract file. That was not in the approved verbal definition, which allows earlier known prep estimates while withholding outcomes. The backend was corrected accordingly, without changing Member 1 source or exposing sealed labels. The old partial zone index was replaced through migration 002. The two-row synthetic fixture originally returned 10.0 in the reference and null in SQL ([before](evidence/member1_sealed_input_policy_before.json)); both now return 10.0 ([after](evidence/member1_sealed_input_policy.json)). Counts remain zero and averages over outcomes remain null. This restored the intended contract; it was not a silent new feature definition.

Member 1 train.py still falls back to its rounded Python reference when a SQL training export has no sealed output rows. Thus final scoring must also use contract-matched unrounded SQL features after model freeze, rather than reintroducing the three-decimal training/serving difference. No actual sealed-label evaluation was performed.

One partial metadata check did pass: all supplied cold-start medians exactly match aggregates recomputed from the verified 350,000 training rows under Member 1's published data pins: [metadata consistency](evidence/member1_metadata_consistency.json). This supports data-version consistency, not claimed validation MAE or learned-model loading.

## Dependency/binding/root-file mismatch — FAIL

The backend's original ML pin proposal is not the published Member 1 runtime. It is retained only as a historical proposal/dry-run record and must not be used to load the newly published model version without reconciliation.

| Package | Active backend / historical proposal | Member 1 published pin |
| --- | --- | --- |
| NumPy | 2.2.5 active | 2.2.6 |
| Pandas | 2.2.3 active | 2.3.3 |
| scikit-learn | 1.6.1 proposal | 1.7.2 |
| CatBoost | 1.2.8 proposal | 1.2.10 |
| joblib | 1.4.2 proposal | 1.6.0 |
| cloudpickle | 3.1.1 proposal | 3.1.3 |
| threadpoolctl | 3.6.0 proposal | 3.8.0 |
| SciPy | 1.15.3 proposal | 1.15.3 |
| Pydantic / core | 2.11.4 / 2.33.2 active | 2.14.4 / 2.50.5 |
| Pytest | 8.3.5 active | 9.2.0 |

Published Python support for the eight shared numerical/model pins was re-fetched: all declare support for both 3.10 and 3.11. That is not artifact compatibility evidence. A pip dry-run with the contradictory NumPy exact pins fails with ResolutionImpossible: [pin_conflict.txt](evidence/pin_conflict.txt). The active backend environment was not silently upgraded; it remains independently tested. Final integration needs one reconciled lock matching the frozen training artifacts and rerun tests under Python 3.11.

The supplied Member 1 metadata lacks the backend binding's `historical_feature_contract` and `input_features` fields. Do not pass it blindly as MODEL_METADATA or relax validation. Preserve the original metadata, and prepare a separate backend binding envelope (using the existing example) after feature precision/runtime parity is resolved. Set MODEL_ARTIFACT_DIR to the actual trained artifact directory before importing Member 1's inference module; its default is relative `artifacts`. The required callable signature is otherwise compatible.

The raw sample columns match the development plan and all rows load. Other format/policy differences need an explicit bridge: Member 1 supplies a summary JSON manifest and Parquet pipeline, while the loader accepts canonical CSV plus an exact per-order CSV manifest. The executed audit bridge verified published hashes/bounds before projecting names and stripping sealed outcomes. Member 1's raw schema is also stricter than the backend's nullable request envelope (distance >0, prep >=1, rating >=1, several required categorical inputs); its inference validator can reject requests accepted by the temporary API. Confirm the final API policy with the frozen package instead of silently tightening shared interfaces.

Shared root files now exist in main: README.md, requirements.txt, DATA.md, .env.example and .gitignore overlap this initially empty checkout. Do not overwrite Member 1's documentation or install both conflicting root locks. The final merge must preserve the ML sections and append/reconcile backend sections and environment fields. The local Member 2 branch still has no commit/common base established from that now-populated main; no merge or history rewrite was performed during the audit.

## Post-load maintenance correction

The first project-data probe attempted export inside the same uncommitted COPY transaction and hit the 30-second limit. That transaction cannot be vacuumed and leaves covering-index scans dependent on heap fetches. The corrected probe committed and ran `VACUUM (ANALYZE)` before reading; the full export then completed under the unchanged 30-second limit. See [initial failure](evidence/member1_initial_timeout.txt) and final plans above.

Module 2 now provides `python -m module_2_backend.database.maintenance`. The load CLI runs maintenance after its data transaction commits. Programmatic users of load_data must commit before maintenance; borrowed connections cannot run VACUUM in an active transaction. A regression verifies page visibility, unchanged data and restored autocommit. Maintenance is a separate post-commit phase: failure there does not mean the already committed ingestion was rolled back.

The six public demo orders were retained. Do not mix their 2026 train timestamps with the project's 2025 sealed chronology: use a clean dedicated database for project history, or obtain approval to remove the demo data. The audit used and removed private schemas; it did not reset the serving database.

## Reproduce the provided-project probe

These wrappers preserve the provided source and never fit or select a model. They intentionally use the pinned audit snapshot rather than a moving branch. Run from the repository root; outputs/intermediate data and the separate data-generation venv stay under ignored data/:

```powershell
git fetch origin
.\.venv\Scripts\python docs/audit/tools/fetch_member1_snapshot.py
py -3.10 -m venv data/audit/member1_data_env
.\data\audit\member1_data_env\Scripts\python -m pip install numpy==2.2.6 pandas==2.3.3 python-dateutil==3.0.0 pytz==2026.6 tzdata==2026.6 six==1.17.0
.\data\audit\member1_data_env\Scripts\python data/audit/member1_snapshot/module_1_ml/data/generate_data.py --n-orders 500000 --seed 42 --output data/audit/member1_orders.csv --sample-output data/audit/member1_regenerated_sample.csv
.\data\audit\member1_data_env\Scripts\python data/audit/member1_snapshot/module_1_ml/data/validate_data.py --input data/audit/member1_orders.csv
.\data\audit\member1_data_env\Scripts\python docs/audit/tools/prepare_member1_probe.py
.\.venv\Scripts\python -m docs.audit.tools.check_member1_backend
```

The wrappers use the unchanged pure reference function AST to compare features without importing/fitting its scikit-learn model pipeline. They are not evidence of trained-model loading. The PostgreSQL probe commits its private load before VACUUM and removes its private schema on success/failure. Raw transcripts only have trailing whitespace normalized for Git checks; result values/plans are retained.
