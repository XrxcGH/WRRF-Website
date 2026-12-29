"""Quality gate: every list of pages the site keeps agrees with the routes it really serves.

The site names its pages in several places that must not drift apart:

    app.routes.resources.PUBLIC_PATHS   the pages the sitemap, link checker and smoke test cover
    /sitemap.xml                        what search engines are told
    app.search.PAGE_TITLES / KEY_PAGES  what site search can return
    layout_nav, layout_nav_calgames, layout_nav_conference, layout_footer_community   menus and the footer
    app.url_map                         the Flask routes that actually exist

A page added to one and forgotten in another is a real defect (a page nobody can find, or a menu item that 404s),
so these tests compare them all. Hidden-until-ready pages (app/features.py) are expected to be missing from the
public lists while their toggle is off and are not counted as forgotten.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

import pytest

from app import content
from app.routes.resources import CONDITIONAL_PATHS, PUBLIC_PATHS
from app.search import KEY_PAGES, PAGE_TITLES, URL_SLUGS

# Routes with no visitor-facing HTML page of their own: crawlers, feeds, health checks, search, error plumbing and
# the legacy URLs that redirect. A new GET route that is none of these must join PUBLIC_PATHS (or be gated).
NOT_PAGES = {
    '/sitemap.xml', '/robots.txt', '/favicon.ico', '/healthz', '/calendar.ics', '/search', '/search/suggest',
    '/.well-known/security.txt', '/security.txt', '/styleguide',
    '/store', '/calgames-archive', '/conference-archive',      # permanent redirects to the pages above
    '/documents',                                              # CONDITIONAL_PATHS: exists once a document is public
}
# Prefixes with their own access rules or no HTML (staff area, downloads, uploaded media, static files).
NOT_PAGE_PREFIXES = ('/staff', '/files/', '/media/', '/assets/', '/p/', '/download', '/documents/')


def _get_rules(app):
    for rule in app.url_map.iter_rules():
        if 'GET' in rule.methods:
            yield rule


def _gated_paths(app) -> dict[str, str]:
    """path -> toggle key, for every static GET route wrapped by app.features.gated (found through its closure)."""
    out: dict[str, str] = {}
    for rule in _get_rules(app):
        fn = app.view_functions.get(rule.endpoint)
        for cell in getattr(fn, '__closure__', None) or ():
            try:
                value = cell.cell_contents
            except ValueError:
                continue
            if isinstance(value, str) and value in content.BY_KEY and content.BY_KEY[value]['type'] == 'toggle':
                out[rule.rule] = value
    return out


def _path(url: str) -> str:
    return urlsplit(url).path or '/'


def _canonical(path: str) -> str:
    return path.rstrip('/') or '/'


# ------------------------------------------------------------------------------------------- PUBLIC_PATHS
def test_public_paths_are_unique_and_well_formed():
    assert len(PUBLIC_PATHS) == len(set(PUBLIC_PATHS))
    assert PUBLIC_PATHS[0] == '/'
    for p in PUBLIC_PATHS:
        assert p.startswith('/') and not p.endswith('/') or p == '/', p
        assert '#' not in p and '?' not in p and ' ' not in p, p


def test_every_public_path_is_a_real_route_that_answers_200(client, app):
    routes = {r.rule for r in _get_rules(app)}
    for p in PUBLIC_PATHS:
        assert p in routes, f'{p} is in PUBLIC_PATHS but no route serves it'
        r = client.get(p)
        assert r.status_code == 200, (p, r.status_code)


def test_no_route_is_missing_from_public_paths(app):
    """A visitor-facing page route that is not listed would be missing from the sitemap, the link checker and the
    smoke test. Add it to PUBLIC_PATHS (or to NOT_PAGES in this file if it is not a page)."""
    gated = _gated_paths(app)
    forgotten = []
    for rule in _get_rules(app):
        path = rule.rule
        if '<' in path or path.startswith(NOT_PAGE_PREFIXES) or path in NOT_PAGES or path in gated:
            continue
        if path not in PUBLIC_PATHS:
            forgotten.append(path)
    assert not forgotten, f'routes missing from PUBLIC_PATHS: {sorted(forgotten)}'


# ----------------------------------------------------------------------------------------------- sitemap
def _sitemap_paths(client) -> list[str]:
    r = client.get('/sitemap.xml')
    assert r.status_code == 200 and r.mimetype == 'application/xml'
    return [_path(u) for u in re.findall(r'<loc>([^<]+)</loc>', r.get_data(as_text=True))]


def test_sitemap_lists_exactly_the_public_paths_plus_published_custom_pages(client):
    listed = _sitemap_paths(client)
    assert len(listed) == len(set(listed)), 'the sitemap repeats a page'
    custom = [p for p in listed if p.startswith('/p/')]
    assert [p for p in listed if not p.startswith('/p/')] == PUBLIC_PATHS
    assert custom == []                               # a seeded site has no published custom pages


def test_every_sitemap_entry_answers_200_without_redirects(client):
    for p in _sitemap_paths(client):
        r = client.get(p)
        assert r.status_code == 200, (p, r.status_code)


def test_sitemap_never_lists_staff_search_or_redirect_urls(client):
    for p in _sitemap_paths(client):
        assert not p.startswith(('/staff', '/search', '/files', '/media', '/assets')), p
        assert p not in NOT_PAGES, p


def test_sitemap_gains_a_published_custom_page_and_loses_it_when_unpublished(app, client):
    from app import cms_store
    form = {'title': 'Coverage Check', 'slug': 'coverage-check', 'summary': 'A page',
            'body': '<p>Body text for the coverage check.</p>', 'published': 'on', 'sort': '1'}
    with app.app_context():
        page_id = cms_store.create_page(form, None, None)
    assert '/p/coverage-check' in _sitemap_paths(client)
    assert client.get('/p/coverage-check').status_code == 200
    with app.app_context():
        cms_store.update_page(page_id, {**form, 'published': ''}, None, None)
    assert '/p/coverage-check' not in _sitemap_paths(client)
    assert client.get('/p/coverage-check').status_code == 404


# ------------------------------------------------------------------------------------------------ search
def test_page_titles_cover_exactly_the_public_paths():
    assert set(PAGE_TITLES) - set(CONDITIONAL_PATHS) == set(PUBLIC_PATHS)


def test_url_slugs_name_public_paths():
    assert set(URL_SLUGS) <= set(PUBLIC_PATHS)


def test_key_pages_point_at_public_paths_and_every_page_has_a_prefix():
    targets = {url for _prefix, url in KEY_PAGES}
    assert targets <= set(PUBLIC_PATHS) | set(CONDITIONAL_PATHS), targets - set(PUBLIC_PATHS)
    uncovered = set(PUBLIC_PATHS) - targets
    assert not uncovered, f'no content-key prefix routes search text to: {sorted(uncovered)}'
    prefixes = [p for p, _u in KEY_PAGES]
    assert len(prefixes) == len(set(prefixes))


def test_key_page_prefixes_match_real_block_keys():
    """A prefix that matches no block (a renamed page) would silently drop that page's text from search."""
    keys = list(content.BY_KEY)
    dead = [p for p, _u in KEY_PAGES if not any(k == p or k.startswith(p + '_') for k in keys)]
    assert not dead, f'search prefixes that match no content key: {dead}'


def test_every_page_title_has_meta_blocks_for_its_slug():
    for url in PAGE_TITLES:
        slug = URL_SLUGS.get(url, url.strip('/').replace('/', '_'))
        assert f'meta_{slug}_title' in content.BY_KEY, url
        assert f'meta_{slug}_description' in content.BY_KEY, url


@pytest.mark.parametrize('url', sorted(set(PAGE_TITLES) - set(CONDITIONAL_PATHS)))
def test_every_public_page_is_found_by_site_search(client, url):
    """Search for each page by the title it shows in results (the editable meta title, else the built-in name)."""
    from app.content_store import get_blocks
    from app.search import _plain
    slug = URL_SLUGS.get(url, url.strip('/').replace('/', '_'))
    with client.application.app_context():
        title = _plain(get_blocks().get(f'meta_{slug}_title', '')) or PAGE_TITLES[url]
    r = client.get('/search/suggest', query_string={'q': title})
    assert r.status_code == 200
    urls = [_path(x['url']) for x in r.get_json()['results']]
    assert url in urls, f'searching for {title!r} does not find {url}: {urls}'


# ------------------------------------------------------------------------------------------ menus and links
def _link_lists() -> dict[str, list[dict]]:
    names = ('layout_nav', 'layout_nav_calgames', 'layout_nav_conference', 'layout_footer_community')
    return {n: content.LISTS[n] for n in names if n in content.LISTS}


def test_navigation_lists_exist():
    assert {'layout_nav', 'layout_nav_calgames', 'layout_nav_conference'} <= set(_link_lists())


def test_primary_nav_has_the_nine_top_level_items_in_order():
    tops = [row['label'] for row in content.LISTS['layout_nav'] if row.get('sub') != 'on']
    assert tops == ['Home', 'About', 'CalGames', 'Conference', 'Resources', 'Volunteer', 'Calendar', 'Merch', 'Contact']


def test_every_internal_menu_link_resolves(client):
    """Each menu row must open a live page (hidden features would answer 404 here) and any #fragment must exist."""
    from app.linkcheck import _Page
    problems = []
    cache: dict[str, tuple[int, set[str]]] = {}
    for name, rows in _link_lists().items():
        for row in rows:
            url = (row.get('url') or '').strip()
            if not url.startswith('/'):
                continue
            parts = urlsplit(url)
            path = parts.path or '/'
            if path in CONDITIONAL_PATHS:      # hidden until its content exists (no public document yet)
                continue
            if path not in cache:
                r = client.get(path)
                ids: set[str] = set()
                if r.status_code == 200 and r.mimetype == 'text/html':
                    doc = _Page()
                    doc.feed(r.get_data(as_text=True))
                    ids = set(doc.ids)
                cache[path] = (r.status_code, ids)
            status, ids = cache[path]
            if status != 200:
                problems.append(f'{name}: {row.get("label")!r} -> {url} answers {status}')
            elif parts.fragment and parts.fragment not in ids:
                problems.append(f'{name}: {row.get("label")!r} -> {url}: no element with id {parts.fragment!r}')
    assert not problems, '\n'.join(problems)


def test_every_public_page_is_reachable_from_the_menu_or_a_sub_brand_bar():
    """Nothing in PUBLIC_PATHS is an orphan: each is in the primary menu or a sub-brand bar (or the footer row)."""
    linked = set()
    for rows in _link_lists().values():
        linked.update(_path(r.get('url') or '') for r in rows)
    linked |= {'/privacy', '/accessibility'}                  # the footer's own link row (owner-approved)
    unreachable = [p for p in PUBLIC_PATHS if p not in linked and p != '/search']
    assert not unreachable, f'pages with no menu entry: {unreachable}'


def test_menu_rows_have_labels_and_urls():
    bad = []
    for name, rows in _link_lists().items():
        for i, row in enumerate(rows):
            if not (row.get('label') or '').strip() or not (row.get('url') or '').strip():
                bad.append(f'{name}[{i}]: {row}')
    assert not bad, bad


# ------------------------------------------------------------------------------------------------ redirects
def test_store_redirects_permanently_to_merch(client):
    r = client.get('/store')
    assert r.status_code == 301
    assert urlsplit(r.headers['Location']).path == '/merch', r.headers['Location']
    r = client.get('/store?ref=x')
    assert r.status_code == 301 and r.headers['Location'].endswith('/merch?ref=x')
    # '/store/' may take one extra permanent hop (slash first) but must end on /merch with only 301s on the way
    r = client.get('/store/')
    hops = 0
    while r.status_code in (301, 308) and hops < 3:
        r = client.get(urlsplit(r.headers['Location']).path)
        hops += 1
    assert r.status_code in (200, 301) and urlsplit(r.request.path).path in ('/merch', '/store')


def test_merch_is_the_page_and_the_nav_calls_it_merch(client):
    assert client.get('/merch').status_code == 200
    assert 'Merch' in [row['label'] for row in content.LISTS['layout_nav']]
    assert not [row for row in content.LISTS['layout_nav'] if row['url'] == '/store' or row['label'] == 'Store']


def test_no_default_link_in_any_block_points_at_the_old_store_url():
    """Content must say /merch, not /store (the redirect is for old bookmarks only)."""
    stale = []
    for b in content.CONTENT_BLOCKS:
        values = [b['value']] if b['type'] != 'list' else [v for row in b['value'] for v in row.values()]
        for v in values:
            if isinstance(v, str) and re.search(r"""(?:^|["'(=])/store(?:[/"'?#)]|$)""", v):
                stale.append(b['key'])
    assert not stale, f'defaults that link to /store instead of /merch: {sorted(set(stale))}'
