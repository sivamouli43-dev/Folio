"""Run the Render start command against a disposable database on Linux or macOS."""
import http.client
import json
import os
import re
import secrets
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlencode


@contextmanager
def server(env):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    command = ['gunicorn', 'app:app', '--bind', f'127.0.0.1:{port}',
               '--workers', '1', '--threads', '2', '--timeout', '180', '--no-control-socket']
    proc = subprocess.Popen(command, env=env, cwd=Path(__file__).parent)
    try:
        def request(path, cookie='', form=None, status=200):
            conn = http.client.HTTPConnection('127.0.0.1', port, timeout=45)
            headers = {'Cookie': cookie}
            if form:
                headers['Content-Type'] = 'application/x-www-form-urlencoded'
            conn.request('POST' if form else 'GET', path,
                         urlencode(form) if form else None, headers)
            response = conn.getresponse()
            body = response.read()
            conn.close()
            assert response.status == status, (path, response.status)
            return body, response.getheader('Set-Cookie', '')
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError('Gunicorn exited before startup')
            try:
                body, cookie = request('/healthz')
                assert json.loads(body)['status']=='ok' and not cookie
                break
            except ConnectionRefusedError:
                time.sleep(.1)
        else:
            raise RuntimeError('Health check timed out')
        yield request
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=30)


def authenticate(request,path,**fields):
    html, cookie = request('/')
    assert 'Secure' in cookie and 'HttpOnly' in cookie
    fields['csrf'] = re.search(r'name=csrf value="([^"]+)"',html.decode())[1]
    _, signed = request(path,cookie.split(';')[0],fields,302)
    return signed.split(';')[0]


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        env=dict(os.environ,DATABASE_URL='',FOLIO_NEON='0',FOLIO_PRODUCTION='1',FOLIO_DATA_DIR=folder,
                 SECRET_KEY=secrets.token_hex(32),FOLIO_ADMIN_PASSWORD=secrets.token_urlsafe(24))
        with server(env) as request:
            admin=authenticate(request,'/',role='admin',uid='mprasad',password=env['FOLIO_ADMIN_PASSWORD'])
            stats=json.loads(request('/admin/reports/summary',admin)[0])['stats']
            assert stats['Titles']==5000 and stats['Total copies']==15007
            student=authenticate(request,'/register',role='student',uid='TEST01',
                                 name='Test',department='Science',password=secrets.token_urlsafe(18))
        assert (Path(folder)/'catalog.sqlite').exists()
        with server(env) as request:
            assert json.loads(request('/admin/reports/summary',admin)[0])['stats']['Students']==1
            html, refreshed = request('/student',student)
            student = refreshed.split(';')[0] or student
            page = html.decode()
            csrf=re.search(r'csrf="([^"]+)"',page)[1]
            results=json.loads(request('/match',student,dict(csrf=csrf,text='Unit I: Graph algorithms'))[0])
            assert results[0]['books']
        print('Health, secure cookies, admin login, catalog, restart persistence and AI search passed.')
