"""Helpers shared by tests/test_cms_*.py (not a test module itself)."""
from __future__ import annotations

import io
import re

from PIL import Image

from conftest import ADMIN_EMAIL, CSRF_RE, do_login

EDITOR_EMAIL = 'editor@example.test'
EDITOR_PASSWORD = 'Editor-Password-Long-7'

XSS = [
    '<script>alert(1)</script>',
    '"><img src=x onerror=alert(1)>',
    "javascript:alert(1)",
    '<svg onload=alert(1)>',
    '<a href="javascript:alert(1)">x</a>',
    "'><iframe src=//evil.example>",
]


def png_bytes(w=40, h=30, color=(85, 26, 115), mode='RGB', fmt='PNG', **save) -> bytes:
    img = Image.new(mode, (w, h), color if mode != 'RGBA' else (*color, 200))
    out = io.BytesIO()
    img.save(out, fmt, **save)
    return out.getvalue()


def gif_animated(frames=3) -> bytes:
    imgs = [Image.new('RGB', (20, 20), (i * 60, 26, 115)) for i in range(frames)]
    out = io.BytesIO()
    imgs[0].save(out, 'GIF', save_all=True, append_images=imgs[1:], duration=80, loop=0)
    return out.getvalue()


def token(client, path='/staff') -> str:
    html = client.get(path).get_data(as_text=True)
    m = CSRF_RE.search(html)
    assert m, f'no CSRF token on {path}'
    return m.group(1)


def make_editor(app, email=EDITOR_EMAIL, password=EDITOR_PASSWORD, role='editor'):
    from app import db
    from app.security import hash_password
    with app.app_context():
        db.run('INSERT INTO users (email, name, password_hash, role, active, must_change_password, created_at, session_version) '
               'VALUES (?,?,?,?,1,0,?,0)', [email, 'Eddie Editor', hash_password(password, 4), role, db.now_iso()])
        return db.scalar('SELECT id FROM users WHERE email = ?', [email])


def admin_client(app):
    c = app.test_client()
    r = do_login(c)
    assert r.status_code == 302, r.get_data(as_text=True)[:500]
    return c


def editor_client(app):
    make_editor(app)
    c = app.test_client()
    r = do_login(c, EDITOR_EMAIL, EDITOR_PASSWORD)
    assert r.status_code == 302
    return c


def post(client, path, data=None, files=None, page='/staff', follow=False):
    data = dict(data or {})
    data.setdefault('_csrf', token(client, page))
    if files:
        data.update(files)
        return client.post(path, data=data, content_type='multipart/form-data', follow_redirects=follow)
    return client.post(path, data=data, follow_redirects=follow)


def file(data: bytes, name: str):
    return (io.BytesIO(data), name)


def text(resp) -> str:
    return resp.get_data(as_text=True)


def admin_id(app) -> int:
    from app import db
    with app.app_context():
        return db.scalar('SELECT id FROM users WHERE email = ?', [ADMIN_EMAIL])


def strip_ws(s: str) -> str:
    return re.sub(r'\s+', ' ', s)
