"""No join button, no group link, and no leftover of one until staff add a real group (owner, November 2026:
"Hide the buttons until the real groups are added from the staff side").

The site used to link "Join the community group", "Join the mailing list", and "WRRF community group" to the Google
Group of the previous website. WRRF's new Google Groups do not exist yet, so:

1. a new site (and the owner's current one after it boots) shows no join button, group link, or sentence about a
   group on any page, in the sitemap, in search, or in any JSON the site serves;
2. the one source of truth is the list "Mailing lists (Google Groups)" (Staff > Mailing Lists, Website Content,
   Global). Saving a row with a join link through the staff form brings the buttons back on Home, every footer,
   Volunteer, Calendar, and CalGames; taking the link out, or removing the row, hides them again;
3. an older database that still holds the old default link loses it at boot, and text staff wrote keeps its words;
4. hidden means gone: no empty band, wrapper, heading, or divider is left where a button was. Home is the one
   place that keeps a band: it closes on a contact band (a heading, one sentence, and the button to the contact
   form), which names no list and links to no group (owner, later in November 2026: "keep a contact-only band by
   default that links to the contact form");
5. staff are told why nothing shows and where to add a group (the status page, the dashboard, the editor hints);
6. every join button, wherever it shows, carries the one label "Join the mailing list" (owner), a single editable
   block; a list's own name stays the title of its card and of its row on the staff pages.

Code: app/content/lists.py (the list), app/routes/lists.py (maillists(where)), app/templates/pages/home.html,
calendar.html, calgames.html, volunteer.html, app/templates/partials/footer.html and join-lists.html,
app/migrations/190_retire_old_group_link.py, app/hidden_features.py, app/templates/admin/maillists.html.
"""
from __future__ import annotations

import importlib
import json
import re
from collections import deque

import pytest
from werkzeug.datastructures import MultiDict

from cms_support import admin_client, token
from conftest import MAILING_LIST_ROW, MAILING_LIST_URL, add_mailing_list

OLD_GROUP = 'https://groups.google.com/g/wrrf-community'
OLD_GROUP_LONG = 'https://groups.google.com/group/wrrf-community?hl=en'
OLD_LIST_DEFAULT = [{'label': 'WRRF Community Group', 'description': 'Event dates and registration news from WRRF.',
                     'group_address': '', 'join_url': OLD_GROUP, 'audience': 'Open to everyone',
                     'show_on': 'home, volunteer, footer', 'button': 'Join the community group'}]
# What must not be served anywhere while no list is set. The last entry is a citation in the Conference archive's
# staff-only source notes (another organization's group); it is never printed, and the test proves that too.
FORBIDDEN = ('groups.google.com', 'wrrf-community', 'Join the community group', 'Join the mailing list',
             'Community Google Group', 'community Google Group', '+subscribe@')
# Markup that exists only around a join button, card, band, or line.
JOIN_MARKUP = ('footer-join', 'home-join', 'join-lists', 'join-card', 'data-join-mode', 'cal-join',
               'calgames-reg-join')
FIELDS = ('label', 'description', 'group_address', 'join_url', 'audience', 'show_on', 'button')
SKIP_PREFIXES = ('/staff', '/assets/', '/media/', '/files/', '/static/')
EXTRA_PATHS = ['/sitemap.xml', '/robots.txt', '/calendar.ics', '/healthz', '/search', '/search?q=group',
               '/search?q=mailing+list', '/search?q=join', '/search?q=community', '/search?q=subscribe',
               '/search/suggest?q=group', '/search/suggest?q=join', '/search/suggest?q=mailing',
               '/search/suggest?q=community', '/no-such-page', '/styleguide']


# ------------------------------------------------------------------------------------------------- helpers
def _static_get_rules(app) -> list[str]:
    return sorted(r.rule for r in app.url_map.iter_rules()
                  if 'GET' in r.methods and not r.arguments and not r.rule.startswith(SKIP_PREFIXES))


def _crawl(app, client, start: list[str], limit: int = 400) -> dict[str, tuple[int, str]]:
    """Every page reachable from `start` by internal links: path -> (status, body). Redirects are followed."""
    seen: dict[str, tuple[int, str]] = {}
    queue = deque(dict.fromkeys(start))
    while queue and len(seen) < limit:
        path = queue.popleft()
        if path in seen:
            continue
        resp = client.get(path, follow_redirects=True)
        body = resp.get_data().decode('utf-8', 'replace')      # the icon and other binary answers are scanned too
        seen[path] = (resp.status_code, body)
        if resp.status_code == 200 and '<html' in body[:300].lower():
            for href in re.findall(r'href="(/[^"#]*)', body):
                href = href.replace('&amp;', '&')
                if href not in seen and not href.startswith(SKIP_PREFIXES):
                    queue.append(href)
    return seen


def _start_paths(app, client) -> list[str]:
    from app.routes.resources import CONDITIONAL_PATHS, PUBLIC_PATHS
    sitemap = client.get('/sitemap.xml').get_data(as_text=True)
    in_sitemap = [re.sub(r'^https?://[^/]+', '', loc) or '/' for loc in re.findall(r'<loc>([^<]+)</loc>', sitemap)]
    return list(PUBLIC_PATHS) + list(CONDITIONAL_PATHS) + in_sitemap + _static_get_rules(app) + EXTRA_PATHS


def _assert_clean(pages: dict[str, tuple[int, str]], who: str) -> None:
    assert len(pages) >= 25, (who, sorted(pages))
    for path, (status, body) in pages.items():
        assert status < 500, (who, path, status)
        for needle in FORBIDDEN:
            assert needle not in body, f'{who}: {path} still serves "{needle}"'
        for cls in JOIN_MARKUP:
            assert cls not in _without_assets(body), f'{who}: {path} still has join markup "{cls}"'


def _without_assets(body: str) -> str:
    """The page without its <link>/<script> tags (a stylesheet may be NAMED home.css; class names are what count)."""
    return re.sub(r'<(?:link|script)\b[^>]*>', '', body)


def _main(html: str) -> str:
    return re.search(r'<main\b[^>]*>(.*?)</main>', html, flags=re.S).group(1)


def _footer(html: str) -> str:
    return re.search(r'<footer class="site-footer">.*?</footer>', html, flags=re.S).group(0)


def _staff_save_lists(ac, rows: list[dict], action: str = 'save'):
    """Save the Mailing lists block exactly as the Website Content form posts it (Staff > Mailing Lists, Edit)."""
    form = [('_group', 'global'), ('_action', action), ('l.maillists.present', '1'),
            ('_csrf', token(ac, '/staff/content?group=global'))]
    for i, row in enumerate(rows):
        form.append((f'l.maillists._row.r{i}', '1'))
        form += [(f'l.maillists.{name}', row.get(name, '')) for name in FIELDS]
    resp = ac.post('/staff/content', data=MultiDict(form))
    assert resp.status_code in (302, 303), resp.get_data(as_text=True)[-1200:]
    return resp


def _stored(app, key: str):
    from app import db
    with app.app_context():
        return db.get('SELECT value, updated_by FROM content_blocks WHERE key = ?', [key])


def _migration():
    return importlib.import_module('app.migrations.190_retire_old_group_link')


# ------------------------------------------------------------------- 1. a new site serves no group link at all
def test_no_default_stores_a_group_link():
    from app import content
    everything = json.dumps([b['value'] for b in content.CONTENT_BLOCKS])
    assert 'wrrf-community' not in everything, 'no shipped text or link names the previous site\'s group'
    for row in content.LISTS['maillists']:
        assert row['join_url'] == '' and row['group_address'] == '', 'the example row ships with no link, no address'
    assert 'calendar_subscribe_group_url' not in content.BY_KEY, 'the Calendar keeps no second copy of the link'
    assert 'calendar_subscribe_group_label' not in content.BY_KEY
    for key, block in content.BY_KEY.items():
        if block['type'] == 'url':
            assert 'groups.google.com' not in block['value'], key
    assert all('groups.google.com' not in r['url'] for r in content.LISTS['layout_footer_community'])


def test_fresh_site_serves_no_join_button_or_group_link_to_visitors(app):
    client = app.test_client()
    pages = _crawl(app, client, _start_paths(app, client))
    for path in ('/', '/volunteer', '/calendar', '/calgames', '/sitemap.xml', '/search?q=group',
                 '/search/suggest?q=group', '/calendar.ics', '/styleguide'):
        assert path in pages, path
    _assert_clean(pages, 'visitor')


def test_fresh_site_search_index_and_json_name_no_group(app):
    from app import search
    client = app.test_client()
    with app.test_request_context('/'):
        items = search._page_index() + search._record_index(False)
        index_text = json.dumps([[it.get('title'), it.get('url'), it.get('text'), it.get('fields')] for it in items])
        assert len(items) > 10
        for q in ('community group', 'mailing list', 'google groups join', 'subscribe'):
            for hit in search.search(q):
                blob = json.dumps([hit['title'], hit['url'], hit['snippet']])
                assert 'groups.google.com' not in blob and 'Join the community group' not in blob, (q, hit['url'])
    for needle in FORBIDDEN:
        assert needle not in index_text, f'the search index holds "{needle}"'
    for q in ('group', 'join', 'mailing', 'community', 'google'):
        resp = client.get(f'/search/suggest?q={q}')
        assert resp.status_code == 200 and resp.is_json
        for needle in FORBIDDEN:
            assert needle not in resp.get_data(as_text=True), (q, needle)


def test_staff_previews_serve_no_group_link_either(app):
    """Signed-in staff can open every hidden-until-ready page; none of them may carry the old link or a join button."""
    from app import hidden_features
    ac = admin_client(app)
    previews = [f['preview_url'].split('#')[0] for f in hidden_features.FEATURES if f.get('preview_url')]
    assert '/lists/join' in previews and '/donate' in previews
    pages = _crawl(app, ac, _start_paths(app, ac) + previews)
    for path in previews:
        assert path in pages and pages[path][0] == 200, (path, pages.get(path, ('missing',))[0])
    _assert_clean(pages, 'signed-in staff')
    join_page = pages['/lists/join'][1]
    assert 'No list is open for sign-up right now.' in join_page, 'the sign-up preview says so instead of a button'


# ------------------------------------------------------------------- 4. hidden means gone: no empty leftovers
def test_home_closes_on_a_contact_only_band_while_no_list_exists(app):
    """Changed with the owner's "keep a contact-only band by default that links to the contact form": this test used
    to assert that Home had no closing band at all while no list exists (the whole join band, its Contact WRRF
    button included, had been removed). The band is back as a contact band: no list heading, no join markup, no
    group link, one button to the contact form."""
    from app import content
    html = app.test_client().get('/').get_data(as_text=True)
    main = _main(html)
    assert 'home-join' not in main and 'data-join-mode' not in main and 'join-lists' not in main
    assert content.DEFAULTS['home_join_title'] not in html, 'a heading about email news with no list is a dead heading'
    assert content.DEFAULTS['home_join_text'] not in html and content.DEFAULTS['home_join_eyebrow'] not in main
    assert content.DEFAULTS['maillists_note_google'] not in html
    # the page ends on the contact band: the same band system as the join band, with its own edge
    last = re.findall(r'<section\b[^>]*>.*?</section>', main, flags=re.S)[-1]
    assert last.startswith('<section class="band band--gold-tint band--art band--art-grid band--art-sides home-cta '
                           'home-contact" id="contact">')
    assert main.count('id="contact"') == 1 and main.count('class="divider ') == 2, 'the hero edge and the band edge'
    assert 'class="divider divider--top' in last
    assert f'<p class="eyebrow">{content.DEFAULTS["home_contact_eyebrow"]}</p>' in last
    assert f'<h2>{content.DEFAULTS["home_contact_title"]}</h2>' in last and last.count('<h2') == 1
    assert f'<p class="lead">{content.DEFAULTS["home_contact_text"]}</p>' in last
    # one action, and it is the contact form: the primary button, nothing else to press
    links = re.findall(r'<a\b[^>]*>', last)
    assert links == ['<a class="btn btn--purple btn--lg btn--arrow" href="/contact">'], links
    assert content.DEFAULTS['home_join_contact_label'] in last and last.count('class="btn-row') == 1
    assert not re.search(r'(?i)mailing list|\bgroup\b|\bjoin\b|subscribe', re.sub(r'<[^>]+>', ' ', last))
    assert 'mailto:' not in last, 'the contact form is the dependable channel while no address is live'
    assert not re.search(r'<section\b[^>]*>\s*</section>', main)


def test_contact_band_strings_are_editable_and_the_toggle_hides_it(app):
    from app import cms_store, content
    for key in ('home_contact_eyebrow', 'home_contact_title', 'home_contact_text', 'home_join_contact_label',
                'home_join_contact_url', 'home_join_show'):
        assert content.BY_KEY[key]['page'] == 'Home', key
    with app.app_context():
        cms_store.save_block('home_contact_title', 'Talk with the volunteers', None)
        cms_store.save_block('home_contact_text', 'One line staff wrote.', None)
        cms_store.save_block('home_join_contact_label', 'Write to us', None)
    band = re.search(r'<section[^>]*id="contact".*?</section>', app.test_client().get('/').get_data(as_text=True),
                     flags=re.S).group(0)
    assert '<h2>Talk with the volunteers</h2>' in band and 'One line staff wrote.' in band and 'Write to us' in band
    # a blank heading, a blank button, or the toggle takes the whole band away: no empty band is left
    for key, value in (('home_contact_title', ''), ('home_join_contact_label', ''), ('home_join_show', 'off')):
        with app.app_context():
            cms_store.save_block(key, value, None)
        main = _main(app.test_client().get('/').get_data(as_text=True))
        assert 'id="contact"' not in main and 'home-contact' not in main, key
        assert main.count('class="divider ') == 1, key
        with app.app_context():
            cms_store.reset_block(key, None)
    assert 'home-contact' in app.test_client().get('/').get_data(as_text=True)


def test_footer_keeps_its_three_parts_without_the_button(app):
    client = app.test_client()
    for path in ('/', '/calendar', '/volunteer', '/calgames', '/contact', '/privacy', '/no-such-page'):
        footer = _footer(client.get(path).get_data(as_text=True))
        assert 'footer-join' not in footer and 'btn--gold' not in footer, path
        assert not re.search(r'<li[^>]*>\s*</li>', footer) and not re.search(r'<ul[^>]*>\s*</ul>', footer), path
        # brand, links, connect, legal: the grid keeps every cell, so nothing shifts
        for part in ('class="footer-brand"', '<nav class="footer-links"', '<nav class="footer-connect"',
                     'class="footer-legal"'):
            assert footer.count(part) == 1, (path, part)
        connect = re.search(r'<nav class="footer-connect".*?</nav>', footer, flags=re.S).group(0)
        assert connect.count('<li>') >= 1 and 'chiefdelphi.com' in connect, 'the other community links stay'


def test_footer_drops_the_connect_row_when_nothing_is_left_in_it(app):
    from app import cms_store
    with app.app_context():
        cms_store.save_list('layout_footer_community', [], None)
        for key in ('social_facebook_url', 'social_instagram_url', 'social_youtube_url', 'social_linkedin_url'):
            cms_store.save_block(key, '', None)
    footer = _footer(app.test_client().get('/calendar').get_data(as_text=True))
    assert 'footer-connect' not in footer and 'footer-social' not in footer, 'no empty nav or list is printed'


def test_volunteer_aside_has_no_empty_join_wrapper(app):
    main = _main(app.test_client().get('/volunteer').get_data(as_text=True))
    aside = re.search(r'<aside class="vol-aside">(.*?)</aside>', main, flags=re.S).group(1)
    assert 'join-lists' not in aside and 'join-card' not in aside and MAILING_LIST_ROW['label'] not in main
    assert aside.count('<h3') == aside.count('class="callout-title"') + aside.count('class="card-title"')
    assert 'vol-email' in aside and not re.search(r'<div[^>]*>\s*</div>', aside)


def test_calendar_subscribe_band_keeps_its_two_buttons_and_no_group_words(app):
    from app import content
    main = _main(app.test_client().get('/calendar').get_data(as_text=True))
    band = re.search(r'<section[^>]*id="subscribe".*?</section>', main, flags=re.S).group(0)
    row = re.search(r'<div class="btn-row cal-subscribe-actions">(.*?)</div>', band, flags=re.S).group(1)
    assert len(re.findall(r'<a\b|<button\b', row)) == 2, 'Subscribe and Copy feed link, nothing else'
    assert 'webcal' in row and 'data-copy=' in row and 'cal-join' not in band
    assert content.DEFAULTS['calendar_subscribe_text'] in band
    assert content.DEFAULTS['calendar_subscribe_group_text'] not in main, 'the list sentence waits for a list'
    assert not re.search(r'(?i)\bgroup\b|mailing list', re.sub(r'<[^>]+>', ' ', band))


def test_calendar_empty_state_offers_the_feed_only(app):
    from app import cms_store, content, db
    with app.app_context():
        db.run('DELETE FROM events')
        cms_store.invalidate()
    main = _main(app.test_client().get('/calendar').get_data(as_text=True))
    empty = re.search(r'<div class="cal-empty"[^>]*>(.*?)</div>\s*</div>', main, flags=re.S).group(1)
    assert content.DEFAULTS['calendar_empty_text'] in empty
    assert len(re.findall(r'<a\b', empty)) == 1 and 'cal-join' not in empty
    assert not re.search(r'(?i)\bgroup\b|mailing list|\bjoin\b', re.sub(r'<[^>]+>', ' ', empty))


def test_calgames_registration_panel_has_no_list_line_while_hidden(app):
    from app import content
    main = _main(app.test_client().get('/calgames').get_data(as_text=True))
    panel = re.search(r'<article class="calgames-panel" id="registration".*?</article>', main, flags=re.S).group(0)
    assert 'calgames-reg-join' not in panel and content.DEFAULTS['calgames_registration_list_text'] not in main
    assert not re.search(r'<p[^>]*>\s*</p>', panel)
    assert not re.search(r'(?i)community group|mailing list', re.sub(r'<[^>]+>', ' ', panel))


# ------------------------------------------------- 2. one staff edit shows the buttons everywhere, one hides them
def test_adding_a_list_through_the_staff_form_shows_every_button_and_removing_it_hides_them(app):
    from app import content
    ac = admin_client(app)
    visitor = app.test_client()
    row = dict(MAILING_LIST_ROW)

    _staff_save_lists(ac, [row])
    assert json.loads(_stored(app, 'maillists')['value'])[0]['join_url'] == MAILING_LIST_URL
    link = f'href="{MAILING_LIST_URL}" rel="noopener" data-join-mode="link"'

    # One label for every join button (owner: "Join the mailing list"). The row of the fixture still carries a
    # button text of its own from before that decision; the staff form no longer posts one, and none is printed.
    label = content.DEFAULTS['layout_footer_join']
    assert label == 'Join the mailing list' and 'button' not in json.loads(_stored(app, 'maillists')['value'])[0]

    home = visitor.get('/').get_data(as_text=True)
    band = re.search(r'<section[^>]*id="contact".*?</section>', home, flags=re.S).group(0)
    assert 'home-join' in band and f'<h2>{content.DEFAULTS["home_join_title"]}</h2>' in band
    assert 'home-contact' not in home and content.DEFAULTS['home_contact_title'] not in home, 'the join band replaces it'
    assert f'<a class="btn btn--purple btn--lg" {link}' in band and label in band
    assert f'<a class="btn btn--outline-purple btn--lg btn--arrow" href="/contact">' in band, 'the Contact button stays'
    assert 'class="divider divider--top' in band, 'the band brings its own edge back'
    assert row['button'] not in home

    for path in ('/', '/calendar', '/volunteer', '/calgames', '/contact', '/privacy'):
        footer = _footer(visitor.get(path).get_data(as_text=True))
        join = re.search(r'<li class="footer-join"><a class="btn btn--gold btn--sm" href="([^"]+)"', footer)
        assert join and join.group(1) == MAILING_LIST_URL, path
        assert content.DEFAULTS['layout_footer_join'] in footer, path

    volunteer = _main(visitor.get('/volunteer').get_data(as_text=True))
    card = re.search(r'<div class="join-lists join-lists--compact">.*?</article>', volunteer, flags=re.S).group(0)
    assert row['label'] in card and f'<a class="btn btn--purple btn--sm" {link}' in card and label in card

    calendar = _main(visitor.get('/calendar').get_data(as_text=True))
    subscribe = re.search(r'<section[^>]*id="subscribe".*?</section>', calendar, flags=re.S).group(0)
    assert f'<a class="btn btn--ghost btn--lg cal-join" {link}' in subscribe and label in subscribe
    assert (content.DEFAULTS['calendar_subscribe_text'] + ' ' + content.DEFAULTS['calendar_subscribe_group_text']
            ) in subscribe

    calgames = _main(visitor.get('/calgames').get_data(as_text=True))
    line = re.search(r'<p class="calgames-reg-join">.*?</p>', calgames, flags=re.S).group(0)
    assert content.DEFAULTS['calgames_registration_list_text'] in line
    assert f'<a class="calgames-reg-join-link" {link}' in line and label in line
    assert content.DEFAULTS['maillists_external_note'] in line, 'screen readers hear that the link leaves the site'

    status = ac.get('/staff/lists').get_data(as_text=True)
    assert 'id="lists-empty"' not in status and row['label'] in status
    assert 'Home, Volunteer, Footer, Calendar, CalGames' in status, 'Shows On names every place'

    # taking the join link out of the row hides everything again; the row keeps its words in the editor
    _staff_save_lists(ac, [dict(row, join_url='')])
    assert json.loads(_stored(app, 'maillists')['value'])[0]['label'] == row['label']
    _assert_clean(_crawl(app, visitor, _start_paths(app, visitor)), 'visitor, link removed')

    # back on, then the row itself is removed with the editor's Remove button: hidden again
    _staff_save_lists(ac, [row])
    assert 'footer-join' in visitor.get('/calendar').get_data(as_text=True)
    _staff_save_lists(ac, [row], action='remove:maillists:0')
    assert json.loads(_stored(app, 'maillists')['value']) == []
    _assert_clean(_crawl(app, visitor, _start_paths(app, visitor)), 'visitor, row removed')
    assert 'id="lists-empty"' in ac.get('/staff/lists').get_data(as_text=True)


def test_a_group_address_alone_is_enough(app):
    """"Add one with its join link or group address": the address alone gives the Google subscribe email."""
    ac = admin_client(app)
    _staff_save_lists(ac, [dict(MAILING_LIST_ROW, join_url='', group_address='community@example.org')])
    visitor = app.test_client()
    mailto = 'href="mailto:community+subscribe@example.org?subject=subscribe"'
    assert mailto in _footer(visitor.get('/about').get_data(as_text=True))
    for path in ('/', '/volunteer', '/calendar', '/calgames'):
        assert mailto in _main(visitor.get(path).get_data(as_text=True)), path


def test_show_on_decides_calendar_and_calgames_too(app):
    add_mailing_list(app, show_on='home, footer')
    visitor = app.test_client()
    assert 'cal-join' not in visitor.get('/calendar').get_data(as_text=True)
    assert 'calgames-reg-join' not in visitor.get('/calgames').get_data(as_text=True)
    add_mailing_list(app, show_on='calendar, calgames')
    assert 'cal-join' in visitor.get('/calendar').get_data(as_text=True)
    assert 'calgames-reg-join' in visitor.get('/calgames').get_data(as_text=True)
    home = visitor.get('/').get_data(as_text=True)
    assert 'home-join' not in _without_assets(home) and 'footer-join' not in home


def test_calgames_line_goes_when_registration_opens_or_its_text_is_blank(app):
    from app import cms_store
    add_mailing_list(app)
    visitor = app.test_client()
    assert 'calgames-reg-join' in visitor.get('/calgames').get_data(as_text=True)
    with app.app_context():
        cms_store.save_block('calgames_registration_list_text', '', None)
    assert 'calgames-reg-join' not in visitor.get('/calgames').get_data(as_text=True)
    with app.app_context():
        cms_store.reset_block('calgames_registration_list_text', None)
        cms_store.save_block('calgames_registration_open', 'on', None)
    assert 'calgames-reg-join' not in visitor.get('/calgames').get_data(as_text=True), '"hears first" is over'


# ------------------------------------------------------------------- 3. older databases lose the old link
def test_a_database_with_the_untouched_old_default_follows_at_boot(make_app):
    """The owner's current database: every row still as shipped (never edited), holding the old link."""
    from app import content, db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:retire-old-group-link-v1'")
        db.run('UPDATE content_blocks SET value = ?, updated_by = NULL WHERE key = ?',
               [json.dumps(OLD_LIST_DEFAULT), 'maillists'])
        db.run('UPDATE content_blocks SET value = ?, updated_by = NULL WHERE key = ?',
               [content.SUPERSEDED['layout_footer_community'][0], 'layout_footer_community'])
        for key in ('calendar_subscribe_text', 'calendar_empty_text', 'home_join_text'):
            db.run('UPDATE content_blocks SET value = ?, updated_by = NULL WHERE key = ?',
                   [content.SUPERSEDED[key][-1], key])
        for key, value in (('calendar_subscribe_group_url', OLD_GROUP), ('conference_status_action_url', OLD_GROUP_LONG),
                           ('calendar_subscribe_group_label', 'Join the community group')):
            db.run('INSERT OR REPLACE INTO content_blocks (key, page, label, type, value, updated_by) VALUES (?,?,?,?,?,NULL)',
                   [key, 'Calendar', key, 'url' if key.endswith('_url') else 'text', value])
        run_all(db.get_db())
        left = db.all("SELECT key FROM content_blocks WHERE value LIKE '%wrrf-community%'")
        assert left == [], [r['key'] for r in left]
        assert db.scalar("SELECT value FROM content_blocks WHERE key = 'maillists'") == content.stored_default('maillists')
        assert db.scalar("SELECT value FROM content_blocks WHERE key = 'calendar_subscribe_group_url'") == ''
    client = app.test_client()
    _assert_clean(_crawl(app, client, _start_paths(app, client)), 'visitor, upgraded database')


def test_a_saved_copy_of_the_old_list_default_follows(make_app):
    """Staff opened Website Content and pressed Save without changing the list: the row is "edited" but unchanged."""
    from app import content, db
    from app.migrations import run_all
    assert json.dumps(OLD_LIST_DEFAULT) in content.SUPERSEDED['maillists']
    app = make_app()
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?',
               [json.dumps(OLD_LIST_DEFAULT), 'maillists'])
        run_all(db.get_db())
        row = db.get("SELECT value, updated_by FROM content_blocks WHERE key = 'maillists'")
    assert json.loads(row['value']) == content.LISTS['maillists'] and row['updated_by'] is None
    assert 'footer-join' not in app.test_client().get('/calendar').get_data(as_text=True)


def test_a_reworded_row_keeps_its_words_and_loses_only_the_old_link(make_app):
    from app import db
    from app.migrations import run_all
    app = make_app()
    mine = [{'label': 'WRRF News', 'description': 'What staff wrote.', 'group_address': '', 'join_url': OLD_GROUP,
             'audience': 'Mentors', 'show_on': 'home, footer', 'button': 'Get the news'},
            {'label': 'Volunteers', 'description': 'A real list.', 'group_address': '',
             'join_url': 'https://groups.google.com/a/example.org/g/volunteers', 'audience': '', 'show_on': 'volunteer',
             'button': ''}]
    community = [{'label': 'WRRF community group', 'url': OLD_GROUP, 'icon': 'group'},
                 {'label': 'Our old forum', 'url': OLD_GROUP_LONG, 'icon': 'forum'},
                 {'label': 'Team Chat', 'url': 'https://example.org/chat', 'icon': 'group'}]
    text = ('<p>Staff wrote this. Join the <a href="' + OLD_GROUP + '" rel="noopener noreferrer">old list</a> '
            'or <a href="https://example.org/x">this page</a>.</p>')
    with app.app_context():
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:retire-old-group-link-v1'")
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [json.dumps(mine), 'maillists'])
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?',
               [json.dumps(community), 'layout_footer_community'])
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [text, 'calgames_registration'])
        run_all(db.get_db())
        lists = json.loads(db.scalar("SELECT value FROM content_blocks WHERE key = 'maillists'"))
        links = json.loads(db.scalar("SELECT value FROM content_blocks WHERE key = 'layout_footer_community'"))
        reg = db.scalar("SELECT value FROM content_blocks WHERE key = 'calgames_registration'")
        edited = {r['key']: r['updated_by'] for r in db.all(
            "SELECT key, updated_by FROM content_blocks WHERE key IN ('maillists', 'layout_footer_community', "
            "'calgames_registration')")}
        audit = db.all("SELECT detail FROM audit_log WHERE detail LIKE 'Mailing lists: took the link%'")
    assert lists[0] == dict(mine[0], join_url=''), 'every word kept, only the old link gone'
    assert lists[1] == mine[1], 'a real group is never touched'
    assert links == [{'label': 'Our old forum', 'url': '', 'icon': 'forum'},
                     {'label': 'Team Chat', 'url': 'https://example.org/chat', 'icon': 'group'}], \
        'the shipped copy of the link is removed, a reworded row keeps its words, other links stay'
    assert reg == ('<p>Staff wrote this. Join the old list or <a href="https://example.org/x">this page</a>.</p>')
    assert set(edited.values()) == {1}, 'still staff-edited: later default updates leave these rows alone'
    assert len(audit) == 1 and 'maillists' in audit[0]['detail']
    client = app.test_client()
    for path in ('/', '/calendar', '/calgames', '/contact'):
        body = client.get(path).get_data(as_text=True)
        assert 'wrrf-community' not in body, path
    assert 'volunteers' in client.get('/volunteer').get_data(as_text=True), 'the real list still shows'


def test_the_migration_runs_once_so_a_link_staff_put_back_stays(make_app):
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        assert db.get("SELECT 1 AS x FROM wrrf_meta WHERE key = 'once:retire-old-group-link-v1'")
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?',
               [json.dumps([dict(OLD_LIST_DEFAULT[0], label='Kept on Purpose')]), 'maillists'])
        run_all(db.get_db())
        assert OLD_GROUP in db.scalar("SELECT value FROM content_blocks WHERE key = 'maillists'")


def test_migration_text_helper():
    m = _migration()
    assert m.strip_text(OLD_GROUP) == '' and m.strip_text(' ' + OLD_GROUP_LONG + ' ') == ''
    assert m.strip_text('https://groups.google.com/forum/#!forum/wrrf-community') == ''
    assert m.strip_text('https://groups.google.com/g/wrrf-community-alumni') != '', 'another group is not the old one'
    assert m.strip_text('https://groups.google.com/a/wrrf.org/g/community') == 'https://groups.google.com/a/wrrf.org/g/community'
    assert m.strip_text('<a href="' + OLD_GROUP + '">WRRF community group</a> first.') == 'WRRF community group first.'
    assert m.strip_text('No link here.') == 'No link here.' and m.strip_text('') == ''


@pytest.mark.parametrize('mode', ['premigration', 'migrated'])
def test_node_era_databases_upgrade_to_no_group_link(make_app, old_db, mode):
    from app import db
    path = old_db(mode)
    app = make_app(seed=False, data=path)
    with app.app_context():
        left = db.all("SELECT key FROM content_blocks WHERE value LIKE '%wrrf-community%'")
        assert left == [], [r['key'] for r in left]
        snapshot = db.all('SELECT key, value, updated_by FROM content_blocks ORDER BY key')
    client = app.test_client()
    _assert_clean(_crawl(app, client, _start_paths(app, client)), f'visitor, {mode} database')
    again = make_app(seed=False, data=path)      # a second boot changes nothing
    with again.app_context():
        assert db.all('SELECT key, value, updated_by FROM content_blocks ORDER BY key') == snapshot


# ------------------------------------------------------------------------------------ 5. the staff side says so
def test_staff_lists_page_explains_the_empty_state(app):
    ac = admin_client(app)
    html = ac.get('/staff/lists').get_data(as_text=True)
    empty = re.search(r'<div class="empty empty--compact admin-empty" id="lists-empty">(.*?)</div>', html, flags=re.S).group(1)
    text = ' '.join(re.sub(r'<[^>]+>', ' ', empty).split())
    assert 'No group has been added yet, so no join button shows anywhere on the site.' in text
    assert ('Add one with its join link or group address, and the buttons appear on Home, the footer, Volunteer, '
            'Calendar, and CalGames.') in text
    assert 'href="/staff/content?group=global#block-maillists"' in empty and 'Add a group' in empty
    assert '1 row hidden: a row needs a name and a join link or a group address.' in html, 'the example row is named'
    assert 'groups.google.com' not in html


def test_dashboard_says_mailing_lists_are_hidden_until_a_group_is_added(app):
    from app import hidden_features
    ac = admin_client(app)
    panel = ac.get('/staff').get_data(as_text=True).split('id="not-published"', 1)[1].split('</section>', 1)[0]
    item = panel.split('id="hidden-maillists"', 1)[1].split('</li>', 1)[0]
    assert 'Mailing lists: hidden until a group is added' in item and 'Off' in item
    assert 'href="/staff/lists"' in item and 'Add a group' in item and 'Switch it on' not in item
    assert 'No join button shows on Home, the footer, Volunteer, Calendar, or CalGames' in item
    add_mailing_list(app)
    panel = ac.get('/staff').get_data(as_text=True).split('id="not-published"', 1)[1].split('</section>', 1)[0]
    item = panel.split('id="hidden-maillists"', 1)[1].split('</li>', 1)[0]
    assert hidden_features.MAILLISTS_SHOWN_LABEL in item and 'Published' in item and 'Edit the lists' in item
    assert 'hidden until a group is added' not in panel


def test_editor_hints_say_where_the_link_is_set_now():
    from app import content
    for key in ('maillists', 'layout_footer_join', 'layout_footer_community', 'home_join_show', 'home_join_text',
                'calendar_subscribe_text', 'calendar_subscribe_group_text', 'calendar_empty_text',
                'calgames_registration', 'calgames_registration_list_text'):
        hint = content.BY_KEY[key].get('hint') or ''
        assert re.search(r'(?i)mailing lists?', hint), f'{key}: the hint names where the link is set'
    hint = content.BY_KEY['maillists']['hint']
    assert 'No join button shows anywhere' in hint and 'join page link or a group address' in hint
    for place in ('home', 'volunteer', 'footer', 'calendar', 'calgames'):      # CalGames is written as the name it is
        assert place in hint.lower() and place in content.SCHEMAS['maillists'][5]['label'].lower()
    from app.routes.lists import _places
    assert _places(content.LISTS['maillists'][0]['show_on']) == {'home', 'volunteer', 'footer', 'calendar', 'calgames'}


def test_staff_editor_shows_the_example_row_and_the_hint(app):
    ac = admin_client(app)
    html = ac.get('/staff/content?group=global').get_data(as_text=True)
    block = html.split('id="block-maillists"', 1)[1][:6000]
    assert 'No join button shows anywhere on the site until a row has a name' in block
    assert 'WRRF Community Group' in block and 'wrrf-community' not in html


def test_places_and_labels_cover_every_spot():
    from app.routes import lists
    assert lists.PLACES == ('home', 'volunteer', 'footer', 'calendar', 'calgames')
    assert set(lists.PLACE_LABELS) == set(lists.PLACES)
    assert lists._places('Home, Calendar; calgames nowhere') == {'home', 'calendar', 'calgames'}
    assert lists._places('all') == set(lists.PLACES)


# ------------------------------------------------------------------- the footer stays centered without the button
def test_footer_link_row_stays_on_the_center_line_without_the_join_button():
    """Measured in Chrome at 1200 to 2560px wide: with the button gone, the icons alone were about 220px narrower
    than the logo and tagline, so "auto 1fr auto" put the link row about 110px right of the legal line under it.
    Equal side columns (1fr auto 1fr) put it back on the center line, with and without icons. The rule also covers
    Home while its join band holds the button (home.css hides the footer copy there)."""
    from pathlib import Path
    css = (Path(__file__).resolve().parent.parent / 'public' / 'assets' / 'css' / 'pages' / 'shell.css').read_text(encoding='utf-8')
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    laptop = css.split('@media (min-width: 1200px) {', 1)[1].split('\n}', 1)[0]
    # the Home case is a class the footer template sets (footer-inner--band-join), not a :has() test on <body>
    rule = ('.footer-inner:not(:has(.footer-join)), .footer-inner--band-join '
            '{ grid-template-columns: 1fr auto 1fr; }')
    assert rule in laptop
    assert laptop.index('.footer-inner { grid-template-columns: auto minmax(0, 1fr) auto; }') < laptop.index(rule)
    assert laptop.index(rule) < laptop.index('.chrome-minimal .footer-inner'), 'the slim staff footer keeps one column'
    # below 1200px the link row has a line of its own across the full width, so it is centered already
    tablet = css.split('@media (min-width: 700px) and (max-width: 1199.98px) {', 1)[1].split('\n}', 1)[0]
    assert '.footer-links, .footer-legal { grid-column: 1 / -1; }' in tablet
    assert 'justify-items: center' in css.split('.footer-inner {', 1)[1].split('}', 1)[0]
