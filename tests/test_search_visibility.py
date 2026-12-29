"""Site search indexes only what an anonymous visitor is served (app/search.py builds the page index from each public
page rendered as a signed-out visitor).

Checked here: text inside a section behind a "Publish ..." switch (or any other hidden-feature toggle) is never found
while the switch is off, on /search or /search/suggest, and is found once it is on; a staff member's preview never
reaches the anonymous results; hidden whole pages (Donate, Public Records, the flyer, the sponsor one-pager, the
mailing-list pages) never appear; the index follows content changes without a restart.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

import pytest

from cms_support import admin_client
from page_support import main_html

# The verifier's examples (B1): the toggle(s) that must ALL be on, query, the page whose hidden section holds the words.
# "award letters" is in the Team Grant row of the sponsor levels table: that row also follows grants_show.
EXAMPLES = [
    (('grants_show',), 'per-team limit', '/resources'),
    (('sponsor_levels_show', 'grants_show'), 'award letters', '/contact/sponsor'),
    (('sponsor_why_show',), 'Brandeis', '/contact/sponsor'),
    (('safety_show_standards',), 'Two Adults Present', '/safety'),
    (('calgames_host_show',), 'Your campus provides', '/calgames'),
]
HIDDEN_PAGES = ('/donate', '/records', '/volunteer/flyer', '/sponsor/one-pager', '/lists/join', '/lists/confirm')


def _set(app, key, value):
    """Write a block straight to the database, as another process would (no search.invalidate() call): the index
    must notice the change by itself."""
    from app import content_store, db
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [value, db.now_iso(), key])
        content_store.invalidate()


def _path(url: str) -> str:
    return urlsplit(url).path or '/'


def _suggest(client, q) -> list[str]:
    r = client.get('/search/suggest', query_string={'q': q})
    assert r.status_code == 200
    return [_path(x['url']) for x in r.get_json()['results']]


def _search(client, q) -> list[str]:
    body = main_html(client.get('/search', query_string={'q': q}).get_data(as_text=True))
    return [_path(u) for u in re.findall(r'<h2 class="result-title"><a href="([^"]+)"', body)]


def _found(client, q) -> set[str]:
    return set(_suggest(client, q)) | set(_search(client, q))


def _all(app, q, include_staff_docs=False) -> list[str]:
    from app.search import search
    with app.test_request_context('/'):
        return [_path(r['url']) for r in search(q, include_staff_docs=include_staff_docs)]


def test_examples_default_off():
    from app import content
    for keys, _q, _url in EXAMPLES:
        for key in keys:
            assert content.BY_KEY[key]['type'] == 'toggle' and content.BY_KEY[key]['value'] == 'off', key


@pytest.mark.parametrize('keys,query,url', EXAMPLES, ids=[e[0][0] for e in EXAMPLES])
def test_hidden_section_text_is_not_found_until_published(app, client, keys, query, url):
    assert url not in _found(client, query), f'{query!r} finds {url} while {keys} are off'
    assert url not in _all(app, query)
    for key in keys:                       # one switch of several on: still hidden
        if len(keys) > 1:
            _set(app, key, 'on')
            assert url not in _found(client, query), f'{query!r} finds {url} with only {key} on'
            _set(app, key, 'off')
    for key in keys:
        _set(app, key, 'on')
    assert url in _suggest(client, query), f'{query!r} does not find {url} once {keys} are on'
    assert url in _all(app, query)
    _set(app, keys[0], 'off')
    assert url not in _found(client, query)


def test_staff_previews_never_reach_anonymous_results(app, client):
    staff = admin_client(app)
    for _key, query, url in EXAMPLES:
        # staff see the hidden section as a preview on the page itself...
        assert staff.get(url).status_code == 200
        # ...but the index is built from the visitor's page even when a staff request builds it
        assert url not in _suggest(staff, query)
        assert url not in _found(client, query)


def test_every_hidden_feature_toggle_is_honored(app, client):
    """Generic: for every hidden-feature switch with a preview page that visitors can open, text that shows only
    while the switch is on is not searchable while it is off, and is searchable once it is on. New switches are
    covered by registering them in app/hidden_features.py (or by labelling them "Publish ...")."""
    from app import content, hidden_features
    from app.search import visible_text
    checked = []
    for key in hidden_features.hidden_keys():
        block = content.BY_KEY.get(key)
        row = next((f for f in hidden_features.FEATURES if f['key'] == key), {})
        url = _path(row.get('preview_url') or '') if row.get('preview_url') else ''
        if not block or block['type'] != 'toggle' or block['value'] != 'off' or not url:
            continue
        off = client.get(url)
        if off.status_code != 200:                       # a hidden whole page: test_hidden_pages_never_appear
            continue
        off_text = ' '.join(visible_text(off.get_data(as_text=True))['fields']).lower()
        _set(app, key, 'on')
        on_fields = visible_text(client.get(url).get_data(as_text=True))['fields']
        _set(app, key, 'off')
        query = None
        for field in on_fields:
            words = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]{3,}", field)]
            novel = [w for w in words if w.lower() not in off_text]
            if novel:
                query = ' '.join(dict.fromkeys(novel[:3]))
                break
        if not query:
            continue                                     # the switch changes no visible words (a status line)
        checked.append((key, url, query))
    assert len(checked) >= 4, checked
    for key, url, query in checked:
        assert url not in _all(app, query), f'{query!r} finds {url} while {key} is off'
    for key, url, query in checked:
        _set(app, key, 'on')
        assert url in _all(app, query), f'{query!r} does not find {url} once {key} is on'
        _set(app, key, 'off')


def test_hidden_pages_never_appear(app, client):
    from app.search import _page_index
    with app.test_request_context('/'):
        urls = {_path(p['url']) for p in _page_index()}
    for path in HIDDEN_PAGES:
        assert path not in urls, path
    for q in ('donate', 'public records', 'one-pager', 'flyer', 'mailing list', 'tax receipt'):
        hits = _found(client, q) | set(_all(app, q))
        assert not hits & set(HIDDEN_PAGES), (q, hits)
    # the sitemap agrees
    sitemap = client.get('/sitemap.xml').get_data(as_text=True)
    for path in HIDDEN_PAGES:
        assert f'{path}</loc>' not in sitemap, path


def test_a_published_hidden_page_joins_the_index(app, client):
    _set(app, 'donate_open', 'on')
    assert client.get('/donate').status_code == 200
    assert '/donate' in _all(app, 'donate')


def test_index_text_is_the_visible_main_content_only(app):
    from app.search import _page_index
    with app.test_request_context('/'):
        pages = {p['url']: p for p in _page_index()}
    safety = pages['/safety']['text']
    assert 'Three steps, in this order' in safety           # visible body text is indexed
    assert 'Preview for staff' not in safety                # staff-only notes are not
    assert 'Skip to' not in safety                          # layout chrome (skip link, header, footer) is not
    home = pages['/']['text']
    assert 'Staff sign-in' not in home and 'Staff Sign-In' not in home


def test_index_follows_content_changes(app, client):
    assert '/about' not in _suggest(client, 'zyxwvq')
    with app.app_context():
        from app import db
        db.run("UPDATE content_blocks SET value = 'Zyxwvq special words' WHERE key = 'about_summary'")
    assert '/about' in _suggest(client, 'zyxwvq')
