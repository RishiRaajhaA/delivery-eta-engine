"""Contract-equivalent SQL for bulk training export and live serving."""
import argparse
from pathlib import Path

import pandas as pd

from module_2_backend.api.schemas import Order
from module_2_backend.database.connection import SQL_DIR, connect

FEATURE_SQL = (SQL_DIR / 'features.sql').read_text().strip().rstrip(';')
INPUT_COLUMNS = list(Order.model_fields)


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


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    frame = export_training_features()
    frame.to_csv(args.output, index=False)
    print(f'Exported {len(frame)} nonsealed rows to {args.output}')
