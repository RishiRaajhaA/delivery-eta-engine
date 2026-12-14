"""Disposable query stress fixture, NOT Member 1 data generation or scoring data."""
import argparse
import json
import time
import uuid
import tempfile
from pathlib import Path

import psycopg
from psycopg import sql

from module_2_backend.database.connection import SQL_DIR, connect
from module_2_backend.services.feature_service import FEATURE_SQL, build_training_query
from module_2_backend.services.feature_service import export_training_features, get_live_features, INPUT_COLUMNS
import pandas as pd
from module_2_backend.api.schemas import HistoricalOrder
from module_2_backend.database.load_data import load_data


def run(output, rows=500000, verify_ingestion=False):
    schema = 'audit_' + uuid.uuid4().hex
    report = {'scope': 'deterministic disposable SQL stress fixture; NOT Member 1 history, realistic data, training or scoring evidence',
              'rows': rows, 'riders': 1000, 'zones': 3, 'interval_seconds': 1,
              'split': '70/15/15 chronological; sealed outcomes absent',
              'export_rows_expected': int(rows * .85), 'live_before': [], 'live_after': []}
    with connect() as conn:
        conn.execute('SET statement_timeout=0')
        conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
        conn.execute(sql.SQL('SET LOCAL search_path TO {}').format(sql.Identifier(schema)))
        conn.execute((SQL_DIR / 'schema.sql').read_text())
        for path in sorted((SQL_DIR / 'migrations').glob('*.sql')):
            conn.execute(path.read_text())
        conn.execute('''INSERT INTO orders(order_id,rider_id,restaurant_id,order_timestamp,completion_timestamp,
            distance_km,prep_time_min,city_zone,is_festival,actual_delivery_time_min,split)
            SELECT g,1+g%%1000,1, timestamptz '2026-01-01 00:00:00Z'+g*interval '1 second',
              CASE WHEN g<=%s THEN timestamptz '2026-01-01 00:00:00Z'+(g+60)*interval '1 second' END,
              5,CASE WHEN g%%17=0 THEN NULL ELSE 10+(g%%20)::float8 END,
              (ARRAY['Urban','Suburban','SemiUrban'])[1+g%%3],false,
              CASE WHEN g<=%s THEN 30+(g%%120)::float8 END,
              CASE WHEN g<=%s THEN 'train' WHEN g<=%s THEN 'validation' ELSE 'sealed_test' END
            FROM generate_series(1,%s) g''', (int(rows*.85),int(rows*.85),int(rows*.70),int(rows*.85),rows))
        report['postgres_version'] = conn.execute('SELECT version() v').fetchone()['v']
        report['actual_rows'] = conn.execute('SELECT count(*) n FROM orders').fetchone()['n']
        probe = conn.execute("SELECT order_id,rider_id,city_zone,order_timestamp FROM orders WHERE split='validation' ORDER BY order_id DESC LIMIT 1").fetchone()
        report['probe'] = probe
        for phase in ('live_before', 'live_after'):
            if phase == 'live_after':
                conn.execute((SQL_DIR / 'indexes.sql').read_text())
            conn.execute('ANALYZE orders')
            conn.execute(FEATURE_SQL, probe).fetchone()
            for _ in range(3):
                plan = conn.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' + FEATURE_SQL, probe).fetchone()['QUERY PLAN']
                report[phase].append(plan)
        report['export_sql'] = build_training_query()
        conn.execute('SET LOCAL statement_timeout=30000')
        started = time.perf_counter()
        try:
            with conn.transaction():
                plan = conn.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' + build_training_query()).fetchone()['QUERY PLAN']
                report['export_plan'] = plan
                report['export_status'] = 'completed'
        except psycopg.errors.QueryCanceled:
            report['export_status'] = 'timeout at 30 seconds'
        report['export_wall_seconds'] = time.perf_counter() - started
        if report['export_status'] == 'completed':
            started = time.perf_counter()
            with conn.transaction():
                frame = export_training_features(connection=conn)
            report['dataframe_wall_seconds'] = time.perf_counter() - started
            report['dataframe_rows'] = len(frame)
            report['dataframe_sealed_rows'] = int((frame['split'] == 'sealed_test').sum())
            parity = []
            for index in [0, 19, len(frame)//2, len(frame)-1]:
                record = frame.iloc[index].to_dict()
                request = {k: None if pd.isna(record[k]) else record[k] for k in INPUT_COLUMNS}
                features = get_live_features(request, connection=conn)
                parity.append(all(pd.isna(record[k]) if v is None else abs(record[k]-v) < 1e-9 for k,v in features.items()))
            report['sampled_live_dataframe_parity'] = parity
        conn.execute('SET LOCAL statement_timeout=0')
        if verify_ingestion:
            scratch = Path('data/audit')
            scratch.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='ingestion_', dir=scratch) as temporary:
                source, manifest = Path(temporary)/'orders.csv', Path(temporary)/'split.csv'
                columns = [c for c in HistoricalOrder.model_fields if c != 'split']
                expressions = [sql.SQL('to_char({} AT TIME ZONE \'UTC\', \'YYYY-MM-DD"T"HH24:MI:SS.US"Z"\') AS {}').format(
                    sql.Identifier(c), sql.Identifier(c)) if c in ('order_timestamp','completion_timestamp')
                    else sql.Identifier(c) for c in columns]
                query = sql.SQL('COPY (SELECT {} FROM orders ORDER BY order_id) TO STDOUT WITH (FORMAT CSV, HEADER TRUE)').format(
                    sql.SQL(',').join(expressions))
                for path, statement in [(source, query), (manifest, 'COPY (SELECT order_id,split FROM orders ORDER BY order_id) TO STDOUT WITH (FORMAT CSV, HEADER TRUE)')]:
                    with path.open('wb') as stream, conn.cursor().copy(statement) as copy:
                        for chunk in copy:
                            stream.write(bytes(chunk))
                # Only this function's private, generated stress table is cleared.
                conn.execute('DELETE FROM orders')
                conn.execute('SET LOCAL statement_timeout=30000')
                started = time.perf_counter()
                with conn.transaction():
                    report['ingestion'] = load_data(source, manifest, connection=conn)
                report['ingestion_wall_seconds'] = time.perf_counter()-started
                report['ingestion_repeat'] = load_data(source, manifest, connection=conn)
                report['post_ingestion_rows'] = conn.execute('SELECT count(*) n FROM orders').fetchone()['n']
        conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('actual_rows','export_status','export_wall_seconds')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output')
    parser.add_argument('--rows', type=int, default=500000)
    parser.add_argument('--verify-ingestion', action='store_true')
    args = parser.parse_args()
    run(args.output, args.rows, args.verify_ingestion)
