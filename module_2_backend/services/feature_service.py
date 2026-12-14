"""Contract-equivalent SQL for bulk training export and live serving."""
import argparse
from pathlib import Path

import pandas as pd

from module_2_backend.api.schemas import Order
from module_2_backend.database.connection import SQL_DIR, connect

FEATURE_SQL = (SQL_DIR / 'features.sql').read_text().strip().rstrip(';')
INPUT_COLUMNS = list(Order.model_fields)
HISTORY_COLUMNS = ['rider_avg_last_20', 'rider_completed_order_count', 'zone_avg_prep_last_hour']


def get_live_features(order: dict, connection=None):
    params = Order.model_validate(order).model_dump()
    if connection is not None:
        return dict(connection.execute(FEATURE_SQL, params).fetchone())
    with connect() as conn:
        return dict(conn.execute(FEATURE_SQL, params).fetchone())


def build_training_query():
    columns = ','.join('o.' + column for column in INPUT_COLUMNS)
    return (SQL_DIR / 'export_features.sql').read_text().format(input_columns=columns)


def export_training_features(connection=None):
    """Nonsealed raw inputs, historical features, split and target DataFrame."""
    if connection is not None:
        rows = connection.execute(build_training_query()).fetchall()
    else:
        with connect() as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            rows = conn.execute(build_training_query()).fetchall()
    return pd.DataFrame(rows, columns=INPUT_COLUMNS + ['split', 'actual_delivery_time_min',
                         'rider_avg_last_20', 'rider_completed_order_count', 'zone_avg_prep_last_hour'])


def export_prediction_features(order_ids=None, connection=None):
    """Sealed/festival inputs only. Never exports target or completion columns.

    Load evaluation inputs as sealed_test with outcomes removed beforehand.
    Optional IDs select a festival slice without removing known historical context.
    """
    if order_ids is not None:
        order_ids = list(order_ids)
        if any(isinstance(x, bool) or not isinstance(x, int) or not 0 < x < 2**63 for x in order_ids):
            raise ValueError('order_ids must contain positive bigint identifiers')
        if len(order_ids) != len(set(order_ids)):
            raise ValueError('duplicate requested order IDs')
    query = (SQL_DIR / 'prediction_features.sql').read_text().format(
        input_columns=','.join('o.' + name for name in INPUT_COLUMNS))
    def fetch(conn):
        rows = conn.execute(query, {'order_ids': order_ids}).fetchall()
        if order_ids is not None and {row['order_id'] for row in rows} != set(order_ids):
            raise ValueError('requested IDs must all exist in sealed_test')
        return pd.DataFrame(rows, columns=INPUT_COLUMNS + HISTORY_COLUMNS)
    if connection is not None:
        return fetch(connection)
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        return fetch(conn)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--prediction-inputs', action='store_true')
    parser.add_argument('--ids-csv', type=Path, help='Select sealed/festival IDs; header order_id')
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.ids_csv and not args.prediction_inputs:
        parser.error('--ids-csv requires --prediction-inputs')
    ids = pd.read_csv(args.ids_csv)['order_id'].tolist() if args.ids_csv else None
    frame = export_prediction_features(ids) if args.prediction_inputs else export_training_features()
    frame.to_csv(args.output, index=False)
    print(f'Exported {len(frame)} {"label-free prediction" if args.prediction_inputs else "nonsealed training"} rows to {args.output}')
