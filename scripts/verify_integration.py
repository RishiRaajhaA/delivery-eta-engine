"""Verify actual SQL data, saved predictions and a real localhost HTTP API."""
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

from module_1_ml.features.preprocess import compute_historical_features_leakage_free
from module_1_ml.inference.predict import predict_delivery_time
from module_2_backend.database.connection import connect
from module_2_backend.services.feature_service import get_live_features, INPUT_COLUMNS, HISTORY_COLUMNS
from module_2_backend.services.model_binding import sha256


def verify():
    features = pd.read_parquet('data/integration/training_features.parquet')
    train, val = pd.read_parquet('data/processed/train.parquet'), pd.read_parquet('data/processed/val.parquet')
    raw = pd.concat([train, val], ignore_index=True)
    reference = compute_historical_features_leakage_free(raw)
    expected = reference.set_index('order_id').loc[features.order_id]
    max_diff = {}
    for name in HISTORY_COLUMNS:
        a, b = expected[name].to_numpy(dtype=float), features[name].to_numpy(dtype=float)
        if not np.allclose(a, b, atol=1e-9, rtol=0, equal_nan=True):
            raise AssertionError(f'SQL/reference mismatch: {name}')
        max_diff[name] = float(np.nanmax(np.abs(a-b)))
    assert set(train.order_id).isdisjoint(val.order_id)
    sealed = pd.read_parquet('data/processed/test_inputs.parquet')
    assert set(raw.order_id).isdisjoint(sealed.order_id)
    assert len(sealed) == 75000
    assert pd.to_datetime(train.order_timestamp, utc=True).max() < pd.to_datetime(val.order_timestamp, utc=True).min()
    assert pd.to_datetime(val.order_timestamp, utc=True).max() < pd.to_datetime(sealed.order_timestamp, utc=True).min()
    assert not {'actual_delivery_time_min', 'completion_timestamp'} & set(sealed)
    with connect() as conn:
        sealed_outcomes = conn.execute("SELECT count(*) n FROM orders WHERE split='sealed_test' AND (actual_delivery_time_min IS NOT NULL OR completion_timestamp IS NOT NULL)").fetchone()['n']
        assert sealed_outcomes == 0
    environment = os.environ.copy()
    environment.update(MODEL_MODE='member1', MODEL_ARTIFACT_DIR=str(Path('artifacts').resolve()),
                       MODEL_METADATA=str(Path('artifacts/serving_binding.json').resolve()))
    log = Path('api-smoke.log').open('w')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'module_2_backend.api.main:app',
                                '--host', '127.0.0.1', '--port', str(port)], env=environment,
                               stdout=log, stderr=log,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=30) as client:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError('API exited; inspect api-smoke.log')
                try:
                    if client.get('/health').status_code == 200:
                        break
                except httpx.ConnectError:
                    pass
                time.sleep(.2)
            health = client.get('/health')
            assert health.status_code == 200, health.text
            assert not health.json()['temporary_predictor']
            version = client.get('/version').json()
            assert version['model_version'] == json.loads(Path('artifacts/model_metadata.json').read_text())['model_version']
            assert client.get('/openapi.json').status_code == 200
            parity = []
            for index in np.linspace(0, len(features)-1, 100, dtype=int):
                record = features.iloc[index].to_dict()
                inputs = {k: None if pd.isna(record[k]) else record[k] for k in INPUT_COLUMNS}
                inputs['order_timestamp'] = pd.Timestamp(inputs['order_timestamp']).isoformat()
                live = get_live_features(inputs)
                for name in HISTORY_COLUMNS:
                    assert pd.isna(record[name]) if live[name] is None else abs(record[name]-live[name]) < 1e-9
                direct = predict_delivery_time({**inputs, **live})
                response = client.post('/predict', json=inputs)
                assert response.status_code == 200, response.text
                assert response.json()['predicted_delivery_time_min'] == direct
                assert response.json()['model_version'] == version['model_version']
                parity.append({'order_id': inputs['order_id'], 'direct_min': direct, 'api_min': response.json()['predicted_delivery_time_min']})
            assert client.post('/predict', json={}).status_code == 422
            assert client.post('/predict', json={**inputs, 'distance_km': -1}).status_code == 422
            report = {'status': 'PASS', 'sql_reference_rows': len(features), 'max_absolute_feature_difference': max_diff,
                      'sql_live_api_samples': parity, 'health': health.json(), 'version': version,
                      'sealed_outcomes_in_database': sealed_outcomes, 'sealed_labels_accessed': False,
                      'dataset_split_checks': 'PASS', 'binary_sha256': sha256('artifacts/catboost_model.cbm')}
            Path('docs/integration/evidence/end_to_end.json').write_text(json.dumps(report, indent=2))
            print(json.dumps({'status': 'PASS', 'sql_reference_rows': len(features), 'real_http_prediction_parity_rows': len(parity)}))
    finally:
        process.terminate()
        process.wait(timeout=20)
        log.close()


if __name__ == '__main__':
    verify()
