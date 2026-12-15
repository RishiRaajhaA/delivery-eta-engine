"""Regression checks for defects found while merging the three member branches."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from module_3_evaluation.metrics import load_predictions, regression_metrics
from module_3_evaluation.robustness import attach_operating_columns
from module_3_evaluation.tests.test_metrics import _prediction_frame
from module_1_ml.models.train import _prepare_splits_with_features


@pytest.mark.parametrize('defect', ['duplicate', 'missing', 'null'])
def test_feature_alignment_fails_closed(defect):
    predictions = _prediction_frame()
    features = pd.DataFrame({'order_id': predictions.order_id, 'is_peak_hour': 1})
    if defect == 'duplicate':
        features = pd.concat([features, features.iloc[:1]])
    elif defect == 'missing':
        features = features.iloc[1:]
    else:
        features.loc[0, 'order_id'] = np.nan
    with pytest.raises(ValueError):
        attach_operating_columns(predictions, features)


@pytest.mark.parametrize('column,value', [('actual_min', np.inf), ('order_id', np.nan), ('is_festival', 'maybe')])
def test_invalid_evaluation_input_rejected(tmp_path, column, value):
    frame = _prediction_frame().astype({'is_festival': object})
    frame.loc[0, column] = value
    path = tmp_path / 'invalid.csv'
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError):
        load_predictions(path)


def test_metrics_match_independent_sklearn():
    from sklearn.metrics import mean_absolute_error, root_mean_squared_error
    rng = np.random.default_rng(123)
    actual, pred = rng.normal(size=(2, 100))
    observed = regression_metrics(actual, pred)
    assert observed['mae'] == round(mean_absolute_error(actual, pred), 4)
    assert observed['rmse'] == round(root_mean_squared_error(actual, pred), 4)


@pytest.mark.parametrize('defect', ['duplicate', 'missing'])
def test_sql_training_export_requires_complete_unique_ids(tmp_path, defect):
    from module_1_ml.data.generate_data import generate_orders
    raw = generate_orders(n_orders=20, seed=123)
    raw.iloc[:15].to_parquet(tmp_path / 'train.parquet')
    raw.iloc[15:].to_parquet(tmp_path / 'val.parquet')
    export = pd.DataFrame({'order_id': raw.order_id, 'rider_avg_last_20': np.nan,
                           'zone_avg_prep_last_hour': np.nan, 'rider_completed_order_count': 0})
    export = pd.concat([export, export.iloc[:1]]) if defect == 'duplicate' else export.iloc[1:]
    export.to_csv(tmp_path / 'features.csv', index=False)
    with pytest.raises(ValueError):
        _prepare_splits_with_features(tmp_path, tmp_path / 'features.csv')


def test_artifact_directory_is_resolved_at_call_time(monkeypatch, tmp_path):
    from module_1_ml.inference import predict
    monkeypatch.setenv('MODEL_ARTIFACT_DIR', str(tmp_path))
    monkeypatch.setattr(predict, '_prepare_single_row', lambda _: pd.DataFrame([{}]))
    class Fake:
        def predict(self, frame):
            return [20.0]
    seen = []
    def load(path):
        seen.append(path)
        return Fake()
    monkeypatch.setattr(predict, '_load_catboost', load)
    assert predict.predict_delivery_time({}) == 20.0
    assert seen == [str(tmp_path)]


def test_model_identity_mismatch_rejected(tmp_path):
    from module_3_evaluation.run_evaluation import verify_model_predictions
    (tmp_path / 'catboost_model.cbm').write_bytes(b'invalid test artifact')
    (tmp_path / 'model_metadata.json').write_text('{"model_version":"other"}')
    with pytest.raises(ValueError, match='metadata differ'):
        verify_model_predictions(tmp_path, {'model_version': 'expected'}, _prediction_frame(), None)


def test_missing_prep_does_not_poison_later_zone_windows():
    from module_1_ml.features.preprocess import compute_historical_features_leakage_free
    rows = pd.DataFrame({'order_id': [1, 2, 3], 'rider_id': [1, 2, 3], 'city_zone': 'Urban',
        'order_timestamp': pd.date_range('2025-01-01', periods=3, freq='10min', tz='UTC'),
        'prep_time_min': [np.nan, 1.123456, 2.0]})
    result = compute_historical_features_leakage_free(rows)
    assert pd.isna(result.loc[1, 'zone_avg_prep_last_hour'])
    assert result.loc[2, 'zone_avg_prep_last_hour'] == 1.123456


def test_split_rejects_timestamp_overlap():
    from module_1_ml.data.split_data import chronological_split
    rows = pd.DataFrame({'order_id': range(20), 'order_timestamp': ['2025-01-01T00:00:00Z'] * 20})
    with pytest.raises(ValueError, match='timestamp'):
        chronological_split(rows)


def test_incompatible_model_feature_order_rejected(tmp_path):
    import json
    from module_1_ml.models.catboost_model import CatBoostDeliveryModel
    state = tmp_path / 'state.json'
    state.write_text(json.dumps({'feature_order': ['wrong'], 'categorical_features': []}))
    with pytest.raises(ValueError, match='feature order'):
        CatBoostDeliveryModel.load(tmp_path / 'absent.cbm', state)


@pytest.mark.parametrize('value', [True, float('inf'), 1.5])
def test_direct_inference_rejects_invalid_active_orders(value):
    from module_1_ml.inference.predict import _validate_inference_inputs
    inputs = {'distance_km': 5, 'prep_time_min': 10, 'active_orders': value,
              'weather': 'Sunny', 'traffic_level': 'Low', 'vehicle_type': 'Scooter', 'city_zone': 'Urban'}
    with pytest.raises(ValueError, match='active_orders'):
        _validate_inference_inputs(inputs)


def test_committed_frozen_package_preserves_checksum_bytes():
    import json
    import hashlib
    root = Path(__file__).resolve().parents[1]
    freeze = json.loads((root / 'artifacts/freeze.json').read_text())
    for name, digest in freeze['artifact_sha256'].items():
        assert hashlib.sha256((root / 'artifacts' / name).read_bytes()).hexdigest() == digest
    binding = json.loads((root / 'artifacts/serving_binding.json').read_text())
    assert hashlib.sha256((root / 'contracts/feature_definitions.json').read_bytes()).hexdigest() == binding['feature_contract_sha256']
