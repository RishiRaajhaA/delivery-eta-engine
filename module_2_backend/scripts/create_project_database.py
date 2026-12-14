"""Create a dedicated database without resetting or modifying demo tables."""
import argparse
import re

from psycopg import sql

from module_2_backend.database.connection import connect


def create_project_database(name):
    if not re.fullmatch(r'delivery_eta_project(?:_[a-z0-9]+)?', name):
        raise ValueError('use a dedicated delivery_eta_project database name')
    with connect() as conn:
        if name == conn.info.dbname:
            raise ValueError('connect to the existing admin/demo database first')
        conn.autocommit = True
        exists = conn.execute('SELECT 1 FROM pg_database WHERE datname=%s', (name,)).fetchone()
        if not exists:
            conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        return 'already_exists' if exists else 'created'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('name', nargs='?', default='delivery_eta_project')
    print(create_project_database(parser.parse_args().name))
