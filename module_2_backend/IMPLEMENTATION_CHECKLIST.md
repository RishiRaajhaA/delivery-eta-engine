# Module 2 implementation checklist

Independent audit supersedes earlier verification scope: see docs/audit/MODULE_2_AUDIT.md for current tests, before/after failures, 500,000-row diagnostic evidence and PASS/FAIL/BLOCKED disposition. Corrected CSV/API/model/logging/readiness/encoding/benchmark defects and bulk export scaling; real Member 1 integrations and release commit traceability remain outstanding.

## A — Environment
- [x] Read all three reference documents; record conflicts.
- [x] Inspect empty repository, tools, Python versions and Docker.
- [x] Clone origin into the supplied workspace; establish feature/backend-database.
- [x] Create Python 3.10.11 venv; pin dependencies and resolved lock.
- [x] Retain Python 3.11 final integration target; run all 39 tests on existing 3.10.11 and isolated 3.11.11.
- [x] Publish compatible shared ML pin proposal and verify package metadata/wheel availability for both Python versions.
- [ ] Reconcile proposed ML pins with Member 1's actual training lock and verify real frozen artifacts in final Python 3.11 environment.
- [x] Compose PostgreSQL persistence/health check; verify connectivity.
- [x] Ignore credentials, environment and generated outputs.

## B — Database/ingestion
- [x] Typed wide schema, checks, UTC semantics, migration ledger.
- [x] Atomic validated COPY; exact manifest coverage and chronology checks.
- [x] Input fingerprints, safe reruns, no destructive upsert/reset.
- [x] Execute integrity and ingestion tests.
- [ ] Load Member 1's actual history once supplied.

## C — Features
- [x] Resolve historical feature contract version 1.0 with user-relayed Member 1 approval.
- [x] Shared as-of SQL, null cold starts and deterministic ties.
- [x] Contract-equivalent bulk event-prefix SQL; normalize numeric means identically in live/bulk paths; exact fractional parity regression.
- [x] Offline DataFrame/CSV export; sealed row/label exclusion.
- [x] Execute leakage, boundaries, incomplete outcomes and parity tests.
- [ ] Export final training data from Member 1's approved source/manifest.

## D — Optimization
- [x] Two indexes mapped to rider/zone access paths.
- [x] Execute before/after EXPLAIN ANALYZE with buffers on six-row fixture.
- [x] Save full JSON plans; explicitly withhold speedup claims.
- [x] Execute disposable 500,000-row diagnostic plans/full export/validated COPY/rerun; distinguish this from actual Member 1 history.
- [x] Migration example for adaptability; partition/serving trade-offs documented.
- [ ] Benchmark/tune on actual 500,000-order history.

## E/F — API/testing
- [x] FastAPI/Pydantic predict, health, version, OpenAPI/docs.
- [x] Replaceable model adapter; default unavailable and explicit temporary mode.
- [x] Validate finite durations; sanitized errors; actual request logging.
- [x] Execute core tests and real HTTP smoke checks.
- [ ] Integrate Member 1's actual frozen model and verify real offline/API parity.

## G — Handover
- [x] README, docs, runbook, dependencies, data status, AI_USAGE and handover.
- [x] Setup-script rerun, pip check and Git-ignore verification.
- [x] Keep Member 1/3 modules untouched; no tasks assigned to Member 3.
- [ ] Commit as Member 2 after a real Git author identity is configured; no push/merge performed.
