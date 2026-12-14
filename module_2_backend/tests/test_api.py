import json
import sys
from types import ModuleType

import psycopg
import pytest
from fastapi.testclient import TestClient

from module_2_backend.api.main import create_app
from module_2_backend.services.feature_service import get_live_features
from module_2_backend.services.prediction_service import PredictionService
from module_2_backend.tests.conftest import order


@pytest.fixture
def temporary(monkeypatch):
    monkeypatch.setenv('MODEL_MODE', 'temporary')
    return PredictionService()


def no_history(inputs):
    return dict(rider_avg_last_20=None, rider_completed_order_count=0, zone_avg_prep_last_hour=None)


def test_endpoints_and_temporary_label(temporary):
    with TestClient(create_app(temporary, no_history, lambda: True)) as client:
        response = client.post('/predict', json=order())
        assert response.status_code == 200
        assert response.json() == dict(predicted_delivery_time_min=26, model_version='temporary-plumbing-v1', status='temporary_predictor')
        assert response.headers['X-Request-ID']
        assert client.get('/health').json()['temporary_predictor'] is True
        assert 'git_commit_sha' in client.get('/version').json()
        assert client.get('/docs').status_code == 200
        assert client.get('/openapi.json').status_code == 200


@pytest.mark.parametrize('patch', [dict(order_timestamp='2026-01-01T12:00:00'), dict(distance_km=-1), dict(active_orders=1.5), dict(weather='Snow'), dict(actual_delivery_time_min=12), dict(completion_timestamp='2026-01-01T13:00:00Z')])
def test_request_validation(temporary, patch):
    with TestClient(create_app(temporary, no_history, lambda: True)) as client:
        assert client.post('/predict', json={**order(), **patch}).status_code == 422


def test_database_failure(temporary):
    def fail(*args):
        raise psycopg.OperationalError('sensitive connection details')
    with TestClient(create_app(temporary, fail, fail)) as client:
        response = client.post('/predict', json=order())
        assert response.status_code == 503
        assert 'sensitive' not in response.text
        assert client.get('/health').status_code == 503


def test_unavailable_model(monkeypatch):
    monkeypatch.setenv('MODEL_MODE', 'unavailable')
    with TestClient(create_app(feature_lookup=no_history, db_check=lambda: True)) as client:
        assert client.post('/predict', json=order()).status_code == 503
        assert client.get('/health').status_code == 503


@pytest.mark.parametrize('result', [float('nan'), float('inf'), -1])
def test_invalid_model_output(temporary, result):
    temporary.predictor = lambda f: result
    with TestClient(create_app(temporary, no_history, lambda: True)) as client:
        assert client.post('/predict', json=order()).status_code == 503


def test_missing_values(temporary):
    with TestClient(create_app(temporary, no_history, lambda: True)) as client:
        assert client.post('/predict', json={**order(), 'distance_km': None}).status_code == 422


@pytest.mark.parametrize('number', ['NaN', 'Infinity', '-Infinity'])
def test_nonfinite_json_inputs_return_validation_errors(temporary, number):
    payload = json.dumps(order()).replace('5.0', number, 1)
    with TestClient(create_app(temporary, no_history, lambda: True)) as client:
        response = client.post('/predict', content=payload, headers={'Content-Type': 'application/json'})
        assert response.status_code == 422


def test_database_api_path(database, temporary):
    with TestClient(create_app(temporary, get_live_features, lambda: True)) as client:
        assert client.post('/predict', json=order()).status_code == 200


def test_member1_adapter_contract_and_prediction_parity(monkeypatch, tmp_path):
    # A fake module verifies the replaceable interface, not real ML integration.
    fake = ModuleType('test_member1_adapter')
    fake.predict_delivery_time = lambda f: f['prep_time_min'] + f['distance_km']
    monkeypatch.setitem(sys.modules, fake.__name__, fake)
    path = tmp_path / 'metadata.json'
    path.write_text(json.dumps(dict(model_version='interface-test-v1', historical_feature_contract='1.0',
                                    input_features=['prep_time_min', 'distance_km'])))
    monkeypatch.setenv('MODEL_MODE', 'member1')
    monkeypatch.setenv('MODEL_MODULE', fake.__name__)
    monkeypatch.setenv('MODEL_METADATA', str(path))
    adapter = PredictionService()
    with TestClient(create_app(adapter, no_history, lambda: True)) as client:
        result = client.post('/predict', json=order()).json()
        assert result['status'] == 'ok'
        assert result['predicted_delivery_time_min'] == fake.predict_delivery_time(order())
    path.write_text('{}')
    with TestClient(create_app(feature_lookup=no_history, db_check=lambda: True)) as client:
        assert client.get('/health').status_code == 503
