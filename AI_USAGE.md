# AI usage

## Member 3 (VIGNESVARAN) — evaluation module

Tool: Cursor, with the Grok coding agent. The agent drafted `module_3_evaluation/` from the team plan and the Member 1 handover contract. The checks below were applied while reviewing that draft, and they are encoded in the tests.

1. **Rounded handover versus training metrics.** Copying MAE from `model_metadata.json` would have treated training-time scores (unrounded predictions) as identical to scores on `validation_predictions.csv` (predictions stored to 0.001 minutes). `run_evaluation` recomputes MAE, RMSE, mean residual, and P90 from the CSV, and the report prints the training-time MAE beside that figure.

2. **Residual sign.** The residual is predicted minus actual, locked by `test_regression_metrics_and_residual_sign`. A negative residual is a quote that is shorter than the delivery. Flipping the subtraction would swap the operations advice (pad a short quote versus trim a long one) without changing MAE.

3. **Sealed test stays sealed.** The entry point reads only `evaluation_handover/` validation and festival files. It does not load `data/processed/test_labels_sealed.parquet` and it does not pass `--run-sealed-test`. Scoring the sealed labels while writing the error analysis would break the split rule Member 1 already committed.
