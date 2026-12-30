"""Link check of the whole public site: python -m app check-links [--external]

Runs the site in-process with Flask's test client against the configured database (DATA_DIR), so it sees the
links staff typed in Website content, not only the defaults. As an anonymous visitor it starts from PUBLIC_PATHS,
every published custom page (/p/<slug>) and every target of the permanent redirects, then follows internal links.

For every page it reports, with the page each problem was found on:
  * internal links (and images, scripts, stylesheets) that do not end in a 200 after following redirects;
  * #fragments that name no id (or name) on the target page;
  * empty sections: a <section> with a heading and nothing else, or nothing at all;
  * placeholder text left in visible copy (lorem ipsum, TODO, FIXME, unrendered {{ }} template code).

--external also checks outbound http(s) links: HEAD, then GET when HEAD is refused, 20 second timeout, four at a
time and one second apart per host. 404 and 410 count as broken; timeouts, 401, 403, 429 and 5xx are reported as
"could not confirm" (often bot protection or a passing outage). It is advisory, meant to be run by hand before a
season; pytest never runs it.

Read-only: GET requests only, no forms, no sign-in.
"""
from __future__ import annotations

import logging
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from html.parser import HTMLParser

MAX_PAGES = 600
EXTERNAL_TIMEOUT = 20
EXTERNAL_WORKERS = 4
PER_HOST_GAP = 1.0
USER_AGENT = 'WRRF-link-check/1 (python -m app check-links)'
SKIP_CRAWL = ('/staff', '/files/', '/assets/', '/media/', '/search/suggest', '/calendar.ics')
PLACEHOLDER_RE = re.compile(r'(?i)\blorem ipsum\b|\b(?:TODO|FIXME|TKTK)\b|\{\{|\}\}|\{%|%\}|\[placeholder\]')
CASE_SENSITIVE = re.compile(r'\b(?:TODO|FIXME|TKTK)\b')
MEDIA_TAGS = {'img', 'svg', 'picture', 'video', 'iframe', 'canvas', 'form', 'input', 'select', 'textarea', 'button',
              'table', 'object', 'audio', 'use'}
HEADINGS = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}


class _Page(HTMLParser):
    """Collects links (tag, attribute, value), ids, visible text and empty sections in one pass."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self.ids: set[str] = set()
        self.text: list[str] = []
        self.empty_sections: list[str] = []
        self._skip = 0          # inside script/style/template or a hidden subtree
        self._skip_stack: list[str] = []
        self._sections: list[dict] = []
        self._heading = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for key in ('id', 'name'):
            if a.get(key) and (key == 'id' or tag == 'a'):
                self.ids.add(a[key])
        for attr in ('href', 'src'):
            if a.get(attr) and tag in ('a', 'link', 'img', 'script', 'source', 'iframe', 'area', 'use'):
                if tag == 'link' and (a.get('rel') or '').lower() in ('preconnect', 'dns-prefetch'):
                    continue
                self.links.append((f'{tag}[{attr}]', a[attr]))
        if a.get('srcset'):
            for part in a['srcset'].split(','):
                url = part.strip().split(' ')[0]
                if url:
                    self.links.append((f'{tag}[srcset]', url))
        if tag in VOID:
            if tag in MEDIA_TAGS:
                self._mark_media()
            return
        hidden = 'hidden' in a or (a.get('aria-hidden') == 'true' and tag != 'svg')
        if self._skip or tag in ('script', 'style', 'template', 'noscript') or hidden:
            self._skip += 1
            self._skip_stack.append(tag)
            return
        if tag == 'section':
            label = a.get('id') or a.get('aria-labelledby') or a.get('class') or 'section'
            self._sections.append({'label': label, 'heading': False, 'text': 0, 'media': 0})
        if tag in HEADINGS:
            self._heading += 1
            for s in self._sections:
                s['heading'] = True
        if tag in MEDIA_TAGS or tag == 'a':
            self._mark_media()

    def _mark_media(self):
        for s in self._sections:
            s['media'] += 1

    def handle_endtag(self, tag):
        if self._skip:
            if self._skip_stack and self._skip_stack[-1] == tag:
                self._skip_stack.pop()
                self._skip -= 1
            return
        if tag in HEADINGS and self._heading:
            self._heading -= 1
        if tag == 'section' and self._sections:
            s = self._sections.pop()
            if not s['text'] and not s['media']:
                self.empty_sections.append(s['label'])

    def handle_data(self, data):
        if self._skip or not data.strip():
            return
        self.text.append(data)
        if not self._heading:
            for s in self._sections:
                s['text'] += len(data.strip())


@dataclass
class Result:
    pages: int = 0
    broken: list[tuple[str, str, str]] = field(default_factory=list)     # (found on, link, why)
    fragments: list[tuple[str, str]] = field(default_factory=list)       # (found on, link)
    empty: list[tuple[str, str]] = field(default_factory=list)           # (page, section label)
    placeholders: list[tuple[str, str]] = field(default_factory=list)    # (page, snippet)
    external: dict[str, list[str]] = field(default_factory=dict)         # url -> pages it was found on
    external_broken: list[tuple[str, str]] = field(default_factory=list)     # (url, why)
    external_unsure: list[tuple[str, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.broken or self.fragments or self.empty or self.placeholders or self.external_broken)


def seed_paths(app) -> list[str]:
    """PUBLIC_PATHS, published custom pages and every redirect target the site promises."""
    from .routes.resources import PUBLIC_PATHS
    paths = list(PUBLIC_PATHS)
    with app.app_context():
        try:
            from . import cms_store
            for p in cms_store.get_published_pages() or []:
                if p.get('slug'):
                    paths.append(f"/p/{p['slug']}")
        except Exception:
            pass
        try:
            from .data.history import LEGACY_CONFERENCE_PAGES, calgames_history, conference_history
            from .redirects import CALGAMES_ORG_MAP
            targets = list(CALGAMES_ORG_MAP.values()) + list(LEGACY_CONFERENCE_PAGES.values())
            for ev in list(calgames_history()) + list(conference_history()):
                if ev.get('page'):
                    targets.append(ev['page'])
            paths.extend(targets)
        except Exception:
            pass
    out = []
    for p in paths:
        if p and p not in out:
            out.append(p)
    return out


def _site_hosts(app) -> set[str]:
    hosts = {'localhost', ''}
    site = urllib.parse.urlsplit(app.config.get('SITE_URL') or '')
    if site.hostname:
        hosts.add(site.hostname.lower())
        hosts.add('www.' + site.hostname.lower())
    return hosts


def _internal(url: str, hosts: set[str]) -> str | None:
    """The site path (with query and fragment) for an internal link, else None."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme and parts.scheme not in ('http', 'https'):
        return None
    if parts.scheme or parts.netloc:
        if (parts.hostname or '').lower() not in hosts:
            return None
    path = parts.path or ''
    out = path + (f'?{parts.query}' if parts.query else '') + (f'#{parts.fragment}' if parts.fragment else '')
    return out


def _snippet(text: str, m: re.Match) -> str:
    start, end = max(0, m.start() - 40), min(len(text), m.end() + 40)
    return ' '.join(text[start:end].split())


def crawl(app, start: list[str] | None = None, max_pages: int = MAX_PAGES) -> Result:
    """Crawl the site as an anonymous visitor through the test client."""
    result = Result()
    hosts = _site_hosts(app)
    client = app.test_client()
    old = app.config.get('RATELIMIT_DISABLED')
    app.config['RATELIMIT_DISABLED'] = True
    access = logging.getLogger('wrrf.access')
    level = access.level
    access.setLevel(logging.WARNING)
    cache: dict[str, tuple[int, str, str, set[str]]] = {}   # path+query -> (status, final path, content type, ids)

    def get(target: str):
        """((status, final path, content type, ids), body); body is '' when the answer came from the cache."""
        if target in cache:
            return cache[target], ''
        client.delete_cookie('wrrf_session')
        resp = client.get(target, follow_redirects=True)
        ctype = resp.mimetype or ''
        ids: set[str] = set()
        body = ''
        if ctype == 'text/html':
            body = resp.get_data(as_text=True)
        final = resp.request.path if resp.request is not None else target
        cache[target] = (resp.status_code, final, ctype, ids)
        return cache[target], body

    try:
        queue: deque[str] = deque()
        parsed: dict[str, _Page] = {}
        seen_pages: set[str] = set()
        checks: list[tuple[str, str, str, str]] = []   # (found on, original link, target path+query, fragment)
        for p in start or seed_paths(app):
            path_q, _, frag = p.partition('#')
            if frag:
                checks.append(('(start list)', p, path_q or '/', frag))
            if path_q not in queue:
                queue.append(path_q or '/')
        while queue and len(seen_pages) < max_pages:
            page = queue.popleft()
            if page in seen_pages:
                continue
            seen_pages.add(page)
            (status, final, ctype, _ids), body = get(page)
            if status != 200:
                result.broken.append(('(start list)', page, f'status {status}'))
                continue
            if ctype != 'text/html':
                continue
            doc = _Page()
            doc.feed(body)
            parsed[page] = doc
            cache[page][3].update(doc.ids)
            result.pages += 1
            for label in doc.empty_sections:
                result.empty.append((page, label))
            text = ' '.join(doc.text)
            for m in PLACEHOLDER_RE.finditer(text):
                if m.group(0).upper() in ('TODO', 'FIXME', 'TKTK') and not CASE_SENSITIVE.fullmatch(m.group(0)):
                    continue
                result.placeholders.append((page, _snippet(text, m)))
            for tag, url in doc.links:
                url = url.strip()
                if not url or url.startswith(('mailto:', 'tel:', 'javascript:', 'data:')):
                    continue
                if url.startswith('#'):
                    target = page.split('#', 1)[0] + url
                else:
                    target = _internal(urllib.parse.urljoin('http://localhost' + page, url), hosts)
                if target is None:
                    if url.startswith(('http://', 'https://')) and tag.startswith(('a[', 'iframe[')):
                        result.external.setdefault(url.split('#', 1)[0], [])
                        if page not in result.external[url.split('#', 1)[0]]:
                            result.external[url.split('#', 1)[0]].append(page)
                    continue
                path_q, _, frag = target.partition('#')
                path_q = path_q or page.split('#', 1)[0]
                checks.append((page, url, path_q, frag))
                plain = path_q.split('?', 1)[0]
                if tag.startswith('a[') and '?' not in path_q and not plain.startswith(SKIP_CRAWL) \
                        and path_q not in seen_pages:
                    queue.append(path_q)
        # resolve every collected link (pages already fetched come from the cache)
        reported = set()
        for found_on, url, path_q, frag in checks:
            (status, final, ctype, ids), body = get(path_q)
            if status != 200:
                key = (found_on, url)
                if key not in reported:
                    reported.add(key)
                    result.broken.append((found_on, url, f'status {status}'))
                continue
            # The body only comes back with the first fetch of a target, so its ids are read then, whether or not that
            # first link carries a fragment. (A link to /contact?topic=registration followed by one to
            # /contact?topic=registration#message used to report the second as a missing anchor.)
            if body and ctype == 'text/html' and path_q not in parsed:
                doc = _Page()
                doc.feed(body)
                parsed[path_q] = doc
                ids.update(doc.ids)
            if frag and ctype == 'text/html':
                if path_q in parsed:
                    ids = ids | parsed[path_q].ids
                if urllib.parse.unquote(frag) not in ids and frag not in ('top', 'main', 'content'):
                    key = (found_on, url)
                    if key not in reported:
                        reported.add(key)
                        result.fragments.append((found_on, url))
    finally:
        access.setLevel(level)
        if old is None:
            app.config.pop('RATELIMIT_DISABLED', None)
        else:
            app.config['RATELIMIT_DISABLED'] = old
    return result


# ----------------------------------------------------------------------------- outbound links
PERMANENT = {404, 410}


def classify(status: int | None, error: str = '') -> str:
    """'ok', 'broken' (permanent) or 'unsure' (transient or blocked)."""
    if status is not None and 200 <= status < 400:
        return 'ok'
    if status in PERMANENT:
        return 'broken'
    if status is None and error.startswith('dns'):
        return 'broken'
    return 'unsure'


def _default_open(url: str, method: str, timeout: int):
    req = urllib.request.Request(url, method=method, headers={'User-Agent': USER_AGENT, 'Accept': '*/*'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, ''
    except urllib.error.HTTPError as e:
        return e.code, ''
    except urllib.error.URLError as e:
        reason = str(getattr(e, 'reason', e))
        if 'getaddrinfo' in reason or 'Name or service' in reason or 'nodename' in reason:
            return None, 'dns: ' + reason
        return None, reason
    except (TimeoutError, OSError) as e:
        return None, f'{e.__class__.__name__}: {e}'


def check_external(urls, opener=None, timeout: int = EXTERNAL_TIMEOUT, workers: int = EXTERNAL_WORKERS,
                   gap: float = PER_HOST_GAP) -> dict[str, tuple[str, str]]:
    """url -> (verdict, detail). HEAD first, GET when HEAD is refused or fails; requests to one host are at
    least `gap` seconds apart."""
    opener = opener or _default_open
    last: dict[str, float] = {}
    lock = threading.Lock()

    def polite(host: str):
        with lock:
            wait = last.get(host, 0) + gap - time.monotonic()
            last[host] = max(time.monotonic(), last.get(host, 0) + gap)
        if wait > 0:
            time.sleep(wait)

    def one(url: str):
        host = (urllib.parse.urlsplit(url).hostname or '').lower()
        polite(host)
        status, err = opener(url, 'HEAD', timeout)
        if status is None or status in (400, 403, 405, 406, 429, 500, 501, 503):
            polite(host)
            status2, err2 = opener(url, 'GET', timeout)
            if status2 is not None or status is None:
                status, err = status2, err2
        verdict = classify(status, err)
        return url, (verdict, f'status {status}' if status is not None else err)

    out = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for url, res in pool.map(one, sorted(set(urls))):
            out[url] = res
    return out


def report(result: Result, out=print) -> None:
    out(f'{result.pages} pages checked.')
    for found_on, url, why in result.broken:
        out(f'BROKEN    {url}  ({why}) on {found_on}')
    for found_on, url in result.fragments:
        out(f'NO TARGET {url}  (no element with that id) on {found_on}')
    for page, label in result.empty:
        out(f'EMPTY     section "{label}" on {page}')
    for page, snippet in result.placeholders:
        out(f'TEXT      placeholder text on {page}: "{snippet}"')
    for url, why in result.external_broken:
        out(f'EXTERNAL  {url}  ({why}) on {", ".join(result.external.get(url, []))}')
    for url, why in result.external_unsure:
        out(f'UNSURE    {url}  ({why}) on {", ".join(result.external.get(url, []))}')
    out('No problems found.' if result.ok else 'Problems found.')
