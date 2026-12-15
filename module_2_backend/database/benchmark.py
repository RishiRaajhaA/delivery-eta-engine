"""Compare plans on a disposable copy; never removes indexes from user data."""
import argparse
import json
import platform
import uuid
from datetime import datetime, timezone
from pathlib import Path

from psycopg import sql

from module_2_backend.database.connection import SQL_DIR, connect
from module_2_backend.services.feature_service import FEATURE_SQL


def benchmark(output, source_schema='public'):
    schema = 'benchmark_' + uuid.uuid4().hex
    with connect() as conn:
        conn.execute('SET statement_timeout=0')
        conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
        # Transactional DDL: the copy disappears even if a statement fails.
        conn.execute(sql.SQL('CREATE TABLE {}.orders AS SELECT * FROM {}.orders').format(
            sql.Identifier(schema), sql.Identifier(source_schema)))
        conn.execute(sql.SQL('SET LOCAL search_path TO {}').format(sql.Identifier(schema)))
        count = conn.execute('SELECT count(*) n FROM orders').fetchone()['n']
        probes = []
        for split in ('train', 'validation', 'sealed_test'):
            probe = conn.execute('''SELECT order_id,rider_id,city_zone,order_timestamp,split
                FROM orders WHERE split=%s ORDER BY order_timestamp DESC,order_id DESC LIMIT 1''', (split,)).fetchone()
            if probe:
                probes.append(probe)
        if not probes:
            raise ValueError('load a clearly labeled fixture or Member 1 history before benchmarking')
        report = {'recorded_at': datetime.now(timezone.utc).isoformat(), 'rows': count,
                  'dataset_scope': 'full-size candidate; verify source provenance' if count >= 500000 else 'small dataset only; not the required 500,000-row benchmark',
                  'source_schema': source_schema, 'postgres_version': conn.execute('SELECT version() v').fetchone()['v'],
                  'client_platform': platform.platform(), 'notes': 'Latest order per available split; one warm-up then three measured executions per probe; disposable copy; cache effects remain.',
                  'before': [], 'after': []}
        for stage in ['before', 'after']:
            if stage == 'after':
                conn.execute((SQL_DIR / 'indexes.sql').read_text())
            conn.execute('ANALYZE orders')
            for probe in probes:
                conn.execute(FEATURE_SQL, probe).fetchone()
                plans = []
                for _ in range(3):
                    plans.append(conn.execute((SQL_DIR / 'benchmark.sql').read_text() + FEATURE_SQL, probe).fetchone()['QUERY PLAN'])
                report[stage].append({'probe': probe, 'plans': plans})
        conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output')
    parser.add_argument('--source-schema', default='public')
    args = parser.parse_args()
    result = benchmark(args.output, args.source_schema)
    print(f"Recorded plans for {result['rows']} rows in {args.output}")
