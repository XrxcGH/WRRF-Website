"""End-to-end smoke test: seed a scratch DATA_DIR and serve it with `python -m app run` (waitress)."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from conftest import base_env

ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def _get(url: str):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')


def test_seed_and_serve(data_dir):
    port = _free_port()
    env = {**os.environ, **base_env(data_dir, WRRF_ENV='development', PORT=str(port)), 'PYTHONUTF8': '1'}
    seed = subprocess.run([sys.executable, '-m', 'app', 'seed'], cwd=ROOT, env=env, capture_output=True, text=True,
                          timeout=120)
    assert seed.returncode == 0, seed.stderr
    assert 'Seed complete.' in seed.stdout
    proc = subprocess.Popen([sys.executable, '-m', 'app', 'run', '--port', str(port)], cwd=ROOT, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        base = f'http://127.0.0.1:{port}'
        for _ in range(100):
            try:
                if _get(base + '/healthz')[0] == 200:
                    break
            except OSError:
                time.sleep(0.2)
        else:
            raise AssertionError('server did not start')
        for path, code in (('/', 200), ('/calgames', 200), ('/contact', 200), ('/search?q=calgames', 200),
                           ('/sitemap.xml', 200), ('/no-such-page', 404)):
            status, body = _get(base + path)
            assert status == code, (path, status)
            assert 'Traceback' not in body
        assert (data_dir / 'logs' / 'wrrf.log').is_file()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
