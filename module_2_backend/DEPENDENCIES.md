# Member 1 dependency manifest

**Current availability update:** read-only inspection fetched Member 1 commit `b52ec95908073331b9faacccd0fc46c5aa7453fa`. Sample, data scripts, split/schema/feature contracts, dependency pins and metadata are now available; learned model binaries are not. The provided generator was invoked unchanged, its validator passed 500,000 rows, the supplied sample matched exactly and all split hashes/bounds matched. A verified nonsealed SQL feature CSV is at ignored `data/member1_training_features.csv`. See docs/audit/MEMBER_1_INTEGRATION_REVIEW.md for actual timings and confirmed rounding/dependency/binding conflicts. The current dependency table is updated below; no trained-model compatibility is claimed.

| Dependency | Expected format / integration | Availability |
| --- | --- | --- |
| Raw schema | Exact CSV columns in test fixture; fields/types in API schemas and SQL | Published schema/sample available; final nullable API policy needs coordination |
| Historical semantics | contracts/feature_definitions.json version 1.0 | Resolved: user relayed Member 1 approval |
| Sample data | UTF-8 CSV; ISO-8601 timezone-aware timestamps; empty nullable cells | Provided 1,000-row sample exactly matches regeneration; backend fixture remains separate |
| 500,000 orders | Same CSV; positive integer IDs; enum spelling/case exact | Reproduced using unchanged Member 1 generator/seed; all 500,000 rows validated, projected/loaded and exported without training |
| Sealed split | Separate CSV order_id,split; train/validation/sealed_test; exact ID coverage | Published summary JSON hashes/bounds verified; audit per-order CSV projection preserves membership |
| Split provenance | Committed fixed seed and split script; later sealed period >=15%; source/license/generation details | Published script/seed/manifest available; before-fit runtime conduct remains unverified; no reassignment of splits |
| Preprocessing | Inside predict_delivery_time; receives raw order inputs + three historical values; nulls preserved | Source available; Member 1 handles calendar/preprocessing internally; reference rounds historical averages differently |
| Frozen predictor | Importable module_1_ml.inference.predict.predict_delivery_time(features: dict) -> float | Function source available; learned .cbm/.joblib binaries absent; temporary mode remains explicitly labeled |
| Metadata/artifacts | Model metadata JSON (example under contracts), fitted preprocessing, model files, package-specific pinned dependencies | Metadata/state JSON available but binding fields differ; fitted learned binaries/hash/runtime evidence still absent |
| Parity cases | Representative validation orders + frozen offline predictions, including cold starts and missing values | 425,000 feature rows compared: counts/nulls match but three-decimal reference averages differ; frozen prediction cases absent |
| Shared runtime versions | contracts/shared-runtime-constraints.txt; optional module_2_backend/requirements-model.txt; Python 3.11 final target | Published Member 1 pins differ; reconciled combined lock and actual frozen training-runtime confirmation pending |
| Artifact compatibility evidence | Training Python/platform, full package lock, serialization format/version, artifact hashes, frozen parity cases | Published current pins supplied; actual trained artifacts, hashes and load/prediction parity still pending |

Member 1 must remove sealed target and completion values **before** constructing the backend input CSV. Keep sealed labels in the evaluation-only location. The loader deliberately rejects them, rather than silently dropping labels. Completed outcomes may be missing; rider history counts only observations with a target. Prep is an estimate known at prediction time, never realized kitchen duration.

Member 1 integration: load CSV + manifest; export training_features.csv; train/freeze using SQL feature contract 1.0; implement the existing prediction function with fitted preprocessing internal; supply metadata and artifacts; set MODEL_MODE=member1 and MODEL_METADATA; run backend tests and real offline/API parity before evaluation handover.

No initial tasks have been assigned to Member 3. After model freeze, the team must prepare the development plan's validation/festival features and predictions, metadata, artifacts and tested environment. Backend does not generate evaluation results or analytical conclusions.

Local development remains Python 3.10.11; final integration remains Python 3.11. See docs/python_compatibility.md for the coordinated pin proposal, test commands and artifact compatibility gate. Approval of historical features does not imply approval of the newly proposed ML dependency versions.
