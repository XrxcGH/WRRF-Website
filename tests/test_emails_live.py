"""WRRF addresses are proposals (owner, 2026-11-11): the privacy policy, the board, and the Contact page.

No WRRF address is live while WRRF moves to Google Workspace, so with 'emails_live' off (the default) no public page has
a mailto: link and no page shows a personal address (first.last@wrrf.org); every address comes from its one Global
block. /privacy fills [email:<block>] placeholders from those blocks (the safety one through 'safety_address_live'),
/board shows a single-word role address only once addresses are live, and migration 130 clears personal addresses the
staff never typed. Switched on, the mail links come back.
"""
from __future__ import annotations

import re
from importlib import import_module

import pytest

from page_support import main_html, visible_text

PERSONAL = re.compile(r"\b[a-z][a-z'-]*\.[a-z][a-z'-]*@wrrf\.org\b", re.I)
EXTRA_PAGES = ['/', '/about', '/board', '/interns', '/contact', '/contact/sponsor', '/privacy', '/safety',
               '/accessibility', '/volunteer', '/calgames', '/conference', '/resources', '/calendar', '/merch',
               '/search?q=board']
ADDRESS_BLOCKS = ('contact_email', 'contact_calgames_email', 'contact_registration_email', 'contact_volunteer_email',
                  'contact_conference_email', 'contact_sponsor_email', 'contact_media_email', 'contact_safety_email',
                  'contact_grants_email')


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def _get(client, path):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


def _add_people(app):
    """A director with a personal address typed by staff (it must still never show) and one with a role address."""
    from app import cms_store, db
    with app.app_context():
        db.run("INSERT INTO people (kind, name, role, bio, email, is_lead, sort, active, updated_by) "
               "VALUES ('board', 'Dana Rivera', 'Director', '', 'dana.rivera@wrrf.org', 0, 20, 1, 1)")
        db.run("INSERT INTO people (kind, name, role, bio, email, is_lead, sort, active, updated_by) "
               "VALUES ('board', 'Sam Okafor', 'Director', '', 'outreach@wrrf.org', 0, 21, 1, 1)")
        cms_store.invalidate()


def _public_paths(client):
    xml = client.get('/sitemap.xml').get_data(as_text=True)
    paths = [re.sub(r'^https?://[^/]+', '', u) or '/' for u in re.findall(r'<loc>([^<]+)</loc>', xml)]
    return list(dict.fromkeys(paths + EXTRA_PAGES))


def _privacy_policy(html):
    main = main_html(html)
    return main[main.index('id="policy"'):]


# ------------------------------------------------------------------ every public page, switch off and on
def test_off_no_mailto_and_no_personal_address_on_any_public_page(app):
    _add_people(app)
    client = app.test_client()
    checked = 0
    for path in _public_paths(client):
        r = client.get(path)
        if r.status_code != 200 or 'text/html' not in (r.headers.get('Content-Type') or ''):
            continue
        html = r.get_data(as_text=True)
        assert 'mailto:' not in html.lower(), path
        assert not PERSONAL.search(html), (path, PERSONAL.search(html).group(0))
        checked += 1
    assert checked >= 15


def test_on_links_are_present_and_personal_addresses_still_never_show(app):
    _add_people(app)
    _set(app, 'emails_live', 'on')
    client = app.test_client()
    for path in _public_paths(client):
        r = client.get(path)
        if r.status_code == 200 and 'text/html' in (r.headers.get('Content-Type') or ''):
            assert not PERSONAL.search(r.get_data(as_text=True)), path
    assert 'href="mailto:info@wrrf.org"' in _privacy_policy(_get(client, '/privacy'))
    assert 'href="mailto:media@wrrf.org"' in main_html(_get(client, '/contact'))
    assert 'href="mailto:president@wrrf.org"' in main_html(_get(client, '/board'))


# ------------------------------------------------------------------ the addresses themselves
def test_every_address_is_one_global_single_word_proposal():
    from app import content
    for key in ADDRESS_BLOCKS:
        b = content.BY_KEY[key]
        assert b['page'] == 'Global', key
        assert 'proposed address (not live yet)' in b['label'], key
        local, _, domain = b['value'].partition('@')
        assert domain == 'wrrf.org' and re.fullmatch(r'[a-z]+', local), (key, b['value'])


def test_the_privacy_policy_types_no_address():
    from app import content
    for row in content.LISTS['privacy_sections']:
        assert '@' not in row['body'] and 'mailto' not in row['body'], row['slug']
    bodies = ' '.join(r['body'] for r in content.LISTS['privacy_sections'])
    assert '[email:contact_email]' in bodies and '[email:contact_media_email]' in bodies
    assert '[safety-email]' in bodies and '[safety-note]' in bodies


# ------------------------------------------------------------------ /privacy
def test_privacy_off_shows_block_addresses_as_text_with_one_form_button(client):
    from app import content
    html = _get(client, '/privacy')
    policy = _privacy_policy(html)
    assert 'mailto:' not in html.lower()
    assert '<span class="email-pending">info@wrrf.org</span>' in policy
    assert '<span class="email-pending">media@wrrf.org</span>' in policy
    assert 'safety@wrrf.org' not in html   # the dedicated safety address is not live
    assert content.DEFAULTS['safety_address_pending_form'] in visible_text(policy)
    note = policy[policy.index('privacy-email-note'):policy.index('privacy-sections')]
    assert content.DEFAULTS['privacy_emails_note'] in note
    assert 'href="/contact#message"' in note and content.DEFAULTS['emails_form_button'] in note
    assert '[email:' not in html and '[safety-' not in html


def test_privacy_on_links_every_address_and_keeps_safety_behind_its_own_switch(app):
    from app import content
    _set(app, 'emails_live', 'on')
    client = app.test_client()
    policy = _privacy_policy(_get(client, '/privacy'))
    assert 'href="mailto:info@wrrf.org"' in policy and 'href="mailto:media@wrrf.org"' in policy
    assert 'safety@wrrf.org' not in policy
    assert content.DEFAULTS['safety_address_pending'] in visible_text(policy)
    assert 'privacy-email-note' not in policy
    _set(app, 'safety_address_live', 'on')
    policy = _privacy_policy(_get(client, '/privacy'))
    assert 'href="mailto:safety@wrrf.org"' in policy
    assert content.DEFAULTS['safety_address_pending'] not in visible_text(policy)


def test_privacy_follows_the_one_block(app):
    _set(app, 'contact_email', 'hello@wrrf.org')
    _set(app, 'contact_media_email', 'press@wrrf.org')
    policy = _privacy_policy(_get(app.test_client(), '/privacy'))
    assert 'hello@wrrf.org' in policy and 'press@wrrf.org' in policy
    assert 'info@wrrf.org' not in policy and 'media@wrrf.org' not in policy


# ------------------------------------------------------------------ /board
def test_board_off_shows_no_address_and_the_contact_form_button(app):
    _add_people(app)
    board = main_html(_get(app.test_client(), '/board'))
    assert '@wrrf.org' not in board and 'person-contact' not in board
    serve = board[board.index('id="serve"'):]
    assert 'href="/contact#message"' in serve and 'Contact the board' in serve


def test_board_on_shows_role_addresses_as_mail_links_only(app):
    _add_people(app)
    _set(app, 'emails_live', 'on')
    board = main_html(_get(app.test_client(), '/board'))
    assert 'href="mailto:president@wrrf.org"' in board and 'href="mailto:outreach@wrrf.org"' in board
    assert 'dana.rivera' not in board


def test_role_email_rules(app):
    _set(app, 'emails_live', 'on')
    with app.test_request_context('/'):
        from app.views import role_email
        assert role_email('president@wrrf.org', 'Mike Schmit') == 'president@wrrf.org'
        assert role_email('mike.schmit@wrrf.org', 'Mike Schmit') == ''
        assert role_email('mike@wrrf.org', 'Mike Schmit') == ''        # a first name is personal too
        assert role_email('m_schmit@wrrf.org', 'Mike Schmit') == ''
        assert role_email('not an address', 'X') == '' and role_email(None) == ''
    _set(app, 'emails_live', 'off')
    with app.test_request_context('/'):
        from app.views import role_email
        assert role_email('president@wrrf.org', 'Mike Schmit') == ''


# ------------------------------------------------------------------ /contact
def test_contact_off_media_button_and_safety_note_point_at_the_form(client):
    from app import content
    main = main_html(_get(client, '/contact'))
    press = main[main.index('id="press"'):]
    button = re.search(r'<a class="btn btn--purple" href="([^"]+)">(.*?)</a>', press, re.S)
    assert button.group(1) == '/contact?topic=press#message'
    assert visible_text(button.group(2)) == 'Media inquiries'
    assert 'media@wrrf.org' not in press
    safety = main[main.index('id="safety"'):main.index('id="safety"') + 2500]
    assert content.DEFAULTS['safety_address_pending_form'] in safety
    assert content.DEFAULTS['safety_address_pending'] not in safety
    link = re.search(r'<a class="btn btn--outline-purple" href="([^"]+)">(.*?)</a>', safety, re.S)
    assert link.group(1).startswith('/contact') and visible_text(link.group(2)) == content.DEFAULTS['emails_form_button']


def test_contact_on_media_button_is_the_address_and_the_safety_note_names_the_shown_one(app):
    from app import content
    _set(app, 'emails_live', 'on')
    main = main_html(_get(app.test_client(), '/contact'))
    press = main[main.index('id="press"'):]
    assert re.search(r'href="mailto:media@wrrf.org">.*?media@wrrf\.org</a>', press, re.S)
    safety = main[main.index('id="safety"'):main.index('id="safety"') + 2500]
    assert content.DEFAULTS['safety_address_pending'] in safety     # "use this one": the button shows the address
    assert re.search(r'href="mailto:info@wrrf.org">.*?info@wrrf\.org</a>', safety, re.S)


# ------------------------------------------------------------------ migration 130
def test_migration_clears_untouched_personal_addresses_and_logs_them(app):
    from app import db
    run = import_module('app.migrations.130_people_emails').run
    with app.app_context():
        db.run("DELETE FROM people")
        db.run("INSERT INTO people (kind, name, email) VALUES ('board', 'Mike Schmit', 'mike.schmit@wrrf.org')")
        db.run("INSERT INTO people (kind, name, email) VALUES ('board', 'Laura Hall', 'Laura.Hall@WRRF.org')")
        db.run("INSERT INTO people (kind, name, email, updated_by) VALUES ('board', 'Ann Lee', 'ann.lee@wrrf.org', 1)")
        db.run("INSERT INTO people (kind, name, email) VALUES ('board', 'Alvin Cheng', 'secretary@wrrf.org')")
        db.run("INSERT INTO people (kind, name, email) VALUES ('board', 'Pat Doe', 'pat.doe@example.org')")
        before = db.get("SELECT COUNT(*) AS n FROM audit_log WHERE action = 'migration_people_email_cleared'")['n']
        run(db.get_db())
        emails = {r['name']: r['email'] for r in db.all('SELECT name, email FROM people')}
        assert emails == {'Mike Schmit': '', 'Laura Hall': '', 'Ann Lee': 'ann.lee@wrrf.org',
                          'Alvin Cheng': 'secretary@wrrf.org', 'Pat Doe': 'pat.doe@example.org'}
        notes = [r['detail'] for r in db.all("SELECT detail FROM audit_log WHERE action = "
                                             "'migration_people_email_cleared' ORDER BY id")][before:]
        assert len(notes) == 2 and 'mike.schmit@wrrf.org' in notes[0] and 'Laura.Hall@WRRF.org' in notes[1]
        run(db.get_db())   # idempotent
        assert db.get("SELECT COUNT(*) AS n FROM audit_log WHERE action = 'migration_people_email_cleared'")['n'] \
            == before + 2


def test_node_era_database_board_shows_no_personal_address(old_db, make_app):
    app = make_app(seed=False, data=old_db('migrated'))
    from app import db
    with app.app_context():
        assert not db.all("SELECT email FROM people WHERE email LIKE '%.%@wrrf.org' AND updated_by IS NULL")
    _set(app, 'emails_live', 'on')
    board = _get(app.test_client(), '/board')
    assert not PERSONAL.search(board)
