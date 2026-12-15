"""Independent audit cases, including an oracle that does not reuse feature SQL."""
import io
import json
import logging
import random
import statistics
import sys
from datetime import datetime, timedelta, timezone
from types import ModuleType
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import psycopg
import pytest
from fastapi.testclient import TestClient

from module_2_backend.api.main import create_app, git_sha, logger
from module_2_backend.database.load_data import load_data
from module_2_backend.services.feature_service import export_training_features, get_live_features
from module_2_backend.services.prediction_service import ModelUnavailable, PredictionService
from module_2_backend.tests.conftest import insert, order, write_inputs


@pytest.mark.parametrize('malformation', ['duplicate_header', 'truncated_record'])
def test_malformed_csv_not_silently_repaired(database, tmp_path, malformation):
    source, manifest = write_inputs(tmp_path, [dict(order(), split='train')])
    lines = source.read_text().splitlines()
    if malformation == 'duplicate_header':
        lines[0] += ',prep_time_min'
        lines[1] += ',999'
    else:
        lines[1] = lines[1].rsplit(',', 2)[0]
    source.write_text('\n'.join(lines) + '\n')
    with pytest.raises(ValueError, match='CSV|columns'):
        load_data(source, manifest)
    with database() as conn:
        assert conn.execute('SELECT count(*) n FROM orders').fetchone()['n'] == 0


@pytest.mark.parametrize('patch', [
    {'rider_id': 2**63}, {'order_id': 2**63}, {'restaurant_id': 2**63},
    {'active_orders': 2**31}, {'rider_id': True}, {'prep_time_min': True},
])
def test_api_rejects_values_outside_database_domain(monkeypatch, patch):
    monkeypatch.setenv('MODEL_MODE', 'temporary')
    app = create_app(feature_lookup=lambda _: {}, db_check=lambda: True)
    with TestClient(app) as client:
        assert client.post('/predict', json={**order(), **patch}).status_code == 422


@pytest.mark.parametrize('output', [True, '12', 'not a number', None])
def test_invalid_model_return_is_service_failure(monkeypatch, output):
    monkeypatch.setenv('MODEL_MODE', 'temporary')
    model = PredictionService()
    model.predictor = lambda _: output
    with TestClient(create_app(model, lambda _: {}, lambda: True)) as client:
        assert client.post('/predict', json=order()).status_code == 503


@pytest.mark.parametrize('defect', ['noncallable', 'null_version', 'blank_feature', 'duplicate_feature'])
def test_invalid_model_packages_fail_readiness(monkeypatch, tmp_path, defect):
    module = ModuleType('audit_bad_model')
    module.predict_delivery_time = 123 if defect == 'noncallable' else lambda _: 12.0
    monkeypatch.setitem(sys.modules, module.__name__, module)
    metadata = dict(model_version='audit-fixture', historical_feature_contract='1.0', input_features=['distance_km'])
    if defect == 'null_version':
        metadata['model_version'] = None
    elif defect == 'blank_feature':
        metadata['input_features'] = ['']
    elif defect == 'duplicate_feature':
        metadata['input_features'] *= 2
    path = tmp_path / 'model.json'
    path.write_text(json.dumps(metadata))
    monkeypatch.setenv('MODEL_MODE', 'member1')
    monkeypatch.setenv('MODEL_MODULE', module.__name__)
    monkeypatch.setenv('MODEL_METADATA', str(path))
    with pytest.raises(ModelUnavailable):
        PredictionService()


def test_connection_details_not_written_to_logs(monkeypatch):
    monkeypatch.setenv('MODEL_MODE', 'temporary')
    stream = io.StringIO()
    monkeypatch.setattr(logger, 'handlers', [logging.StreamHandler(stream)])
    def fail(*args):
        raise psycopg.OperationalError('password=adversarial-secret-only-for-test')
    with TestClient(create_app(feature_lookup=fail, db_check=fail)) as client:
        assert client.post('/predict', json=order()).status_code == 503
        assert client.get('/health').status_code == 503
    assert 'adversarial-secret-only-for-test' not in stream.getvalue()


def test_version_uses_code_repository_not_process_cwd(monkeypatch):
    from pathlib import Path
    monkeypatch.delenv('GIT_COMMIT_SHA', raising=False)
    calls = []
    def check_output(*args, **kwargs):
        calls.append(kwargs)
        return 'a' * 40
    monkeypatch.setattr('module_2_backend.api.main.subprocess.check_output', check_output)
    assert git_sha() == 'a' * 40
    assert calls[0].get('cwd') == Path(__file__).resolve().parents[2]


@pytest.mark.parametrize('assignment', [
    "prep_time_min='Infinity'::float8", "rider_rating='NaN'::float8",
    "actual_delivery_time_min='NaN'::float8,completion_timestamp=order_timestamp+interval '1 minute'",
    "completion_timestamp='infinity'::timestamptz", "order_timestamp='-infinity'::timestamptz",
])
def test_nonfinite_values_rejected_at_database_layer(database, assignment):
    with database() as conn:
        insert(conn, [dict(order(), split='train')])
    with pytest.raises(psycopg.errors.CheckViolation), database() as conn:
        conn.execute('UPDATE orders SET ' + assignment)


def test_concurrent_exact_load_is_idempotent(database, tmp_path):
    paths = write_inputs(tmp_path, [dict(order(), split='train')])
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: load_data(*paths), range(2)))
    assert sorted(r['status'] for r in results) == ['already_loaded', 'loaded']
    with database() as conn:
        assert conn.execute('SELECT count(*) n FROM orders').fetchone()['n'] == 1
        assert conn.execute('SELECT count(*) n FROM ingestion_audit').fetchone()['n'] == 1


def test_source_changes_during_load_roll_back(database, tmp_path, monkeypatch):
    from module_2_backend.database import load_data as loader
    source, manifest = write_inputs(tmp_path, [dict(order(), split='train')])
    original = loader.HistoricalOrder.model_validate
    def tamper(record, *args, **kwargs):
        parsed = original(record, *args, **kwargs)
        source.write_text(source.read_text().replace('Sunny', 'Rainy'))
        return parsed
    monkeypatch.setattr(loader.HistoricalOrder, 'model_validate', tamper)
    with pytest.raises(ValueError, match='changed during ingestion'):
        loader.load_data(source, manifest)
    with database() as conn:
        assert conn.execute('SELECT count(*) n FROM orders').fetchone()['n'] == 0


def test_empty_export_has_stable_columns(database):
    frame = export_training_features()
    assert frame.empty
    assert set(frame.columns) == set(order()) | {'split','actual_delivery_time_min',
        'rider_avg_last_20','rider_completed_order_count','zone_avg_prep_last_hour'}


def test_health_detects_incompatible_database_schema(database, monkeypatch):
    monkeypatch.setenv('MODEL_MODE', 'temporary')
    monkeypatch.setattr('module_2_backend.api.main.connect', database)
    with database() as conn:
        conn.execute('ALTER TABLE orders DROP COLUMN prep_time_min')
    with TestClient(create_app()) as client:
        assert client.get('/health').status_code == 503


def test_malformed_quoted_csv_has_clear_line_error(database, tmp_path):
    source, manifest = write_inputs(tmp_path, [dict(order(), split='train')])
    source.write_text(source.read_text().splitlines()[0] + '\n"unterminated')
    with pytest.raises(ValueError, match='CSV.*line'):
        load_data(source, manifest)


def test_borrowed_connection_load_error_is_atomic(database, tmp_path):
    source, manifest = write_inputs(tmp_path, [dict(order(1, '2026-01-02T12:00:00Z'), split='train'),
                                              dict(order(2), split='validation')])
    with database() as conn:
        with pytest.raises(ValueError, match='chronological'):
            load_data(source, manifest, connection=conn)
        assert conn.execute('SELECT count(*) n FROM orders').fetchone()['n'] == 0


def test_benchmark_probes_cover_splits_instead_of_only_sealed_tail(database, tmp_path, monkeypatch):
    from module_2_backend.database.benchmark import benchmark
    monkeypatch.setattr('module_2_backend.database.benchmark.connect', database)
    with database() as conn:
        insert(conn, [dict(order(1), split='train'), dict(order(2, '2026-01-02T12:00:00Z'), split='validation')]
               + [dict(order(key, f'2026-01-0{key}T12:00:00Z'), split='sealed_test') for key in (3,4,5)])
        schema = conn.execute('SELECT current_schema() s').fetchone()['s']
    result = benchmark(tmp_path / 'plans.json', source_schema=schema)
    assert {probe['probe']['split'] for probe in result['before']} == {'train','validation','sealed_test'}


def test_utf8_model_metadata_is_preserved_on_windows(monkeypatch, tmp_path):
    module = ModuleType('audit_unicode_model')
    module.predict_delivery_time = lambda _: 12.0
    monkeypatch.setitem(sys.modules, module.__name__, module)
    from module_2_backend.tests.conftest import binding_fixture
    metadata = binding_fixture(tmp_path, monkeypatch, version='model-配送-v1')
    path = tmp_path/'metadata.json'
    path.write_text(json.dumps(metadata, ensure_ascii=False), encoding='utf-8')
    monkeypatch.setenv('MODEL_MODE','member1')
    monkeypatch.setenv('MODEL_MODULE',module.__name__)
    monkeypatch.setenv('MODEL_METADATA',str(path))
    assert PredictionService().version == metadata['model_version']


def test_fractional_averages_are_exactly_equal_offline_and_live(database):
    start = datetime(2026,1,1,11,tzinfo=timezone.utc)
    rows = []
    for key in range(1, 5):
        row = dict(order(key, start+timedelta(minutes=10*key)),split='train')
        row.update(prep_time_min=0.1, actual_delivery_time_min=0.1,
                   completion_timestamp=row['order_timestamp']+timedelta(minutes=1))
        rows.append(row)
    with database() as conn:
        insert(conn,rows)
    exported = export_training_features().set_index('order_id')
    request = {key: rows[-1][key] for key in order()}
    actual = get_live_features(request)
    for feature in ('rider_avg_last_20','zone_avg_prep_last_hour'):
        assert actual[feature] == exported.loc[4,feature]


def test_post_load_maintenance_marks_pages_visible_without_changing_data(database):
    from module_2_backend.database.maintenance import vacuum_orders
    with database() as conn:
        insert(conn,[dict(order(),split='train')])
        conn.commit()
        vacuum_orders(conn)
        assert conn.autocommit is False
        assert conn.execute('SELECT count(*) n FROM orders').fetchone()['n'] == 1
        assert conn.execute("SELECT relallvisible FROM pg_class WHERE oid='orders'::regclass").fetchone()['relallvisible'] > 0


def test_known_sealed_prep_is_available_without_exposing_outcomes(database):
    at = datetime(2030,1,1,tzinfo=timezone.utc)
    with database() as conn:
        insert(conn,[dict(order(1,at),split='sealed_test'),dict(order(2,at+timedelta(minutes=30)),split='sealed_test')])
    assert get_live_features(order(2,at+timedelta(minutes=30))) == dict(
        rider_avg_last_20=None,rider_completed_order_count=0,zone_avg_prep_last_hour=10.0)


def test_legacy_partial_zone_index_is_migrated_without_data_loss(database):
    from module_2_backend.database.connection import initialize
    with database() as conn:
        insert(conn,[dict(order(),split='sealed_test')])
        conn.execute("DELETE FROM schema_migrations WHERE name='002_zone_known_inputs_index.sql'")
        conn.execute("CREATE INDEX orders_zone_time_idx ON orders(city_zone,order_timestamp) WHERE split<>'sealed_test'")
    initialize()
    with database() as conn:
        assert conn.execute("SELECT to_regclass('orders_zone_time_idx') i").fetchone()['i'] is None
        definition=conn.execute("SELECT indexdef FROM pg_indexes WHERE schemaname=current_schema() AND indexname='orders_zone_known_inputs_idx'").fetchone()['indexdef']
        assert 'WHERE' not in definition
        assert conn.execute('SELECT count(*) n FROM orders').fetchone()['n'] == 1


def oracle(rows, request):
    at = request['order_timestamp']
    past = [r for r in rows if r['order_id'] != request['order_id'] and r['order_timestamp'] < at]
    rider = sorted([r for r in past if r['split'] != 'sealed_test' and r['rider_id'] == request['rider_id'] and r.get('actual_delivery_time_min') is not None
                    and r.get('completion_timestamp') is not None and r['completion_timestamp'] < at],
                   key=lambda r: (r['order_timestamp'], r['order_id']), reverse=True)
    prep = [r['prep_time_min'] for r in past if r['city_zone'] == request['city_zone']
            and r['order_timestamp'] >= at - timedelta(hours=1) and r['prep_time_min'] is not None]
    return dict(rider_avg_last_20=statistics.mean([r['actual_delivery_time_min'] for r in rider[:20]]) if rider else None,
                rider_completed_order_count=len(rider), zone_avg_prep_last_hour=statistics.mean(prep) if prep else None)


@pytest.mark.parametrize('seed', [7, 29])
def test_sql_and_export_against_independent_oracle(database, seed):
    rng = random.Random(seed)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rows = []
    for key in range(1, 161):
        at = start + timedelta(minutes=rng.randrange(240), microseconds=rng.choice([0, 0, 1]))
        row = dict(order(key, at), split='train')
        row.update(rider_id=rng.randrange(1, 4), city_zone=rng.choice(['Urban', 'Suburban']),
                   prep_time_min=rng.choice([None, 0.0, 10.5, 70.0]),
                   completion_timestamp=at + timedelta(minutes=rng.randrange(1, 100)))
        row['actual_delivery_time_min'] = rng.choice([None, 12.5, 22.0, 150.0])
        if rng.randrange(7) == 0:
            row.update(split='sealed_test', completion_timestamp=None, actual_delivery_time_min=None)
        rows.append(row)
    with database() as conn:
        insert(conn, rows)
    exported = export_training_features().set_index('order_id')
    for row in rows:
        request = {k: row[k] for k in order()}
        expected = oracle(rows, request)
        actual = get_live_features(request)
        for feature, value in expected.items():
            if value is None:
                assert actual[feature] is None
            else:
                assert actual[feature] == pytest.approx(value)
            if row['split'] != 'sealed_test':
                observed = exported.loc[row['order_id'], feature]
                assert pd.isna(observed) if value is None else observed == pytest.approx(value)
        assert (row['order_id'] in exported.index) == (row['split'] != 'sealed_test')
