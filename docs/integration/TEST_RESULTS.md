# Actual test results

Final source suite: **125 tests, 0 failures, 0 errors, 0 skipped**. Passed = tests minus failures/errors/skips. One Starlette/AnyIO deprecation warning; dependency upgrade was unnecessary. Evidence: [JUnit](evidence/final_tests.xml). Initial integration suite: 114 passed, zero skipped/failures, one warning (46.48s); subsequent 114-test run 18.17s; final JUnit includes added regressions.

Final counts by suite: {'module_1_ml': 7, 'module_2_backend': 86, 'module_3_evaluation': 10, 'tests': 22}. All passed; no failures or skips. Final measured JUnit suite runtime:22.905 seconds. Warning text: `DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.`

Command: `python -m pytest module_1_ml/tests module_2_backend/tests module_3_evaluation/tests tests -q --junitxml=docs/integration/evidence/final_tests.xml`

Coverage includes existing original module suites, database constraints/isolation/transactions, split/time boundaries, missing-value preprocessing, artifact loading and missing/corrupt packages, API validation/failure handling, independent sklearn metric comparisons, evaluation alignment/report generation, and new defect regressions. Tests were preserved, not weakened. Test-only small fitted models do not count as actual performance evidence.

Additional executed checks: `python -m pip check`; 425000 SQL/reference comparisons; 100 direct/SQL/live HTTP predictions; /health, /version, /openapi.json; invalid HTTP requests; actual prediction replay on both full evaluation datasets; 1000-row SHAP/permutation; real-history query plans; credential/history/oversize scan.

Clean checkout/fresh environment: **PASS**. [Receipt](evidence/clean_checkout.json).

Closure reruns every121 accepted test plus four new scoring/alignment fixture tests. The earlier clean-checkout receipt covers121 accepted tests; the closure suite covers125. No actual sealed-label reads occur in tests. No additional clean-environment model recreation was needed.

Closure execution stdout and warning: [closure_tests.log](evidence/closure_tests.log). No tests were removed, disabled or weakened.

Post-closure release update (`scripts.final_sealed_evaluation --reproduce` + doc cleanup): `module_1_ml/tests` (7), `module_3_evaluation/tests` (10), and `tests/` (23, including the new `--reproduce` non-overwrite test) passed **40/40**, and non-database backend API/readiness tests passed **25/25** on Windows Python 3.10.11 (`module_2_backend` PostgreSQL fixture tests require a running PostgreSQL server, which was not present on the release host; the full 125-test PostgreSQL-backed suite remains recorded in `evidence/final_tests.xml`).
