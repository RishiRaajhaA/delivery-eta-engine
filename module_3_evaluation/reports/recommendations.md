# Operations recommendations

Prepared for the dispatch team from the frozen CatBoost model (`v1.0.0`). Figures are minutes of delivery time.

## Use the tuned model, and show the tail

Quote the CatBoost ETA. On validation it is off by 3.00 minutes on average, compared with 14.34 minutes if the app quotes the historical median (79.1% lower MAE). Linear regression sits in between at 7.06 minutes MAE, so it is a fallback if CatBoost cannot be served, and it is a weaker customer promise.

The average hides a tail. One in ten validation orders is off by at least 6.03 minutes, and 50.3% are promised a time that is too short. Show a window, not a single minute. A practical validation window is the point prediction plus about 6.0 minutes on the late side when the order matches a high-error condition below.

## Festival season

On festival-shift orders the same frozen model is off by 4.43 minutes MAE, 1.43 minutes worse than its validation MAE of 3.00. Keep serving CatBoost. Widen the customer window by about 1.4 minutes during festival weeks, and treat 8.9 minutes as the late-side cushion for the noisiest festival orders. Staff the severe-traffic and storm slots first. Those are the cells where prep, batching, and incidents stack.

## Watch these operating conditions

- **Distance band: 10km+.** MAE 3.60 minutes on 4097 validation orders. Average absolute error is higher here than on the full validation set. For this cell, pad the displayed upper bound toward the slice P90 of 7.4 minutes.
- **Festival, Distance band: 10km+.** MAE 9.18 minutes (P90 19.8 min, n=1427). Add buffer and dispatch capacity to this slice rather than applying a blanket delay to short urban trips.
- **Festival, Weather: Stormy.** MAE 6.72 minutes (P90 12.0 min, n=242). Add buffer and dispatch capacity to this slice rather than applying a blanket delay to short urban trips.
- **Festival, Vehicle: Bicycle.** MAE 6.54 minutes (P90 13.0 min, n=5192). Add buffer and dispatch capacity to this slice rather than applying a blanket delay to short urban trips.

## How to read the driver list

On a 1000-order validation sample, the prediction moves most with: distance_km (10.54 min), vehicle_type (6.02 min), prep_time_min (4.50 min), active_orders (4.44 min), traffic_level (2.33 min). A positive mean SHAP value lines up with a longer predicted ETA. Shuffling features agrees that `distance_km` is among the inputs the model actually uses. Tell the operations team these are associations inside the model. They are not proof that changing one input by itself will cut lateness by that many minutes.

## Limits of this note

The orders are synthetic, with relationships documented in DATA.md. A pattern here is a property of that generator and of this model. Confirm it on live orders before changing rider pay or restaurant SLAs. This review did not tune anything on the sealed test.
