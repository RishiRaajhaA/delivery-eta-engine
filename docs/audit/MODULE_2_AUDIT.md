# Module 2 independent engineering audit

Audit completed: 2026-12-15 (Asia/Calcutta); executions span December 14?15. This is a new inspection and execution pass, not acceptance of earlier generated claims. No human verification or separate human reviewer is claimed. Only Module 2 and its existing shared contracts/configuration/documentation were changed. No Member 1/3 module was modified; no task was assigned to Member 3.

**Conclusion: the corrected backend passes the executed tests and diagnostic workload; the repository is not ready as a final hackathon submission.** Member 1 source/sample/contracts were discovered in a final remote check; its 500,000-row history was reproduced, validated and profiled. Learned model binaries and complete final evaluation outputs remain absent, and actual cross-module feature precision/runtime/binding mismatches are confirmed. The Member 2 checkout has no commit and `/version` returns `unknown`, so release traceability fails. Stretch omissions are identified separately from mandatory requirements.

Disposition: **40 PASS, 9 BLOCKED, 7 FAIL** across 56 requirements. Four FAILs are optional stretch omissions; three are release/integration failures (Member 2 SHA/commit, actual cross-module mean precision parity, and combined runtime/binding/root-file compatibility).

## References and interpretation

All three supplied documents were re-extracted and read. Their SHA-256 values and sizes are recorded in [references_security.json](evidence/references_security.json).

* **H**: AI_ML_Intern_Hiring_Hackathon___Value Health.pdf — general production/data expectations pp. 3–4, Track B pp. 6–7, kickoff adaptability p. 12, submission pp. 14–15.
* **B**: Track_B_Food_Delivery_Time_Prediction 1.pdf — data/split p. 1, database/window/index/shift requirements p. 2, reproducibility p. 3, scoring p. 4, submission p. 5.
* **P**: Track_B_Team_Development_Plan.docx — shared contracts sections 01/02, Member 2 section 04, handover/release sections 05/06.
* **U**: user's master implementation request, subsequent approval of historical contract 1.0, Python compatibility instructions and this audit request.

B specifically says bring your own data and sealed test set; H describes organiser-provided data. The audit follows the track-specific requirement and Member 1's assigned data ownership. Python 3.10.11 remains the unchanged local runtime; Python 3.11 remains the final integration target. The user's approved historical semantics govern eligibility and boundaries; no feature values, ownership or inference function signature were changed.

The pre-audit staged source tree is Git tree object `c8ee07f4de0e184e01b38de109e3b0b282457cbf`. This is an index snapshot, **not a commit, author attribution or submission SHA**. The audit does not fabricate a release commit.

## Re-executed evidence

| Execution | Actual result | Evidence |
| --- | --- | --- |
| Original checkout suite | 39 passed, one warning, 4.59s | Executed before fixes in this audit; earlier reports were not relied on |
| First adversarial suite, before fixes | 17 failed, 3 passed | [adversarial_before.xml](evidence/adversarial_before.xml) |
| Additional readiness/quoted-CSV cases before fixes | 2 failed | [secondary_before.xml](evidence/secondary_before.xml) |
| UTF-8 metadata case before fix | 1 failed on Windows | [metadata_before.xml](evidence/metadata_before.xml) |
| Exact fractional parity after initial optimization | 1 failed (0.10000000000000002 vs 0.1) | [precision_before.xml](evidence/precision_before.xml) |
| Final Windows Python 3.10.11 suite | **76 passed**, zero failed/skipped, one warning, 26.85s | [backend_after.xml](evidence/backend_after.xml) |
| Final Linux Docker Python 3.11.11 suite | **76 passed**, zero failed/skipped, one warning, 6.81s | [python311_final.txt](evidence/python311_final.txt) |
| 3.10 grammar / installed version metadata | 22 Python files and 31 locked distributions checked | [python310_metadata.json](evidence/python310_metadata.json); 3.11 check in its transcript |
| Backend dependency integrity | pip check passed on both runtimes | 3.11 transcript; local command executed again |
| Optional ML dependency proposal | Windows 3.10 binary-only dry-run resolved; packages were not installed | [model_dependency_resolution.json](evidence/model_dependency_resolution.json) |
| Live HTTP after restarting the old agent-started API with audited code | health/version/docs/OpenAPI/predict 200; invalid huge ID, boolean measurement and target input 422 | [http_smoke.json](evidence/http_smoke.json) |
| Setup command rerun | Existing venv preserved; pinned installation, Compose health, migrations and indexes succeeded | `powershell -ExecutionPolicy Bypass -File module_2_backend/scripts/setup.ps1` executed |
| Private workload cleanup | No audit/test/benchmark schemas remained; six public fixture rows retained | Executed database query; recorded final receipt |

Both runtime suites emit the same Starlette/AnyIO deprecated alias warning. No test skip hides a missing database. Tests create/drop private UUID schemas. Real HTTP predictions are explicitly labeled `temporary_predictor`; their values are not ML accuracy evidence.

## Confirmed defects and corrections

| ID | Initial defect and demonstrated consequence | Correction / verification |
| --- | --- | --- |
| F1 | CSV header validation used a set, silently accepting duplicate columns; DictReader filled truncated nullable records with None. Malformed quoting leaked a raw csv.Error without the promised line context. | Validate exact header cardinality and row width, enable strict parsing, wrap parser failures with physical line numbers. Three malformed-input regression cases now pass; loads roll back. Recheck source/manifest hashes before insertion, and test a source file changed during validation. |
| F2 | API accepted integers larger than PostgreSQL bigint/int and booleans as numeric measurements/IDs. Six adversarial requests returned 200. | Bound IDs/counts to PostgreSQL types and reject booleans for numeric fields. Those requests now return 422. |
| F3 | Metadata accepted a null version as string "None", blank/duplicate input names and a noncallable predictor. Such a package could falsely appear ready. | Require a nonblank string version, unique nonblank input names and a callable export. All invalid-package cases fail initialization. |
| F4 | Model output True became 1.0, numeric strings became successful predictions, and an invalid string became a client 422. | Require a real numeric scalar before conversion; nonnumeric/bool/null/invalid finite durations produce service failure 503. NumPy real scalar types remain supported through numbers.Real. |
| F5 | logger.exception wrote raw dependency exception text and tracebacks, including a planted fake password, despite sanitized HTTP responses. | Log failure categories and exception class only. Regression injects a fake password and checks both feature and health failure logs. No actual local password was found in scanned repository files. |
| F6 | Git SHA lookup depended on process cwd and could report another repository's commit. | Anchor Git subprocess cwd to this code repository. Regression verifies the anchored path. The actual absent commit remains an honest release FAIL. |
| F7 | Full export repeated rider lifetime/zone-hour scans for each output order and timed out at the configured 30 seconds on a 500,000-row workload. | Use SQL event prefixes for bulk completion counts and zone sums/counts, keeping strict time boundaries; use the same rider eligibility/order with LIMIT 20. All manual/oracle/parity tests pass, and full diagnostic export completes. |
| F8 | `/health` checked only order_id/table access and reported 200 after a required prep_time_min column was removed in an isolated schema. | Check the full required order-column projection and ingestion table. The damaged-schema regression now returns 503. |
| F9 | Model metadata used the Windows default code page; valid UTF-8 non-ASCII model versions failed to load. | Read metadata explicitly as UTF-8. The reproduced Windows decoding failure is fixed and tested on both runtimes. |
| F10 | Benchmark probes selected only the three newest orders. A sealed tail could give no training/validation probes and empty zone histories. | Sample the latest order from each available split. Regression uses a three-row sealed tail and verifies train/validation/sealed coverage. |
| F11 | During the audit, the first optimized bulk zone average used numeric arithmetic while live SQL still used float8 AVG. Approximate tests passed but an exact fractional case failed. | Use identical numeric sum/count arithmetic with trim_scale normalization before float64 conversion in both paths. Fractional live/export equality is now explicitly tested; final scale/test evidence follows this correction. |

Post-load maintenance was also corrected after the provided-history check: the CLI now commits data before VACUUM ANALYZE and a page-visibility/data-preservation regression covers the helper. The audit also gives caller-supplied loader connections a savepoint, tests concurrent exact-source ingestion and rollback after a chronology failure, and tests nonfinite values directly against PostgreSQL constraints. The feature contract's documentation now describes semantically equivalent live/bulk SQL rather than claiming both paths execute the same query text.

Independent feature verification uses a Python oracle that does not import or reproduce the SQL query. Two fixed seeds produce 320 request cases with repeated timestamps, microsecond differences, unavailable outcomes, missing estimates, multiple riders/zones and sealed rows. Every case checks live SQL; every nonsealed row checks the bulk export. Existing small manually verifiable cases cover last-20 deterministic ties, exact hour boundaries, strict completion equality, offsets and cold starts. No leakage was observed in those cases. Delayed ingestion/corrected timestamps remain an explicitly unmodeled availability assumption.

## Earlier 500,000-row diagnostic workload

These diagnostic measurements predate the final known-input index correction; current regenerated-project measurements are in the integration review. This is an ephemeral SQL **test fixture**, not Member 1's synthetic-data pipeline, actual project history, a realistic delivery dataset or scoring evidence. It has 1,000 riders, three zones, one order per second, one-minute completion delay, some missing prep estimates and a 70/15/15 chronological split. Sealed outcomes are absent. Arbitrary targets exercise storage/aggregation only; they have no accuracy meaning. Generated CSVs are temporary and removed. Public serving data is untouched.

| Measurement | Actual result | Evidence |
| --- | --- | --- |
| Legacy bulk query on 500,000 rows | Timed out after 30.0165s | [scale_before.json](evidence/scale_before.json) |
| Optimized SQL plan, first two runs | 11.6558s / 11.7113s wall time, 425,000 output rows | [scale_after.json](evidence/scale_after.json), [scale_after_final.json](evidence/scale_after_final.json) |
| Prior end-to-end optimized SQL plan (before numeric normalization) | 10.3294s wall time | [scale_end_to_end.json](evidence/scale_end_to_end.json) |
| Final numeric-normalized SQL plan | 13.2906s wall time, 425,000 output rows | [scale_numeric_final.json](evidence/scale_numeric_final.json) |
| Full DataFrame from actual export function | 425,000 rows, zero sealed rows, 13.7093s wall time; four sampled rows match live values | Final numeric report; earlier DataFrame runs took 11.0855s / 12.2026s |
| Actual validated loader on diagnostic UTC CSV + manifest | 500,000 loaded in 14.0119s; rerun already_loaded; 500,000 retained in private table | Final numeric report |
| Final live query without the two candidate indexes | 48.194 / 48.288 / 50.063 ms, one warmed validation probe | Full plans/buffers in final numeric report |
| Same live query with indexes | 1.112 / 1.078 / 1.029 ms; both rider and zone indexes used | Full plans/buffers in final numeric report |

The canceled legacy query gives a timeout bound, not an exact old execution time. Warm-cache effects, different runs and one diagnostic distribution prohibit a production latency/speedup claim. Heavy rider concentration, long delays, disk pressure and concurrent serving still need profiling on real history. The DataFrame is materialized in memory. These limitations are not marked PASS.

One audit harness mistake was caught during execution: PostgreSQL COPY emitted timestamp offsets like `+00`, which Pydantic did not accept as the agreed canonical input. The initial ingestion diagnostic failed before loading. The harness was corrected to emit explicit UTC `...Z` timestamps; the loader was not weakened. The successful final run above includes actual validation/COPY and idempotence.

## Final remote discovery and provided-project verification

A final `git ls-remote`/fetch found commits added after the initial empty clone. The initial audit draft incorrectly repeated that all Member 1 inputs were unavailable; that assumption was corrected. The [Member 1 integration review](MEMBER_1_INTEGRATION_REVIEW.md) records inspected commits, actual published formats/versions and unresolved differences. The main branch already contains Member 1 files; this audit did not merge or overwrite them.

The unchanged Member 1 generator was invoked with seed 42 under its published NumPy/Pandas data pins; its validator passed 500,000 rows. All 1,000 supplied sample rows matched exactly, as did all split ID hashes/timestamp boundaries. Sealed outcomes were stripped before actual backend loading. The final project-history rerun ingested 500,000 rows in 11.9463s; the full 425,000-row DataFrame export took 14.2209s after commit and VACUUM ANALYZE. Raw plans, null/count/precision comparisons and provenance are in [member1_backend_integration.json](evidence/member1_backend_integration.json) and [member1_data_provenance.json](evidence/member1_data_provenance.json). The nonsealed SQL export is at ignored `data/member1_training_features.csv`.

The provided reference rounds historical averages to three decimals, whereas the approved SQL contract preserves the mean. The measured nonsealed comparison has zero null/count mismatches, but 217,022 rider-average and 338,503 zone-average differences greater than 1e-9, maximum approximately 0.0005. The supplied metadata says its feature source was the Python reference. These are feature mismatches, not measured model prediction errors: learned binaries are missing. This is a current integration FAIL and was not silently hidden by rounding the backend or editing Member 1.

A synthetic unlabeled two-row probe exposed an AI-added blanket sealed-row exclusion: the reference returned 10.0 while the initial SQL returned null. That restriction was not in the user-approved verbal definition. The audit restored eligibility for earlier known prep estimates while continuing to prohibit sealed outcomes, updated the covering index with migration 002, and verified 10.0 on both paths. See [before](evidence/member1_sealed_input_policy_before.json) and [corrected result](evidence/member1_sealed_input_policy.json). No actual sealed labels or predictions were used. The remaining reference mismatch is three-decimal rounding, including its final-scoring fallback. Separately, the supplied cold-start medians exactly match recomputed training-only aggregates: [consistency check](evidence/member1_metadata_consistency.json); this does not verify model metrics.

The initial project-data probe timed out at 30 seconds while exporting in an uncommitted bulk-load transaction. After commit/VACUUM, the same bounded export completed. Post-load maintenance was missing from the CLI workflow; it now runs after the data commit, with a standalone maintenance command and page-visibility/data-preservation regression. See [initial condition/error](evidence/member1_initial_timeout.txt). This operational correction is separate from the diagnostic query optimization.

Published exact pins also differ from the active backend/historical proposal; a contradictory NumPy pip dry-run fails. Member 1 raw metadata does not match the backend binding shape, and root files now overlap. Details and resolution steps are recorded in the integration review. No unavailable weights, train-time provenance or reported MAE were marked verified. The locally regenerated files remain ignored and no model training/selection or sealed-label evaluation was run.

The generated contract file also incorrectly added a blanket sealed-row exclusion beyond the approved verbal feature definition. That AI-added restriction was removed for earlier known prep inputs only; sealed outcomes remain prohibited. Migration 002 replaces the old partial zone index with the known-input index. A migration/data-preservation test, two-row policy regression, independent oracle and refreshed full project-history plans verify the correction. This restores the approved semantics instead of treating an earlier generated file as an instruction.

## Requirement-by-requirement disposition

PASS means observed within the stated evidence scope, not proof for all data or release readiness. FAIL means a requirement is absent/unmet in this checkout. BLOCKED means necessary external input/authorization/evidence is unavailable. Stretch FAIL rows are optional and do not imply missing mandatory work.

| ID | Requirement / source | Priority | Status | Evidence or unresolved condition |
| --- | --- | --- | --- | --- |
| R01 | Read references, resolve conflicts; U | Core | PASS | Re-extracted/read all three; hashes and precedence above. |
| R02 | Assigned module/branch and ownership; P04/U | Core | PASS | feature/backend-database; only Member 2/shared files changed; remote Member 1 source was inspected in an ignored snapshot without editing/merging it. |
| R03 | Keep local 3.10.11, support 3.10/3.11, target 3.11; U/P01 | Core | PASS | Actual 76-test runs on both; host interpreter unchanged; no 3.11-exclusive source syntax/API used. Native Windows 3.11 is not tested. |
| R04 | Pinned backend dependencies and integrity; H3/B3 | Core | PASS | Same 31-pin lock installed/tested under both runtimes; pip check passed. |
| R05 | Shared NumPy/Pandas/ML/serialization agreement; P01/U | Core | BLOCKED | Published Member 1 pins now available and conflict with active backend/historical proposal. Combined lock and frozen artifact runtime need coordination; no blind upgrade. |
| R06 | PostgreSQL Compose persistence/health/environment; H3/B1/P04 | Core | PASS | Running postgres:16.8 healthy; named volume, loopback port, environment configuration; setup rerun succeeded. |
| R07 | Reproducible schema/migrations; H3/B5/P04 | Core | PASS | New private schemas initialized throughout tests; repeated initialization/ledger test passes. No destructive reset. |
| R08 | Wide-vs-normalized/store rationale; H3/B2 | Core | PASS | Data-model/architecture docs match snapshot access patterns; no unused dimensions or indexes claimed. |
| R09 | Correct types, PK and integrity constraints; B2/P01 | Core | PASS | Real PostgreSQL negative/enum/nonfinite/completion/sealed/uniqueness tests; 64/32-bit input alignment fixed. |
| R10 | UTC-aware timestamp handling; P01/U | Core | PASS | Offset parity, naive-time rejection and strict timestamp-boundary tests; canonical UTC ingestion. |
| R11 | Clear malformed-data handling and atomic loads; H3/P04 | Core | PASS | Duplicate/truncated/quoted CSV rejection, line errors, changed-file detection and rollback tests. |
| R12 | Repeatable/concurrent ingestion; P04/U | Core | PASS | Exact rerun, changed-manifest/conflicting-ID failures, two concurrent loaders, savepoint rollback all tested. |
| R13 | Loader suitable for at least 500,000 rows; U/P04 | Core | PASS | Actual 500,000-row diagnostic CSV passed validation/COPY in 14.0119s, then already_loaded. Scope is diagnostic only. |
| R14 | Actual project history/sample and provenance; B1/B3/P02 | Core | PASS | Provided generator/seed reproduced and validated on 500,000 rows; all 1,000 sample rows, split ID hashes and timestamp bounds match. Source/runtime/hash evidence is linked in the integration review. |
| R15 | Preserve manifest membership and chronology; P01/U | Core | PASS | Exact coverage, duplicates, cross-boundary chronology and unchanged export memberships tested. |
| R16 | Seal later test >=15% before modeling; B1/B3/P01 | Core | BLOCKED | Committed seed/script/manifest now available; regenerated membership is 70/15/15 and hashes match. Historical pre-fit sealing/tuning conduct is not independently certified by source commit order alone. |
| R17 | rider_avg_last_20 exact semantics; P01/U contract 1.0 | Core | PASS | 25-order manual deterministic test, unfinished/equal-time exclusion, independent oracle and bulk/live parity. |
| R18 | rider_completed_order_count exact semantics; P01/U | Core | PASS | Counts all eligible nonmissing completed outcomes; independent oracle/manual count and cold starts. |
| R19 | zone_avg_prep_last_hour exact semantics; P01/U | Core | PASS | Exact [t−1h,t) boundaries, timestamp peers, missing prep, future/sealed and incomplete-estimate cases. |
| R20 | Current/future/unavailable outcomes excluded; B2/P01/U | Core | PASS | Manual and 320 oracle cases; completion must strictly precede prediction. No observed leakage in tested scope. |
| R21 | Explicit-frame SQL window features/equivalent as-of logic; B2 | Core | PASS | Live as-of predicates plus ranking; bulk event prefixes with explicit 1 PRECEDING frame; executed by tests and scale workload. |
| R22 | Cold starts and missing historical observations; P04/U | Core | PASS | Null averages/count zero, null prep ignored, empty export columns; no future/global imputation introduced. |
| R23 | Offline/live features and export interface; P02/P04 | Core | PASS | DataFrame and dictionary interfaces retained; independent oracle and full diagnostic export plus four scale parity samples. |
| R24 | No target inference input / sealed outcomes exposure; P01/P02/U | Core | PASS | API forbids target/completion; database rejects sealed outcomes; 425,000-row export has zero sealed rows. |
| R25 | Real preprocessing and Member 1 calendar/band features; P01/P02 | Core | BLOCKED | Owned source now available: Asia/Kolkata calendar/preprocessing internal. Trained binaries/final feature-source parity missing; reference precision differs from SQL. |
| R26 | Choose indexes from actual access patterns; B2/H3 | Core | PASS | Rider/time and zone/hour indexes both used in diagnostic plans; no speculative extra indexes added. |
| R27 | EXPLAIN ANALYZE/BUFFERS before/after at 500,000-row scale; B2 | Core | PASS | Full diagnostic and regenerated project-history plans/buffers and actual row counts retained; source-specific measurements do not certify worst-case production latency. |
| R28 | Real-history query optimization/certification; B2/P04 | Core | PASS | Regenerated/validated Member 1 500,000-row project history profiled after commit/VACUUM; both indexes used, full export completed under the unchanged timeout. No production/worst-case latency guarantee. |
| R29 | Efficient bulk feature export; P04/U | Core | PASS | Legacy timeout reproduced; corrected export/actual 425,000-row DataFrame complete within the configured timeout on diagnostic data. Memory/worst-case limits documented. |
| R30 | Partition/serving trade-off design; H3/B2/P04 | Core | PASS | Written design explains monthly range pruning, rider lifetime cost, global-PK change and direct-SQL vs TTL trade-offs; no partition execution claimed. |
| R31 | Demonstrate adaptable schema migration; H12/B2/P04 | Core | PASS | Ingestion-audit migration/ledger executes repeatedly without rewriting shared orders contract. This is a documented example. |
| R32 | Implement actual announced kickoff change; H12/B2 | Core | BLOCKED | No additional concrete kickoff data-layer requirement supplied; example is not presented as that implementation. |
| R33 | Required predict/health/version/docs endpoints; H4/B3/P02 | Core | PASS | TestClient and actual post-fix HTTP execution, documented OpenAPI and response fields. |
| R34 | Validate inputs and reject invalid model outputs; H3/P04 | Core | PASS | Finite values, enums, missing inputs, unknown/target fields, integer bounds and fake model output cases pass. |
| R35 | DB/model failure handling and readiness; H3/P04 | Core | PASS | 503 error cases, invalid metadata/callables, missing-column health test; actual readiness remains limited to columns/predictor presence. |
| R36 | Replaceable predict_delivery_time adapter; P02/P04 | Core | PASS | Fake module exercises stable interface, metadata and direct/API parity; explicitly not real ML integration. |
| R37 | Frozen real model/artifact loading and real prediction parity; P02/P06/U | Core | BLOCKED | Source/metadata now available; learned binaries, actual artifact runtime/hashes and frozen offline prediction cases absent. The measured precision mismatch must also be resolved; the unsupported sealed-input exclusion was corrected. |
| R38 | Temporary predictor explicitly labeled and opt-in; P02/U | Core | PASS | Default unavailable mode tested; actual HTTP response labels temporary formula/model version. |
| R39 | Request logging without leaking secrets; H3/P04 | Core | PASS | Request ID/status/time observed; injected fake-secret exception absent from corrected error logs. |
| R40 | No committed credentials/large outputs; H3/B3 | Core | PASS | Blank example password, ignored env/venv/data/artifacts; known local password scan zero; no Member 2 HEAD. Fetched Member 1 history is not claimed to have received a complete secret audit. Scope does not claim external-account secret auditing. |
| R41 | Version endpoint code-root SHA lookup; H4/B3 | Core | PASS | cwd regression and live response tested; absent release SHA is a separate FAIL. |
| R42 | Real commit SHA and attributable Member 2 commit; H14–15/B5/P06 | Core | FAIL | No Member 2 commit/author configured (fetched Member 1 commits do exist); actual endpoint reports unknown. Must create a reviewed commit under the real author identity. No identity fabricated. |
| R43 | Executed automated tests and API smoke tests; H3/B3/P04 | Core | PASS | Final 76 tests on each interpreter, no failed/skipped tests; actual HTTP smoke checks recorded. |
| R44 | Backend architecture/schema/API/runbook/limitations docs; H4/B3/P04 | Core | PASS | Corrected stale same-query/performance/readiness claims; docs now name actual files, evidence and remaining limits. |
| R45 | Factual AI_USAGE and dependency/handover manifest; B5/P04/P06 | Core | PASS | Corrected backend findings plus independently confirmed cross-module conflicts with failure/code/plan evidence, fixes and retests; no human verification invented; external dependencies listed. |
| R46 | Reproduce final system/data/model from fresh clone; H3/B3/P06 | Core | BLOCKED | Local setup and fresh 3.11 container install pass; project data regenerated, but learned binaries, shared-root reconciliation and Member 2 release commit are missing. |
| R47 | Naive baseline, two trained models, MAE and final predictions; B1/B5/P03 | Team core | BLOCKED | Member 1 code/metadata now available, but claimed metrics not accepted without artifacts/reproduction; no training or final predictions.csv fabricated. |
| R48 | Festival-shift evaluation/explainability/error analysis/recommendations; B2/B5/P05 | Team core | BLOCKED | Member 1 generator and reported shift metadata exist, but learned artifacts/prepared prediction tables/reports are absent; no analytics invented or initial tasks assigned. |
| R49 | Complete data source/license/gaps/split DATA.md; B3/B5/P03 | Team core | PASS | Member 1 DATA.md/source now inspected; synthetic generator/seed/sample/hash/split facts verified and reflected in backend data docs. Realism/model-fit conduct not certified; preserve both sections during root merge. |
| R50 | Main-branch repository submission/merge and frozen evaluation handover; B5/P06 | Team core | BLOCKED | User has not authorized publishing/merging; real artifacts and final Member 3 package absent. |
| R51 | Declarative partitions/pruning evidence; B2 | Stretch | FAIL | Not implemented or claimed. Design exists; no mandatory penalty inferred. |
| R52 | NoSQL/TTL feature serving; B2 | Stretch | FAIL | Not implemented or claimed; direct SQL serving documented. |
| R53 | App Dockerfile/CI workflow; H4/B3 | Stretch | FAIL | Test-container profile is not an app image or CI workflow; neither is present. |
| R54 | Public deployed URL; H4/B3 | Stretch | FAIL | No deployment performed. Local API is not represented as public deployment. |
| R55 | Actual Member 1 reference/SQL feature parity; P02/P06 | Core integration | FAIL | Full nonsealed comparison finds 217,022 rider-average and 338,503 zone-average differences >1e-9 (max ~0.0005), with matching counts/nulls, from Member 1 rounding. The sealed-input exclusion was fixed and now matches. Requires a matched SQL-based final training/scoring path or explicit precision agreement. |
| R56 | Published Member 1 dependency/binding/root-file compatibility; P01/P02/P06 | Core integration | FAIL | Shared exact pins conflict; metadata lacks backend binding fields; summary JSON/split names need projection and root files overlap. Do not merge/install blindly. Coordination/envelope/runtime reconciliation remains outstanding. |

## Reproduce the audit

Run from the workspace root with Docker Desktop running:

```powershell
powershell -ExecutionPolicy Bypass -File module_2_backend/scripts/setup.ps1
.\.venv\Scripts\python -m pytest module_2_backend/tests -q
.\.venv\Scripts\python module_2_backend/scripts/verify_python.py
.\.venv\Scripts\python -m pip check
docker compose --profile compatibility run --rm compatibility
.\.venv\Scripts\python -m module_2_backend.database.audit_scale data/audit/recheck.json --verify-ingestion
```

The stress command creates only disposable diagnostic data and can consume substantial memory/disk. It does not drop/reset public data or user volumes. Use the root README's serving command and HTTP example for live checks; the audited temporary API is currently running on loopback port 8000. No commit, push, merge, system Python upgrade, real model training or evaluation was performed.
