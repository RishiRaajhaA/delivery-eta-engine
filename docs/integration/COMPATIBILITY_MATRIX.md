# Cross-module compatibility

| Boundary | Result | Evidence |
|---|---|---|
| M1/M2 schema, order IDs, UTC and local calendar | PASS | 425000 SQL/reference rows; UTC storage, Asia/Kolkata calendar |
| M1/M2 historical eligibility, cold start, precision | PASS | Full-precision SQL; missing averages retained, train-only medians; 100 offline/live checks |
| M1/M2 inference, artifacts, feature order/version | PASS | Frozen binary hashes, preprocessing contract check, 100 exact direct/real-HTTP predictions |
| M1/M3 model and prediction identity | PASS | Full validation and festival predictions replayed against actual binary; metadata equality |
| M1/M3 baseline/model evaluation, SHAP, robustness | PASS | 75000 validation +25000 festival; 1000-row TreeSHAP/permutation |
| M2/M3 ground truth and features | PASS | Unique exact ID sets and matching targets; SQL festival inputs never include outcomes |
| Unified dependencies | PASS | requirements.txt installed; pip check; clean checkout receipt |
| Final sealed metrics | PASS | 75000 sealed orders; baseline MAE 13.557297 min; CatBoost MAE 3.004894 min; improvement 77.8356%. One user-authorized post-freeze evaluation; labels remain local and ignored; no tuning or model changes. |

Original Member 1 binary was absent. The recreated model uses the previously selected depth8/0.06/L2=5/1100-max configuration, same MAE loss and 60-round early stopping, seed42, and authoritative SQL features. No new search or original-result equivalence is claimed. Festival rider history excludes festival outcomes, matching serving behavior; known earlier prep inputs remain eligible.
