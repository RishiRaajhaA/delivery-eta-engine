# Integration changes

Work stays on integration/final. No push, branch deletion, history rewrite or main merge occurred. Member2 fast-forwards from main; Member3 merges with both original README versions and AI usage retained. Integration commits use Codex Integration, not a member identity.

1. Unified pinned runtime including missing FastAPI, HTTPX, Psycopg and dotenv dependencies; corrected root environment/compose defaults.
2. Corrected runtime artifact directory lookup; enforce saved feature order; reject nonfinite/bool/fractional direct numeric inputs.
3. Removed Python historical rounding and missing-prep window poisoning. SQL remains authoritative; all 425000 dev rows compared to reference within 1e-9.
4. Reject SQL feature duplicate/missing IDs; require matching SQL festival features. Original festival path used target-updating Python history, inconsistent with label-free serving.
5. Reject duplicate/null/missing evaluation IDs, nonfinite values and malformed booleans; no silent row deduplication. Bind report predictions/targets/metadata to actual loaded model.
6. Reject timestamp-straddling chronological splits and enforce at least 15% with ceiling, plus nonempty unique split rows.
7. Disable sealed-label access in the training CLI. Separate frozen, label-free submission export; no sealed metrics fabricated.
8. Recreated missing model with user approval and recorded original selected parameters only. Added stable frozen artifact/binding/checksum receipts and reproducible handover export without fitting.
9. Added actual HTTP parity, full data-integrity/reference checks, one-command pipeline and regression tests; included small frozen binaries and submission predictions in Git.
10. Updated consolidated README, runbook and six integration reports. Earlier audit snapshots retain their historical scope and are superseded by this directory.
11. Preserved exact JSON/CSV/model bytes across Git checkouts so Windows line-ending conversion cannot invalidate frozen checksums. The added checksum regression and separate fresh-clone workflow both pass; original dependency manifests are retained as historical snapshots with active entrypoints routed to root pins.

Execution issues corrected: Windows stdout encoding during source PDF extraction; log redirection made successful native stderr appear as PowerShell errors (subprocess return-code capture used for final checks); Windows denied a fixed HTTP port (now choose an available local port); freeze path comparison now normalizes Windows separators. Initial optional resource probe lacked psutil; native Windows resource inventory succeeded without adding dependencies.

## Authorized final closure

Added only a guarded one-shot evaluator, four fixture-based alignment regressions and submission evidence/docs. Accepted model, preprocessing, feature definitions and predictions remain unchanged. Committed pre-access freeze75fd4a3 before the single label deserialization. 75000 sealed orders; baseline MAE 13.557297 min; CatBoost MAE 3.004894 min; improvement 77.8356%. One user-authorized post-freeze evaluation; labels remain local and ignored; no tuning or model changes.
