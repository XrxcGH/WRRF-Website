"""Site search over what visitors actually see: the rendered pages, the event history, events, people, public
documents and published custom pages.

    search(query, include_staff_docs=False, type_filter=None, limit=None) -> list[dict]
        each: type, type_key, title, url, snippet (plain text), snippet_html (Markup with <mark>), score
    suggest(query, include_staff_docs=False) -> list[dict(title, url, type)]  (max 8)
    normalise_query(value) -> str
    invalidate()   drop the cached page index (app/cms_store.py calls it after every staff write)

Every word of the query must appear (in any order); the exact phrase, title matches and pages rank higher.

PAGES ARE INDEXED FROM WHAT AN ANONYMOUS VISITOR IS SERVED. Each public page (the sitemap's list: PUBLIC_PATHS, the
conditional and hidden-until-ready pages, published custom pages) is rendered through the real route as a signed-out
visitor, in a fresh application context, and the text of its <main> element is indexed (navigation, breadcrumbs,
decorative and staff-only markup left out). So every "Publish ..." switch, every {% if feature_on(...) %} section, every
hidden list row and every hidden page is honored automatically, today and for switches added later: a page or section
a visitor cannot see is never searchable, and a staff preview can never reach the index. A page that answers anything
but 200 to a visitor (a 404 while hidden, a redirect) is left out. The index is cached per database and rebuilt when
content, the visible tables or the date change, at the latest after INDEX_TTL seconds.

NO SEARCH WAITS FOR A REBUILD: it runs once, in a background thread. Until it is done,
  * only time has passed (INDEX_TTL, a new day): the old index answers;
  * content changed: the old index may hold text that was just hidden, so it is never used again. The answer comes from
    the pages rendered again so far, plus the events, people and documents, which are always read live;
  * the server has just started (warm): a search waits COLD_WAIT seconds at most, then answers the same way.
Such an answer is marked `partial`, and the page and the suggestions say that search is updating, never "nothing found".
When a build fails, search() raises SearchUnavailable (the error state) and a new build is tried after BUILD_RETRY seconds.
Tests build in the foreground (SEARCH_BACKGROUND in the app config overrides that).
"""
from __future__ import annotations

import hashlib
import html as _html
import logging
import re
import threading
import time
from html.parser import HTMLParser

from jinja2 import BytecodeCache
from markupsafe import Markup, escape

from . import db
from .content_store import get_blocks
from .data.conference_data import pacific_today, public_conference_history as conference_history  # staff-only years left out
from .data.history import calgames_history
from .sanitize import brand_markup, safe_url

log = logging.getLogger('wrrf.search')

MAX_QUERY = 100
SNIPPET = 170
COLD_WAIT = 2     # seconds the first search after a restart may wait for the first index
BUILD_RETRY = 15  # seconds after a failed build before the next one starts
BUILD_ROUNDS = 5  # a build that content changes keep overtaking stops here; the next search starts another
INDEX_TTL = 300   # seconds: a time-based change (an event moving to "past", a deadline closing) shows within this

# content key prefix -> the page that shows those blocks. Search no longer reads blocks directly (it indexes the rendered
# page); tests/test_coverage.py uses this map to check that every public page has editable content of its own.
KEY_PAGES = [
    ('calgames_2026', '/calgames/2026'), ('calgames_2025', '/calgames/2025'), ('calgames_archive', '/calgames/archive'),
    ('calgames', '/calgames'), ('conference_2025', '/conference/2025'), ('conference_archive', '/conference/archive'),
    ('conference', '/conference'), ('home', '/'), ('about', '/about'), ('board', '/board'), ('interns', '/interns'),
    ('volunteer', '/volunteer'), ('resources', '/resources'), ('documents', '/documents'), ('merch', '/merch'),
    ('store', '/merch'), ('calendar', '/calendar'), ('privacy', '/privacy'), ('contact', '/contact'),
    ('sponsor', '/contact/sponsor'), ('safety', '/safety'), ('accessibility', '/accessibility'),
]
# Built-in result titles, used only when a page's editable meta title block is blank.
PAGE_TITLES = {
    '/': 'Home', '/about': 'About WRRF', '/board': 'Board of Directors', '/interns': 'Interns',
    '/calgames': 'CalGames', '/calgames/2026': 'CalGames 2026', '/calgames/2025': 'CalGames 2025',
    '/calgames/archive': 'CalGames Archive', '/conference': 'WRRF Conference', '/conference/2025': 'Conference 2025',
    '/conference/archive': 'Past Conferences', '/resources': 'Team Resources', '/documents': 'Document Library',
    '/volunteer': 'Volunteer', '/calendar': 'Event Calendar', '/merch': 'Merch', '/contact': 'Contact',
    '/contact/sponsor': 'Sponsor WRRF', '/privacy': 'Privacy Policy', '/safety': 'Safety and Reporting',
    '/accessibility': 'Accessibility',
}
URL_SLUGS = {'/': 'home', '/calgames/2026': 'calgames_2026', '/calgames/2025': 'calgames_2025',
             '/calgames/archive': 'calgames_archive', '/conference/2025': 'conference_2025',
             '/conference/archive': 'conference_archive', '/contact/sponsor': 'sponsor'}
TYPES = {'page': 'Page', 'event': 'Event', 'person': 'Person', 'document': 'Document'}
BASE = {'page': 12, 'event': 9, 'person': 6, 'document': 7}


def normalise_query(value) -> str:
    if not isinstance(value, str):
        return ''
    value = ''.join(ch if ch.isprintable() else ' ' for ch in value)
    return ' '.join(value.split())[:MAX_QUERY]


INLINE_TAGS = re.compile(r'(?i)</?(?:em|strong|b|i|u|s|a|span|mark|abbr|small|sup|sub|code|cite|q)\b[^>]*>')


def _plain(value: str) -> str:
    text = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', value or '')
    text = INLINE_TAGS.sub('', text)              # "<em>FIRST</em>&reg;" stays "FIRST®"
    text = re.sub(r'<[^>]+>', ' ', text)
    return ' '.join(_html.unescape(text).split())


def _fields(parts) -> list[str]:
    """Distinct non-empty texts in order. A text that repeats, or that is already contained in a longer
    one kept earlier (a heading echoed in a summary), is dropped so snippets never read like field dumps."""
    out: list[str] = []
    seen: list[str] = []
    for p in parts:
        p = (p or '').strip()
        low = p.lower()
        if not p or any(low == s or (len(low) < len(s) and low in s) for s in seen):
            continue
        out.append(p)
        seen.append(low)
    return out


def _tokens() -> dict[str, str]:
    """Placeholders some blocks carry and their pages fill in (the Conference session count)."""
    try:
        from .routes.conference import SESSION_TOKEN, session_count
        return {SESSION_TOKEN: str(session_count())}
    except Exception:
        return {}


def _item(type_key: str, title: str, url: str, parts, tokens: dict | None = None, **extra) -> dict:
    parts = list(parts)
    for token, value in (tokens or {}).items():
        parts = [p.replace(token, value) if p else p for p in parts]
    fields = _fields(parts)
    return {'type_key': type_key, 'title': title, 'url': url, 'fields': fields, 'text': ' '.join(fields), **extra}


# ---------------------------------------------------------------------------------------------- visible text
# Elements that end one piece of text and start the next (so a snippet is cut from one paragraph, never two).
_BREAK_TAGS = frozenset(
    'address article aside blockquote br button caption dd details dialog div dl dt fieldset figcaption figure footer '
    'form h1 h2 h3 h4 h5 h6 header hr label legend li main nav ol option p pre section summary table tbody td tfoot th '
    'thead tr ul'.split())
# Never visitor text: code, decoration, navigation and form widgets.
_SKIP_TAGS = frozenset('script style svg template noscript nav select textarea iframe object canvas'.split())
_VOID_TAGS = frozenset('area base br col embed hr img input link meta param source track wbr'.split())
# Classes that mark text a visitor does not read on the page (screen-reader extras, staff notes and previews).
_SKIP_CLASSES = frozenset(('visually-hidden', 'sr-only'))


class _VisibleText(HTMLParser):
    """The text of a page's <main> element, one entry per paragraph-like element, plus the meta description and the
    first h1. Skipped: anything aria-hidden, `hidden`, data-nosearch, a staff-* class, or a _SKIP_TAGS element."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.fields: list[str] = []
        self.description = ''
        self.h1 = ''
        self._main = False
        self._skip: list = []        # [tag, depth] while inside a skipped element
        self._buf: list[str] = []
        self._boxes: list[bool] = []   # one flag per open <a>: does it render as a button or chip box?
        self._in_h1 = False
        self._h1buf: list[str] = []

    def _flush(self):
        text = ' '.join(''.join(self._buf).split())
        if text:
            self.fields.append(text)
        self._buf = []

    def _meta(self, tag: str, a: dict) -> bool:
        if tag == 'meta' and a.get('name', '').lower() == 'description':
            if not self.description:
                self.description = ' '.join(a.get('content', '').split())
            return True
        return False

    @staticmethod
    def _skipped(tag: str, a: dict) -> bool:
        if tag in _SKIP_TAGS or 'hidden' in a or 'data-nosearch' in a:
            return True
        if a.get('aria-hidden', '').lower() == 'true':
            return True
        return any(c in _SKIP_CLASSES or c.startswith('staff-') for c in a.get('class', '').split())

    def handle_starttag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        if self._meta(tag, a):
            return
        if tag == 'main':
            self._main = True
        if not self._main:
            return
        if self._skip:
            if tag == self._skip[0] and tag not in _VOID_TAGS:
                self._skip[1] += 1
            return
        if self._skipped(tag, a):
            if tag not in _VOID_TAGS:
                self._skip = [tag, 1]
            return
        if tag in _BREAK_TAGS:
            self._flush()
        elif tag == 'a':
            # a link styled as a button or chip is its own box: "Ask for an accommodation" and "CalGames venue details"
            # side by side must not run together into one word group
            box = any(c == 'btn' or c.startswith(('btn--', 'chip')) for c in a.get('class', '').split())
            self._boxes.append(box)
            if box:
                self._flush()
        if tag == 'h1' and not self.h1:
            self._in_h1 = True

    def handle_startendtag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        if not self._meta(tag, a) and self._main and not self._skip and tag in _BREAK_TAGS:
            self._flush()

    def handle_endtag(self, tag):
        if not self._main:
            return
        if self._skip:
            if tag == self._skip[0]:
                self._skip[1] -= 1
                if self._skip[1] <= 0:
                    self._skip = []
            return
        if tag in _BREAK_TAGS:
            self._flush()
        elif tag == 'a' and self._boxes and self._boxes.pop():
            self._flush()
        if tag == 'h1' and self._in_h1:
            self._in_h1 = False
            self.h1 = ' '.join(''.join(self._h1buf).split())
        if tag == 'main':
            self._flush()
            self._main = False

    def handle_data(self, data):
        if self._main and not self._skip:
            self._buf.append(data)
            if self._in_h1:
                self._h1buf.append(data)


def visible_text(page_html: str) -> dict:
    """{'fields': [...], 'description': str, 'h1': str} for one rendered page (see _VisibleText)."""
    parser = _VisibleText()
    try:
        parser.feed(page_html or '')
        parser.close()
    except Exception:   # malformed markup: keep what was read
        log.debug('search: could not parse a page completely', exc_info=True)
    parser._flush()
    return {'fields': parser.fields, 'description': parser.description, 'h1': parser.h1}


# ---------------------------------------------------------------------------------------------- rendering
def _visitor_pages() -> list[tuple[str, str]]:
    """(path, built-in title) for every page a visitor may reach: the sitemap's list. Hidden pages are included on
    purpose: rendering them as a visitor answers 404 while they are hidden, so they drop out by themselves."""
    out: list[tuple[str, str]] = []
    try:
        from .routes.resources import CONDITIONAL_PATHS, PUBLIC_PATHS
        out += [(p, PAGE_TITLES.get(p, '')) for p in [*PUBLIC_PATHS, *CONDITIONAL_PATHS]]
    except Exception:
        log.exception('search: public page list unavailable')
        out += list(PAGE_TITLES.items())
    try:
        from .routes.trust import GATED_PAGES
        out += [(path, title) for path, _toggle, _prefix, title in GATED_PAGES]
    except Exception:
        log.debug('search: trust pages unavailable', exc_info=True)
    try:
        from . import cms_store
        getter = getattr(cms_store, 'get_published_pages', None)
        for p in (getter() if callable(getter) else []) or []:
            if p.get('slug'):
                out.append((f"/p/{p['slug']}", str(p.get('title') or '')))
    except Exception:
        log.debug('search: custom pages unavailable', exc_info=True)
    seen, unique = set(), []
    for path, title in out:
        if path not in seen:
            seen.add(path)
            unique.append((path, title))
    return unique


def _render_as_visitor(app, path: str) -> str | None:
    """The HTML an anonymous visitor gets for `path`, or None when the answer is not a 200 HTML page.

    A NEW application context is pushed first: Flask would otherwise reuse the current one, and with it `g` (the
    signed-in staff member, preview flags, cached content) of the request that asked for the index."""
    from flask import g
    from werkzeug.exceptions import HTTPException
    from .security import current_user
    with app.app_context():
        with app.test_request_context(path, base_url='http://localhost', environ_base={'REMOTE_ADDR': '127.0.0.1'}):
            try:
                rv = app.preprocess_request()
                if rv is None:
                    if current_user() is not None:      # never index anything a signed-in person sees
                        return None
                    rv = app.dispatch_request()
                resp = app.make_response(rv)
            except HTTPException:
                return None
            except Exception:
                log.exception('search: could not render %s for the index', path)
                return None
            if resp.status_code != 200 or g.get('preview_of') or resp.mimetype != 'text/html':
                return None
            return resp.get_data(as_text=True)


class _SharedBytecode(BytecodeCache):
    """Compiled templates kept in memory for the whole process, so building the index (about 20 pages) does not
    compile every template again for each new app (the test suite builds hundreds). Jinja stores the source checksum
    with each entry and recompiles when a template file changes, so an entry is never stale."""

    def __init__(self):
        self._data: dict[str, bytes] = {}

    def load_bytecode(self, bucket):
        data = self._data.get(bucket.key)
        if data is not None:
            bucket.bytecode_from_string(data)

    def dump_bytecode(self, bucket):
        self._data[bucket.key] = bucket.bytecode_to_string()


_BYTECODE = _SharedBytecode()


def _rendered_pages(into: list | None = None) -> list[dict]:
    """Every page a visitor can read, rendered now. `into`: a list that grows page by page while this runs."""
    from flask import current_app
    app = current_app._get_current_object()
    if app.jinja_env.bytecode_cache is None:
        app.jinja_env.bytecode_cache = _BYTECODE
    blocks = get_blocks()
    pages = [] if into is None else into
    for path, builtin in _visitor_pages():
        page_html = _render_as_visitor(app, path)
        if page_html is None:
            continue
        seen = visible_text(page_html)
        slug = URL_SLUGS.get(path, path.strip('/').replace('/', '_'))
        meta_title = '' if path.startswith('/p/') else _plain(blocks.get(f'meta_{slug}_title', ''))
        title = meta_title or builtin or seen['h1'] or path
        pages.append(_item('page', title, path, [seen['description'], *seen['fields']]))
    return pages


# ---------------------------------------------------------------------------------------------- the cached index
_lock = threading.Lock()
_cache: dict[str, dict] = {}     # database path -> {'version', 'day', 'built': monotonic seconds, 'pages': [...]}
_building: dict[str, dict] = {}  # database path -> {'version', 'pages'} of the background build that is running
_generation = 0                  # goes up on every staff write: part of the version an index is built from
# Tables whose rows never show on a public page (accounts, messages, logs, sign-ups): left out of the change stamp.
# Every other table (content_blocks, events, people, documents, custom pages, sponsors, gallery...) is hashed, so any
# change to what a page can show rebuilds the index, even a write that skipped invalidate().
_PRIVATE_TABLES = re.compile(r'(?i)user|session|log|audit|message|signup|subscri|confirm|token|attempt|rate|meta|'
                             r'migration|^sqlite_')
_HASH_ROW_LIMIT = 5000


def invalidate() -> None:
    """The page index is out of date (called after every staff write, see app/cms_store.invalidate). When there was one,
    its replacement starts building at once, so it is usually ready before the next visitor searches."""
    global _generation
    from flask import current_app, has_app_context
    with _lock:
        _generation += 1
    if not has_app_context():
        return
    key = str(current_app.config.get('DB_PATH') or '')
    if key in _cache and _in_background():
        _start_build(key)


def _stamp() -> tuple:
    """Changes whenever anything a page shows may have changed: the visible tables (content blocks included) and
    the date. About 10 ms on the seeded database."""
    digest = hashlib.sha256()
    try:
        tables = [r['name'] for r in db.all("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    except Exception:
        tables = []
    for t in tables:
        if _PRIVATE_TABLES.search(t) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', t):
            continue
        try:
            n = db.scalar(f'SELECT COUNT(*) FROM "{t}"', default=0) or 0
            if n > _HASH_ROW_LIMIT:
                digest.update(repr((t, n, db.scalar(f'SELECT MAX(rowid) FROM "{t}"'))).encode())
            else:
                for row in db.all(f'SELECT * FROM "{t}"'):
                    digest.update(repr((t, tuple(dict(row).values()))).encode())
        except Exception:
            digest.update(t.encode())
    return (digest.hexdigest(), pacific_today().isoformat())


class Results(list):
    """A list that knows whether it came from a finished index: `partial` means there may be more in a few seconds."""
    partial = False


class SearchUnavailable(RuntimeError):
    """The index for the current content could not be built."""


_failed: dict[str, dict] = {}    # database path -> {'version', 'at': monotonic seconds} of the last build, if it failed


def _version() -> tuple[tuple, str]:
    """((generation, content digest), day). Read the generation first: a write that lands in between makes the version
    look older than it is, which costs a rebuild and never serves old text as new."""
    generation = _generation
    digest, day = _stamp()
    return (generation, digest), day


_build_lock = threading.Lock()   # one build at a time


def _in_background() -> bool:
    from flask import current_app
    return bool(current_app.config.get('SEARCH_BACKGROUND', not current_app.testing))


def _build(key: str) -> dict:
    version, day = _version()
    progress = {'version': version, 'pages': []}
    _building[key] = progress
    try:
        _rendered_pages(progress['pages'])
        entry = {'version': version, 'day': day, 'built': time.monotonic(), 'pages': progress['pages']}
        _cache[key] = entry
        _failed.pop(key, None)
    except Exception:
        _failed[key] = {'version': version, 'at': time.monotonic()}
        raise
    finally:
        _building.pop(key, None)      # after _cache is set: a search always finds one or the other
    return entry


def _refresh(key: str) -> bool:
    """Bring an index up to date: True when that now happens in the background, False when it was done here."""
    if _in_background():
        _start_build(key)
        return True
    with _build_lock:
        _build(key)
    return False


_threads: dict[str, threading.Thread] = {}


def _start_build(key: str) -> None:
    """Build the index in one background thread per database (a second call while it runs does nothing: the thread
    checks for newer content before it ends)."""
    from flask import current_app
    app = current_app._get_current_object()

    def run():
        try:
            for _ in range(BUILD_ROUNDS):
                with _build_lock, app.app_context():
                    entry = _build(key)
                with app.app_context():
                    if _version()[0] == entry['version']:
                        break
        except Exception:
            log.exception('search: the background index build failed')
        finally:
            with _lock:
                _threads.pop(key, None)

    version = _version()[0]
    with _lock:
        failed = _failed.get(key)
        if key in _threads or (failed and failed['version'] == version and time.monotonic() - failed['at'] < BUILD_RETRY):
            return
        thread = _threads[key] = threading.Thread(target=run, name='search-index', daemon=True)
        thread.start()


def warm(app) -> None:
    """Build the index in the background when the server starts, so the first search does not pay for it."""
    try:
        with app.app_context():
            _start_build(str(app.config.get('DB_PATH') or ''))
    except Exception:       # the site must start even when search cannot
        log.exception('search: could not start the first index build')


def _page_index() -> Results:
    from flask import current_app
    partial = False
    key = str(current_app.config.get('DB_PATH') or '')
    version, day = _version()
    entry = _cache.get(key)
    if entry and entry['version'] == version:
        if (entry['day'] != day or time.monotonic() - entry['built'] >= INDEX_TTL) and not _refresh(key):
            entry = _cache[key]
        pages = list(entry['pages'])
    elif _in_background():     # content changed: never answer from the old text (see the module docstring)
        _start_build(key)
        deadline = time.monotonic() + (0 if entry else COLD_WAIT)
        while key not in _cache and key in _threads and time.monotonic() < deadline:
            time.sleep(0.05)
        build = _building.get(key)
        done = _cache.get(key)
        if done and done['version'] == version:
            pages = list(done['pages'])
        elif (_failed.get(key) or {}).get('version') == version:
            raise SearchUnavailable('the search index could not be built')
        else:
            partial = True
            pages = list(build['pages']) if build and build['version'] == version else []
    else:                      # tests: build it here, one request at a time
        with _build_lock:
            entry = _cache.get(key)
            if not entry or entry['version'] != version:
                entry = _build(key)
        pages = list(entry['pages'])
    tokens = _tokens()
    for label, history, url in (('CalGames', calgames_history(), '/calgames/archive'),
                                ('Conference', conference_history(), '/conference/archive')):
        for e in history:
            if not (e['dates'] or e['venue'] or e['notes']):
                continue
            cancelled = 'Canceled' if e['status'] == 'cancelled' and 'cancel' not in e['notes'].lower() else ''
            pages.append(_item('page', f"{label} {e['year']}", e['page'] or f"{url}#y{e['year']}",
                               (e['notes'], e['dates'], e['venue'], cancelled, *e.get('search_parts', ())), tokens))
    out = Results(pages)
    out.partial = partial
    return out


def _record_index(include_staff_docs: bool) -> list[dict]:
    from .views import date_label
    out = []
    for ev in db.all('SELECT * FROM events'):
        out.append(_item('event', ev['title'] or '', safe_url(ev['url']) or '/calendar',
                         (ev['description'], date_label(ev), ev['location'])))
    for p in db.all('SELECT * FROM people WHERE active = 1'):
        page = '/board' if p['kind'] == 'board' else '/interns' if p['kind'] == 'intern' else '/about'
        out.append(_item('person', p['name'] or '', page, (p['bio'], p['role'])))
    docs = db.all('SELECT * FROM documents' if include_staff_docs else "SELECT * FROM documents WHERE visibility = 'public'")
    for d in docs:
        out.append(_item('document', d['title'] or '', f"/files/{d['id']}", (d['description'], d['original_name']),
                         staff_only=d['visibility'] != 'public'))
    return out


def _best_field(fields: list[str], terms: list[str], phrase: str) -> str:
    """The one text a snippet is cut from, so a snippet never strings unrelated labels together.

    A sentence-length field that holds the exact phrase or the most query words wins. When the words only
    appear in a short label (an eyebrow, a heading) or only in the title, the record's first sentence-length
    field is used instead: that is its summary, which says more than the label."""
    if not fields:
        return ''
    phrase = phrase.lower()
    sentences = [f for f in fields if len(f.split()) >= 6]

    def rank(f: str):
        low = f.lower()
        return (phrase in low, sum(1 for t in terms if t in low))
    matching = [f for f in sentences if rank(f)[1]]
    if matching:
        return max(matching, key=rank)       # max keeps the first of equals: page order
    if sentences:
        return sentences[0]
    labels = [f for f in fields if rank(f)[1]]
    return max(labels, key=rank) if labels else fields[0]


def _snippet(text: str, terms: list[str], phrase: str) -> str:
    low = text.lower()
    i = low.find(phrase.lower())
    if i < 0:
        hits = [low.find(t) for t in terms if low.find(t) >= 0]
        i = min(hits) if hits else -1
    if i < 0:
        cut = text[:SNIPPET]
        return cut + ('…' if len(text) > SNIPPET else '')
    start = max(0, i - 60)
    if start:
        space = text.rfind(' ', 0, start + 1)
        start = space + 1 if space > i - 90 else start
    end = min(len(text), start + SNIPPET)
    if end < len(text):
        space = text.rfind(' ', start, end)
        end = space if space > start + 60 else end
    return ('…' if start else '') + text[start:end].strip() + ('…' if end < len(text) else '')


def highlight(text: str, terms: list[str]) -> Markup:
    """Escaped text with <mark> around query words and FIRST in italics (brand rule)."""
    return Markup(brand_markup(str(_highlight(text, terms))))


def _highlight(text: str, terms: list[str]) -> Markup:
    if not terms or not text:
        return Markup(escape(text))
    pattern = re.compile('|'.join(re.escape(t) for t in sorted(set(terms), key=len, reverse=True)), re.I)
    out, pos = [], 0
    for m in pattern.finditer(text):
        out.append(escape(text[pos:m.start()]))
        out.append(Markup('<mark>') + escape(m.group(0)) + Markup('</mark>'))
        pos = m.end()
    out.append(escape(text[pos:]))
    return Markup('').join(out)


def search(query, include_staff_docs: bool = False, type_filter: str | None = None, limit: int | None = None) -> Results:
    q = normalise_query(query)
    if len(q) < 2:
        return Results()
    terms = [t for t in (w.lower() for w in re.findall(r'\w[\w\'.+-]*', q)) if len(t) >= 2 or t.isdigit()]
    if not terms:
        return Results()
    phrase = q.lower()
    index = _page_index()
    items = index + _record_index(include_staff_docs)
    results = []
    for it in items:
        if type_filter and it['type_key'] != type_filter:
            continue
        title, text = it['title'].lower(), it['text'].lower()
        if not all(t in title or t in text for t in terms):
            continue
        score = BASE[it['type_key']]
        score += sum(30 if t in title else 0 for t in terms)
        score += sum(min(text.count(t), 5) * 2 for t in terms)
        if phrase in title:
            score += 60 + (40 if title == phrase else 0)
        elif phrase in text and len(terms) > 1:
            score += 25
        snippet = _snippet(_best_field(it['fields'], terms, q), terms, q)
        results.append({'type': TYPES[it['type_key']], 'type_key': it['type_key'], 'title': it['title'],
                        'url': it['url'], 'snippet': snippet, 'snippet_html': highlight(snippet, terms),
                        'title_html': highlight(it['title'], terms), 'score': score,
                        'staff_only': it.get('staff_only', False)})
    # one result per URL and type (a page and a history row can share a URL): keep the best. The type is part of the
    # key because a rendered page also shows its people and events, and those keep their own result.
    best: dict[tuple, dict] = {}
    for r in results:
        key = (r['type_key'], r['url'])
        if key not in best or r['score'] > best[key]['score']:
            best[key] = r
    # A calendar event whose link is a page of the same name (CalGames 2026 -> /calgames/2026) is one destination,
    # not two: keep the event row (its snippet carries the date and venue) at the better of the two scores.
    for (type_key, url), r in list(best.items()):
        page = best.get(('page', url)) if type_key == 'event' else None
        if page and page['title'].strip().lower() == r['title'].strip().lower():
            r['score'] = max(r['score'], page['score'])
            del best[('page', url)]
    ordered = sorted(best.values(), key=lambda r: (-r['score'], r['title'].lower()))
    out = Results(ordered[:limit] if limit else ordered)
    out.partial = index.partial
    return out


def suggest(query, include_staff_docs: bool = False) -> Results:
    found = search(query, include_staff_docs=include_staff_docs, limit=8)
    out = Results({'title': r['title'], 'url': r['url'], 'type': r['type']} for r in found)
    out.partial = found.partial
    return out
