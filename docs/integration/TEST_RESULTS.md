# Actual test results

Final source suite: **120 tests, 0 failures, 0 errors, 0 skipped**. Passed = tests minus failures/errors/skips. One Starlette/AnyIO deprecation warning; dependency upgrade was unnecessary. Evidence: [JUnit](evidence/final_tests.xml). Initial integration suite: 114 passed, zero skipped/failures, one warning (46.48s); subsequent 114-test run 18.17s; final JUnit includes added regressions.

Command: `python -m pytest module_1_ml/tests module_2_backend/tests module_3_evaluation/tests tests -q --junitxml=docs/integration/evidence/final_tests.xml`

Coverage includes existing original module suites, database constraints/isolation/transactions, split/time boundaries, missing-value preprocessing, artifact loading and missing/corrupt packages, API validation/failure handling, independent sklearn metric comparisons, evaluation alignment/report generation, and new defect regressions. Tests were preserved, not weakened. Test-only small fitted models do not count as actual performance evidence.

Additional executed checks: `python -m pip check`; 425000 SQL/reference comparisons; 100 direct/SQL/live HTTP predictions; /health, /version, /openapi.json; invalid HTTP requests; actual prediction replay on both full evaluation datasets; 1000-row SHAP/permutation; real-history query plans; credential/history/oversize scan.

Clean checkout/fresh environment: **PENDING**. [Receipt](evidence/clean_checkout.json).
