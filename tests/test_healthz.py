"""/healthz: for the host health check and an uptime monitor; never cached, never indexed, says nothing else."""
from __future__ import annotations

import shutil


def test_healthz_ok_headers_and_minimal_body(client):
    resp = client.get('/healthz')
    assert resp.status_code == 200
    assert resp.get_json() == {'status': 'ok'}
    assert resp.headers['Cache-Control'] == 'no-store'
    assert 'noindex' in resp.headers['X-Robots-Tag']
    assert 'Set-Cookie' not in resp.headers
    body = resp.get_data(as_text=True).lower()
    for word in ('version', 'python', 'flask', 'host', 'sqlite', 'werkzeug', 'waitress'):
        assert word not in body


def test_healthz_503_when_uploads_cannot_be_written(app, client):
    shutil.rmtree(app.config['UPLOAD_DIR'])
    resp = client.get('/healthz')
    assert resp.status_code == 503
    assert resp.get_json() == {'status': 'error'}
    assert resp.headers['Cache-Control'] == 'no-store'


def test_healthz_503_when_the_database_fails(app, client, monkeypatch):
    from app import db

    def broken(*a, **k):
        raise RuntimeError('database is locked')
    monkeypatch.setattr(db, 'scalar', broken)
    resp = client.get('/healthz')
    assert resp.status_code == 503
    assert 'locked' not in resp.get_data(as_text=True)


def test_healthz_is_not_in_the_sitemap(client):
    assert '/healthz' not in client.get('/sitemap.xml').get_data(as_text=True)
