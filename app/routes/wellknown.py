"""/.well-known/security.txt (RFC 9116), built from the 'security_contact_email' content block.

Blank block (the default until WRRF has a security group address) -> 404, so nothing points researchers at an
address nobody reads. Expires is computed at request time (now + EXPIRES_DAYS) so the file never goes stale;
RFC 9116 asks for less than a year.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, abort, current_app, redirect, request

from ..content_store import get_blocks
from ..sanitize import safe_url

bp = Blueprint('wellknown', __name__)

EXPIRES_DAYS = 180
EMAIL_RE = re.compile(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$')


def _base() -> str:
    site = (current_app.config.get('SITE_URL') or '').rstrip('/')
    return site if re.match(r'^https?://[A-Za-z0-9.-]+(:\d+)?$', site) else request.host_url.rstrip('/')


def security_contact() -> str:
    value = (get_blocks().get('security_contact_email') or '').strip()
    if value.lower().startswith('mailto:'):
        value = value[7:]
    return value if EMAIL_RE.match(value) else ''


def security_txt_body(now: datetime | None = None) -> str | None:
    contact = security_contact()
    if not contact:
        return None
    now = now or datetime.now(timezone.utc)
    expires = (now + timedelta(days=EXPIRES_DAYS)).replace(microsecond=0)
    base = _base()
    lines = [f'Contact: mailto:{contact}',
             f"Expires: {expires.strftime('%Y-%m-%dT%H:%M:%SZ')}",
             'Preferred-Languages: en',
             f'Canonical: {base}/.well-known/security.txt']
    policy = (get_blocks().get('security_policy_url') or '').strip()
    if policy:
        safe = safe_url(policy)
        if safe and safe.startswith('/'):
            safe = base + safe
        if safe and safe.startswith('https://'):
            lines.append(f'Policy: {safe}')
    return '\n'.join(lines) + '\n'


@bp.get('/.well-known/security.txt')
def security_txt():
    body = security_txt_body()
    if body is None:
        abort(404)
    resp = Response(body, mimetype='text/plain')
    resp.headers['Cache-Control'] = 'public, max-age=86400'
    return resp


@bp.get('/security.txt')
def security_txt_legacy():
    if security_contact() == '':
        abort(404)
    return redirect('/.well-known/security.txt', 301)
