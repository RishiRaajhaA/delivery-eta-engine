import pytest
import psycopg

from module_2_backend.database.connection import initialize
from module_2_backend.database.load_data import load_data
from module_2_backend.tests.conftest import insert, order, write_inputs


def test_connectivity_and_repeatable_migration(database):
    initialize()
    with database() as conn:
        assert conn.execute('SELECT count(*) n FROM schema_migrations').fetchone()['n'] == 2


@pytest.mark.parametrize('assignment', ["distance_km=-1", "rider_rating=6", "weather='Snow'", "active_orders=-1", "completion_timestamp=order_timestamp", "distance_km='NaN'::float8", "split='sealed_test',actual_delivery_time_min=20,completion_timestamp=order_timestamp+interval '20 minutes'"])
def test_database_constraints(database, assignment):
    with database() as conn:
        insert(conn, [dict(order(), split='train')])
    with pytest.raises(psycopg.errors.CheckViolation), database() as conn:
        conn.execute('UPDATE orders SET ' + assignment)  # fixed test cases only


def test_ingestion_repeatability(database, tmp_path):
    rows = [dict(order(), split='train'), dict(order(2, '2026-01-02T12:00:00Z'), split='sealed_test')]
    paths = write_inputs(tmp_path, rows)
    assert load_data(*paths) == {'rows': 2, 'status': 'loaded'}
    assert load_data(*paths)['status'] == 'already_loaded'
    with database() as conn:
        assert conn.execute('SELECT count(*) n FROM orders').fetchone()['n'] == 2


def test_conflicting_existing_id_rolls_back(database, tmp_path):
    rows = [dict(order(), split='train')]
    paths = write_inputs(tmp_path, rows)
    load_data(*paths)
    rows[0]['distance_km'] = 2
    paths = write_inputs(tmp_path, rows)
    with pytest.raises(psycopg.errors.UniqueViolation):
        load_data(*paths)
    with database() as conn:
        assert conn.execute('SELECT distance_km FROM orders').fetchone()['distance_km'] == 5
        assert conn.execute('SELECT count(*) n FROM ingestion_audit').fetchone()['n'] == 1


def test_same_source_changed_manifest_rejected(database, tmp_path):
    source, manifest = write_inputs(tmp_path, [dict(order(), split='train')])
    load_data(source, manifest)
    manifest.write_text('order_id,split\n1,validation\n')
    with pytest.raises(ValueError, match='different manifest'):
        load_data(source, manifest)


@pytest.mark.parametrize('kind', ['negative', 'naive_time', 'sealed_label', 'nonchronological', 'duplicate', 'manifest_mismatch'])
def test_invalid_load_rolls_back(database, tmp_path, kind):
    rows = [dict(order(), split='train'), dict(order(2, '2026-01-02T12:00:00Z'), split='sealed_test')]
    if kind == 'negative':
        rows[1]['distance_km'] = -1
    elif kind == 'naive_time':
        rows[1]['order_timestamp'] = '2026-01-02T12:00:00'
    elif kind == 'sealed_label':
        rows[1].update(actual_delivery_time_min=10, completion_timestamp='2026-01-02T12:10:00Z')
    elif kind == 'nonchronological':
        rows[0]['order_timestamp'] = '2026-01-03T12:00:00Z'
    elif kind == 'duplicate':
        rows[1]['order_id'] = 1
    source, manifest = write_inputs(tmp_path, rows)
    if kind == 'manifest_mismatch':
        manifest.write_text('order_id,split\n1,train\n')
    with pytest.raises(ValueError):
        load_data(source, manifest)
    with database() as conn:
        assert conn.execute('SELECT count(*) n FROM orders').fetchone()['n'] == 0
        assert conn.execute('SELECT count(*) n FROM ingestion_audit').fetchone()['n'] == 0
