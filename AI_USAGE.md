# AI usage

## Member 1 (`RishiRaajhaA`) — data pipeline & ML module

Tool: Antigravity coding agent (Gemini). The agent scaffolded `contracts/`, `module_1_ml/`, and `DATA.md` under Member 1's direction and ran the local verification suite.

Actual mistakes caught and corrected during Member 1 development:

1. **Mixed fractional-second ISO8601 CSV timestamps.** `pd.to_datetime(df["completion_timestamp"], utc=True)` inferred `%Y-%m-%d %H:%M:%S.%f%z` from early rows and crashed with `ValueError` on `data/sample_orders_1k.csv` when a `.00`-second timestamp appeared without microseconds. Fixed all timestamp parsing across `validate_data.py`, `split_data.py`, and `preprocess.py` to pass `format="ISO8601"`, and verified against the 1k sample CSV and 25k festival dataset.
2. **Last-20 window ordering mismatch.** The initial reference implementation of `rider_avg_last_20` kept completed orders in a completion-time FIFO deque instead of sorting eligible completed orders (`completion_timestamp < prediction_timestamp`) by `(order_timestamp DESC, order_id DESC)`. Replaced it with a size-20 min-heap keyed on `(order_timestamp, order_id)` and added `test_rider_avg_last_20_sorts_by_order_timestamp_desc_order_id_desc` to lock the behavior.
3. **Timezone and cold-start null alignment.** Initial drafts used UTC calendar hours and pre-filled missing historical averages with training medians inside feature generation. Aligned `add_order_features()` to convert UTC timestamps to `Asia/Kolkata` for calendar features and kept unavailable historical averages as `NaN`/`NULL` so imputation stays exclusively inside train-fitted preprocessing.

## Member 2 (`Karthikeya Gutta`) — backend & PostgreSQL module

OpenAI Codex implemented and executed the backend under the user's direction. No subagents were used. All verification below was automated/agent-executed; no human review is claimed. Member 1's feature-contract approval was explicitly relayed by the user.

Actual mistakes found during this session:

1. **Missing-value replay in a generated test.** The first full fast test run had 35 passes and one failure: the parity test passed pandas NaN from a missing prep estimate directly to Pydantic, which correctly rejects nonfinite request measurements. Corrected the test's DataFrame-to-request conversion to map missing values to None, documented that serialization boundary for Member 1, and executed the corrected parity suite successfully. This was a test-boundary mistake, not permission to accept NaN in API inputs.
2. **Request logging configuration.** The initial generated API used a named logger without configuring its level/handler; an INFO request log would be suppressed by Python's default warning level. Code inspection caught this. Added an INFO stream handler to the module logger and disabled propagation to avoid duplicate records; local HTTP smoke verification checks actual emitted logs. No prior production logging claim is made.
3. **Document extraction command encoding.** The initial reference-reading command used Windows' default output encoding and failed on the rupee character with UnicodeEncodeError, so that extraction did not finish. Re-executed with PYTHONIOENCODING=utf-8 and read the remaining document content before implementation. This was a tool-command mistake, not a database defect.

Additional tool-command correction: the first staged-secret scan called load_dotenv() without a path from a stdin script; python-dotenv's automatic source-frame discovery raised AssertionError. Re-executed with the explicit `.env` path. The scan completed and found no local database password in any staged file.

Additional preventive correction during review: sanitized request-validation errors to avoid echoing nonfinite or sensitive raw payload values. Tests explicitly send NaN/Infinity/-Infinity and verify 422 responses. Candidate index plans were measured on only six fixture rows; no real-history speedup, trained-model integration, accuracy or human verification has been invented.

Python compatibility follow-up: retained the host Python 3.10.11 installation and final integration target Python 3.11. Executed 39 backend tests successfully under Windows 3.10.11 and isolated Docker/Linux 3.11.11 using identical backend pins. Published an explicitly unagreed shared ML pin proposal, verified Python metadata and Windows wheels for both versions, and documented the future artifact compatibility gate. No real-model compatibility or Member 1 agreement on ML package versions is claimed.

## Independent audit corrections

The original 39-test suite passed when rerun, but additional adversarial cases found actual defects. The first new run had 17 failures; additional readiness/quoted-CSV cases had two failures, and UTF-8 metadata had one Windows decoding failure. These are retained in docs/audit/evidence. Confirmed mistakes and corrections:

1. Set-based CSV header comparison accepted duplicate columns, and truncated nullable rows were silently filled with None. Strict header cardinality/record width checks now reject both; malformed quoting now becomes a line-numbered ValueError rather than a raw csv.Error.
2. Numeric request fields accepted booleans and integers outside PostgreSQL's ranges. Added boolean rejection and matching signed 64/32-bit bounds; adversarial requests now get 422.
3. Model metadata coerced null version to "None", allowed blank/duplicate input names and accepted a noncallable predictor export. Startup validation now rejects these packages.
4. Model results True and numeric strings were converted to successful float predictions; an invalid string was wrongly treated as a client 422. Enforce a real numeric scalar and return 503 for invalid model output.
5. Sanitized HTTP errors still had unsanitized logger.exception tracebacks. A test's planted fake password appeared in logs. Log only failure category/exception class, and verify the fake secret is absent. No claim that real credentials were exposed is made.
6. Git SHA lookup used the process cwd. It now anchors to the code repository; the test verifies that path. No actual commit exists yet, so the endpoint honestly reports unknown and release traceability remains failed.
7. The per-order training export re-scanned zone-hour/rider history and timed out after 30 seconds on a disposable 500,000-row diagnostic fixture. Bulk SQL now uses event prefixes for count/zone features and indexed top-20 lookup, with boundaries/eligibility unchanged. Actual full export and 500,000-row validated ingestion are measured in the audit; no real-history or model-performance claim is made.
8. Health was green after a required feature column was removed from a private test schema. It now checks all required order columns and correctly returns 503 for the damaged schema.
9. Model metadata used Windows' default encoding and failed on valid UTF-8 non-ASCII model versions. Explicit UTF-8 decoding fixes the reproduced failure.
10. Benchmark probes only used the newest orders, which can all be in a sealed tail. Sampling now covers the latest order in each available split; a regression verifies a three-row sealed-tail case.
11. The audit's initial export optimization used numeric zone sums while live SQL still averaged float8 values. A later exact-equality case caught 0.10000000000000002 live versus 0.1 offline, despite approximate tests passing. Both paths now use the same numeric sum/count arithmetic and trim_scale normalization before float64 conversion. An exact fractional regression guards this correction. This was an AI-generated mistake during the audit itself, not an inherited defect.

Additional verified hardening: reject source/manifest mutation during loading, preserve atomicity for caller-owned connections using savepoints, and test concurrent exact-source loads. An audit harness initially emitted PostgreSQL's timestamp text with `+00`, which strict input validation rejected; fixed the harness to export canonical UTC `...Z`, without relaxing the loader. A report-reading command also omitted UTF-8 and failed on package metadata; rerunning with an explicit encoding corrected that tool-command error.

The requirement audit and raw evidence are linked from docs/audit/MODULE_2_AUDIT.md. All checks were agent-executed; no human review or real trained-model compatibility is claimed. Learned model/artifact provenance, shared precision/runtime agreement, pre-fit sealing-conduct verification and author-attributed release commits remain outstanding; later paragraphs update newly available data/source evidence.

Late dependency verification corrected an additional audit mistake: the draft repeated the original empty-repository assumption and marked all Member 1 inputs unavailable. A read-only remote check found new committed sample/contracts/generator/metadata/pins. The unchanged provided generator was then invoked in a separate, pinned data environment (not implemented or trained by Member 2). Its 500,000 rows validated; all 1,000 sample rows and published split hashes/bounds matched. The resulting data was projected without sealed outcomes, loaded, exported and compared against the provided reference. Published average rounding produces real cross-module feature mismatches, and exact dependency pins/binding formats conflict. These remain explicit integration FAILs; Member 1's source/model selection was not changed. Learned binaries remain absent, so no real prediction/accuracy result was accepted.

The first provided-history probe also exposed a maintenance/workflow omission: export inside an uncommitted large COPY transaction hit the 30-second limit. Committing and vacuuming allowed covering-index visibility and completed the real export within the same limit. The CLI now runs VACUUM ANALYZE after ingestion commits; a standalone command and page-visibility/data-preservation regression cover programmatic use. Maintenance is correctly documented as separate from ingestion atomicity. Reproducible audit wrapper snapshots are under docs/audit/tools; they never fit models.

The final policy review corrected another substantive AI mistake: the generated feature-definition file had added a blanket exclusion of sealed rows that was not in the approved verbal zone-feature definition. Initially the audit mistakenly treated that generated clause as authoritative and called the mismatch an unresolved shared-policy decision. The correct rule permits earlier known prep estimates while prohibiting sealed outcomes. Both SQL paths and the documentation were corrected to that intended rule; migration 002 replaces the legacy partial zone index without changing table data. The two-row counterexample now matches Member 1 (10.0), with rider outcome features still null/zero. New index-migration and known-input regressions pass. Only Member 1's independent three-decimal rounding difference remains unresolved; no source edit or model training was done in its module.

## Integration-readiness follow-up

Preserved the original staged implementation in an external verified 90-file archive, then transferred backend-owned files to a separate worktree based on main. Repository-local Member 2 identity was supplied by the user. Member 1 source, root requirements and root environment defaults were preserved; backend documentation was appended. Historical reports retain their original execution scope.

Added separate label-free sealed/festival SQL exports and artifact-hash plus initialization readiness gates. Test model bytes are explicitly fake; no real ML compatibility is asserted. A preparation command initially attempted to import a nonexistent apply_indexes function from the CLI module; execution stopped before loading data. The corrected workflow executes the existing SQL script, without changing Member 1 code or weakening validation.

The Python 3.11 proposal uses published Member 1 pins in an isolated Docker volume, preserving the Python 3.10 backend. Passing package resolution/imports and fixture tests are separate from unavailable trained-model provenance/parity. Full-precision source agreement and nullable policy remain pending Member 1.


# AI usage

## Member 3 (VIGNESVARAN) — evaluation module

Tool: Cursor, with the Grok coding agent. The agent drafted `module_3_evaluation/` from the team plan and the Member 1 handover contract. The checks below were applied while reviewing that draft, and they are encoded in the tests.

1. **Rounded handover versus training metrics.** Copying MAE from `model_metadata.json` would have treated training-time scores (unrounded predictions) as identical to scores on `validation_predictions.csv` (predictions stored to 0.001 minutes). `run_evaluation` recomputes MAE, RMSE, mean residual, and P90 from the CSV, and the report prints the training-time MAE beside that figure.

2. **Residual sign.** The residual is predicted minus actual, locked by `test_regression_metrics_and_residual_sign`. A negative residual is a quote that is shorter than the delivery. Flipping the subtraction would swap the operations advice (pad a short quote versus trim a long one) without changing MAE.

3. **Sealed test stays sealed.** The entry point reads only `evaluation_handover/` validation and festival files. It does not load `data/processed/test_labels_sealed.parquet` and it does not pass `--run-sealed-test`. Scoring the sealed labels while writing the error analysis would break the split rule Member 1 already committed.

## Final integration: OpenAI Codex, 2026-12-15

No subagents were used. Actual mistakes corrected: Windows path separators made the first freeze checker reject valid SQL provenance (normalize paths); a fixed HTTP smoke port was Windows-reserved (choose an available port); native PowerShell stderr formatting made successful informational logs look like command failures (capture subprocess return codes). Existing tests were preserved. No sealed labels were opened and no original-model equivalence is claimed.

## Final evaluation closure

The earlier statements that labels were unopened describe the pre-evaluation stage. After explicit user authorization and a committed pre-access freeze, exactly one held-out evaluation ran. No labels were committed, and no tuning or model/prediction changes followed it. The one-shot evaluator and four fixture-only alignment tests are the only new analytical code; no independent module development resumed.
