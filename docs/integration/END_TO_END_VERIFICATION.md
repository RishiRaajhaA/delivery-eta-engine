# End-to-end verification

Executed 2026-12-15, Asia/Kolkata. Current runtime: Windows Python3.10.11, PostgreSQL16.8 in existing local Docker; dedicated database delivery_eta_project_final. Prior audit reports are not substituted for current measurements.

| Stage | Result | Measured evidence |
|---|---|---|
| Fresh pinned environment | PASS | requirements.txt installation, pip check |
| Generate/validate/seal | PASS | 500000 rows; committed hashes/bounds reproduced, seed42 |
| Database initialization/load/indexes | PASS | 500000 history +25000 festival inputs; zero sealed outcomes |
| SQL exports | PASS | 425000 training/validation, 75000 sealed, 25000 festival |
| Fit selected configuration | PASS | User-approved recreation; original params; training.json/log |
| Frozen artifacts and predictions | PASS | model_freeze.json; 75000 submission predictions |
| Actual backend startup/HTTP | PASS | Healthy actual model; 100 exact direct/API matches |
| Evaluation/SHAP/robustness/reports | PASS | 75000 validation and 25000 festival; 1000 SHAP rows |
| Clean checkout complete workflow | PASS | clean_checkout.json |
| Sealed-label scoring | PASS | 75000 sealed orders; baseline MAE 13.557297 min; CatBoost MAE 3.004894 min; improvement 77.8356%. One user-authorized post-freeze evaluation; labels remain local and ignored; no tuning or model changes. |

Commands: `python -m scripts.prepare_integration`; training command in [receipt](evidence/training.json); `python -m scripts.freeze_model`; `python -m scripts.export_predictions`; `python -m scripts.predict_sealed`; `python -m module_3_evaluation.run_evaluation`; `python -m scripts.verify_integration`.

Full clone workflow uses committed artifacts: `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`. It generates local-only configuration if absent, starts dedicated Postgres, recreates inputs/SQL/handover and runs evaluation, real HTTP smoke and all tests. `-UseExistingDatabase` reuses a configured dedicated database. No fitting or sealed scoring occurs in this setup workflow.

Validation model MAE 3.0025, median baseline 14.3375; festival model MAE 4.6529. These are actual generated-data results, not hidden/held-out test metrics. Model provenance and checksum: [freeze](evidence/model_freeze.json).

Closure commands: `python -m scripts.final_sealed_evaluation --freeze` (receipt committed as75fd4a3), then `python -m scripts.final_sealed_evaluation --evaluate` exactly once. The scorer refuses repeated label access. [Pre-access freeze](evidence/sealed_evaluation_freeze.json), [aggregate result](evidence/sealed_evaluation.json).
