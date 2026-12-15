# Python compatibility and final integration

The local Python **3.10.11** installation is retained unchanged. Module 2 supports Python **3.10 and 3.11**; the final shared integration target remains **Python 3.11**, as specified in the development plan. Moving the final integration environment does not require replacing the user's local Python or virtual environment.

`module_2_backend/scripts/verify_python.py` parses every Module 2 Python file using the 3.10 grammar and checks every locked installed distribution's version and Requires-Python metadata against 3.10.11 and 3.11.11. Code uses no 3.11-only standard-library APIs (for example tomllib, asyncio.TaskGroup, datetime.UTC or ExceptionGroup) or syntax. Syntax/metadata checks complement runtime tests; they are not evidence about unavailable trained artifacts.

## Verification commands

Executed results (2026-12-14):

| Runtime | Platform | Backend suite | Dependency check |
| --- | --- | --- | --- |
| 3.10.11 | Existing Windows venv | 76 passed in 26.85 seconds | pip check passed |
| 3.11.11 | Isolated Linux Docker image | 76 passed in 6.81 seconds | pip check passed |

Both runs emitted the same Starlette/AnyIO alias deprecation warning. All 22 Module 2 Python files passed the 3.10 grammar check, and all 31 locked distributions passed version/Python-requirement checks. Detailed scope is recorded in `compatibility/runtime-verification.json` and the [independent audit](audit/MODULE_2_AUDIT.md). No host Python was installed, upgraded or replaced.

Local environment:

```powershell
.\.venv\Scripts\python module_2_backend/scripts/verify_python.py
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python -m pytest module_2_backend/tests -q
```

Isolated final-target interpreter, without installing Python 3.11 on Windows:

```powershell
docker compose --profile compatibility run --rm compatibility
```

The compatibility profile uses Python 3.11.11 on Linux, installs the same backend lock, runs the version/syntax checks, pip check and all backend tests against PostgreSQL. Source is mounted read-only; tests create/drop their own private database schemas. It does not install packages into the host or restart the API/database. This validates Linux Python 3.11, not native Windows Python 3.11. A release using Windows 3.11 must rerun the suite on that platform.

The normal setup defaults to the existing Python 3.10 environment. `setup.ps1 -PythonVersion 3.11` can create a virtual environment only if a 3.11 interpreter is already installed and `.venv` is absent; it never installs Python or replaces an existing environment. Existing supported virtual environments are preserved.

## Shared package coordination with Member 1

`contracts/shared-runtime-constraints.txt` retains the **historical proposal used in the original resolver probe**. The fetched Member 1 snapshot publishes different versions; see the [current integration review](audit/MEMBER_1_INTEGRATION_REVIEW.md) for the actual pin comparison. Do not use the historical proposal to load its artifacts. Backend active pins remain unchanged and tested; final combined-lock/artifact runtime reconciliation remains blocked.

| Distribution | Pinned proposal | Current backend use |
| --- | --- | --- |
| NumPy | 2.2.5 | Installed and tested |
| Pandas | 2.2.3 | Installed and tested |
| scikit-learn | 1.6.1 | Optional; Member 1 agreement pending |
| CatBoost | 1.2.8 | Optional; Member 1 agreement pending |
| SciPy | 1.15.3 | Optional; Member 1 agreement pending |
| joblib | 1.4.2 | Optional serialization; Member 1 agreement pending |
| threadpoolctl | 3.6.0 | Optional scikit-learn runtime; agreement pending |
| cloudpickle | 3.1.1 | Optional only if Member 1 uses it; agreement pending |

Published Python requirements and Windows wheel availability for both versions were checked for all eight pins; evidence is in `compatibility/shared-package-support.json`. This is not an end-to-end ML installation or trained-model compatibility claim. [NumPy 2.2.5](https://pypi.org/project/numpy/2.2.5/) supports Python >=3.10; [scikit-learn 1.6.1](https://pypi.org/project/scikit-learn/1.6.1/) supports both interpreters. [CatBoost 1.2.8's release notes](https://github.com/catboost/catboost/releases/tag/v1.2.8) explicitly add NumPy 2 support, which is why this proposal pairs it with the existing NumPy 2.2.5 pin.

The original proposal below is not the currently published Member 1 environment. Review the observed pin differences and agree one combined lock against the actual frozen artifacts before final fitting/model freeze. If their existing artifacts need other versions, reconcile the shared constraints and lock together, then rerun tests. No Member 1 files were modified and no agreement about ML pins is claimed. The prediction function and historical feature contract remain unchanged.

## Artifact compatibility gate when the model arrives

Member 1 supplies the frozen artifacts and fitted preprocessing, source commit, full training dependency lock, training Python patch version, platform/architecture, serialization format and library versions, artifact SHA-256 values, expected input feature names/order/types, and representative frozen offline predictions. Keep these in the handover beside model_metadata.json; the existing metadata interface is unchanged.

1. Establish the agreed Python 3.11 final environment and exact coordinated package versions. Check artifact hashes against Member 1's supplied values before loading. Record the actual tested patch/platform; do not assume a 3.10 artifact is compatible merely because both runtimes can install the packages.
2. Install the coordinated model dependencies into that integration environment. `requirements-model.txt` is the starting proposal; also apply the shared constraints to the complete integration install. Resolve and freeze the entire environment, including Member 1's extra dependencies, before claiming reproducibility.
3. Configure MODEL_MODE=member1, MODEL_MODULE and MODEL_METADATA. Load the real predictor and preprocessing, then rerun `python -m pip check` and `python -m pytest module_2_backend/tests -q` under Python 3.11.
4. Replay Member 1's frozen validation examples with the same historical database snapshot. Compare their saved offline predictions, direct predict_delivery_time(raw_inputs + SQL_history) output, and POST /predict output, using a recorded numerical tolerance and the same model_version. Include cold starts, missing values, category handling, festival inputs and timezone boundaries. Preserve the approved split and sealed-label restrictions.
5. Record loading results, runtime/package versions, artifact hashes, case count and maximum prediction difference in the handover. Rerun the 3.10 backend regression suite after any coordinated dependency changes. If artifacts will also be served on 3.10, verify real model loading/parity there separately.

Use CatBoost's native `cbm` format where Member 1's packaging supports it, while shipping fitted preprocessing separately. It is a documented [CatBoost serialization format](https://catboost.ai/docs/en/concepts/python-reference_catboost_save_model), not a guarantee that the rest of a pipeline transfers unchanged. For scikit-learn/joblib/cloudpickle artifacts, reproduce the training environment: [scikit-learn's persistence documentation](https://scikit-learn.org/1.6/model_persistence.html) requires matching dependencies and makes no cross-version loading guarantee. Do not silently reserialize, retrain, change preprocessing or accept warnings as proof of compatibility.

The real-artifact gate remains **blocked on Member 1's files**. Backend and fake-adapter tests cannot certify it.
