# Error analysis

This note describes where the frozen CatBoost ETA misses. It uses the validation handover and the festival-shift slice. It does not use the sealed test.

## Residual shape on validation

Mean residual -0.1989 minutes, median residual 0.0020 minutes. 50.0% of orders are quoted a time shorter than the outcome. 1.7% miss by more than 10 minutes. The 90th percentile absolute error is 6.0440 minutes, against an MAE of 3.0025. The typical order is much closer than the tail.

Plots: `mae_comparison.png`, `residual_hist_validation.png`, `residual_vs_predicted_validation.png`.

## Conditions with worse error

A condition is listed when it has at least 100 orders and its MAE is 15% or more above the dataset MAE, its P90 absolute error is 25% or more above the dataset P90, or its under-prediction rate is at least 8 percentage points higher.

### Validation

- **Distance band: 10km+** (n=4097). MAE 3.66 min, P90 7.47 min, mean residual -0.43 min, under-prediction 50.5%. MAE 3.66 min is at least 15% higher than the dataset MAE 3.00 min.

### Traffic

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Low | 18176 | 2.9758 | 4.0366 | -0.1627 | 5.9970 | 0.4959 |
| Medium | 27323 | 2.9776 | 4.0272 | -0.2317 | 5.9900 | 0.5051 |
| High | 21654 | 3.0231 | 4.1384 | -0.1928 | 6.0958 | 0.4966 |
| Severe | 7847 | 3.0940 | 4.2234 | -0.1849 | 6.2444 | 0.4971 |

### Weather

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Sunny | 35056 | 3.0000 | 4.0687 | -0.1833 | 6.0325 | 0.4967 |
| Cloudy | 17401 | 2.9664 | 4.0433 | -0.2620 | 5.9630 | 0.5095 |
| Rainy | 19482 | 2.9966 | 4.0448 | -0.1428 | 6.0639 | 0.4939 |
| Stormy | 3061 | 3.2731 | 4.6645 | -0.3748 | 6.5030 | 0.5129 |

### Festival flag on this file

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Festival | 2784 | 3.1517 | 4.2629 | -0.2093 | 6.2254 | 0.4960 |
| Ordinary day | 72216 | 2.9967 | 4.0756 | -0.1985 | 6.0360 | 0.4997 |

### Peak period

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Off-peak | 35209 | 2.9809 | 4.0580 | -0.2088 | 5.9870 | 0.4989 |
| Peak | 39791 | 3.0216 | 4.1043 | -0.1900 | 6.0990 | 0.5002 |

### Week part

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Weekday | 53853 | 2.9897 | 4.0669 | -0.1948 | 6.0368 | 0.5005 |
| Weekend | 21147 | 3.0351 | 4.1224 | -0.2092 | 6.0638 | 0.4973 |

### Vehicle

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Bicycle | 16496 | 3.2344 | 4.5304 | -0.3382 | 6.4865 | 0.5135 |
| Motorcycle | 25763 | 2.9642 | 3.9974 | -0.1430 | 5.9790 | 0.4932 |
| Scooter | 32741 | 2.9158 | 3.9073 | -0.1726 | 5.8740 | 0.4976 |

### City zone

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| SemiUrban | 12997 | 3.1477 | 4.3971 | -0.3471 | 6.2368 | 0.5158 |
| Suburban | 23349 | 2.9866 | 4.0290 | -0.1172 | 6.1022 | 0.4936 |
| Urban | 38654 | 2.9633 | 4.0044 | -0.1983 | 5.9507 | 0.4978 |

### Distance band

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| 0-2km | 22810 | 2.9005 | 3.9398 | -0.2390 | 5.7622 | 0.4952 |
| 2-5km | 32176 | 2.9685 | 3.9769 | -0.1357 | 6.0225 | 0.4984 |
| 5-10km | 15917 | 3.0477 | 4.1038 | -0.2098 | 6.1900 | 0.5069 |
| 10km+ | 4097 | 3.6619 | 5.3919 | -0.4283 | 7.4724 | 0.5050 |

### Active orders already on the rider

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 33076 | 2.9710 | 4.0618 | -0.2100 | 5.9520 | 0.4984 |
| 1 | 24862 | 2.9921 | 3.9983 | -0.1426 | 6.0627 | 0.4966 |
| 2 | 11462 | 3.0479 | 4.2050 | -0.2541 | 6.1349 | 0.5051 |
| 3+ | 5600 | 3.1416 | 4.3155 | -0.2700 | 6.3924 | 0.5088 |

### Rider history

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Has completed orders | 75000 | 3.0025 | 4.0827 | -0.1989 | 6.0440 | 0.4996 |

## Festival-shift errors

Festival-shift MAE is 4.6529 minutes (+1.6504 versus validation). Mean residual on that slice is -3.5108 minutes and P90 absolute error is 9.4140 minutes. Under-prediction rate is 75.7%.

### Festival shift

- **Distance band: 10km+** (n=1427). MAE 9.54 min, P90 19.81 min, mean residual -9.05 min, under-prediction 88.6%. MAE 9.54 min is at least 15% higher than the dataset MAE 4.65 min; P90 absolute error 19.81 min is at least 25% higher than the dataset P90; Under-prediction is at least 8 percentage points more common than on the full dataset.
- **Weather: Stormy** (n=242). MAE 6.74 min, P90 12.01 min, mean residual -5.99 min, under-prediction 81.8%. MAE 6.74 min is at least 15% higher than the dataset MAE 4.65 min; P90 absolute error 12.01 min is at least 25% higher than the dataset P90.
- **Vehicle: Bicycle** (n=5192). MAE 6.72 min, P90 13.28 min, mean residual -6.13 min, under-prediction 85.7%. MAE 6.72 min is at least 15% higher than the dataset MAE 4.65 min; P90 absolute error 13.28 min is at least 25% higher than the dataset P90; Under-prediction is at least 8 percentage points more common than on the full dataset.
- **City zone: SemiUrban** (n=5014). MAE 5.58 min, P90 11.30 min, mean residual -4.59 min, under-prediction 78.3%. MAE 5.58 min is at least 15% higher than the dataset MAE 4.65 min.
- **Distance band: 5-10km** (n=5602). MAE 5.41 min, P90 11.21 min, mean residual -4.60 min, under-prediction 82.3%. MAE 5.41 min is at least 15% higher than the dataset MAE 4.65 min.

### Traffic

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Low | 1406 | 4.2369 | 5.9528 | -2.9334 | 8.3820 | 0.7297 |
| Medium | 5634 | 4.2616 | 5.9462 | -3.0242 | 8.7180 | 0.7346 |
| High | 9466 | 4.6549 | 6.8638 | -3.5167 | 9.4525 | 0.7590 |
| Severe | 8494 | 4.9790 | 7.4677 | -3.9226 | 10.0838 | 0.7728 |

### Weather

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Sunny | 13790 | 4.4371 | 6.2955 | -3.2047 | 8.9997 | 0.7437 |
| Cloudy | 5319 | 4.5396 | 6.2715 | -3.4559 | 9.2940 | 0.7610 |
| Rainy | 5649 | 5.1971 | 8.2337 | -4.2038 | 10.5442 | 0.7810 |
| Stormy | 242 | 6.7366 | 11.1250 | -5.9880 | 12.0129 | 0.8182 |

### Festival flag on this file

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Festival | 25000 | 4.6529 | 6.8372 | -3.5108 | 9.4140 | 0.7566 |

### Peak period

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Off-peak | 11788 | 4.5413 | 6.6167 | -3.3762 | 9.2623 | 0.7505 |
| Peak | 13212 | 4.7525 | 7.0281 | -3.6309 | 9.5476 | 0.7620 |

### Week part

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Weekday | 18201 | 4.6511 | 6.8844 | -3.5134 | 9.3760 | 0.7563 |
| Weekend | 6799 | 4.6576 | 6.7091 | -3.5039 | 9.5228 | 0.7572 |

### Vehicle

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Bicycle | 5192 | 6.7209 | 10.1644 | -6.1308 | 13.2759 | 0.8571 |
| Motorcycle | 8475 | 3.9259 | 5.3971 | -2.4435 | 8.0278 | 0.6990 |
| Scooter | 11333 | 4.2491 | 5.8315 | -3.1087 | 8.5826 | 0.7536 |

### City zone

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| SemiUrban | 5014 | 5.5823 | 8.9942 | -4.5911 | 11.2987 | 0.7826 |
| Suburban | 8253 | 4.7268 | 6.7462 | -3.6474 | 9.5026 | 0.7688 |
| Urban | 11733 | 4.2037 | 5.7466 | -2.9531 | 8.6508 | 0.7368 |

### Distance band

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| 0-2km | 7272 | 3.7383 | 5.1332 | -2.2052 | 7.5434 | 0.6856 |
| 2-5km | 10699 | 4.2255 | 5.7982 | -3.0903 | 8.5622 | 0.7527 |
| 5-10km | 5602 | 5.4105 | 7.1567 | -4.5980 | 11.2139 | 0.8231 |
| 10km+ | 1427 | 9.5433 | 15.2171 | -9.0484 | 19.8128 | 0.8858 |

### Active orders already on the rider

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 4484 | 4.5409 | 6.7359 | -3.3614 | 9.2304 | 0.7493 |
| 1 | 7389 | 4.5943 | 6.5261 | -3.4616 | 9.3126 | 0.7580 |
| 2 | 6350 | 4.6591 | 6.8083 | -3.5240 | 9.5400 | 0.7554 |
| 3+ | 6777 | 4.7850 | 7.2497 | -3.6510 | 9.4994 | 0.7608 |

### Rider history

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Has completed orders | 25000 | 4.6529 | 6.8372 | -3.5108 | 9.4140 | 0.7566 |
