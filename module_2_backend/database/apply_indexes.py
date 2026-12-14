from module_2_backend.database.connection import SQL_DIR, connect


if __name__ == '__main__':
    with connect() as conn:
        conn.execute((SQL_DIR / 'indexes.sql').read_text())
        conn.execute('ANALYZE orders')
    print('Feature indexes applied.')
