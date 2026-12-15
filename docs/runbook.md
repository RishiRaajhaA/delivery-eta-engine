# Integrated runbook

Fresh Windows setup: `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`. This creates a Python 3.10 venv, installs root pins, creates ignored local configuration if absent, starts dedicated PostgreSQL 16.8 and executes the complete frozen-model pipeline. Pass `-UseExistingDatabase` to reuse a configured dedicated database. Earlier audit/handover instructions retain their historical scope; root README and `docs/integration` are current.

Configuration: `.env.example` lists individual PostgreSQL fields, MODEL_MODE=member1, MODEL_ARTIFACT_DIR=artifacts and MODEL_METADATA=artifacts/serving_binding.json. DATABASE_URL overrides PostgreSQL fields when nonempty. Initialized Docker volumes retain their original credentials. Never commit .env or passwords.

Serve: `python -m uvicorn module_2_backend.api.main:app --host 127.0.0.1 --port 8000`. `/health` must report ready and temporary_predictor=false; `/version` returns model and actual code SHA; `/docs` is OpenAPI. Restart after artifact changes because model loading is cached per process. Only complete hash-bound packages start successfully.

Test all modules: `python -m pytest module_1_ml/tests module_2_backend/tests module_3_evaluation/tests tests -q`. Requires PostgreSQL permission for private UUID test schemas; project tables are preserved. Full SQL/reference and real HTTP parity: `python -m scripts.verify_integration`. Its server uses an available local port and is stopped afterward.

Regenerate actual evaluation inputs without fitting: `python -m scripts.export_predictions`. Reports: `python -m module_3_evaluation.run_evaluation`. Submission predictions: `python -m scripts.predict_sealed`, which requires frozen artifact checksums and the exact sealed input ID hash. These commands never open sealed labels. Training recreation is a separate explicit command in the README; do not retrain merely to serve or evaluate.

Loaders validate exact columns/manifest coverage and are transactional/idempotent for exact reruns. `VACUUM ANALYZE` runs after committed loading to support covering-index visibility. The full setup generates 500,000 history rows and 25,000 festival inputs in serving storage, with sealed outcomes absent. Generated data stays ignored.

Troubleshoot: connection refused → Docker/port; authentication failure → original volume credentials; 503 model unavailable → mode, paths, binding and hashes; CSV error → inspect reported line, enum and timezone; 422 → finite required measurements and valid categories, serialize pandas missing values as JSON null; SQL timeout → run maintenance and inspect measured plans before changing timeouts. Public deployment needs its own configuration; no deployment or production latency guarantee is claimed.

Stop the new setup database with `docker compose -p valuehealth-final stop`; restart with `docker compose -p valuehealth-final up -d postgres`. Volumes are preserved. Back up via pg_dump and test restore into a separate database before operational changes. Do not remove volumes without explicitly deciding to discard data.

One authorized sealed evaluation has completed; repeat label mutation, model changes based on results, and overwriting original receipts remain prohibited. See [release gates](integration/FINAL_READINESS_REPORT.md).

Final closure evidence: `docs/integration/evidence/sealed_evaluation_freeze.json` was committed before label deserialization; `sealed_evaluation.json` stores only aggregate scores. Judges can reproduce and verify the score on a fresh clone (after generating data/splits) without overwriting original receipts via `python -m scripts.final_sealed_evaluation --reproduce`. All 125 regression tests in the integrated run use fixtures, never actual sealed labels.
