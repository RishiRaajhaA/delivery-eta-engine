"""Atomic, streaming COPY loader. Split manifest is supplied by Member 1."""
import argparse
import csv
import hashlib
from pathlib import Path
from contextlib import contextmanager

from psycopg import sql

from module_2_backend.api.schemas import HistoricalOrder
from module_2_backend.database.connection import connect


def csv_reader(stream):
    reader = csv.DictReader(stream, strict=True)
    try:
        _ = reader.fieldnames
    except csv.Error as exc:
        raise ValueError(f'invalid CSV header at line 1: {exc}') from exc
    return reader


def csv_records(reader):
    while True:
        try:
            row = next(reader)
        except StopIteration:
            return
        except csv.Error as exc:
            raise ValueError(f'invalid CSV record at line {reader.reader.line_num}: {exc}') from exc
        yield reader.line_num, row


@contextmanager
def ingestion_connection(connection):
    if connection is not None:
        with connection.transaction():
            yield connection
    else:
        with connect() as conn:
            yield conn


def digest(path):
    value = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def load_data(source, manifest, connection=None):
    """Exact reruns are no-ops; conflicting IDs or changed manifests fail atomically."""
    source_hash, manifest_hash = digest(source), digest(manifest)
    with open(manifest, newline='', encoding='utf-8-sig') as stream:
        reader = csv_reader(stream)
        if reader.fieldnames != ['order_id', 'split']:
            raise ValueError('manifest columns must be order_id,split')
        splits = {}
        for line, row in csv_records(reader):
            try:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError('manifest CSV row width does not match header')
                key = int(row['order_id'])
                if key <= 0 or key > 2**63 - 1 or key in splits or row['split'] not in ('train', 'validation', 'sealed_test'):
                    raise ValueError('invalid or duplicate manifest ID or invalid split')
                splits[key] = row['split']
            except (ValueError, TypeError) as exc:
                raise ValueError(f'invalid manifest CSV record at line {line}: {exc}') from exc
    columns = list(HistoricalOrder.model_fields)
    # A borrowed connection gets its own savepoint; failures remain atomic.
    with ingestion_connection(connection) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(20422026)')
        previous = conn.execute('SELECT * FROM ingestion_audit WHERE source_sha256=%s', (source_hash,)).fetchone()
        if previous:
            if previous['manifest_sha256'] != manifest_hash:
                raise ValueError('source already loaded using a different manifest')
            return {'rows': previous['row_count'], 'status': 'already_loaded'}
        conn.execute('CREATE TEMP TABLE incoming (LIKE orders INCLUDING CONSTRAINTS) ON COMMIT DROP')
        statement = sql.SQL('COPY incoming ({}) FROM STDIN').format(sql.SQL(',').join(map(sql.Identifier, columns)))
        seen = set()
        with open(source, newline='', encoding='utf-8-sig') as stream, conn.cursor() as cur:
            reader = csv_reader(stream)
            expected = set(columns) - {'split'}
            if set(reader.fieldnames or []) != expected or len(reader.fieldnames or []) != len(expected):
                raise ValueError(f'raw CSV must have exactly these columns: {sorted(expected)}')
            with cur.copy(statement) as copy:
                for line, row in csv_records(reader):
                    try:
                        if None in row or any(value is None for value in row.values()):
                            raise ValueError('CSV row width does not match header')
                        row = {k: None if v == '' else v for k, v in row.items()}
                        key = int(row['order_id'])
                        if key in seen:
                            raise ValueError('duplicate order ID')
                        parsed = HistoricalOrder.model_validate({**row, 'split': splits[key]})
                        seen.add(key)
                        values = parsed.model_dump()
                        copy.write_row(tuple(values[k] for k in columns))
                    except (ValueError, KeyError, TypeError) as exc:
                        raise ValueError(f'invalid CSV record at line {line}: {exc}') from exc
        if seen != set(splits):
            raise ValueError('manifest must cover exactly the source IDs')
        if digest(source) != source_hash or digest(manifest) != manifest_hash:
            raise ValueError('CSV source or manifest changed during ingestion; transaction rolled back')
        conn.execute('INSERT INTO orders SELECT * FROM incoming')
        # No timestamp is allowed to straddle split boundaries, even across loads.
        ranges = conn.execute('SELECT split,min(order_timestamp) lo,max(order_timestamp) hi FROM orders GROUP BY split').fetchall()
        by_split = {r['split']: r for r in ranges}
        for left, right in [('train', 'validation'), ('train', 'sealed_test'), ('validation', 'sealed_test')]:
            if left in by_split and right in by_split and by_split[left]['hi'] >= by_split[right]['lo']:
                raise ValueError('split manifest is not strictly chronological')
        conn.execute('INSERT INTO ingestion_audit(source_sha256,manifest_sha256,row_count) VALUES (%s,%s,%s)',
                     (source_hash, manifest_hash, len(seen)))
        conn.execute('ANALYZE orders')
    return {'rows': len(seen), 'status': 'loaded'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    print(load_data(args.source, args.manifest))
    # Loading commits before VACUUM; a maintenance failure does not undo data.
    from module_2_backend.database.maintenance import vacuum_orders
    vacuum_orders()
    print('Post-load VACUUM ANALYZE complete.')
