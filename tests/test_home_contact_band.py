"""Home closes on a contact band until a mailing list exists, and every join button reads one label.

Owner, November 2026 (two answers given together):

1. "keep a contact-only band by default that links to the contact form". The closing band of Home has two states.
   With no list in Mailing lists (Global group) set for Home it is the contact band: a small label, a heading, one
   sentence, and one button to the contact form. Once staff add a list it becomes the join band by itself (the
   mailing list heading, the join button, and the same contact button). Nothing links to a group while no list
   exists (tests/test_hide_group_buttons.py crawls for that).
2. "Join the mailing list" is the ONE label of every join button: the footer, the Home band, the Volunteer card,
   the Calendar button, and the CalGames line. It is one editable block (layout_footer_join, Global group, listed
   beside the lists), so staff change the wording once. A list's own name stays the title of its card and of its
   row on the staff pages.

Code: app/templates/pages/home.html (band 9), app/content/home.py, public/assets/css/pages/home.css,
app/content/lists.py, app/routes/lists.py (join_label), app/templates/partials/footer.html and join-lists.html.
"""
from __future__ import annotations

import html as html_lib
import json
import re
from collections import deque
from pathlib import Path

from conftest import MAILING_LIST_ROW, MAILING_LIST_URL, add_mailing_list

ROOT = Path(__file__).resolve().parent.parent
HOME_CSS = ROOT / 'public' / 'assets' / 'css' / 'pages' / 'home.css'
LABEL = 'Join the mailing list'
OLD_WORDS = ('Join the community group', 'Join the list')
SKIP_PREFIXES = ('/staff', '/assets/', '/media/', '/files/', '/static/')
# every anchor that is a join button: the component's link (data-join-mode) and the footer's own button
JOIN_LINK = re.compile(r'<a\b[^>]*\bdata-join-mode="[^"]*"[^>]*>(.*?)</a>', re.S)
FOOTER_JOIN = re.compile(r'<li class="footer-join"><a\b[^>]*>(.*?)</a></li>', re.S)


def _css(path: Path = HOME_CSS) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _band(html: str) -> str:
    m = re.search(r'<section[^>]*id="contact".*?</section>', html, flags=re.S)
    return m.group(0) if m else ''


def _visible(fragment: str) -> str:
    """The words a sighted visitor reads: tags, icons, and visually hidden notes taken out."""
    fragment = re.sub(r'<svg\b.*?</svg>', '', fragment, flags=re.S)
    fragment = re.sub(r'<span class="visually-hidden">.*?</span>', '', fragment, flags=re.S)
    return ' '.join(html_lib.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def _crawl(client, start: list[str], limit: int = 400) -> dict[str, str]:
    """Every HTML page reachable from `start` by internal links: path -> body."""
    seen: dict[str, str] = {}
    queue = deque(dict.fromkeys(start))
    while queue and len(seen) < limit:
        path = queue.popleft()
        if path in seen:
            continue
        resp = client.get(path, follow_redirects=True)
        body = resp.get_data().decode('utf-8', 'replace')
        assert resp.status_code < 500, (path, resp.status_code)
        seen[path] = body
        if resp.status_code == 200 and '<html' in body[:300].lower():
            for href in re.findall(r'href="(/[^"#]*)', body):
                href = href.replace('&amp;', '&')
                if href not in seen and not href.startswith(SKIP_PREFIXES):
                    queue.append(href)
    return seen


def _start(app, client) -> list[str]:
    from app.routes.resources import CONDITIONAL_PATHS, PUBLIC_PATHS
    sitemap = client.get('/sitemap.xml').get_data(as_text=True)
    locs = [re.sub(r'^https?://[^/]+', '', loc) or '/' for loc in re.findall(r'<loc>([^<]+)</loc>', sitemap)]
    rules = sorted(r.rule for r in app.url_map.iter_rules()
                   if 'GET' in r.methods and not r.arguments and not r.rule.startswith(SKIP_PREFIXES))
    return list(PUBLIC_PATHS) + list(CONDITIONAL_PATHS) + locs + rules + ['/no-such-page', '/styleguide', '/lists/join']


def _join_buttons(body: str) -> list[str]:
    return [_visible(m) for m in JOIN_LINK.findall(body)] + [_visible(m) for m in FOOTER_JOIN.findall(body)]


# ------------------------------------------------------------------------------------ 1. the contact band
def test_contact_band_is_the_default_closing_band_of_home(client):
    from app import content
    html = client.get('/').get_data(as_text=True)
    band = _band(html)
    assert band.startswith('<section class="band band--gold-tint band--art band--art-grid band--art-sides home-cta '
                           'home-contact" id="contact">'), 'the same band system as the join band'
    assert 'class="container container--narrow home-center"' in band, 'centered, like every Home call to action'
    assert 'class="divider divider--top' in band, 'it brings its faceted edge'
    words = _visible(band)
    assert words == ' '.join([content.DEFAULTS['home_contact_eyebrow'], content.DEFAULTS['home_contact_title'],
                              content.DEFAULTS['home_contact_text'], content.DEFAULTS['home_join_contact_label']])
    assert re.findall(r'href="([^"]+)"', band) == ['/contact'], 'one action: the contact form'
    assert 'btn btn--purple btn--lg btn--arrow' in band, 'the only button is the primary one'
    # the band is the last thing in <main>, straight before the footer
    main = re.search(r'<main\b[^>]*>(.*?)</main>', html, flags=re.S).group(1)
    assert main.rstrip().endswith(band)


def test_contact_band_defaults_meet_the_copy_standards():
    from app import content, copycheck
    assert content.DEFAULTS['home_contact_title'] == 'Have a question for WRRF?', 'a question: sentence case'
    assert content.DEFAULTS['home_contact_text'] == ('Ask about events, volunteering, or sponsorship through the '
                                                     'contact form.'), 'one sentence, Oxford comma'
    assert content.DEFAULTS['home_join_contact_url'] == '/contact'
    for key, label in (('home_contact_eyebrow', None), ('home_contact_title', 'heading'), ('home_contact_text', None),
                       ('home_join_contact_label', None)):
        value = content.DEFAULTS[key]
        errors = [i for i in copycheck.check_text(value, 'text', label) if i.severity == 'error']
        assert not errors, (key, [(i.rule, i.snippet) for i in errors])
        assert len(value.split()) <= 12, key
    for key in ('home_contact_eyebrow', 'home_contact_title', 'home_contact_text'):
        block = content.BY_KEY[key]
        assert block['page'] == 'Home' and block['type'] == 'text' and block['label'].startswith('Contact: ')
    assert 'contact form' in content.BY_KEY['home_join_show']['hint']


def test_the_band_becomes_the_join_band_when_a_list_is_added_and_back(app):
    from app import cms_store, content
    client = app.test_client()
    assert 'home-contact' in _band(client.get('/').get_data(as_text=True))
    add_mailing_list(app)
    band = _band(client.get('/').get_data(as_text=True))
    assert 'home-join' in band and 'home-contact' not in band
    assert f'<h2>{content.DEFAULTS["home_join_title"]}</h2>' in band and content.DEFAULTS['home_contact_title'] not in band
    hrefs = re.findall(r'<a\b[^>]*href="([^"]+)"', band)
    assert hrefs == [MAILING_LIST_URL, '/contact'], 'the join button first, then the contact button'
    assert band.count('btn--purple btn--lg') == 1 and 'btn btn--outline-purple btn--lg btn--arrow' in band
    # a list that is not shown on Home leaves the contact band
    add_mailing_list(app, show_on='footer')
    band = _band(client.get('/').get_data(as_text=True))
    assert 'home-contact' in band and 'data-join-mode' not in band
    with app.app_context():
        cms_store.save_list('maillists', [], None)
    assert 'home-contact' in _band(client.get('/').get_data(as_text=True))


def test_contact_band_shares_the_join_band_styles():
    css = _css()
    assert ('.home-join, .home-contact { padding-block-start: calc(var(--section-y) + clamp(14px, 2.4vw, 44px)); }'
            in css), 'room for the faceted edge in both states'
    phones = css.split('@media (max-width: 559.98px) {', 1)[1].split('\n}', 1)[0]
    assert '.home-contact .btn-row > .btn' in phones and 'flex: 1 1 100%' in phones, 'a full-width button on phones'
    # the footer copy of the join button is hidden only while the band itself holds a join button
    # (the footer template marks that case with footer-inner--band-join; no :has() test on <body>)
    assert '.footer-inner--band-join .footer-join { display: none; }' in _css(HOME_CSS.with_name('shell.css'))
    assert 'body:has(' not in css
    assert '.home-contact [data-join-mode]' not in css


# --------------------------------------------------------------------------------- 2. one label everywhere
def test_the_one_join_label_is_a_single_global_block():
    from app import content
    block = content.BY_KEY['layout_footer_join']
    assert block['value'] == LABEL and block['page'] == 'Global' and block['module'] == 'lists'
    assert block['label'].startswith('Mailing lists: join button text')
    for place in ('footer', 'Home', 'Volunteer', 'Calendar', 'CalGames'):
        assert place in block['hint'], place
    assert 'maillists_button_label' not in content.BY_KEY, 'no second block names the button'
    assert [f['name'] for f in content.SCHEMAS['maillists']] == ['label', 'description', 'group_address', 'join_url',
                                                                'audience', 'show_on'], 'no button text per row'
    keys = [b['key'] for b in content.CONTENT_BLOCKS if b['page'] == 'Global']
    assert keys.index('layout_footer_join') == keys.index('maillists') + 1, 'staff find it right under the lists'
    for old in OLD_WORDS:
        assert old not in json.dumps([b['value'] for b in content.CONTENT_BLOCKS]), old


def test_every_join_button_on_every_page_reads_the_one_label(app):
    """The crawl: with a list added, every join button on every page says the same words."""
    add_mailing_list(app)               # the fixture row still carries button words of its own; they are not read
    assert MAILING_LIST_ROW['button'] == 'Join the community group'
    client = app.test_client()
    pages = _crawl(client, _start(app, client))
    assert len(pages) >= 25, sorted(pages)
    found: dict[str, list[str]] = {}
    for path, body in pages.items():
        if '<html' not in body[:300].lower():
            continue
        for old in OLD_WORDS:
            assert old not in body, f'{path} still says "{old}"'
        buttons = _join_buttons(body)
        if buttons:
            found[path] = buttons
        for words in buttons:
            assert words == LABEL, f'{path}: a join button reads "{words}"'
    # the five places, by the markup only each of them prints
    assert len(found['/']) == 2, 'Home: the band button and the footer copy (hidden by home.css while the band shows)'
    assert len(found['/volunteer']) == 2 and 'join-card' in pages['/volunteer']
    assert len(found['/calendar']) == 2 and 'cal-join' in pages['/calendar']
    assert len(found['/calgames']) == 2 and 'calgames-reg-join-link' in pages['/calgames']
    assert found['/contact'] == [LABEL] and found['/privacy'] == [LABEL], 'the footer button on every other page'
    assert len(found) >= 20, 'the footer carries the button across the site'
    # the list's own name is the title of its card, where a list is named as a list
    assert f'<h3 class="card-title">{MAILING_LIST_ROW["label"]}</h3>' in pages['/volunteer']


def test_staff_change_the_wording_once_for_every_button(app):
    from app import cms_store
    add_mailing_list(app)
    with app.app_context():
        cms_store.save_block('layout_footer_join', 'Get WRRF email', None)
    client = app.test_client()
    for path in ('/', '/volunteer', '/calendar', '/calgames', '/contact'):
        body = client.get(path).get_data(as_text=True)
        buttons = _join_buttons(body)
        assert buttons and set(buttons) == {'Get WRRF email'}, (path, buttons)
        assert LABEL not in body, path


def test_several_lists_keep_their_names_as_titles_and_one_button_label(app):
    from app import cms_store
    rows = [dict(MAILING_LIST_ROW, label='WRRF News', join_url='https://groups.google.com/g/example-news'),
            dict(MAILING_LIST_ROW, label='WRRF Volunteers', join_url='https://groups.google.com/g/example-volunteers')]
    with app.app_context():
        cms_store.save_list('maillists', rows, None)
        stored = json.loads(cms_store.db.scalar("SELECT value FROM content_blocks WHERE key = 'maillists'"))
    assert all('button' not in r for r in stored), 'a saved row keeps no button text'
    band = _band(app.test_client().get('/').get_data(as_text=True))
    assert '<h3 class="card-title">WRRF News</h3>' in band and '<h3 class="card-title">WRRF Volunteers</h3>' in band
    assert [_visible(m) for m in JOIN_LINK.findall(band)] == [LABEL, LABEL]


def test_join_label_helper_never_returns_an_empty_name(app):
    from app import cms_store
    from app.routes import lists
    with app.test_request_context('/'):
        assert lists.join_label() == LABEL
    with app.app_context():
        cms_store.save_block('layout_footer_join', '   ', None)
    with app.test_request_context('/'):
        assert lists.join_label() == LABEL, 'a blank block falls back to the shipped words'
    add_mailing_list(app)
    html = app.test_client().get('/calendar').get_data(as_text=True)
    assert 'footer-join' not in html, 'blank still hides the footer button, as the hint says'
    assert [w for w in _join_buttons(html)] == [LABEL], 'the Calendar button keeps its name'


def test_a_database_with_the_example_row_and_its_old_button_text_follows(make_app):
    """The row that shipped before the one label (no link, button text "Join the community group") moves to the
    current example row at boot, even where a staff save stored it unchanged."""
    from app import content, db
    from app.migrations import run_all
    old = [{'label': 'WRRF Community Group', 'description': 'Event dates and registration news from WRRF.',
            'group_address': '', 'join_url': '', 'audience': 'Open to everyone',
            'show_on': 'home, volunteer, footer, calendar, CalGames', 'button': 'Join the community group'}]
    assert json.dumps(old) in content.SUPERSEDED['maillists']
    app = make_app()
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [json.dumps(old), 'maillists'])
        run_all(db.get_db())
        row = db.get("SELECT value, updated_by FROM content_blocks WHERE key = 'maillists'")
        label = db.get("SELECT label, page FROM content_blocks WHERE key = 'layout_footer_join'")
    assert json.loads(row['value']) == content.LISTS['maillists'] and row['updated_by'] is None
    assert label['label'] == content.BY_KEY['layout_footer_join']['label'] and label['page'] == 'Global'
