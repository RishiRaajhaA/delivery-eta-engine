# Error analysis

This note describes where the frozen CatBoost ETA misses. It uses the validation handover and the festival-shift slice. It does not use the sealed test.

## Residual shape on validation

Mean residual -0.2337 minutes, median residual -0.0290 minutes. 50.3% of orders are quoted a time shorter than the outcome. 1.7% miss by more than 10 minutes. The 90th percentile absolute error is 6.0330 minutes, against an MAE of 3.0012. The typical order is much closer than the tail.

Plots: `mae_comparison.png`, `residual_hist_validation.png`, `residual_vs_predicted_validation.png`.

## Conditions with worse error

A condition is listed when it has at least 100 orders and its MAE is 15% or more above the dataset MAE, its P90 absolute error is 25% or more above the dataset P90, or its under-prediction rate is at least 8 percentage points higher.

### Validation

- **Distance band: 10km+** (n=4097). MAE 3.60 min, P90 7.39 min, mean residual -0.43 min, under-prediction 51.1%. MAE 3.60 min is at least 15% higher than the dataset MAE 3.00 min.

### Traffic

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Low | 18176 | 2.9777 | 4.0385 | -0.2077 | 5.9810 | 0.5017 |
| Medium | 27323 | 2.9721 | 4.0153 | -0.2626 | 5.9726 | 0.5077 |
| High | 21654 | 3.0209 | 4.1083 | -0.2159 | 6.0760 | 0.4993 |
| Severe | 7847 | 3.1024 | 4.2480 | -0.2429 | 6.2464 | 0.5039 |

### Weather

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Sunny | 35056 | 2.9994 | 4.0667 | -0.2156 | 6.0225 | 0.5003 |
| Cloudy | 17401 | 2.9634 | 4.0406 | -0.2728 | 5.9760 | 0.5080 |
| Rainy | 19482 | 2.9946 | 4.0164 | -0.2015 | 6.0389 | 0.5026 |
| Stormy | 3061 | 3.2787 | 4.6395 | -0.4246 | 6.5390 | 0.5181 |

### Festival flag on this file

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Festival | 2784 | 3.1448 | 4.2729 | -0.2754 | 6.2356 | 0.5025 |
| Ordinary day | 72216 | 2.9957 | 4.0648 | -0.2321 | 6.0260 | 0.5034 |

### Peak period

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Off-peak | 35209 | 2.9808 | 4.0477 | -0.2516 | 5.9620 | 0.5044 |
| Peak | 39791 | 3.0192 | 4.0948 | -0.2180 | 6.1030 | 0.5025 |

### Week part

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Weekday | 53853 | 2.9894 | 4.0561 | -0.2297 | 6.0250 | 0.5045 |
| Weekend | 21147 | 3.0313 | 4.1147 | -0.2441 | 6.0558 | 0.5007 |

### Vehicle

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Bicycle | 16496 | 3.2257 | 4.4838 | -0.3647 | 6.5050 | 0.5161 |
| Motorcycle | 25763 | 2.9661 | 4.0020 | -0.1930 | 5.9526 | 0.4984 |
| Scooter | 32741 | 2.9158 | 3.9070 | -0.1998 | 5.8780 | 0.5009 |

### City zone

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| SemiUrban | 12997 | 3.1379 | 4.3356 | -0.3875 | 6.2334 | 0.5217 |
| Suburban | 23349 | 2.9831 | 4.0225 | -0.1500 | 6.0712 | 0.4958 |
| Urban | 38654 | 2.9662 | 4.0112 | -0.2326 | 5.9390 | 0.5018 |

### Distance band

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| 0-2km | 22810 | 2.9009 | 3.9419 | -0.2745 | 5.7661 | 0.4999 |
| 2-5km | 32176 | 2.9705 | 3.9818 | -0.1785 | 6.0085 | 0.5015 |
| 5-10km | 15917 | 3.0518 | 4.1065 | -0.2351 | 6.1584 | 0.5103 |
| 10km+ | 4097 | 3.6044 | 5.2057 | -0.4348 | 7.3870 | 0.5113 |

### Active orders already on the rider

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 33076 | 2.9688 | 4.0434 | -0.2500 | 5.9325 | 0.5029 |
| 1 | 24862 | 2.9938 | 3.9980 | -0.1739 | 6.0350 | 0.4995 |
| 2 | 11462 | 3.0466 | 4.1936 | -0.2765 | 6.1617 | 0.5095 |
| 3+ | 5600 | 3.1324 | 4.3155 | -0.3162 | 6.3906 | 0.5114 |

### Rider history

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Has completed orders | 75000 | 3.0012 | 4.0727 | -0.2337 | 6.0330 | 0.5034 |

## Festival-shift errors

Festival-shift MAE is 4.4265 minutes (+1.4253 versus validation). Mean residual on that slice is -3.1557 minutes and P90 absolute error is 8.9491 minutes. Under-prediction rate is 73.5%.

### Festival shift

- **Distance band: 10km+** (n=1427). MAE 9.18 min, P90 19.77 min, mean residual -8.61 min, under-prediction 87.5%. MAE 9.18 min is at least 15% higher than the dataset MAE 4.43 min; P90 absolute error 19.77 min is at least 25% higher than the dataset P90; Under-prediction is at least 8 percentage points more common than on the full dataset.
- **Weather: Stormy** (n=242). MAE 6.72 min, P90 11.99 min, mean residual -5.96 min, under-prediction 83.1%. MAE 6.72 min is at least 15% higher than the dataset MAE 4.43 min; P90 absolute error 11.99 min is at least 25% higher than the dataset P90; Under-prediction is at least 8 percentage points more common than on the full dataset.
- **Vehicle: Bicycle** (n=5192). MAE 6.54 min, P90 12.98 min, mean residual -5.92 min, under-prediction 85.0%. MAE 6.54 min is at least 15% higher than the dataset MAE 4.43 min; P90 absolute error 12.98 min is at least 25% higher than the dataset P90; Under-prediction is at least 8 percentage points more common than on the full dataset.
- **City zone: SemiUrban** (n=5014). MAE 5.35 min, P90 10.74 min, mean residual -4.30 min, under-prediction 77.3%. MAE 5.35 min is at least 15% higher than the dataset MAE 4.43 min.
- **Distance band: 5-10km** (n=5602). MAE 5.11 min, P90 10.68 min, mean residual -4.20 min, under-prediction 80.2%. MAE 5.11 min is at least 15% higher than the dataset MAE 4.43 min.

### Traffic

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Low | 1406 | 4.0728 | 5.7807 | -2.6849 | 8.1695 | 0.7134 |
| Medium | 5634 | 4.0541 | 5.6972 | -2.6455 | 8.2815 | 0.7100 |
| High | 9466 | 4.4455 | 6.5867 | -3.1963 | 9.0040 | 0.7386 |
| Severe | 8494 | 4.7109 | 7.2562 | -3.5267 | 9.4800 | 0.7506 |

### Weather

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Sunny | 13790 | 4.2435 | 6.0968 | -2.8976 | 8.6533 | 0.7256 |
| Cloudy | 5319 | 4.3837 | 6.1171 | -3.1943 | 8.9564 | 0.7449 |
| Rainy | 5649 | 4.8154 | 7.7612 | -3.6291 | 9.6312 | 0.7438 |
| Stormy | 242 | 6.7163 | 12.1751 | -5.9575 | 11.9864 | 0.8306 |

### Festival flag on this file

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Festival | 25000 | 4.4265 | 6.5962 | -3.1557 | 8.9491 | 0.7348 |

### Peak period

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Off-peak | 11788 | 4.3348 | 6.3808 | -3.0295 | 8.8435 | 0.7269 |
| Peak | 13212 | 4.5083 | 6.7827 | -3.2683 | 9.0310 | 0.7419 |

### Week part

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Weekday | 18201 | 4.4162 | 6.6255 | -3.1464 | 8.8870 | 0.7340 |
| Weekend | 6799 | 4.4542 | 6.5174 | -3.1803 | 9.1384 | 0.7370 |

### Vehicle

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Bicycle | 5192 | 6.5426 | 9.9551 | -5.9247 | 12.9777 | 0.8502 |
| Motorcycle | 8475 | 3.7523 | 5.1984 | -2.1454 | 7.6034 | 0.6805 |
| Scooter | 11333 | 3.9613 | 5.5110 | -2.6426 | 7.9562 | 0.7227 |

### City zone

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| SemiUrban | 5014 | 5.3492 | 8.6839 | -4.3025 | 10.7396 | 0.7726 |
| Suburban | 8253 | 4.4929 | 6.5647 | -3.2630 | 9.1020 | 0.7457 |
| Urban | 11733 | 3.9855 | 5.4927 | -2.5901 | 8.1704 | 0.7111 |

### Distance band

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| 0-2km | 7272 | 3.5927 | 4.9678 | -1.9274 | 7.1994 | 0.6630 |
| 2-5km | 10699 | 3.9987 | 5.5530 | -2.7174 | 8.1490 | 0.7302 |
| 5-10km | 5602 | 5.1149 | 6.8425 | -4.1986 | 10.6838 | 0.8015 |
| 10km+ | 1427 | 9.1807 | 14.8834 | -8.6060 | 19.7698 | 0.8746 |

### Active orders already on the rider

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 4484 | 4.3361 | 6.4951 | -3.0593 | 8.8114 | 0.7357 |
| 1 | 7389 | 4.3660 | 6.2915 | -3.1054 | 8.8348 | 0.7343 |
| 2 | 6350 | 4.4338 | 6.5670 | -3.1482 | 9.0623 | 0.7332 |
| 3+ | 6777 | 4.5456 | 7.0020 | -3.2811 | 9.0860 | 0.7363 |

### Rider history

| Level | Orders | MAE | RMSE | Mean residual | P90 | Under-prediction |
| --- | --- | --- | --- | --- | --- | --- |
| Has completed orders | 25000 | 4.4265 | 6.5962 | -3.1557 | 8.9491 | 0.7348 |
