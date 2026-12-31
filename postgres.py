"""PostgreSQL transactions and Neon WebSocket transport for Docker Spaces."""
import os
import re
import socket
import sqlite3
import tempfile
from contextlib import contextmanager, suppress
from threading import Thread

import psycopg
from psycopg.conninfo import conninfo_to_dict
from websockets.sync.client import connect as websocket
from websockets.exceptions import ConnectionClosed


def rows(cursor):
    """Keep name, position and unpacking access consistent with sqlite3.Row."""
    names = tuple(field.name for field in cursor.description or ())

    class Row(tuple):
        def keys(self):
            return names

        def __getitem__(self, index):
            return super().__getitem__(names.index(index) if isinstance(index, str) else index)

    return Row


def relay(listener, ws):
    # Only libpq inside this process uses the temporary private Unix socket.
    with listener.accept()[0] as client:
        def receive():
            try:
                for frame in ws:
                    client.sendall(frame)
            except (ConnectionClosed, OSError):
                pass
            finally:
                with suppress(OSError):
                    client.shutdown(socket.SHUT_RDWR)

        reader = Thread(target=receive, daemon=True)
        reader.start()
        try:
            while chunk := client.recv(65536):
                ws.send(chunk)
        except (ConnectionClosed, OSError):
            pass
        finally:
            ws.close()
            reader.join(timeout=3)


@contextmanager
def neon(url):
    try:
        params = conninfo_to_dict(url)
        host = params['host']
        credentials = {k: params[k] for k in ('user', 'password', 'dbname')}
    except (KeyError, psycopg.Error, ValueError):
        raise RuntimeError("Check the Neon DATABASE_URL secret.") from None
    if not re.fullmatch(r'ep-[a-z0-9-]+(?:\.[a-z0-9-]+)+\.neon\.tech', host):
        raise RuntimeError("Use a Neon endpoint ending in .neon.tech.")
    with tempfile.TemporaryDirectory() as directory, socket.socket(socket.AF_UNIX) as listener:
        listener.bind(os.path.join(directory, '.s.PGSQL.5432'))
        listener.listen(1)
        # TLS and certificate verification happen on WSS. No TCP listener is exposed.
        with websocket(f'wss://{host}/v2', compression=None, max_size=None,
                       open_timeout=15, close_timeout=2) as ws:
            bridge = Thread(target=relay, args=(listener, ws), daemon=True)
            bridge.start()
            try:
                with psycopg.connect(host=directory, port=5432, sslmode='disable',
                                     connect_timeout=25, row_factory=rows,
                                     prepare_threshold=None, **credentials) as db:
                    yield db
            finally:
                ws.close()
                bridge.join(timeout=4)


class Database:
    def __init__(self, db):
        self.db = db

    def execute(self, sql, args=()):
        if sql == 'BEGIN IMMEDIATE':
            # Serialize inventory changes and approval decisions until commit.
            sql = 'SELECT pg_advisory_xact_lock(368140)'
        elif sql == 'BEGIN':
            sql = 'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ'
        return self.db.execute(sql.replace('?', '%s'), args)

    def executemany(self, sql, batch):
        with self.db.cursor() as cursor:
            cursor.executemany(sql.replace('?', '%s'), batch)

    def executescript(self, schema):
        self.db.execute(schema)


@contextmanager
def connection(url, space):
    try:
        with (neon(url) if space else psycopg.connect(url, row_factory=rows)) as db:
            yield Database(db)
    except psycopg.IntegrityError as exc:
        raise sqlite3.IntegrityError from exc
    except (psycopg.OperationalError, OSError, ConnectionClosed) as exc:
        raise sqlite3.OperationalError("PostgreSQL unavailable") from exc
