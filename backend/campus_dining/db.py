"""Request-local MySQL connections and explicit write transactions."""

from contextlib import contextmanager

from flask import current_app, g
from mysql import connector

SQL_MODE = (
    'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,'
    'ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION'
)


def get_db():
    if 'database' not in g:
        config = current_app.config
        connection = connector.connect(
            host=config['MYSQL_HOST'], port=int(config['MYSQL_PORT']),
            user=config['MYSQL_USER'], password=config['MYSQL_PASSWORD'],
            database=config['MYSQL_DATABASE'], charset='utf8mb4',
            collation='utf8mb4_0900_as_cs', autocommit=True, connection_timeout=5,
            time_zone='+08:00', sql_mode=SQL_MODE,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute('SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            setup = config.get('DB_SESSION_SETUP')
            if setup:
                setup(connection)
        except Exception:
            connection.close()
            raise
        g.database = connection
    return g.database


def close_db(_error=None):
    connection = g.pop('database', None)
    if connection is not None:
        connection.close()


def query(sql, params=(), *, connection=None):
    if connection is None:
        connection = get_db()
    with connection.cursor(dictionary=True) as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


@contextmanager
def transaction():
    connection = get_db()
    connection.start_transaction()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
