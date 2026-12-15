from datetime import datetime, timedelta, timezone

import pytest
import pandas as pd

from module_2_backend.services.feature_service import export_training_features, get_live_features
from module_2_backend.tests.conftest import insert, order


def test_asof_boundaries_and_parity(database):
    rows = [
        dict(order(1, '2026-01-01T11:00:00Z'), completion_timestamp='2026-01-01T11:30:00Z', actual_delivery_time_min=30, split='train'),
        dict(order(2, '2026-01-01T11:30:00Z'), completion_timestamp='2026-01-01T12:00:00Z', actual_delivery_time_min=999, split='train'),
        dict(order(3, '2026-01-01T11:40:00Z'), completion_timestamp='2026-01-01T13:00:00Z', actual_delivery_time_min=888, split='train'),
        dict(order(4, '2026-01-01T11:50:00Z'), completion_timestamp=None, actual_delivery_time_min=None, split='train'),
        dict(order(5, '2026-01-01T12:00:00Z'), completion_timestamp='2026-01-01T12:30:00Z', actual_delivery_time_min=777, split='validation'),
        dict(order(6, '2026-01-01T12:00:00Z'), completion_timestamp='2026-01-01T12:10:00Z', actual_delivery_time_min=666, split='validation'),
        dict(order(7, '2026-01-01T12:10:00Z'), completion_timestamp=None, actual_delivery_time_min=None, split='sealed_test'),
    ]
    rows[0]['prep_time_min'] = 20
    rows[1]['prep_time_min'] = None
    rows[2]['prep_time_min'] = 40
    rows[3]['prep_time_min'] = 60
    with database() as conn:
        insert(conn, rows)
    live = get_live_features(order(5))
    assert live == dict(rider_avg_last_20=30, rider_completed_order_count=1, zone_avg_prep_last_hour=40)
    frame = export_training_features()
    assert set(frame.order_id) == {1, 2, 3, 4, 5, 6}
    for row in frame.to_dict('records'):
        inputs = {k: None if pd.isna(row[k]) else row[k] for k in order()}
        features = get_live_features(inputs)
        for key, value in features.items():
            if value is None:
                assert pd.isna(row[key])
            else:
                assert row[key] == pytest.approx(value)
    assert get_live_features(order(5, '2026-01-01T17:30:00+05:30')) == live


def test_last20_determinism_count_and_missing(database):
    at = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    rows = [dict(order(i, at - timedelta(hours=2)),
                 completion_timestamp=at - timedelta(hours=1), actual_delivery_time_min=float(i), split='train')
            for i in range(1, 26)]
    with database() as conn:
        insert(conn, rows)
    feature = get_live_features(order(100))
    assert feature['rider_avg_last_20'] == pytest.approx(sum(range(6, 26)) / 20)
    assert feature['rider_completed_order_count'] == 25
    assert feature['zone_avg_prep_last_hour'] is None
    cold = order(100)
    cold.update(rider_id=999, city_zone='Suburban')
    assert get_live_features(cold) == dict(rider_avg_last_20=None, rider_completed_order_count=0, zone_avg_prep_last_hour=None)


def test_current_order_excluded_even_if_id_has_earlier_timestamp(database):
    with database() as conn:
        insert(conn, [dict(order(1, '2026-01-01T11:30:00Z'), completion_timestamp='2026-01-01T11:45:00Z', actual_delivery_time_min=15, split='train')])
    assert get_live_features(order()) == dict(rider_avg_last_20=None, rider_completed_order_count=0, zone_avg_prep_last_hour=None)


def test_hour_lower_boundary_future_exclusion_and_known_sealed_prep(database):
    rows = []
    for key, at, prep, split in [
        (1, '2026-01-01T10:59:59Z', 500, 'train'),
        (2, '2026-01-01T11:00:00Z', 20, 'train'),
        (3, '2026-01-01T11:59:59Z', 40, 'train'),
        (4, '2026-01-01T12:00:00Z', 900, 'train'),
        (5, '2026-01-01T12:00:01Z', 800, 'train'),
        (6, '2026-01-01T11:45:00Z', 600, 'sealed_test'),
    ]:
        record = dict(order(key, at), split=split)
        record['prep_time_min'] = prep
        rows.append(record)
    with database() as conn:
        insert(conn, rows)
    assert get_live_features(order(100))['zone_avg_prep_last_hour'] == 220
