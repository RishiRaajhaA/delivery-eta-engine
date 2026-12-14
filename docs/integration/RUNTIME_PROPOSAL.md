# Proposed final runtime and model gates

The proposed combined environment retains every exact pin in Member 1's published root requirements, with backend-only dependencies added. The root file is unchanged. `module_2_backend/requirements-integration-py311.in` records the 49 constraints; `requirements-integration-py311.lock` records the actual isolated Linux Python 3.11 resolution. No conflict remained in that resolution. It is a proposal matching **published** requirements, not verified provenance of unavailable final trained binaries.

Actual execution: Python 3.11.11, pip check passed, Member 1 inference and backend imports passed, 86 backend tests passed with one AnyIO/Starlette warning in 12.42s. The original Python 3.10.11 backend environment was preserved and passed 86 tests in 16.58s. All 49 combined distributions' installed metadata declares support for 3.10.11 and 3.11.11, but this combined lock was executed only on Linux 3.11. Native Windows/combined 3.10 and real artifact compatibility remain unverified. No Member 1 model training was run.

Key overrides relative to the standalone backend/historical proposal: NumPy 2.2.6, Pandas 2.3.3, scikit-learn 1.7.2, CatBoost 1.2.10, joblib 1.6.0, cloudpickle 3.1.3, threadpoolctl 3.8.0, Pydantic/core 2.14.4/2.50.5 and pytest 9.2.0; SciPy remains 1.15.3. These are Member 1's published pins, not a newly asserted agreement.

## Isolated reproduction

No host Python upgrade is needed. From the integration repository root in PowerShell, create the ignored evidence directory and run the resolver/test script. Supply database environment variables from your local configuration without printing passwords. The host port in the executed run was 55432, user eta, database delivery_eta. Docker accesses the host through host.docker.internal. Test schemas are isolated and removed.

```powershell
New-Item -ItemType Directory -Force data/audit/runtime | Out-Null
$env:POSTGRES_HOST = 'host.docker.internal'
$env:POSTGRES_PORT = '55432'
$env:POSTGRES_DB = 'delivery_eta'
$env:POSTGRES_USER = 'eta'
# Set POSTGRES_PASSWORD privately from the local initialized cluster.
docker run --rm -v "${PWD}:/workspace:ro" -v "${PWD}/data/audit/runtime:/evidence" -v module2-integration-py311:/opt/runtime -w /workspace -e POSTGRES_HOST -e POSTGRES_PORT -e POSTGRES_DB -e POSTGRES_USER -e POSTGRES_PASSWORD -e MODEL_MODE=unavailable -e PYTHONDONTWRITEBYTECODE=1 python:3.11.11-slim-bookworm python module_2_backend/scripts/test_integration_runtime.py
```

The script installs only inside the Docker volume, checks grammar 3.10, imports both modules and runs the backend tests. The source mount is read-only. Database credentials are supplied through environment variables, not command arguments containing password values. The committed lock excludes environments, datasets and model binaries.

To execute a data command in the already prepared isolated environment, mount source writable so the generator can write only the explicitly named ignored outputs:

```powershell
docker run --rm -v "${PWD}:/workspace" -v module2-integration-py311:/opt/runtime -w /workspace python:3.11.11-slim-bookworm /opt/runtime/bin/python -m module_1_ml.data.generate_data --n-orders 500000 --seed 42 --output data/audit/project_raw.csv --sample-output data/audit/project_sample.csv
```

Use the same invocation prefix with the validator/projection modules from MEMBER1_HANDOVER.md. Database commands additionally need the local database variables above, with POSTGRES_DB=delivery_eta_project and host.docker.internal. Do not pass a host-only localhost DATABASE_URL into the container.

## Binding verified metadata

After Member 1 supplies matching learned binaries, a final training runtime and an attestation confirming SQL contract/full precision:

```powershell
$env:MODEL_ARTIFACT_DIR = 'artifacts'
python -m module_2_backend.services.model_binding artifacts contracts/feature_spec.json data/handover/member1_attestation.json data/handover/member1_backend_binding.json
$env:MODEL_MODE = 'member1'
$env:MODEL_MODULE = 'module_1_ml.inference.predict'
$env:MODEL_METADATA = 'data/handover/member1_backend_binding.json'
$env:MODULE2_ENV_FILE = '.env.project'
python -m uvicorn module_2_backend.api.main:app --host 127.0.0.1 --port 8001
```

The attestation and binding filenames are future inputs/outputs, not files containing fabricated package information. Original metadata stays untouched. The adapter verifies externally supplied artifact hashes, original version, fitted feature order and current contract digest. Startup forces a prediction to trigger the real package's lazy loading. Set the artifact directory before importing inference, restart after package changes, and use a frozen/read-only package for integration.

The current supplied metadata identifies the rounded Python reference and its binaries are absent; it cannot produce a valid production binding for the proposed SQL model. No production binding was fabricated.

## Remaining acceptance gates

1. Member 1 agreement on SQL full precision and nullable-input policy.
2. Final model freeze using matching training/scoring features and package lock.
3. Artifact hashes/provenance and successful real initialization.
4. Frozen offline/API prediction parity for normal, cold-start, missing-value and boundary cases.
5. Tests under the agreed Python 3.11 runtime, actual Git SHA and fresh-clone end-to-end verification.

The previous shared-runtime-constraints.txt and requirements-model.txt remain historical proposals only. Do not install them alongside the new combined lock. Optional stretch features are not included.
