> Current integration workflow: [Member 1 handover](integration/MEMBER1_HANDOVER.md). Use its dedicated project database, full-precision label-free scoring exports and verified binding. Historical minimal metadata instructions below are superseded.

# Setup, operation and integration

Use the root README commands on Windows. Keep the existing Python 3.10.11 installation for local development; Module 2 supports both 3.10 and 3.11, with Python 3.11 retained as the final shared integration target. No system upgrade is needed. `requirements-lock.txt` pins the backend environment; `requirements.txt` records direct dependency choices. See [Python compatibility](python_compatibility.md) for isolated 3.11 checks, proposed shared ML pins and the real-artifact compatibility gate. No cloud credentials or service is required.

Configuration loads `.env` without overriding existing environment variables. PostgreSQL variables: POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_PORT (default 55432), POSTGRES_HOST (default 127.0.0.1). Optional DATABASE_URL overrides connection fields. Password values remain local/ignored; `.env.example` is blank. Compose binds only to loopback. Use a dedicated local database account; a networked deployment requires separate role/security work. Existing persistent-volume credentials are not changed by editing `.env`.

Setup/start: `powershell -ExecutionPolicy Bypass -File module_2_backend/scripts/setup.ps1`. Initialize/migrate again with `python -m module_2_backend.database.connection`. Add indexes with `python -m module_2_backend.database.apply_indexes`. Normal reruns preserve data. On existing large tables index creation takes a lock; schedule maintenance. This module intentionally does not offer a destructive reset command.

Load Member 1 CSV plus exact split manifest:

```powershell
.\.venv\Scripts\python -m module_2_backend.database.load_data data/orders_backend.csv data/split_manifest.csv
.\.venv\Scripts\python -m module_2_backend.database.maintenance
.\.venv\Scripts\python -m module_2_backend.services.feature_service data/training_features.csv
.\.venv\Scripts\python -m module_2_backend.database.benchmark docs/benchmarks/full_history.json
```

Raw CSV exact columns follow the fixture, without split. Manifest header is `order_id,split`; memberships must be chronological with no equal timestamps crossing splits. Do not import sealed labels/completion. Empty cells represent nulls. The loader requires complete, exact manifest coverage for each source. It does not merge partial manifests. Keep generation/split scripts and seed under Member 1 ownership and commit them before training. Generated CSVs live under ignored `data/`.

The load CLI now runs VACUUM ANALYZE after its data transaction commits; the separate maintenance command is safe to rerun and needed after programmatic loading. It preserves data while marking committed pages visible for covering indexes. A maintenance failure does not roll back the already committed load. Do not run VACUUM inside a caller transaction. The [Member 1 review](audit/MEMBER_1_INTEGRATION_REVIEW.md) describes the executed summary-JSON-to-membership-CSV bridge and known precision/runtime conflicts. The actual project export is locally available as `data/member1_training_features.csv`; it contains no sealed rows. Load project history into a clean dedicated database rather than mixing its 2025 sealed dates with the public 2026 demo train rows.

Export API: `from module_2_backend.services.feature_service import export_training_features, get_live_features`. The former returns a DataFrame, the latter a three-key dictionary. Training export has no sealed rows; incomplete nonsealed observations retain a missing target, which Member 1 must exclude from supervised fitting. Convert pandas NaN to None before JSON replay. Live SQL is `database/features.sql`; bulk export uses contract-equivalent `database/export_features.sql` with event prefixes. Both are checked against an independent oracle and each other. The frame remains materialized in memory and SQL uses a 30-second timeout. Diagnostic 500,000-row measurements are in [the audit](audit/MODULE_2_AUDIT.md); profile Member 1's real history before changing timeouts or batching.

Install Member 1's package dependencies in a coordinated lock update; set MODEL_MODE=member1, MODEL_MODULE=module_1_ml.inference.predict, MODEL_METADATA=path/to/model_metadata.json. Metadata example is under contracts. The callable must accept raw inputs plus backend history and perform all fitted preprocessing internally, returning a positive finite float. Restart after artifacts change. Compare representative frozen offline predictions against API predictions for the same order/time/history and model version; the fixture adapter test does not certify real model parity.

Use `$env:MODEL_MODE='temporary'` only for explicit integration plumbing. Remove that environment override (`Remove-Item Env:MODEL_MODE`) to fall back to `.env`. No-model readiness is intentionally 503. Serve locally using the README. Request logs use the `module2` Python logger with an INFO stream handler. Avoid recording order payloads or secrets in logs.

Test: `.\.venv\Scripts\python -m pytest module_2_backend/tests -q`. Tests require running PostgreSQL and permission to create/drop private UUID schemas. They never truncate serving tables. Benchmarking creates a disposable copy in a transaction; provision disk space for a full table copy. Check JSON row count/provenance before publishing performance claims.

Audit stress workload (not Member 1 data generation/training): `.\.venv\Scripts\python -m module_2_backend.database.audit_scale data/audit/recheck.json --verify-ingestion`. It creates 500,000 deterministic diagnostic rows in a private transaction, measures live plans before/after indexes and full bulk export, writes temporary canonical UTC CSVs under ignored data/audit, and exercises the real loader/rerun on only that private table. The private schema and CSVs are removed; public serving data is retained. It requires memory for a 425,000-row DataFrame and disk for table/index/temp CSV copies. This does not satisfy provenance or realism requirements for the final dataset.

Stop services without removing volumes: `docker compose stop`. Restart with `docker compose up -d --wait`. Back up data using PostgreSQL pg_dump before operational changes; test restore into a separate database. Do not remove the named volume unless explicitly choosing to discard local data.

Troubleshooting: connection refused → check Docker health and port; authentication failure → use credentials from the original initialized volume; 503 model unavailable → install artifacts or explicitly enable temporary mode; invalid CSV → inspect the reported line and exact enums/timestamp offsets; export timeout → profile full-history plans and coordinate a batched export rather than removing temporal safeguards. No automatic retries are used for non-idempotent writes.
