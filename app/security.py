"""Security: client IP, rate limiting, CSRF, security headers + CSP, passwords, sessions, guards.

Template/route API (stable for other modules):
    csrf_token()                         lazily minted, signed, expiring form token (template global)
    current_user()                       None or dict(id, name, email, role, must_change_password)
    login_user(user_row), logout_user(), bump_session_version(user_id) -> int
    hash_password(pw), verify_password(pw, hash), password_needs_rehash(hash), password_problems(pw, ...)
    login_required (decorator), role_required('admin') (decorator), require_staff() (for before_request)
    client_ip(), check_rate(limiter, key=None)  (raises 429), LIMITERS['login'|'contact'|'suggest'|...]
"""
from __future__ import annotations

import functools
import hmac
import ipaddress
import re
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit

import bcrypt
from flask import abort, current_app, flash, g, has_app_context, redirect, request, session, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.exceptions import Forbidden, TooManyRequests

from . import db

# ------------------------------------------------------------------------- client IP
def _valid_ip(value: str) -> str | None:
    value = (value or '').strip()
    if value.startswith('[') and ']' in value:            # [v6]:port
        value = value[1:value.index(']')]
    elif value.count(':') == 1 and '.' in value:          # v4:port
        value = value.split(':', 1)[0]
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def client_ip_from(environ: dict, trusted_proxies: int) -> str:
    """The visitor's address. With N trusted proxies, X-Forwarded-For is read from the right: the
    entry N places from the end is the one the outermost trusted proxy saw, so anything a client
    prepends cannot change the result. With 0 proxies the header is ignored entirely."""
    remote = _valid_ip(environ.get('REMOTE_ADDR', '')) or 'unknown'
    if trusted_proxies <= 0:
        return remote
    header = environ.get('HTTP_X_FORWARDED_FOR', '')
    parts = [p.strip() for p in header.split(',') if p.strip()]
    if len(parts) < trusted_proxies:
        return remote
    return _valid_ip(parts[-trusted_proxies]) or remote


_direct_exposure_warned = False


def client_ip() -> str:
    ip = g.get('client_ip')
    if ip is None:
        trusted = current_app.config.get('TRUSTED_PROXIES', 0)
        ip = client_ip_from(request.environ, trusted)
        g.client_ip = ip
        if trusted and not request.environ.get('HTTP_X_FORWARDED_FOR'):
            _warn_direct_exposure(trusted)
    return ip


def rate_key(ip: str) -> str:
    """What a per-IP limit counts by. One home or server normally holds a whole IPv6 /64 and can use a new address for
    every request, so an IPv6 client is its /64 network; an IPv4-mapped address is its IPv4 address. Logs and stored
    messages keep the full address (client_ip())."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:        # 'unknown'
        return ip
    if addr.version == 4:
        return ip
    if addr.ipv4_mapped:
        return str(addr.ipv4_mapped)
    return str(ipaddress.ip_network((int(addr) >> 64 << 64, 64)))


def _warn_direct_exposure(trusted: int) -> None:
    """With TRUSTED_PROXIES > 0 every request should arrive through the proxy, which always adds
    X-Forwarded-For. One without it means the app is reachable directly, and then anyone can spoof the
    header to dodge every per-IP limit. Logged once per process."""
    global _direct_exposure_warned
    if _direct_exposure_warned:
        return
    _direct_exposure_warned = True
    current_app.logger.warning(
        'TRUSTED_PROXIES=%s but a request from %s arrived without X-Forwarded-For: the site seems reachable '
        'without its proxy, so per-IP rate limits can be bypassed. Bind to 127.0.0.1 or firewall the port.',
        trusted, request.environ.get('REMOTE_ADDR', '?'))


# ----------------------------------------------------------------------- rate limiting
class RateLimiter:
    """In-process sliding-window limiter: at most `limit` hits per `window` seconds per key."""

    MAX_KEYS = 20000

    def __init__(self, name: str, limit: int, window: float):
        self.name, self.limit, self.window = name, limit, window
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, now: float | None = None) -> tuple[bool, int]:
        """Record one attempt. Returns (allowed, retry_after_seconds)."""
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._hits.get(key)
            if q is None:
                if len(self._hits) >= self.MAX_KEYS:
                    self._prune(now)
                q = self._hits[key] = deque()
            while q and q[0] <= now - self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False, max(1, int(q[0] + self.window - now) + 1)
            q.append(now)
            return True, 0

    def peek(self, key: str, now: float | None = None) -> int:
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._hits.get(key) or ()
            return sum(1 for t in q if t > now - self.window)

    def retry_after(self, key: str, now: float | None = None) -> int:
        """Seconds until `key` has room for one more hit (0 when it has room now)."""
        now = time.monotonic() if now is None else now
        with self._lock:
            live = [t for t in (self._hits.get(key) or ()) if t > now - self.window]
            if len(live) < self.limit:
                return 0
            return max(1, int(live[-self.limit] + self.window - now) + 1)

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)

    def _prune(self, now: float) -> None:
        for k in [k for k, q in self._hits.items() if not q or q[-1] <= now - self.window]:
            del self._hits[k]
        if len(self._hits) >= self.MAX_KEYS:  # still full: drop the oldest half
            for k in sorted(self._hits, key=lambda k: self._hits[k][-1])[: self.MAX_KEYS // 2]:
                del self._hits[k]


LIMITERS = {
    'login': RateLimiter('login', 20, 15 * 60),          # per IP
    # Failed sign-ins per submitted email. Enforced only against clients that have themselves failed on that
    # email recently ('login_fail'), so a stranger cannot keep the real person out by failing on purpose.
    'login_email': RateLimiter('login_email', 10, 15 * 60),
    'login_fail': RateLimiter('login_fail', 5, 15 * 60),  # failed sign-ins per (email, client IP) pair
    'contact': RateLimiter('contact', 6, 10 * 60),        # per IP
    'suggest': RateLimiter('suggest', 60, 60),            # per IP
    'search': RateLimiter('search', 120, 60),             # per IP
}


class RateLimited(TooManyRequests):
    description = 'Too many requests in a short time. Please wait a few minutes and try again.'

    def __init__(self, retry_after: int, description: str | None = None):
        super().__init__(description=description)
        self.retry_after = retry_after

    def get_headers(self, environ=None, scope=None):
        headers = super().get_headers(environ, scope)
        headers.append(('Retry-After', str(self.retry_after)))
        return headers


def check_rate(limiter: RateLimiter | str, key: str | None = None, description: str | None = None) -> None:
    """Count one hit for this client (or `key`); raise 429 when over the limit."""
    lim = LIMITERS[limiter] if isinstance(limiter, str) else limiter
    if current_app.config.get('RATELIMIT_DISABLED'):
        return
    allowed, retry = lim.hit(key or rate_key(client_ip()))
    if not allowed:
        raise RateLimited(retry, description)


def reset_rate_limits() -> None:
    for lim in LIMITERS.values():
        lim.reset()


# -------------------------------------------------------------------------------- CSRF
CSRF_FIELD = '_csrf'
CSRF_HEADER = 'X-CSRF-Token'
CSRF_MAX_AGE = 12 * 3600
UNSAFE_METHODS = ('POST', 'PUT', 'PATCH', 'DELETE')


class CSRFError(Forbidden):
    description = ('This form expired or was opened in another browser session. '
                   'Go back, reload the page and send it again. If it keeps happening, allow cookies for this site.')


class CrossSiteError(CSRFError):
    description = 'This form was sent from another website, so it was not accepted. Open the page here and send it again.'


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.secret_key, salt='wrrf-csrf')


def csrf_token() -> str:
    """Mint (once per request) a signed token bound to this session.

    Calling it is what creates the session cookie for an anonymous visitor, so only pages that
    render a form needing a token ever set a cookie."""
    tok = g.get('csrf_token')
    if tok:
        return tok
    secret = session.get('csrf')
    if not isinstance(secret, str) or len(secret) < 20:
        secret = secrets.token_urlsafe(24)
        session['csrf'] = secret
    tok = _serializer().dumps(secret)
    g.csrf_token = tok
    return tok


def _allowed_origins() -> set[tuple[str, str]]:
    """(scheme, host[:port]) pairs a form may come from: this request's own origin and SITE_URL's.
    The scheme counts, so on an https site a page served over plain http (where a network attacker
    could inject one) is another origin."""
    origins = {(request.scheme.lower(), request.host.lower())}
    site = current_app.config.get('SITE_URL') or ''
    try:
        if site:
            parts = urlsplit(site)
            origins.add((parts.scheme.lower(), parts.netloc.lower()))
    except ValueError:
        pass
    if current_app.config.get('WRRF_PRODUCTION') and request.is_secure:
        origins = {o for o in origins if o[0] == 'https'}
    return origins


def _same_origin(value: str) -> bool:
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    if parts.scheme not in ('http', 'https') or not parts.netloc:
        return False
    return (parts.scheme.lower(), parts.netloc.lower()) in _allowed_origins()


def verify_csrf() -> None:
    """Abort with 403 unless the request carries a valid token for this session and, when the
    browser says where it came from (Origin, else Referer), that place is this site."""
    origin = request.headers.get('Origin')
    if origin is not None:
        if not _same_origin(origin):
            raise CrossSiteError()
    else:
        referer = request.headers.get('Referer')
        if referer and not _same_origin(referer):
            raise CrossSiteError()
    token = request.headers.get(CSRF_HEADER)
    if token is None:
        values = request.form.getlist(CSRF_FIELD)
        token = values[0] if values else None
    secret = session.get('csrf')
    if not isinstance(token, str) or not token or not isinstance(secret, str) or not secret:
        raise CSRFError()
    try:
        value = _serializer().loads(token, max_age=CSRF_MAX_AGE)
    except SignatureExpired:
        raise CSRFError('This form was open for too long and expired. Reload the page and send it again.')
    except BadSignature:
        raise CSRFError()
    if not isinstance(value, str) or not hmac.compare_digest(value, secret):
        raise CSRFError()


def csrf_protect() -> None:
    """before_request hook: every unsafe method must pass verify_csrf()."""
    if request.routing_exception is not None:
        return  # let the 404/405 handler answer
    if request.method in UNSAFE_METHODS and not current_app.config.get('CSRF_DISABLED'):
        view = current_app.view_functions.get(request.endpoint) if request.endpoint else None
        if view is not None and getattr(view, 'csrf_exempt', False):
            return
        verify_csrf()


# ------------------------------------------------------------------- headers and CSP
ALWAYS_FRAMED = ('https://www.facebook.com', 'https://www.youtube-nocookie.com')
_ORIGIN_RE = re.compile(r'^https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+(?::\d{1,5})?$')


def valid_frame_origin(origin: str) -> bool:
    return bool(isinstance(origin, str) and _ORIGIN_RE.match(origin))


def frame_sources() -> list[str]:
    """Allowed frame origins: the two fixed embeds plus validated feed-widget origins.
    Any failure (bad data, database trouble) falls back to the fixed list, never a broken header."""
    out = list(ALWAYS_FRAMED)
    try:
        from .content_store import get_blocks
        from .social import frame_origins
        for o in frame_origins(get_blocks()):
            if valid_frame_origin(o) and o not in out:
                out.append(o)
    except Exception:
        current_app.logger.exception('could not compute frame origins; using the defaults')
    return out


def content_security_policy(frames: list[str] | None = None) -> str:
    frames = [f for f in (frames if frames is not None else ALWAYS_FRAMED) if valid_frame_origin(f)]
    return '; '.join([
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        "media-src 'self'",
        'frame-src ' + ' '.join(["'self'"] + frames),
        "form-action 'self'",
        "base-uri 'self'",
        "object-src 'none'",
        "frame-ancestors 'self'",
    ])


def apply_security_headers(response):
    h = response.headers
    is_html = (response.mimetype or '') == 'text/html'
    if is_html:
        h.setdefault('Content-Security-Policy', content_security_policy(frame_sources()))
    else:
        h.setdefault('Content-Security-Policy', "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; sandbox"
                     if request.path.startswith(('/media/', '/files/')) else content_security_policy())
    h.setdefault('X-Content-Type-Options', 'nosniff')
    h.setdefault('X-Frame-Options', 'SAMEORIGIN')
    h.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    h.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()')
    h.setdefault('Cross-Origin-Opener-Policy', 'same-origin')
    if current_app.config.get('WRRF_PRODUCTION') and request.is_secure:
        h.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
    if request.path.startswith('/staff') or (g.get('user') and request.endpoint != 'static'):
        h['Cache-Control'] = 'no-store'
        h.setdefault('X-Robots-Tag', 'noindex, nofollow')
    return response


# ----------------------------------------------------------------------- passwords
BCRYPT_ROUNDS = 12
MIN_PASSWORD = 10
MAX_PASSWORD_BYTES = 72
_dummy_hash: bytes | None = None
COMMON = {'password', 'password1', 'password123', '1234567890', 'qwertyuiop', 'wrrf-admin-2026', 'letmein123',
          'calgames2026', 'robotics123', 'administrator', 'changeme123'}


def _pw_bytes(password) -> bytes:
    return (password if isinstance(password, str) else '').encode('utf-8')[:MAX_PASSWORD_BYTES]


def hash_password(password: str, rounds: int | None = None) -> str:
    if not rounds:
        rounds = current_app.config.get('BCRYPT_ROUNDS', BCRYPT_ROUNDS) if has_app_context() else BCRYPT_ROUNDS
    return bcrypt.hashpw(_pw_bytes(password), bcrypt.gensalt(rounds)).decode('ascii')


def verify_password(password, stored_hash) -> bool:
    """Checks bcrypt hashes from either app ($2a$ from bcryptjs, $2b$ from Python). Never raises."""
    if not isinstance(stored_hash, str) or not stored_hash.startswith('$2'):
        return False
    try:
        return bcrypt.checkpw(_pw_bytes(password), stored_hash.encode('ascii'))
    except (ValueError, TypeError):
        return False


def burn_password_check(password) -> None:
    """Spend the same time as a real check, so unknown accounts are not faster to reject."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = bcrypt.hashpw(b'wrrf-timing-equaliser', bcrypt.gensalt(BCRYPT_ROUNDS))
    try:
        bcrypt.checkpw(_pw_bytes(password), _dummy_hash)
    except ValueError:
        pass


def password_needs_rehash(stored_hash: str) -> bool:
    m = re.match(r'^\$(2[aby])\$(\d\d)\$', stored_hash or '')
    if not m:
        return True
    return m.group(1) != '2b' or int(m.group(2)) < BCRYPT_ROUNDS


def password_problems(password, email: str = '', name: str = '') -> list[str]:
    """Policy for new passwords (empty list = acceptable)."""
    if not isinstance(password, str) or not password:
        return ['Enter a new password.']
    out = []
    if len(password) < MIN_PASSWORD:
        out.append(f'Use at least {MIN_PASSWORD} characters.')
    if len(password.encode('utf-8')) > MAX_PASSWORD_BYTES:
        out.append('Use at most 72 characters (fewer if you use accented letters or symbols).')
    low = password.lower()
    if low in COMMON or len(set(password)) < 4:
        out.append('That password is too easy to guess. Try a short phrase of unrelated words.')
    if email and low == email.lower():
        out.append('Do not use your email address as your password.')
    if name and low == name.lower():
        out.append('Do not use your name as your password.')
    return out


def generate_password(length: int = 16) -> str:
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789'
    return ''.join(secrets.choice(alphabet) for _ in range(length))


# --------------------------------------------------------------- sessions and users
SESSION_LIFETIME = timedelta(hours=12)
LOCK_AFTER = 5


def _row_to_user(row: dict) -> dict:
    return {'id': row['id'], 'name': row['name'], 'email': row['email'], 'role': row['role'],
            'must_change_password': bool(row.get('must_change_password'))}


def load_user() -> None:
    """before_request: resolve the signed-in user. A missing, deactivated or outdated session
    (password changed or reset elsewhere) is cleared, and the visitor is simply anonymous."""
    g.user = None
    uid = session.get('uid') if session else None
    if uid is None:
        return
    try:
        row = db.get('SELECT id, name, email, role, active, must_change_password, session_version FROM users WHERE id = ?',
                     [int(uid)])
    except (TypeError, ValueError):
        row = None
    if not row or not row['active'] or int(row.get('session_version') or 0) != session.get('sv'):
        session.clear()
        return
    if not _session_fresh(session.get('at')):
        session.clear()            # absolute lifetime: renewing the cookie never extends it
        return
    g.user = _row_to_user(row)


def _session_fresh(signed_in_at) -> bool:
    """True while the sign-in time stored at login is less than SESSION_LIFETIME ago. The cookie's own
    signature age resets whenever the session changes (every flash message), so it only bounds idle time."""
    if isinstance(signed_in_at, bool) or not isinstance(signed_in_at, (int, float)):
        return False
    age = time.time() - signed_in_at
    return -300 <= age <= SESSION_LIFETIME.total_seconds()


def current_user() -> dict | None:
    """The signed-in staff member, or None. Someone still on a temporary password counts as anonymous
    everywhere outside /staff (where they can only reach their account page), so they cannot download
    staff-only documents or see staff-only search results before choosing their own password."""
    user = g.get('user')
    if user and user.get('must_change_password'):
        try:
            if not request.path.startswith('/staff'):
                return None
        except RuntimeError:  # no request context
            return user
    return user


def login_user(row: dict) -> None:
    session.clear()                # new session: drops any pre-login state, including the old CSRF secret
    g.pop('csrf_token', None)
    session['uid'] = row['id']
    session['sv'] = int(row.get('session_version') or 0)
    session['at'] = int(time.time())
    session.permanent = True
    g.user = _row_to_user(row)


def logout_user() -> None:
    session.clear()
    g.pop('csrf_token', None)
    g.user = None


def bump_session_version(user_id: int) -> int:
    """Sign the user out everywhere. Returns the new version (the caller may keep its own session
    alive by storing it in session['sv'])."""
    db.run('UPDATE users SET session_version = COALESCE(session_version, 0) + 1 WHERE id = ?', [user_id])
    return int(db.scalar('SELECT session_version FROM users WHERE id = ?', [user_id], 0) or 0)


def set_password(user_id: int, new_password: str, keep_current_session: bool = False, must_change: bool = False) -> None:
    """Store a new password hash and invalidate every other session of that user."""
    db.run('UPDATE users SET password_hash = ?, must_change_password = ?, password_changed_at = ?, '
           'failed_logins = 0, locked_until = NULL WHERE id = ?',
           [hash_password(new_password), 1 if must_change else 0, db.now_iso(), user_id])
    version = bump_session_version(user_id)
    if keep_current_session and session.get('uid') == user_id:
        session['sv'] = version


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


FAIL_DECAY = timedelta(hours=1)   # failed_logins starts again from 0 when the last failure is older than this


def _parse_utc(value) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _client_or_local() -> str:
    try:
        return client_ip()
    except RuntimeError:  # no request context (CLI, tests)
        return 'local'


def _fail_key(email: str) -> str:
    return f'{email}|{rate_key(_client_or_local())}'


def login_email_check(email: str, description: str | None = None) -> None:
    """Per-account sign-in limit (raises 429). It only binds a client that has itself failed on this email
    recently, so failures sent by strangers never lock the real person out."""
    if not email or current_app.config.get('RATELIMIT_DISABLED'):
        return
    lim = LIMITERS['login_email']
    retry = lim.retry_after(email)
    if retry and LIMITERS['login_fail'].peek(_fail_key(email)):
        raise RateLimited(retry, description)


def _record_failure(email: str) -> None:
    if email:
        LIMITERS['login_email'].hit(email)
        LIMITERS['login_fail'].hit(_fail_key(email))


def authenticate(email: str, password: str) -> tuple[dict | None, str]:
    """Check credentials with lockout and constant-ish timing.
    Returns (user_row, '') on success or (None, reason) where reason is for the audit log only.

    Lockout is aimed at the client that fails, not at the account: a client that failed LOCK_AFTER times on
    this email in 15 minutes is refused outright, and the account-wide lock (failed_logins / locked_until,
    shown to admins) only refuses clients that have failed on it recently. The real person, signing in
    from their own connection with the right password, always gets in, however many failures strangers sent.
    A successful sign-in with a password that today's policy would refuse (a known default, too short)
    forces a password change."""
    email = (email or '').strip().lower()[:254]
    row = db.get('SELECT * FROM users WHERE email = ?', [email]) if email else None
    if not row:
        burn_password_check(password)
        _record_failure(email)
        return None, 'unknown'
    recent = LIMITERS['login_fail'].peek(_fail_key(email))
    until = _parse_utc(row.get('locked_until'))
    if recent >= LOCK_AFTER or (recent and until and until > _utcnow()):
        burn_password_check(password)
        _record_failure(email)
        return None, 'locked'
    ok = verify_password(password, row['password_hash'])
    if not ok or not row['active']:
        if not ok:
            _record_failure(email)
            last = _parse_utc(row.get('last_failed_login_at'))
            stale = not last or _utcnow() - last > FAIL_DECAY
            fails = (0 if stale else int(row.get('failed_logins') or 0)) + 1
            lock = None
            if fails >= LOCK_AFTER:
                seconds = min(15 * 60, 30 * 2 ** (fails - LOCK_AFTER))
                lock = (_utcnow() + timedelta(seconds=seconds)).isoformat()
            db.run('UPDATE users SET failed_logins = ?, locked_until = ?, last_failed_login_at = ? WHERE id = ?',
                   [fails, lock, db.now_iso(), row['id']])
            if fails == LOCK_AFTER or (lock and fails % LOCK_AFTER == 0):
                db.audit(row['id'], 'login_locked',
                         f'{fails} failed sign-ins in a row; latest from {_client_or_local()}')
        return None, 'inactive' if ok else 'bad_password'
    updates = ['failed_logins = 0', 'locked_until = NULL', 'last_login_at = ?']
    params: list = [db.now_iso()]
    if password_needs_rehash(row['password_hash']):
        updates.append('password_hash = ?')
        params.append(hash_password(password))
    if not row.get('must_change_password') and password_problems(password, row['email'], row.get('name') or ''):
        updates.append('must_change_password = 1')
    db.run(f'UPDATE users SET {", ".join(updates)} WHERE id = ?', params + [row['id']])
    LIMITERS['login_fail'].reset(_fail_key(email))
    return db.get('SELECT * FROM users WHERE id = ?', [row['id']]), ''


# ------------------------------------------------------------------------- guards
def _login_redirect():
    target = request.full_path if request.query_string else request.path
    flash('Please sign in to continue.', 'info')
    return redirect(url_for('auth.login') + '?' + urlencode({'next': target}))


def require_staff(*roles: str):
    """For a blueprint's before_request: returns a response (redirect/403) or None to continue."""
    user = g.get('user')
    if not user:
        return _login_redirect()
    if roles and user['role'] not in roles:
        abort(403)
    return None


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        resp = require_staff()
        if resp is not None:
            return resp
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles: str):
    def deco(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            resp = require_staff(*roles)
            if resp is not None:
                return resp
            return view(*args, **kwargs)
        return wrapped
    return deco


def csrf_exempt(view):
    view.csrf_exempt = True
    return view


PASSWORD_CHANGE_ALLOWED = {'auth.account', 'auth.change_password', 'auth.logout', 'auth.login', 'static'}


def enforce_password_change():
    """before_request: an account with a temporary password can only reach its account page."""
    user = g.get('user')
    if not user or not user['must_change_password']:
        return None
    if not request.path.startswith('/staff'):
        return None
    if request.endpoint in PASSWORD_CHANGE_ALLOWED:
        return None
    flash('Choose a new password before continuing.', 'info')
    return redirect(url_for('auth.account'))


def init_app(app) -> None:
    app.permanent_session_lifetime = SESSION_LIFETIME
    app.before_request(load_user)
    app.before_request(csrf_protect)
    app.before_request(enforce_password_change)
    app.after_request(apply_security_headers)
    app.jinja_env.globals['csrf_token'] = csrf_token
