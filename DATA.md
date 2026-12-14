# Dataset Documentation (`DATA.md`)

## 1. Source & Licence
- **Source:** 100% synthetic data generated with a seeded Python/NumPy script (`module_1_ml/data/generate_data.py`, `seed=42`; festival-shift slice via `module_1_ml/data/generate_festival_data.py`, `seed=101`).
- **Licence / Privacy:** Publicly reproducible synthetic data only; contains no real customer, rider, restaurant, or company data.

## 2. Dataset Size & Files
| Dataset | Rows | File (recreated via script) | Purpose |
|---|---|---|---|
| Historical Orders | `500,000` | `data/raw/orders.parquet` | Full chronological order history |
| Integration Sample | `1,000` | `data/sample_orders_1k.csv` | Fast DB & pipeline smoke testing (committed) |
| Train Split (70%) | `350,000` | `data/processed/train.parquet` | Model fitting & train-only imputation |
| Validation Split (15%) | `75,000` | `data/processed/val.parquet` | Model comparison & hyperparameter tuning |
| Sealed Test Split (15%) | `75,000` | `data/processed/test_inputs.parquet` / `test_labels_sealed.parquet` | Final post-freeze evaluation only |
| Festival Shift Slice | `25,000` | `data/processed/festival_shift.parquet` | Out-of-distribution robustness test |

## 3. Fields (`orders` Wide Table)
Matches [contracts/schema.json](contracts/schema.json):
- `order_id` (`BIGINT`), `rider_id` (`INTEGER`, 1–2,000), `restaurant_id` (`INTEGER`, 1–500)
- `order_timestamp`, `completion_timestamp` (`TIMESTAMPTZ`, stored in **UTC**; local features derived in **`Asia/Kolkata`**)
- `distance_km` (`DOUBLE PRECISION`, 0.4–22.0 km, zone-dependent gamma distribution)
- `prep_time_min` (`DOUBLE PRECISION`, 3.0–60.0 min, estimate available at prediction time)
- `weather` (`Sunny`, `Cloudy`, `Rainy`, `Stormy`)
- `traffic_level` (`Low`, `Medium`, `High`, `Severe`)
- `rider_rating` (`DOUBLE PRECISION`, 1.0–5.0, ~3% missing `NaN`)
- `active_orders` (`INTEGER`, 0–5 concurrent orders held by the rider)
- `vehicle_type` (`Bicycle`, `Scooter`, `Motorcycle`)
- `city_zone` (`Urban`, `Suburban`, `SemiUrban`)
- `is_festival` (`BOOLEAN`)
- `actual_delivery_time_min` (`DOUBLE PRECISION`, target — never an inference input)

## 4. Assumed Relationships & Messy Cases
The synthetic data-generating process (`generate_orders`) models realistic operational nonlinearities rather than a trivial linear formula:
1. **Diurnal Demand & Congestion:** Order arrivals peak during `Asia/Kolkata` lunch (`12:00–14:59`) and dinner (`19:00–22:59`) windows, elevating `traffic_level`, `prep_time_min`, and `active_orders`.
2. **Vehicle × Distance × Weather Interactions:**
   - `Bicycle` incurs a superlinear distance penalty (`distance_km^1.25`) and extra slowdown in `Rainy`/`Stormy` weather.
   - `Motorcycle` is faster on longer `Suburban`/`SemiUrban` trips but incurs short-hop `Urban` parking overhead under `2 km`.
3. **Traffic × Peak × Festival Compounding:** Traffic multipliers (`1.00`, `1.18`, `1.44`, `1.78`) and weather multipliers (`1.00`, `1.05`, `1.24`, `1.50`) multiply travel duration rather than adding independently.
4. **Superlinear Order Batching Penalty:** Holding multiple active orders adds `2.8 * active_orders + 1.15 * active_orders^2` minutes due to multi-stop detours.
5. **Latent Entity Effects & Temporal Shocks:** Each of the 2,000 riders has a latent speed bias (driving `rider_avg_last_20`), and each `city_zone` experiences hourly prep-time surges (driving `zone_avg_prep_last_hour`).
6. **Messy Cases & Heavy-Tailed Noise:**
   - ~3% of `rider_rating` values are missing (`NaN`).
   - Unobserved kitchen overrun adds variance beyond the initial `prep_time_min` estimate during peaks and festivals.
   - ~2.5% of normal orders (4.5% during festival shift) experience right-skewed gamma incident delays (address confusion, parking, kitchen bottlenecks).

## 5. Sealed Chronological Split & Festival Shift
Defined in [contracts/split_manifest.json](contracts/split_manifest.json) (`split_method: chronological_70_15_15`, `seed: 42`):
- **Train (350,000 rows):** `2024-12-31T18:31:51+00:00` to `2025-09-13T13:28:24+00:00`
- **Validation (75,000 rows):** `2025-09-13T13:28:29+00:00` to `2025-11-07T04:24:42+00:00`
- **Sealed Test (75,000 rows):** `2025-11-07T04:26:00+00:00` to `2025-12-31T18:29:41+00:00`

Labels (`actual_delivery_time_min`, `completion_timestamp`) for the sealed test split are isolated into `test_labels_sealed.parquet` and excluded from `test_inputs.parquet` and all model fitting/tuning steps.

The **festival-shift slice** (`25,000` orders starting `2026-01-01T00:00:00Z`, `order_id > 1,000,000`) sets `is_festival = True` and increases traffic severity, kitchen prep overrun, multi-order batching (`active_orders`), and incident probability to stress-test model generalization under distribution shift.

## 6. Known Gaps & Biases
- Synthetic distributions approximate urban/suburban food delivery mechanics and do not capture real road-network topology or turn-by-turn GPS routing.
- Rider fleet and restaurant catalog sizes are fixed (`2,000` riders, `500` restaurants) without seasonal rider churn.
- Cold-start riders/zones early in the chronological window have `NULL` historical features (`rider_avg_last_20`, `zone_avg_prep_last_hour`), imputed model-side using training-set medians.

## Member 2 serving projection

The backend accepts canonical CSV plus per-order CSV split membership. Sealed completion timestamps and targets are removed before ingestion. Earlier known prep estimates remain eligible; outcomes remain protected. See [integration handover](docs/integration/MEMBER1_HANDOVER.md) for provenance and commands.
