import csv
import uuid
import json
from pathlib import Path

import pytest
from psycopg import sql

from module_2_backend.api.schemas import HistoricalOrder
from module_2_backend.database import connection


@pytest.fixture
def database(monkeypatch):
    """Each test owns a separate schema; never truncates user tables."""
    schema = 'test_' + uuid.uuid4().hex
    original = connection.connect
    with original() as conn:
        conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))

    def isolated_connect():
        conn = original()
        conn.execute(sql.SQL('SET search_path TO {}').format(sql.Identifier(schema)))
        conn.commit()
        return conn

    monkeypatch.setattr(connection, 'connect', isolated_connect)
    monkeypatch.setattr('module_2_backend.database.load_data.connect', isolated_connect)
    monkeypatch.setattr('module_2_backend.services.feature_service.connect', isolated_connect)
    connection.initialize()
    yield isolated_connect
    with original() as conn:
        # Only the UUID schema created above is removed.
        conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


def order(order_id=1, at='2026-01-01T12:00:00Z', **overrides):
    return dict(order_id=order_id, rider_id=1, restaurant_id=1, order_timestamp=at,
                distance_km=5.0, prep_time_min=10.0, weather='Sunny', traffic_level='Low',
                rider_rating=4.5, active_orders=1, vehicle_type='Scooter', city_zone='Urban',
                is_festival=False, **overrides)


def write_inputs(tmp_path, rows):
    source, manifest = tmp_path / 'orders.csv', tmp_path / 'manifest.csv'
    with source.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(HistoricalOrder.model_fields)[:-1])
        writer.writeheader()
        writer.writerows([{k: v for k, v in row.items() if k != 'split'} for row in rows])
    with manifest.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['order_id', 'split'])
        writer.writeheader()
        writer.writerows([{k: row[k] for k in ('order_id', 'split')} for row in rows])
    return source, manifest


def insert(conn, rows):
    for row in rows:
        validated = HistoricalOrder.model_validate(row).model_dump()
        conn.execute(sql.SQL('INSERT INTO orders ({}) VALUES ({})').format(
            sql.SQL(',').join(map(sql.Identifier, validated)),
            sql.SQL(',').join(sql.Placeholder() for _ in validated)), tuple(validated.values()))


def binding_fixture(tmp_path, monkeypatch, version='interface-test-v1'):
    """Explicit fake package: checks plumbing, never real learned-model parity."""
    from module_2_backend.services.model_binding import sha256
    from module_2_backend.services.feature_service import INPUT_COLUMNS, HISTORY_COLUMNS
    (tmp_path/'catboost_model.cbm').write_bytes(b'FAKE UNIT TEST MODEL')
    (tmp_path/'catboost_state.json').write_text(json.dumps({'feature_order': HISTORY_COLUMNS}))
    (tmp_path/'model_metadata.json').write_text(json.dumps({'model_version': version, 'feature_source': 'fixture SQL'}))
    monkeypatch.setenv('MODEL_ARTIFACT_DIR', str(tmp_path))
    return dict(model_version=version, historical_feature_contract='1.0',
                historical_precision='full', historical_source='sql',
                input_features=INPUT_COLUMNS + HISTORY_COLUMNS,
                model_feature_order=HISTORY_COLUMNS,
                artifact_sha256={n: sha256(tmp_path/n) for n in
                    ['catboost_model.cbm','catboost_state.json','model_metadata.json']},
                feature_contract_sha256=sha256(Path(__file__).resolve().parents[2]/'contracts/feature_definitions.json'),
                initialization_input={**order(), 'rider_avg_last_20': None,
                    'rider_completed_order_count': 0, 'zone_avg_prep_last_hour': None})
