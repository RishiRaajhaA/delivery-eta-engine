# API reference

Run `python -m uvicorn module_2_backend.api.main:app`. OpenAPI is `/openapi.json`; interactive docs are `/docs`.

| Route | Result |
| --- | --- |
| POST /predict | Validates a prediction-time order; queries historical features; calls predict_delivery_time; returns predicted_delivery_time_min, model_version, status |
| GET /health | 200 when database tables and predictor are available; otherwise 503; explicitly reports temporary mode |
| GET /version | Model version, Git commit SHA (environment override or git HEAD), feature contract version |

Required request fields: order_id, rider_id, restaurant_id (positive signed-64-bit integers), timezone-aware order_timestamp, city_zone (Urban/Suburban/SemiUrban), is_festival (boolean). Optional nullable inputs: nonnegative distance_km/prep_time_min, weather (Sunny/Cloudy/Rainy/Stormy), traffic_level (Low/Medium/High/Severe), rider_rating [0,5], active_orders (nonnegative signed-32-bit integer), vehicle_type (Bicycle/Scooter/Motorcycle). Numeric fields reject booleans and nonfinite values. Unknown fields, target and completion are rejected. Missing nullable fields pass through; the selected model requires distance>0, prep>=1, active_orders and weather/traffic/vehicle/zone. Missing rating/history is imputed from training. Nullable storage/request schema does not guarantee every incomplete row is scoreable.

Example request:

```json
{"order_id":990000,"rider_id":1,"restaurant_id":1,"order_timestamp":"2026-01-01T12:00:00Z","distance_km":5,"prep_time_min":15,"weather":"Sunny","traffic_level":"Low","rider_rating":4.5,"active_orders":1,"vehicle_type":"Scooter","city_zone":"Urban","is_festival":false}
```

In temporary mode this returns `{"predicted_delivery_time_min":31.0,"model_version":"temporary-plumbing-v1","status":"temporary_predictor"}`. Trained mode returns status `ok` and the frozen model version. The duration must be a positive finite real number; strings, booleans, arrays and null returned by a model are service failures (503), not silently converted predictions. 422 covers invalid requests/incompatible model inputs; 503 covers missing models, database failure and failed/invalid model output. HTTP errors omit connection details. Logs record request ID, route, status and duration, with a response X-Request-ID; dependency failure logs contain the exception class, not raw exception text/tracebacks that may include secrets. `/health` checks required table columns and successful startup initialization. Real-mode startup verifies required artifact hashes and forces a prediction to load fitted state; health does not rerun predictions or certify offline parity/dataset completeness. No batch endpoint, authentication or public deployment is included.

Model metadata is UTF-8 JSON. Model versions must be nonblank strings; required input names must be nonblank and unique; the exported prediction attribute must be callable. Git SHA lookup is anchored to this source repository. The original standalone checkout had no commit; current integration commits supply a real SHA when served from this worktree. Real mode additionally requires the artifact/contract binding described in [the handover](integration/MEMBER1_HANDOVER.md). The old minimal model_metadata.example.json is historical, not a valid production binding.
