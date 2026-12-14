"""Post-COPY maintenance for covering-index visibility; run outside a transaction."""
from contextlib import nullcontext

from module_2_backend.database.connection import connect


def vacuum_orders(connection=None):
    with (nullcontext(connection) if connection is not None else connect()) as conn:
        previous = conn.autocommit
        conn.autocommit = True  # psycopg rejects this if a caller transaction is active
        try:
            conn.execute('VACUUM (ANALYZE) orders')
        finally:
            conn.autocommit = previous


if __name__ == '__main__':
    vacuum_orders()
    print('Post-load VACUUM ANALYZE complete; table data retained.')
