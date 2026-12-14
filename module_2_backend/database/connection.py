import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv(Path(os.environ['MODULE2_ENV_FILE']) if os.getenv('MODULE2_ENV_FILE')
            else Path(__file__).resolve().parents[2] / '.env')
SQL_DIR = Path(__file__).parent


def connect():
    options = dict(row_factory=dict_row, connect_timeout=5,
                   options='-c timezone=UTC -c statement_timeout=30000')
    if os.getenv('DATABASE_URL'):
        return psycopg.connect(os.environ['DATABASE_URL'], **options)
    return psycopg.connect(host=os.getenv('POSTGRES_HOST', '127.0.0.1'),
                           port=os.getenv('POSTGRES_PORT', '55432'),
                           dbname=os.getenv('POSTGRES_DB', 'delivery_eta'),
                           user=os.getenv('POSTGRES_USER', 'eta'),
                           password=os.environ['POSTGRES_PASSWORD'], **options)


def initialize():
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(20422026)')
        conn.execute((SQL_DIR / 'schema.sql').read_text())
        for path in sorted((SQL_DIR / 'migrations').glob('*.sql')):
            if not conn.execute('SELECT 1 FROM schema_migrations WHERE name=%s', (path.name,)).fetchone():
                conn.execute(path.read_text())
                conn.execute('INSERT INTO schema_migrations(name) VALUES (%s)', (path.name,))


if __name__ == '__main__':
    initialize()
    print('Database initialized; migrations applied.')
