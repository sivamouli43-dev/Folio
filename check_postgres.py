"""Run the Folio tests in new, disposable databases on a local PostgreSQL server."""
import os
import secrets
import unittest
from unittest.mock import patch
import socket
from threading import Thread

from websockets.sync.server import serve
from websockets.sync.client import connect


import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

import test_app
import app


class PostgresCatalog(test_app.TestCatalog):
    def setUp(self):
        name = 'folio_test_' + secrets.token_hex(8)
        params = dict(host="127.0.0.1", port=os.getenv("PGPORT", "55432"),
                      dbname="postgres", user="postgres")
        control = psycopg.connect(**params, autocommit=True)
        self.addCleanup(control.close)
        control.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        self.addCleanup(control.execute, sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
        params["dbname"] = name
        app.database_url = make_conninfo(**params)
        self.addCleanup(setattr, app, "database_url", None)
        app.initialize()
        app.initialize()
        with app.connect() as db:
            db.execute("INSERT INTO users VALUES('ST101','Alex','Science','student','unused')")


    def test_space_transport(self):
        # Only the remote TLS endpoint is replaced. Run libpq through the real bridge.
        def forward(ws):
            with socket.create_connection(("127.0.0.1", int(os.getenv("PGPORT", "55432")))) as sock:
                def reply():
                    while chunk := sock.recv(65536):
                        ws.send(chunk)
                Thread(target=reply, daemon=True).start()
                for msg in ws:
                    sock.sendall(msg)
                sock.shutdown(socket.SHUT_RDWR)

        host = "ep-example.us-east-2.aws.neon.tech"
        with serve(forward, "127.0.0.1", 0) as server:
            Thread(target=server.serve_forever, daemon=True).start()

            def local(url, **kwargs):
                self.assertEqual(url, f"wss://{host}/v2")
                return connect(f"ws://127.0.0.1:{server.socket.getsockname()[1]}/v2", **kwargs)

            url = make_conninfo(app.database_url, host=host, password=os.environ["PGPASSWORD"])
            with patch("postgres.websocket", local), patch.object(app, "space", True), \
                    patch.object(app, "database_url", url):
                self.assertEqual(app.app.test_client().get("/healthz").status_code, 200)
                self.assertEqual(len(app.books()), 5000)


if __name__ == '__main__':
    unittest.main()
