"""Post-deploy smoke check against a running site: python -m app smoke <base_url> [--staging]

Read-only GET requests; redirects are NOT followed (so a redirect is seen as one); no form is submitted and
nothing signs in. Checks, in order:

  * every public page (PUBLIC_PATHS plus every same-site URL in the live /sitemap.xml) answers 200 with an <h1>,
    and sets NO cookie: the privacy promise "reading this site sets no cookie", checked at the live edge so a
    host, CDN or proxy that adds one is caught. Pages with a form (Contact, Volunteer) may set exactly one
    cookie, wrrf_session (HttpOnly, SameSite=Lax, and Secure over https), and nothing else;
  * /store answers 301 to /merch; /staff and /staff/content answer 302 to /staff/login; a nonsense path is 404;
  * /healthz is 200 {"status": "ok"} with Cache-Control no-store and X-Robots-Tag noindex;
  * /robots.txt and /sitemap.xml are 200; robots.txt must not block everything on a production address
    (use --staging, or a localhost address, where blocking everything is expected);
  * /.well-known/security.txt is either 404 (no security contact yet) or text with Contact and a future Expires;
  * over https, the home page sends Strict-Transport-Security.

Exit 0 when everything passes, 1 on any failure.
"""
from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.message import Message

USER_AGENT = 'WRRF-smoke-check/1 (python -m app smoke)'
TIMEOUT = 20
FORM_PATHS = ('/contact', '/volunteer')
SESSION_COOKIE = 'wrrf_session'
NONSENSE_PATH = '/smoke-check-no-such-page-7f3a'
H1_RE = re.compile(r'<h1\b[^>]*>(.*?)</h1>', re.I | re.S)
TAG_RE = re.compile(r'<[^>]+>')
LOC_RE = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>', re.I)


@dataclass
class Reply:
    status: int
    headers: Message
    body: str = ''

    def header(self, name: str) -> str:
        return self.headers.get(name, '') or ''

    def cookies(self) -> list[str]:
        return self.headers.get_all('Set-Cookie') or []


@dataclass
class Report:
    passed: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def check(self, ok: bool, label: str, why: str = '') -> bool:
        (self.passed if ok else self.failed).append(label if ok or not why else f'{label}: {why}')
        return ok

    @property
    def ok(self) -> bool:
        return not self.failed


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401 - urllib API
        return None


def url_fetcher(base_url: str, timeout: int = TIMEOUT):
    """fetch(path) -> Reply, using urllib with redirects not followed and no cookie jar."""
    opener = urllib.request.build_opener(_NoRedirect)
    base = base_url.rstrip('/')

    def fetch(path: str) -> Reply:
        req = urllib.request.Request(base + path, headers={'User-Agent': USER_AGENT, 'Accept': 'text/html,*/*'})
        try:
            with opener.open(req, timeout=timeout) as r:
                return Reply(r.status, r.headers, r.read(2_000_000).decode('utf-8', 'replace'))
        except urllib.error.HTTPError as e:
            body = e.read(200_000).decode('utf-8', 'replace') if e.fp else ''
            return Reply(e.code, e.headers, body)
    return fetch


def _cookie_name(set_cookie: str) -> str:
    return set_cookie.split('=', 1)[0].strip()


def _location_path(location: str) -> str:
    parts = urllib.parse.urlsplit(location or '')
    return parts.path or ''


def _h1(body: str) -> str:
    m = H1_RE.search(body or '')
    return ' '.join(TAG_RE.sub(' ', m.group(1)).split()) if m else ''


def _sitemap_paths(body: str) -> list[str]:
    out = []
    for loc in LOC_RE.findall(body or ''):
        path = urllib.parse.urlsplit(loc).path or '/'
        if path not in out:
            out.append(path)
    return out


def _check_page(report: Report, path: str, r: Reply, https: bool) -> None:
    label = f'GET {path}'
    if not report.check(r.status == 200, label, f'status {r.status}'):
        return
    report.check(bool(_h1(r.body)), f'{label} has a heading', 'no <h1> text')
    cookies = r.cookies()
    if path in FORM_PATHS:
        names = [_cookie_name(c) for c in cookies]
        report.check(all(n == SESSION_COOKIE for n in names), f'{label} sets only {SESSION_COOKIE}',
                     'unexpected cookie(s): ' + ', '.join(n for n in names if n != SESSION_COOKIE))
        for c in cookies:
            low = c.lower()
            flags_ok = 'httponly' in low and 'samesite=lax' in low and (not https or 'secure' in low)
            report.check(flags_ok, f'{label} cookie flags', c.split(';', 1)[0].split('=', 1)[0] + ' lacks HttpOnly, '
                         'SameSite=Lax' + (' or Secure' if https else ''))
    else:
        report.check(not cookies, f'{label} sets no cookie',
                     'Set-Cookie: ' + ', '.join(_cookie_name(c) for c in cookies))


def run_smoke(fetch, base_url: str = '', staging: bool | None = None, public_paths=None) -> Report:
    """Run every check through `fetch(path) -> Reply`. `staging` None = decide from the address (localhost and
    127.0.0.1 count as staging)."""
    report = Report()
    host = (urllib.parse.urlsplit(base_url).hostname or '').lower()
    https = base_url.lower().startswith('https://')
    if staging is None:
        staging = host in ('', 'localhost', '127.0.0.1', '::1') or host.endswith('.localhost')
    if public_paths is None:
        from .routes.resources import PUBLIC_PATHS
        public_paths = list(PUBLIC_PATHS)

    # sitemap first: it adds pages staff published (custom pages, features switched on)
    sm = fetch('/sitemap.xml')
    report.check(sm.status == 200, 'GET /sitemap.xml', f'status {sm.status}')
    paths = list(public_paths)
    for p in _sitemap_paths(sm.body if sm.status == 200 else ''):
        if p not in paths:
            paths.append(p)
    for path in paths:
        _check_page(report, path, fetch(path), https)

    r = fetch('/store')
    report.check(r.status == 301 and _location_path(r.header('Location')) == '/merch', 'GET /store is 301 to /merch',
                 f"status {r.status}, Location {r.header('Location') or 'none'}")
    for path in ('/staff', '/staff/content'):
        r = fetch(path)
        report.check(r.status == 302 and _location_path(r.header('Location')) == '/staff/login',
                     f'GET {path} is 302 to /staff/login', f"status {r.status}, Location {r.header('Location') or 'none'}")
    r = fetch(NONSENSE_PATH)
    report.check(r.status == 404, 'GET of a nonsense path is 404', f'status {r.status}')

    r = fetch('/healthz')
    report.check(r.status == 200 and '"ok"' in r.body, 'GET /healthz is 200 ok', f'status {r.status}')
    report.check('no-store' in r.header('Cache-Control'), '/healthz Cache-Control no-store',
                 r.header('Cache-Control') or 'missing')
    report.check('noindex' in r.header('X-Robots-Tag'), '/healthz X-Robots-Tag noindex',
                 r.header('X-Robots-Tag') or 'missing')
    report.check(not r.cookies(), '/healthz sets no cookie', 'Set-Cookie present')

    r = fetch('/robots.txt')
    if report.check(r.status == 200, 'GET /robots.txt', f'status {r.status}'):
        blocks_all = bool(re.search(r'(?im)^\s*Disallow:\s*/\s*$', r.body))
        if staging:
            report.notes.append('robots.txt ' + ('blocks everything (expected on a staging or local copy)' if blocks_all
                                                  else 'allows crawling'))
        else:
            report.check(not blocks_all, 'robots.txt allows search engines',
                         '"Disallow: /" on a production address: is WRRF_ENV=production set?')

    r = fetch('/.well-known/security.txt')
    if r.status == 404:
        report.notes.append('security.txt is not published (no security contact set yet)')
    else:
        ok = r.status == 200 and 'Contact:' in r.body
        report.check(ok, 'GET /.well-known/security.txt', f'status {r.status}')
        m = re.search(r'(?m)^Expires:\s*(\S+)', r.body)
        future = False
        if m:
            try:
                future = datetime.fromisoformat(m.group(1).replace('Z', '+00:00')) > datetime.now(timezone.utc)
            except ValueError:
                future = False
        report.check(future, 'security.txt Expires is in the future', m.group(1) if m else 'no Expires field')

    if https:
        r = fetch('/')
        report.check('max-age' in r.header('Strict-Transport-Security'), 'HSTS on the home page',
                     'Strict-Transport-Security missing')
    return report


def smoke(base_url: str, staging: bool | None = None, out=print, verbose: bool = False) -> int:
    if not re.match(r'^https?://[^/\s]+', base_url or ''):
        out('Give the site address, for example: python -m app smoke https://wrrf.org')
        return 2
    try:
        report = run_smoke(url_fetcher(base_url), base_url, staging)
    except OSError as exc:
        out(f'Could not reach {base_url}: {exc}')
        return 1
    if verbose:
        for line in report.passed:
            out(f'ok    {line}')
    for line in report.notes:
        out(f'note  {line}')
    for line in report.failed:
        out(f'FAIL  {line}')
    out(f'{len(report.passed)} passed, {len(report.failed)} failed.')
    return 0 if report.ok else 1
