"""Quality gate: crawl the whole public site as a visitor and check what a visitor would notice.

Starting from PUBLIC_PATHS the crawler follows every internal link (Flask test client, no network) and checks, on
every page it reaches:

* every internal link answers, every #fragment names an element on its target page, no page repeats an id;
* exactly one <h1>, one <main>, a non-empty <title>, a meta description and <html lang>;
* no empty section, and no heading with nothing under it before the next heading of the same or higher rank;
* no leaked template or Python text: None, undefined, NaN, [object Object], {{ }}, a Traceback;
* no link to or from a hidden-until-ready feature while its toggle is off.

Then the hidden-feature contract itself (app/features.py): while a feature is off, visitors get a 404 and the page
is missing from the sitemap, search, menus and footer; a signed-in staff member can preview it, with `noindex`;
switching the toggle on publishes it. The mechanism is tested on a throwaway route as well as on every real gated
route, so it is checked even before the first hidden page ships.
"""
from __future__ import annotations

import html as html_mod
import re
from collections import deque
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlsplit

import pytest

from conftest import base_env, do_login

# Not followed by the crawler: staff screens, downloads, uploaded media, static files, feeds and JSON.
SKIP = ('/staff', '/files/', '/media/', '/assets/', '/search/suggest', '/calendar.ics', '/healthz')
MAX_PAGES = 300
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
HEADINGS = {'h1': 1, 'h2': 2, 'h3': 3, 'h4': 4, 'h5': 5, 'h6': 6}
MEDIA = {'img', 'svg', 'picture', 'video', 'iframe', 'canvas', 'form', 'input', 'select', 'textarea', 'button',
         'audio', 'object', 'embed', 'table', 'details', 'ul', 'ol', 'dl', 'blockquote'}
LEAK_RE = re.compile(r'(?<![\w-])(?:undefined|NaN)(?![\w-])|\[object Object\]|\{\{|\}\}|\{%|%\}|Traceback \(most|'
                     r'jinja2\.|UndefinedError|TemplateNotFound')
BARE_RE = re.compile(r'^(?:None|null|undefined|NaN|True|False)$')
ATTR_LEAK = re.compile(r'^(?:None|undefined|null|NaN)$')


class Doc(HTMLParser):
    """Everything the checks need from one HTML page."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ''
        self.lang = ''
        self.description = None
        self.h1: list[str] = []
        self.mains = 0
        self.links: list[tuple[str, str]] = []      # (kind, url)
        self.ids: list[str] = []
        self.text_nodes: list[str] = []
        self.attr_leaks: list[str] = []
        self.empty_sections: list[str] = []
        self.empty_headings: list[str] = []
        self._stack: list[dict] = []
        self._skip = 0
        self._in_title = False
        self._heading = None                        # (level, tag index) while inside a heading
        self._heading_text = ''
        self._h1_open = False
        self._h1_text = ''
        self._heading_depth = 0
        self._pending: list[tuple[int, str, int]] = []   # (rank, text, depth) of headings with nothing after them yet
        self._in_main = 0

    # ---- helpers
    def _content(self):
        """Something a visitor can see or use has appeared: clear every pending heading."""
        self._pending.clear()
        for frame in self._stack:
            frame['content'] = True

    def handle_starttag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        if tag == 'html':
            self.lang = a.get('lang', '')
        if tag == 'title':
            self._in_title = True
        if tag == 'meta' and a.get('name', '').lower() == 'description':
            self.description = a.get('content', '')
        for name in ('alt', 'title', 'aria-label', 'value', 'href', 'src', 'placeholder'):
            if name in a and ATTR_LEAK.match(a[name].strip()):
                self.attr_leaks.append(f'<{tag} {name}="{a[name]}">')
        if a.get('id'):
            self.ids.append(a['id'])
        if tag == 'a' and a.get('name'):
            self.ids.append(a['name'])
        if tag == 'a' and 'href' in a:
            self.links.append(('a', a['href']))
        elif tag in ('img', 'script', 'source') and a.get('src'):
            self.links.append((tag, a['src']))
        elif tag == 'link' and a.get('href'):
            self.links.append(('link', a['href']))
        if tag in ('script', 'style', 'template', 'noscript') or 'hidden' in a or a.get('aria-hidden') == 'true' and tag == 'svg':
            if tag not in VOID:
                self._skip += 1
                self._stack.append({'tag': tag, 'skip': True, 'content': False, 'id': a.get('id', '')})
            return
        if tag == 'h1' and not self._skip:
            self._h1_open, self._h1_text = True, ''
        if tag == 'main':
            self.mains += 1
            self._in_main += 1
        if tag in VOID:
            if self._in_main and (tag in MEDIA) and not self._skip and not (tag == 'input' and a.get('type') == 'hidden'):
                self._content()
            return
        frame = {'tag': tag, 'skip': False, 'content': False, 'id': a.get('id', ''), 'cls': a.get('class', '')}
        self._stack.append(frame)
        if self._skip:
            return
        if self._in_main:
            if tag in HEADINGS:
                self._heading = HEADINGS[tag]
                self._heading_depth = len(self._stack)
                self._heading_text = ''
            elif tag in MEDIA:
                self._content()

    def handle_endtag(self, tag):
        if tag == 'title':
            self._in_title = False
        if tag in VOID:
            return
        # pop to the matching open tag (tolerates the sloppy nesting real HTML has)
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i]['tag'] == tag:
                frames = self._stack[i:]
                del self._stack[i:]
                break
        else:
            return
        frame = frames[0]
        if frame['skip']:
            self._skip -= 1
            return
        if tag == 'h1' and self._h1_open:
            self._h1_open = False
            self.h1.append(' '.join(self._h1_text.split()))
        if tag == 'main':
            self._in_main -= 1
        if tag in HEADINGS and self._heading is not None and self._in_main:
            level, text = self._heading, ' '.join(self._heading_text.split())
            self._heading = None
            if tag == 'h1':
                pass
            if text:
                # A later heading leaves a pending one empty when it outranks it, or when it is a sibling of the
                # same rank (same or shallower place in the markup). A same-rank heading nested deeper is a card
                # or sub-item title inside the pending heading's own block, so the pending heading still has
                # content coming.
                depth, keep = self._heading_depth, []
                for plevel, ptext, pdepth in self._pending:
                    if plevel > level or (plevel == level and depth <= pdepth):
                        self.empty_headings.append(ptext)
                    else:
                        keep.append((plevel, ptext, pdepth))
                self._pending = keep
                if tag != 'h1':
                    self._pending.append((level, text, depth))
        if tag == 'section' and self._in_main and not frame['content'] and not self._skip:
            self.empty_sections.append(frame['id'] or frame.get('cls', '') or 'section')

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._skip or not data.strip():
            return
        if self._h1_open:
            self._h1_text += data
        if self._heading is not None:
            self._heading_text += data
            if self._in_main:
                return
        if self._in_main and self._heading is None:
            self._content()
        self.text_nodes.append(data.strip())

    def close(self):
        super().close()
        # headings still pending at the end of the page had nothing under them
        self.empty_headings.extend(t for _l, t, _d in self._pending)
        self._pending = []


def parse(html: str) -> Doc:
    d = Doc()
    d.feed(html)
    d.close()
    return d


# ---------------------------------------------------------------------------------------------- the crawl
class Site:
    """One crawl of the seeded site as an anonymous visitor."""

    def __init__(self, app):
        self.app = app
        self.client = app.test_client()
        self.pages: dict[str, Doc] = {}          # path (with query) -> parsed page
        self.status: dict[str, int] = {}
        self.raw: dict[str, str] = {}
        self.found_on: dict[str, str] = {}       # link target -> a page that links to it
        self.links: list[tuple[str, str, str]] = []   # (from, kind, resolved target)

    def crawl(self):
        from app.routes.resources import PUBLIC_PATHS
        queue = deque(PUBLIC_PATHS)
        seen = set(queue)
        while queue and len(self.pages) < MAX_PAGES:
            path = queue.popleft()
            r = self.client.get(path)
            self.status[path] = r.status_code
            if r.status_code != 200 or r.mimetype != 'text/html':
                continue
            text = r.get_data(as_text=True)
            doc = parse(text)
            self.pages[path] = doc
            self.raw[path] = text
            for kind, href in doc.links:
                target = self._resolve(path, href)
                if target is None:
                    continue
                self.links.append((path, kind, target))
                self.found_on.setdefault(target, path)
                base = urldefrag(target)[0]
                if kind == 'a' and base not in seen and not base.startswith(SKIP) and len(seen) < MAX_PAGES * 2:
                    seen.add(base)
                    queue.append(base)

    def _resolve(self, page: str, href: str) -> str | None:
        href = html_mod.unescape(href.strip())
        if not href or href.startswith(('mailto:', 'tel:', 'javascript:', 'data:', 'sms:')):
            return None
        parts = urlsplit(urljoin('http://localhost' + page, href))
        if parts.scheme not in ('http', 'https') or parts.netloc not in ('localhost', 'localhost:80'):
            return None                            # outbound: not this test's business (see app/linkcheck.py)
        return parts.path + (f'?{parts.query}' if parts.query else '') + (f'#{parts.fragment}' if parts.fragment else '')

    def fetch(self, path: str) -> int:
        if path not in self.status:
            self.status[path] = self.client.get(path).status_code
        return self.status[path]


@pytest.fixture(scope='module')
def site(tmp_path_factory):
    from app import create_app
    from app.config import load_settings
    from app.seed import seed
    from app.security import reset_rate_limits
    d = tmp_path_factory.mktemp('integrity')
    settings = load_settings(base_env(d), use_dotenv=False)
    app = create_app(settings=settings)
    app.config['TESTING'] = True
    with app.app_context():
        seed(settings, out=lambda *a, **k: None)
    reset_rate_limits()
    s = Site(app)
    s.crawl()
    return s


def test_the_crawl_reached_the_whole_public_site(site):
    from app.routes.resources import PUBLIC_PATHS
    assert set(PUBLIC_PATHS) <= set(site.pages), set(PUBLIC_PATHS) - set(site.pages)
    assert len(site.pages) >= 18


def _problems(site, check):
    out = []
    for path, doc in site.pages.items():
        for p in check(path, doc):
            out.append(f'{path}: {p}')
    return out


# ------------------------------------------------------------------------------------------- page structure
def test_every_page_has_exactly_one_h1(site):
    bad = _problems(site, lambda p, d: [f'{len(d.h1)} h1 elements {d.h1[:3]}'] if len(d.h1) != 1 else [])
    assert not bad, '\n'.join(bad)


def test_every_page_has_one_main_a_title_a_language_and_a_meta_description(site):
    def check(path, d):
        out = []
        if d.mains != 1:
            out.append(f'{d.mains} <main> elements')
        if not d.title.strip():
            out.append('empty <title>')
        if not d.lang:
            out.append('<html> has no lang')
        if not (d.description or '').strip():
            out.append('no meta description')
        elif len(d.description.strip()) < 40 and not path.startswith('/search'):   # the search page is a noindex tool
            out.append(f'meta description is only {len(d.description.strip())} characters')
        return out
    bad = _problems(site, check)
    assert not bad, '\n'.join(bad)


def test_titles_and_descriptions_are_not_shared_between_pages(site):
    titles, descriptions = {}, {}
    for path, d in site.pages.items():
        if '?' in path:
            continue
        titles.setdefault(d.title.strip().lower(), []).append(path)
        descriptions.setdefault((d.description or '').strip().lower(), []).append(path)
    dup = {k: v for k, v in {**titles, **descriptions}.items() if len(v) > 1 and k}
    assert not dup, dup


def test_no_page_repeats_an_id(site):
    def check(path, d):
        seen, out = set(), []
        for i in d.ids:
            if i in seen:
                out.append(f'duplicate id {i!r}')
            seen.add(i)
        return out
    bad = _problems(site, check)
    assert not bad, '\n'.join(bad)


def test_no_empty_sections(site):
    bad = _problems(site, lambda p, d: [f'empty <section> {s!r}' for s in d.empty_sections])
    assert not bad, '\n'.join(bad)


def test_no_heading_has_nothing_under_it(site):
    bad = _problems(site, lambda p, d: [f'heading with nothing under it: {h!r}' for h in d.empty_headings])
    assert not bad, '\n'.join(bad)


# ----------------------------------------------------------------------------------------- leaked text
def test_no_leaked_placeholder_text_in_pages(site):
    def check(path, d):
        out = []
        for t in d.text_nodes:
            if BARE_RE.match(t) or LEAK_RE.search(t):
                out.append(f'text {t[:80]!r}')
        out.extend(f'attribute {a}' for a in d.attr_leaks)
        return out
    bad = _problems(site, check)
    assert not bad, '\n'.join(bad[:40])


def test_leak_detector_finds_the_things_it_claims_to():
    d = parse('<html lang="en"><body><main><h1>x</h1><p>None</p><p>Total: NaN</p><p>{{ y }}</p>'
              '<img alt="None" src="/a.png"></main></body></html>')
    assert any(BARE_RE.match(t) or LEAK_RE.search(t) for t in d.text_nodes)
    assert sum(1 for t in d.text_nodes if BARE_RE.match(t) or LEAK_RE.search(t)) == 3
    assert d.attr_leaks == ['<img alt="None">']
    ok = parse('<main><h1>None of this is a leak</h1><p>The NaNo team</p></main>')
    assert not [t for t in ok.text_nodes if BARE_RE.match(t) or LEAK_RE.search(t)]


def test_structure_detector_finds_empty_sections_and_headings():
    d = parse('<main><h1>Page</h1><section id="a"><h2>Only a title</h2></section>'
              '<section id="b"><h2>Has text</h2><p>Words</p></section>'
              '<section id="c"><h2>Parent</h2><h3>Child</h3><p>Text</p></section>'
              '<section id="d"><h2>Empty parent</h2><h2>Next</h2><p>Text</p></section>'
              '<section id="e"><img src="/x.png" alt=""></section><section id="f" hidden><h2>Hidden</h2></section>'
              '<section id="g"></section></main>')
    assert d.empty_sections == ['a', 'g']
    assert d.empty_headings == ['Only a title', 'Empty parent']
    assert len(d.h1) == 1


# ------------------------------------------------------------------------------------------ links
def test_every_internal_link_and_asset_answers(site):
    bad, checked = [], set()
    for src, kind, target in site.links:
        base = urldefrag(target)[0]
        if base in checked or base.startswith(('/staff', '/files/')):
            continue
        checked.add(base)
        status = site.fetch(base)
        if status not in (200, 301, 302, 304):
            bad.append(f'{src} {kind} -> {base} answers {status}')
        elif status in (301, 302) and kind != 'a':
            bad.append(f'{src} {kind} -> {base} redirects (link the real file)')
    assert not bad, '\n'.join(bad)


def test_internal_links_point_at_pages_not_redirects(site):
    """A visible link should go straight to the page (the legacy redirects are for old bookmarks)."""
    bad = []
    for src, kind, target in site.links:
        base = urldefrag(target)[0]
        if kind == 'a' and site.status.get(base) in (301, 308) and not base.startswith('/staff'):
            bad.append(f'{src} -> {target}')
    assert not bad, '\n'.join(sorted(set(bad)))


def test_every_fragment_names_an_element_on_its_page(site):
    bad = []
    for src, kind, target in site.links:
        base, frag = urldefrag(target)
        if kind != 'a' or not frag or frag in ('top', 'main', 'content') or base.startswith('/staff'):
            continue
        doc = site.pages.get(base)
        if doc is None:
            r = site.client.get(base)
            doc = parse(r.get_data(as_text=True)) if r.status_code == 200 and r.mimetype == 'text/html' else None
        if doc is None:
            continue
        if frag not in doc.ids:
            bad.append(f'{src} -> {target}: no element with id {frag!r} on {base}')
    assert not bad, '\n'.join(sorted(set(bad)))


def test_same_page_skip_links_have_a_target(site):
    for path, doc in site.pages.items():
        for kind, href in doc.links:
            if kind == 'a' and href.startswith('#') and len(href) > 1:
                assert href[1:] in doc.ids, f'{path}: {href} has no target'


def test_error_page_has_one_h1_and_the_layout(site):
    r = site.client.get('/this-page-does-not-exist')
    assert r.status_code == 404
    d = parse(r.get_data(as_text=True))
    assert len(d.h1) == 1 and d.mains == 1 and d.title.strip()


# --------------------------------------------------------------------------------- hidden-until-ready features
def _gated(app):
    from test_coverage import _gated_paths
    return _gated_paths(app)


def test_hidden_features_have_no_trace_while_off(site):
    """Visitors get a 404 for each real gated route, which is in no menu, footer, link, sitemap or search result."""
    gated = _gated(site.app)
    sitemap = site.client.get('/sitemap.xml').get_data(as_text=True)
    for path, toggle in gated.items():
        assert site.client.get(path).status_code == 404, f'{path} is visible while {toggle} is off'
        assert path not in sitemap, f'{path} is in the sitemap while {toggle} is off'
        linked = [(src, tgt) for src, _k, tgt in site.links if urldefrag(tgt)[0] == path]
        assert not linked, f'{path} is linked while {toggle} is off: {linked[:3]}'
        for html in site.raw.values():
            assert f'href="{path}"' not in html and f"href='{path}'" not in html


def test_off_publish_toggles_leave_no_visible_trace(site):
    """The FAQ bands are the shipped hidden feature: with faq_show off, no page shows one."""
    from app import content
    assert content.BY_KEY['faq_show']['value'] == 'off'
    for path, raw in site.raw.items():
        assert 'faq-band' not in raw, f'{path} shows the shared FAQ band while it is off'
        assert 'Preview, not published' not in raw, f'{path} shows a preview notice to a visitor'


def _add_hidden_route(app, key='faq_show'):
    from flask import render_template_string
    from app.features import gated

    @gated(key)
    def hidden_page():
        return render_template_string(
            '{% extends "layout.html" %}{% block content %}<main id="main"><h1>Hidden Test Page</h1>'
            '{% include "partials/preview-notice.html" %}<p>Real content for the page.</p></main>{% endblock %}')
    app.add_url_rule('/zz-hidden-test', 'zz_hidden_test', hidden_page)


@pytest.fixture
def hidden_app(make_app):
    app = make_app()
    _add_hidden_route(app)
    return app


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def test_gated_route_is_a_404_for_visitors_while_off(hidden_app):
    c = hidden_app.test_client()
    assert c.get('/zz-hidden-test').status_code == 404
    assert 'Real content' not in c.get('/zz-hidden-test').get_data(as_text=True)


def test_gated_route_is_found_by_the_closure_scan(hidden_app):
    from test_coverage import _gated_paths
    assert _gated_paths(hidden_app).get('/zz-hidden-test') == 'faq_show'   # real hidden pages are found too


def test_hidden_route_is_absent_from_sitemap_search_menus_and_footer(hidden_app):
    c = hidden_app.test_client()
    assert '/zz-hidden-test' not in c.get('/sitemap.xml').get_data(as_text=True)
    found = c.get('/search/suggest', query_string={'q': 'Hidden Test Page'}).get_json()['results']
    assert all(r['url'] != '/zz-hidden-test' for r in found)
    full = c.get('/search', query_string={'q': 'Hidden Test Page'}).get_data(as_text=True)
    assert '/zz-hidden-test' not in full
    for path in ('/', '/about', '/contact', '/volunteer'):
        assert '/zz-hidden-test' not in c.get(path).get_data(as_text=True)


def test_staff_can_preview_a_hidden_page_and_it_is_noindex(hidden_app):
    c = hidden_app.test_client()
    assert do_login(c).status_code == 302
    r = c.get('/zz-hidden-test')
    assert r.status_code == 200
    body = r.get_data(as_text=True)
    assert 'Preview, not published' in body and 'Real content for the page' in body
    robots = r.headers.get('X-Robots-Tag', '').lower()
    assert 'noindex' in robots and 'nofollow' in robots
    assert 'no-store' in r.headers.get('Cache-Control', '')
    # the preview page itself still obeys the page rules
    d = parse(body)
    assert len(d.h1) == 1 and d.mains >= 1


def test_preview_does_not_leak_into_the_visitors_view(hidden_app):
    staff = hidden_app.test_client()
    do_login(staff)
    assert staff.get('/zz-hidden-test').status_code == 200
    visitor = hidden_app.test_client()
    assert visitor.get('/zz-hidden-test').status_code == 404
    assert 'noindex' not in visitor.get('/about').headers.get('X-Robots-Tag', '')


def test_switching_the_toggle_on_publishes_and_off_hides_again(hidden_app):
    visitor = hidden_app.test_client()
    _set(hidden_app, 'faq_show', 'on')
    r = visitor.get('/zz-hidden-test')
    assert r.status_code == 200
    assert 'noindex' not in r.headers.get('X-Robots-Tag', '').lower()
    assert 'Preview, not published' not in r.get_data(as_text=True)
    _set(hidden_app, 'faq_show', 'off')
    assert visitor.get('/zz-hidden-test').status_code == 404


@pytest.mark.parametrize('value', ['', 'OFF', 'false', '0', 'yes', 'true', 'On '])
def test_only_the_exact_word_on_publishes(hidden_app, value):
    """live() accepts 'on' (any case, spaces trimmed) and nothing else, so a stray value never publishes a page."""
    from app import content_store, db
    with hidden_app.app_context():
        db.run('UPDATE content_blocks SET value = ? WHERE key = ?', [value, 'faq_show'])
        content_store.invalidate()
    code = hidden_app.test_client().get('/zz-hidden-test').status_code
    assert code == (200 if value.strip().lower() == 'on' else 404), value


def test_faq_band_is_visible_to_staff_only_while_off(app):
    staff = app.test_client()
    do_login(staff)
    visitor = app.test_client()
    assert 'faq-band' not in visitor.get('/volunteer').get_data(as_text=True)
    body = staff.get('/volunteer').get_data(as_text=True)
    assert 'faq-band' in body and 'Preview, not published' in body
    _set(app, 'faq_show', 'on')
    shown = visitor.get('/volunteer').get_data(as_text=True)
    assert 'faq-band' in shown and 'Preview, not published' not in shown
    assert shown.count('id="faq"') == 1, 'the shared band and the older page FAQ must never both claim #faq'


def test_security_txt_is_a_404_until_an_address_is_set(client):
    for path in ('/.well-known/security.txt', '/security.txt'):
        assert client.get(path).status_code == 404, path


def test_staff_preview_of_every_real_gated_route(app):
    """Runs against each real hidden page once it exists: preview 200 with noindex for staff, 404 for visitors,
    and a normal page once switched on."""
    gated = _gated(app)
    if not gated:
        pytest.skip('no hidden-until-ready page is registered yet (the mechanism is tested on a throwaway route)')
    staff, visitor = app.test_client(), app.test_client()
    do_login(staff)
    for path, toggle in gated.items():
        assert visitor.get(path).status_code == 404, path
        r = staff.get(path)
        assert r.status_code == 200, path
        assert 'noindex' in r.headers.get('X-Robots-Tag', '').lower(), path
        assert 'Preview, not published' in r.get_data(as_text=True), f'{path} does not include the preview notice'
        d = parse(r.get_data(as_text=True))
        assert len(d.h1) == 1 and (d.description or '').strip(), path
        _set(app, toggle, 'on')
        live = visitor.get(path)
        assert live.status_code == 200, path
        assert 'noindex' not in live.headers.get('X-Robots-Tag', '').lower(), path
        _set(app, toggle, 'off')
