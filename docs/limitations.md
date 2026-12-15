# Known limitations

Data is synthetic. Results validate the documented generator assumptions, not real customer operations. Festival MAE rises 54.97%, with substantial underprediction. Explanations describe predictive associations, not causes.

One authorized frozen evaluation scored 75,000 sealed orders: baseline MAE 13.5573 minutes, CatBoost MAE 3.0049 minutes, improvement 77.84%. Labels remain local and ignored; no model or prediction changes followed scoring. Judges can reproduce the score from `predictions.csv` via `python -m scripts.final_sealed_evaluation --reproduce` without altering the original receipts. Starter prediction template, actual kickoff data-layer change, and administrative/event confirmations remain external to the repository.

Original trained binaries were absent. Approved recreation uses the original selected algorithm/configuration with authoritative SQL features; original-result equivalence is not claimed. Final Windows Python 3.10 verification does not certify every OS/runtime. Prior backend 3.11 tests are separately scoped historical evidence.

No physical partitions/pruning, NoSQL TTL feature store, app Dockerfile/CI or deployed URL is implemented. These are optional. Serving is local, synchronous and unauthenticated; public deployment needs separate operational configuration. DataFrames and loader ID sets use linear memory; query plans include cache effects and do not prove production p95 latency.

Git cannot prove off-repository event conduct or historical private tuning. Current recreation uses training/validation for fitting, freezes artifacts before final report execution and did not open sealed labels before the separately authorized final evaluation.
