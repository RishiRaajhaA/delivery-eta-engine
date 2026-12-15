import json
import sys
from datetime import datetime, timedelta, timezone
from types import ModuleType

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from module_2_backend.api.main import create_app
from module_2_backend.services.feature_service import (
    INPUT_COLUMNS, HISTORY_COLUMNS, export_prediction_features, get_live_features,
)
from module_2_backend.services.prediction_service import PredictionService, ModelUnavailable
from module_2_backend.services.model_binding import prepare_binding
from module_2_backend.scripts.prepare_serving_data import prepare
from module_2_backend.tests.conftest import order, insert, binding_fixture


def test_label_free_sealed_and_festival_features_match_live(database):
    at = datetime(2026, 1, 1, 10, tzinfo=timezone.utc)
    rows = [dict(order(1, at), split='train', actual_delivery_time_min=20,
                 completion_timestamp=at+timedelta(minutes=20)),
            dict(order(2, at+timedelta(minutes=30)), split='validation'),
            dict(order(3, at+timedelta(hours=1)), split='sealed_test'),
            dict(order(1000001, at+timedelta(hours=1, minutes=30)),
                 split='sealed_test', is_festival=True)]
    with database() as conn:
        insert(conn, rows)
    frame = export_prediction_features()
    assert frame.order_id.tolist() == [3, 1000001]
    assert list(frame.columns) == INPUT_COLUMNS + HISTORY_COLUMNS
    assert not {'split','actual_delivery_time_min','completion_timestamp'} & set(frame.columns)
    for row in frame.to_dict('records'):
        raw = {key: row[key] for key in INPUT_COLUMNS}
        live = get_live_features(raw)
        for key in HISTORY_COLUMNS:
            assert row[key] == live[key] or (pd.isna(row[key]) and live[key] is None)
    selected = export_prediction_features([1000001])
    assert selected.order_id.tolist() == [1000001]
    assert selected.iloc[0].zone_avg_prep_last_hour == 10
    assert export_prediction_features([]).empty
    with pytest.raises(ValueError, match='sealed_test'):
        export_prediction_features([1])
    with pytest.raises(ValueError, match='duplicate'):
        export_prediction_features([3,3])


@pytest.mark.parametrize('defect', ['missing','tampered','initialization','rounded','version','contract'])
def test_real_mode_never_ready_for_invalid_package(monkeypatch, tmp_path, defect):
    binding = binding_fixture(tmp_path, monkeypatch)
    module = ModuleType('readiness_fixture_model')
    module.predict_delivery_time = lambda _: 12.0
    if defect == 'missing':
        (tmp_path/'catboost_model.cbm').unlink()
    elif defect == 'tampered':
        (tmp_path/'catboost_model.cbm').write_bytes(b'changed')
    elif defect == 'initialization':
        def fail(_):
            raise RuntimeError('lazy loading failed')
        module.predict_delivery_time = fail
    elif defect == 'rounded':
        binding['historical_precision'] = 'rounded'
    elif defect == 'version':
        binding['model_version'] = 'invented-version'
    else:
        binding['feature_contract_sha256'] = '0'*64
    monkeypatch.setitem(sys.modules, module.__name__, module)
    path = tmp_path/'binding.json'
    path.write_text(json.dumps(binding))
    monkeypatch.setenv('MODEL_MODE','member1')
    monkeypatch.setenv('MODEL_MODULE',module.__name__)
    monkeypatch.setenv('MODEL_METADATA',str(path))
    with pytest.raises(ModelUnavailable):
        PredictionService()
    with TestClient(create_app(db_check=lambda: True)) as client:
        assert client.get('/health').status_code == 503
        assert client.post('/predict',json=order()).status_code == 503


def test_binding_adapter_preserves_supplied_version_and_rejects_false_hashes(tmp_path, monkeypatch):
    binding = binding_fixture(tmp_path, monkeypatch)
    spec = tmp_path/'spec.json'
    spec.write_text(json.dumps({'numeric_features': HISTORY_COLUMNS, 'categorical_features': []}))
    attestation = tmp_path/'attestation.json'
    attestation.write_text(json.dumps(binding))
    output = tmp_path/'binding.json'
    result = prepare_binding(tmp_path, spec, attestation, output)
    assert result['model_version'] == 'interface-test-v1'
    binding['artifact_sha256']['catboost_model.cbm'] = '0'*64
    attestation.write_text(json.dumps(binding))
    with pytest.raises(ValueError, match='hash mismatch'):
        prepare_binding(tmp_path, spec, attestation, output)


def test_festival_projection_discards_all_outcomes(tmp_path):
    source = tmp_path/'festival.csv'
    pd.DataFrame([dict(order(1000001), actual_delivery_time_min=15,
                       completion_timestamp='2026-01-01T12:15:00Z')]).to_csv(source,index=False)
    result = prepare(source, tmp_path/'unused.json', tmp_path/'serving', all_sealed=True)
    assert result['splits'] == {'sealed_test': 1}
    frame = pd.read_csv(tmp_path/'serving/orders_backend.csv')
    assert frame.actual_delivery_time_min.isna().all()
    assert frame.completion_timestamp.isna().all()
    assert pd.read_csv(tmp_path/'serving/request_ids.csv').order_id.tolist() == [1000001]


def test_projection_rejects_published_manifest_mismatch(tmp_path):
    source = tmp_path/'source.csv'
    pd.DataFrame([order()]).to_csv(source,index=False)
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps({'total_rows':500000}))
    with pytest.raises(ValueError, match='row count differs'):
        prepare(source,manifest,tmp_path/'serving')
    assert not (tmp_path/'serving').exists()
