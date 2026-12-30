"""Staff area leftovers (owner: "Fix any leftover issues"): the findings of the last independent recheck that were
still open, and what the staff re-read of every page found. One test holds each fix in place.

RC1-06  a message sent without a subject showed its topic twice (the public form stores the topic as the subject)
RC1-11  an open photo editor stood beside a small picture and left about 700px blank under it
"""
from __future__ import annotations

import re
from pathlib import Path

from cms_support import admin_client, file, png_bytes, post, text
from conftest import CSRF_RE

ROOT = Path(__file__).resolve().parent.parent
STAFF_CSS = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'staff.css').read_text(encoding='utf-8')
TPL = ROOT / 'app' / 'templates' / 'admin'


def _css() -> str:
    return re.sub(r'/\*.*?\*/', '', STAFF_CSS, flags=re.S)


def _rule(selector: str) -> str:
    """Declarations of every rule in staff.css whose selector is exactly `selector`."""
    found = [body for sel, body in ((' '.join(m.group(1).split()), m.group(2))
                                    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', _css())) if sel == selector]
    assert found, f'no rule for {selector}'
    return ' '.join(found)


def _message(app, **kw) -> int:
    from app import db
    row = {'name': 'Pat Sender', 'email': 'pat@example.test', 'team': '', 'topic': 'Sponsorship', 'subject': 'Hello',
           'message': 'A message.', 'is_read': 0, 'is_archived': 0}
    row.update(kw)
    with app.app_context():
        cur = db.run('INSERT INTO contact_messages (name, email, team, topic, subject, message, ip, user_agent, is_read, '
                     'is_archived, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                     [row['name'], row['email'], row['team'], row['topic'], row['subject'], row['message'], '127.0.0.1',
                      'test', row['is_read'], row['is_archived'], db.now_iso()])
        return cur.lastrowid


# ------------------------------------------------------------------------------------------------ RC1-06
def test_rc106_message_sent_through_the_form_without_a_subject_shows_its_topic_once(app):
    """The real path: the public form stores the topic as the subject when the subject box is empty, so the stored
    subject is never blank. The inbox card then read "Sponsorship" beside the chip "Sponsorship"."""
    from app import db
    from app.content_store import get_lists
    visitor = app.test_client()
    page = visitor.get('/contact').get_data(as_text=True)
    with app.app_context():
        topic = next(t['label'] for t in get_lists().get('contact_form_topics', []) if t.get('label'))
    r = visitor.post('/contact', data={'_csrf': CSRF_RE.search(page).group(1), 'form': 'contact', 'name': 'Dana Whitfield',
                                       'email': 'dana@example.test', 'team': '', 'topic': topic, 'subject': '',
                                       'message': 'Who should we speak with?', 'leave_blank': ''})
    assert r.status_code in (200, 302)
    with app.app_context():
        row = db.get('SELECT subject, topic FROM contact_messages ORDER BY id DESC LIMIT 1')
    assert row and row['subject'] == topic == row['topic'], 'the form still stores the topic as the subject'
    html = text(admin_client(app).get('/staff/messages'))
    card = html.split('class="admin-message', 1)[1].split('</article>', 1)[0]
    assert '<h2 class="admin-panel-title h4 is-untitled">No subject</h2>' in card
    assert card.count(f'>{topic}<') == 1, 'the topic is named once, by its chip'


def test_rc106_typed_subject_rules(app):
    from app.routes.admin_messages import typed_subject
    assert typed_subject({'subject': 'Sponsorship', 'topic': 'Sponsorship'}) == ''
    assert typed_subject({'subject': ' sponsorship ', 'topic': 'Sponsorship'}) == ''          # case and spaces
    assert typed_subject({'subject': 'Website message', 'topic': ''}) == ''                   # the form's fallback
    assert typed_subject({'subject': '', 'topic': 'Sponsorship'}) == ''
    assert typed_subject({'subject': None, 'topic': None}) == ''
    # a subject the sender typed stays, also when it mentions the topic
    assert typed_subject({'subject': 'Sponsorship for 2027', 'topic': 'Sponsorship'}) == 'Sponsorship for 2027'
    assert typed_subject({'subject': 'Volunteer interest', 'topic': 'CalGames'}) == 'Volunteer interest'
    _message(app, subject='Parking at the venue', topic='General question')
    html = text(admin_client(app).get('/staff/messages'))
    assert '<h2 class="admin-panel-title h4">Parking at the venue</h2>' in html
    # a reply still gets a useful subject line
    assert 'subject=Re%3A%20Parking%20at%20the%20venue' in html


def test_rc106_dashboard_names_a_message_once(app):
    _message(app, subject='Sponsorship', topic='Sponsorship')
    _message(app, subject='', topic='')
    html = text(admin_client(app).get('/staff'))
    feed = html.split('Recent Messages', 1)[1].split('</section>', 1)[0]
    assert feed.count('>Sponsorship<') == 1
    assert '<strong>No subject</strong>' in feed and '(no subject)' not in feed


# ------------------------------------------------------------------------------------------------ RC1-11
def test_rc111_open_photo_editor_is_a_row_with_the_form_under_it(app):
    ac = admin_client(app)
    assert post(ac, '/staff/photos', {'alt': 'Robots on the field', 'section': 'calgames', 'active': 'on',
                                      'release_confirmed': 'on'}, {'image_file': file(png_bytes(), 'a.png')},
                page='/staff/photos').status_code == 302
    page = text(ac.get('/staff/photos'))
    card = page.split('class="admin-thumb', 1)[1].split('</li>', 1)[0]
    # the fields and the Media Release box share one wrapper inside the edit form, so they can share a row
    form = card.split('class="form admin-inline-form"', 1)[1]
    wrap = form.split('<div class="admin-photo-edit">', 1)[1]
    assert 'class="admin-field-grid admin-field-grid--2"' in wrap and 'admin-release' in wrap
    assert form.index('name="sort"') < form.index('admin-photo-edit') < form.index('class="btn-row"')
    css = _css()
    opened = '.admin-thumb:has(> .admin-inline-form:not([hidden]))'
    # the open card is a row (picture, caption and chips, actions at the end); the form takes the whole next row
    assert f'{opened} {{ grid-template-columns: minmax(0, 15rem) minmax(0, 1fr) auto;' in css
    assert 'grid-area: 4 / 1 / 5 / -1' in _rule(f'{opened} > .admin-inline-form')
    assert 'grid-area: 1 / 3 / 4 / 4' in _rule(f'{opened} > .admin-row-actions')
    assert f'{opened} > .admin-inline-form {{ grid-column: 2;' not in css, 'the form no longer stands beside the picture'
    # fields beside the Media Release box when the form itself is wide enough (a container query, not the screen)
    assert re.search(r'@container \(min-width: 52rem\) \{\s*\.admin-thumb > \.admin-inline-form > \.admin-photo-edit '
                     r'\{ display: grid; grid-template-columns: minmax\(0, 1\.5fr\) minmax\(0, 1fr\);', css)
    assert 'container-type: inline-size' in _rule(':is(.admin-doc-row, .admin-folder, .admin-thumb) > .admin-inline-form')


def test_rc111_photo_forms_follow_their_own_width_not_the_screen():
    css = _css()
    # the add form: fields beside the Media Release box from 52rem of its own width (it has that room beside the
    # sidebar at 1280 and 1440px, where it used to stack and stand 1,070px tall)
    assert 'container-type: inline-size' in _rule('.admin-photo-form')
    assert re.search(r'@container \(min-width: 52rem\) \{\s*\.admin-photo-form > \.admin-panel-body \{ display: grid;', css)
    assert not re.search(r'@media \(min-width: 1536px\) \{\s*\.admin-photo-form', css)
    # a narrow edit form (beside the sidebar at 1024px) pairs its short fields from 30rem
    assert ('@container (min-width: 30rem) and (max-width: 34rem) { .admin-thumb > .admin-inline-form .admin-field-grid '
            '{ grid-template-columns: repeat(2, minmax(0, 1fr)); } }') in css
    # while a photo is edited the groups stack, so the open form has the whole width on very wide screens
    # (the groups are a tile row on the fluid engine now, so "stack" is a ceiling of one column, not a grid template)
    stacked = '.admin-photo-groups:has(.admin-inline-form:not([hidden]))'
    assert '--tile-max-cols: 1' in _rule(stacked)
    assert not re.search(r'@media[^{]*\{\s*\.admin-photo-groups', css), 'no screen step lays the photo groups out'
    # the release text fills its box: tile rule R3 (tests/test_staff_tiles.py) replaced its 88ch cap
    assert 'max-inline-size' not in _rule('.admin-release > .caption')


# ------------------------------------------------------------------------------------------------ FVSC-19
def test_fvsc19_message_box_runs_to_the_card_edge_and_keeps_the_measure():
    """The tinted message box stopped at 80ch and left a blank strip between itself and the card's edge (140px at
    1440px, 480px at 2560px). The box now fills its column. Its end padding then held the text at 80 characters,
    which broke lines with a third of the box empty (tile rule R3, the fluid tiles package): the text now fills the
    box, so no rule in staff.css narrows it."""
    for m in re.finditer(r'([^{}]*\.admin-message-text[^{}]*)\{([^{}]*)\}', _css()):
        assert not re.search(r'max-inline-size|max-width|padding-inline-end|\d+ch', m.group(2)), m.group(1)
    body = _rule('.admin-message .admin-panel-body')
    assert 'grid-template-columns: clamp(16rem, 24%, 30rem) minmax(0, 1fr)' in body


# ------------------------------------------------------------------------------------------------ the re-read
def test_reading_measures_on_wide_screens():
    # page-head captions and notes ran 145 to 174 characters a line at 1920 and 2560px
    assert 'max-inline-size: 88ch' in _rule('.admin-head-main > :is(.caption, .admin-note)')
    # a hint under a full-width field sits in a panel (a tile): it fills the field's width. Tile rule R3
    # (tests/test_staff_tiles.py) replaced its 88ch cap, which broke the line before the box ended.
    assert '.field--full > .field-hint' not in _css()


def test_small_links_are_24px_targets_on_mouse_screens():
    # "View on the site" measured 23px beside the People tables, Preview and Switch it on 22px on the dashboard
    assert 'min-height: 24px' in _rule('.admin-panel-tools .link-arrow')
    assert 'min-height: 24px' in _rule('.admin-hidden-actions a')


def test_custom_pages_empty_state_is_compact_like_its_siblings(app):
    html = text(admin_client(app).get('/staff/pages'))
    assert '<div class="empty empty--compact admin-empty"><p class="empty-title">No custom pages yet.</p>' in html


def test_temporary_password_sign_in_lands_on_the_page_without_a_repeated_notice(app):
    """The choose-password page is headed "Choose your own password to continue". A notice with the same words
    came with it after sign-in and, on a phone, covered the form's fields for its first seconds. The notice stays
    for the case it is news: opening another staff page before the password is changed."""
    from app import db
    from app.security import hash_password
    from conftest import do_login
    with app.app_context():
        db.run('INSERT INTO users (email, name, password_hash, role, active, must_change_password, created_at, session_version) '
               'VALUES (?,?,?,?,1,1,?,0)', ['temp@example.test', 'Tina Temporary', hash_password('Temp-Password-Long-7', 4),
                                           'editor', db.now_iso()])
    c = app.test_client()
    r = do_login(c, 'temp@example.test', 'Temp-Password-Long-7')
    assert r.status_code == 302 and r.headers['Location'].endswith('/staff/account')
    landing = text(c.get('/staff/account'))
    assert 'Choose your own password to continue' in landing
    assert 'Choose a new password before continuing.' not in landing
    # another staff page is still closed, and says why
    r = c.get('/staff/events')
    assert r.status_code == 302 and r.headers['Location'].endswith('/staff/account')
    assert 'Choose a new password before continuing.' in text(c.get('/staff/account'))


def test_document_row_chips_follow_a_long_title_instead_of_stacking_beside_it(app):
    """At 1280px a long title was held to 62% of the row: it broke over three short lines and its two chips stacked
    beside it, 2px short of fitting. The title now takes what it needs and the chips wrap under it as one row."""
    css = _css()
    wide = css.split('@container (min-width: 52rem) {\n  .admin-doc-row {', 1)[1].split('\n}', 1)[0]
    assert '.admin-doc-row .doc-body { display: flex; flex-wrap: wrap;' in wide
    assert '.admin-doc-row .doc-title { order: 1; flex: 0 1 auto;' in wide
    assert '.admin-doc-row .admin-chips { order: 2; flex: none;' in wide
    assert '.admin-doc-row .doc-meta { order: 3; flex: 1 1 100%;' in wide
    assert 'fit-content(62%)' not in css
    # a date in a row's details never breaks in two ("November 13," then "2026")
    ac = admin_client(app)
    pdf = b'%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n'
    assert post(ac, '/staff/documents', {'title': 'Bylaws', 'visibility': 'public', 'status': 'reference'},
                {'file': file(pdf, 'bylaws.pdf')}, page='/staff/documents').status_code == 302
    assert post(ac, '/staff/pages', {'title': 'Sponsor Thank-You', 'published': 'on', 'body': '<p>Thanks.</p>', 'sort': '0'},
                page='/staff/pages/new').status_code == 302
    stamp = r'<time class="admin-stamp" datetime="[^"]+"><span>[A-Z][a-z]+ \d{1,2}, \d{4}</span></time>'
    assert re.search(r'uploaded ' + stamp, text(ac.get('/staff/documents')))
    assert re.search(r'Edited ' + stamp, text(ac.get('/staff/pages')))
    assert 'white-space: nowrap' in _rule('.admin-stamp > span')


# ------------------------------------------------------------------------------------------------ RC2-06
def test_rc206_not_published_banner_keeps_a_reading_measure_on_wide_screens():
    """The callout's text fills the callout: tile rule R3 (tests/test_staff_tiles.py) replaced the 88ch cap on its
    paragraphs and switch rows, which broke every line before the box ended. What keeps the lines readable on a wide
    screen is the list: its switches sit two to a row as soon as the box holds two columns of 72ch."""
    assert '.admin-hidden-banner > p' not in _css()
    # where two columns each hold the longest switch on one line, the switches sit two to a row instead of one short
    # link per line beside an empty half of the box; the list never makes a column narrower than 72ch. The box's own
    # width decides: the rule stands outside any media query (it used to wait for a 1920px screen).
    assert ('display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 72ch), 1fr)); column-gap: var(--space-7);'
            in _rule('.admin-hidden-banner > ul'))
    assert not re.search(r'@media[^{]*\{\s*\.admin-hidden-banner > ul', _css())
    # the box itself still follows the page's right edge
    assert not re.search(r'\.admin-hidden-banner \{[^}]*max-(?:inline-size|width)', _css())
    banner =(TPL / 'content.html').read_text(encoding='utf-8').split('id="not-published"', 1)[1].split('</div>', 1)[0]
    assert banner.count('<ul>') == 1 and '<p>' in banner, 'the capped parts are direct children of the callout'


# ------------------------------------------------------------------------------------------------ RC2-07
def _opens_links(app, admin) -> dict[str, str]:
    """Every "Opens:" preview in the content editor: block key -> address, over every group and every page tab."""
    from app import cms_store, content
    from app.routes import admin_content
    found: dict[str, str] = {}
    for page in content.pages():
        tabs = [None] + [cms_store.slugify(name) for name, _url, _p in admin_content.SUBPAGES.get(page, [])[1:]]
        for tab in tabs:
            url = '/staff/content?group=' + cms_store.slugify(page) + (f'&sub={tab}' if tab else '')
            for block in text(admin.get(url)).split('id="block-')[1:]:
                m = re.search(r'class="caption admin-opens">Opens: <a href="([^"]+)"', block)
                if m:
                    found[block.split('"', 1)[0]] = m.group(1).replace('&amp;', '&')
    return found


def test_rc207_an_anchor_only_link_previews_on_the_page_its_block_shows_on(app):
    """"#ways" is the Sponsor page's button, but its block lives in the Contact group, so the preview opened
    /contact#ways: no such place, and staff landed at the top of Contact."""
    from app import content
    assert content.DEFAULTS['sponsor_head_url'] == '#ways', 'the case under test: an anchor on the Sponsor page'
    admin = admin_client(app)
    links = _opens_links(app, admin)
    assert links['sponsor_head_url'] == '/contact/sponsor#ways'
    assert links['home_hero_primary_url'] == '/#next'        # a group with one page still previews on that page
    # every preview that names a place on a page of this site lands on something that is there
    checked = 0
    for key, href in sorted(links.items()):
        if not href.startswith('/') or '#' not in href:
            continue
        path, anchor = href.split('#', 1)
        r = admin.get(path)
        assert r.status_code == 200, f'{key}: {href} answers {r.status_code}'
        assert re.search(r'\bid="%s"' % re.escape(anchor), text(r)), f'{key}: nothing on {path} has the id "{anchor}"'
        checked += 1
    assert checked >= 9, 'the anchor-only defaults and the links with a path and an anchor were all followed'


def test_rc207_block_pages_name_real_pages_and_real_blocks(app):
    from app import content
    from app.routes import admin_content
    adapter = app.url_map.bind('localhost')
    for group, entries in admin_content.BLOCK_PAGES.items():
        keys = [b['key'] for b in content.CONTENT_BLOCKS if b['page'] == group]
        assert keys, f'{group} is not a content group'
        for prefixes, url in entries:
            adapter.match(url, method='GET')                                     # raises when the page is gone
            assert any(k.startswith(prefixes) for k in keys), f'no {group} block starts with {prefixes}'
    cases = {('Contact', 'sponsor_head_url'): '/contact/sponsor', ('Contact', 'donate_other_url'): '/donate',
             ('Contact', 'onepager_qr_path'): '/sponsor/one-pager',
             ('Contact', 'meta_sponsor_one_pager_title'): '/sponsor/one-pager',
             ('Contact', 'meta_sponsor_title'): '/contact/sponsor', ('Contact', 'contact_sponsor_url'): '/contact',
             ('About', 'safety_conduct_url'): '/safety', ('About', 'records_title'): '/records',
             ('About', 'about_policies_url'): '/about', ('About', 'board_empty_url'): '/board',
             ('Privacy', 'accessibility_venue_url'): '/accessibility', ('Privacy', 'privacy_cta_button_url'): '/privacy',
             ('Volunteer', 'flyer_qr_path'): '/volunteer/flyer', ('Volunteer', 'volunteer_hero_cta_url'): '/volunteer',
             ('CalGames', 'calgames_2026_video_url'): '/calgames/2026', ('Home', 'home_hero_primary_url'): '/'}
    for (group, key), url in cases.items():
        assert key in content.BY_KEY and content.BY_KEY[key]['page'] == group, f'{key} is no longer a {group} block'
        row = {'page': group, 'key': key}
        assert admin_content.block_page_url(row) == url, key
        assert admin_content._opens('#top', row) == url + '#top'
        # a value that is more than an anchor is previewed as written
        assert admin_content._opens('/contact?topic=sponsor#message', row) == '/contact?topic=sponsor#message'
        assert admin_content._opens('https://example.org/a#b', row) == 'https://example.org/a#b'


def test_rc207_a_saved_anchor_on_the_donate_page_previews_there(app):
    """An existing database follows without a migration: the preview is worked out from the block, not stored."""
    from app import cms_store
    with app.app_context():
        assert cms_store.save_block('donate_other_url', '#give', None) == '#give'
    page = text(admin_client(app).get('/staff/content?group=contact'))
    block = page.split('id="block-donate_other_url"', 1)[1].split('class="admin-block-foot"', 1)[0]
    assert 'Opens: <a href="/donate#give"' in block and '/contact#give' not in block
