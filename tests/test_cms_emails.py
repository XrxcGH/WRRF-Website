"""The one email switch ('emails_live', Global group, default off).

Owner, 2026-11-11: no WRRF address is live yet; every address is a proposal while WRRF moves to Google Workspace.
While the switch is off no public page carries a mailto: link: addresses print as plain text and every email button
leads to the Contact form (with the matching topic picked). Switched on, the links come back.
"""
from __future__ import annotations

import re

import pytest

from cms_support import admin_client

EXTRA_PAGES = ['/', '/about', '/board', '/interns', '/contact', '/privacy', '/volunteer', '/calgames', '/conference',
               '/resources', '/calendar', '/merch', '/search?q=calgames', '/accessibility', '/safety']


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def _public_paths(client) -> list[str]:
    xml = client.get('/sitemap.xml').get_data(as_text=True)
    paths = [re.sub(r'^https?://[^/]+', '', u) or '/' for u in re.findall(r'<loc>([^<]+)</loc>', xml)]
    return list(dict.fromkeys(paths + EXTRA_PAGES))


def _seed_person_with_email(app):
    from app import db
    with app.app_context():
        db.run("INSERT INTO people (name, role, bio, email, kind, active, sort) "
               "VALUES ('Pat Board', 'Treasurer', '', 'treasurer@wrrf.org', 'board', 1, 0)")
        from app import cms_store
        cms_store.invalidate()


def _contact_rich(app):
    """A formatted block with a mailto: link typed into it, like the privacy table."""
    from app import cms_store, content
    key = next((b['key'] for b in content.CONTENT_BLOCKS if b['type'] == 'html' and b['key'] == 'calgames_rules'), None)
    if key:
        with app.app_context():
            cms_store.save_block(key, '<p>Write to <a href="mailto:calgames@wrrf.org">calgames@wrrf.org</a> today.</p>', None)
    return key


def test_switch_is_declared_off_in_global_with_a_clear_label():
    from app import content
    b = content.BY_KEY['emails_live']
    assert b['type'] == 'toggle' and b['value'] == 'off' and b['page'] == 'Global'
    assert b['label'].endswith('WRRF email addresses are live')
    assert 'Google Workspace' in b['hint'] and 'contact form' in b['hint']
    for key in ('emails_pending_note', 'emails_form_button'):
        assert content.DEFAULTS[key]


def test_off_no_mailto_anywhere_on_any_public_page(app):
    _seed_person_with_email(app)
    _contact_rich(app)
    client = app.test_client()
    checked = 0
    for path in _public_paths(client):
        r = client.get(path)
        if r.status_code != 200 or 'text/html' not in (r.headers.get('Content-Type') or ''):
            continue
        html = r.get_data(as_text=True)
        assert 'mailto:' not in html.lower(), path
        checked += 1
    assert checked >= 12


def test_off_addresses_are_plain_text_and_buttons_open_the_contact_form(app):
    _seed_person_with_email(app)
    client = app.test_client()
    contact = client.get('/contact').get_data(as_text=True)
    assert '<span class="email-pending contact-method-email">calgames@wrrf.org</span>' in contact
    from app import content
    assert content.DEFAULTS['emails_pending_note'] in contact
    # the press button is labeled 'Media inquiries' (not the address) and leads to the form with the press topic picked
    assert re.search(r'href="/contact\?topic=press#message">.*?Media inquiries</a>', contact, re.S)
    assert 'media@wrrf.org' not in contact
    # footer: the address is not live, so the link row offers the contact form instead of a mail link
    footer = contact.split('<footer', 1)[1]
    assert 'data-copy="info@wrrf.org"' not in footer and 'href="/contact"' in footer
    board = client.get('/board').get_data(as_text=True)
    if 'treasurer@wrrf.org' in board:
        assert '<span class="email-pending person-contact">treasurer@wrrf.org</span>' in board


def test_off_rich_text_and_link_blocks_follow_the_switch(app):
    key = _contact_rich(app)
    if not key:
        pytest.skip('calgames_rules block not present')
    with app.test_request_context('/'):
        from app.views import rich, url_ok
        html = str(rich('<p>Write to <a href="mailto:calgames@wrrf.org">us</a>.</p>'))
        assert 'mailto:' not in html and '<span class="email-pending">us</span>' in html
        assert url_ok('mailto:calgames@wrrf.org') == '/contact?topic=calgames#message'
        assert url_ok('mailto:nobody@example.org') == '/contact#message'
        assert url_ok('https://wrrf.org/x') == 'https://wrrf.org/x'


def test_mailto_filter_picks_the_matching_topic(app):
    with app.test_request_context('/'):
        from app.views import contact_form_url, mailto
        assert mailto('volunteers@wrrf.org') == '/contact?topic=volunteer#message'
        assert mailto('registration@wrrf.org') == '/contact?topic=registration#message'
        assert mailto('info@wrrf.org') == '/contact?topic=general#message'
        assert mailto('not an address') == ''
        assert contact_form_url('') == '/contact#message'


def test_on_links_come_back(app):
    _seed_person_with_email(app)
    _contact_rich(app)
    _set(app, 'emails_live', 'on')
    client = app.test_client()
    contact = client.get('/contact').get_data(as_text=True)
    assert 'href="mailto:calgames@wrrf.org"' in contact and 'href="mailto:media@wrrf.org"' in contact
    from app import content
    assert content.DEFAULTS['emails_pending_note'] not in contact
    assert 'href="mailto:info@wrrf.org"' in contact.split('<footer', 1)[1]
    with app.test_request_context('/'):
        from app.views import mailto, rich, url_ok
        assert mailto('volunteers@wrrf.org', 'Hello') == 'mailto:volunteers@wrrf.org?subject=Hello'
        assert 'href="mailto:calgames@wrrf.org"' in str(rich('<a href="mailto:calgames@wrrf.org">x</a>'))
        assert url_ok('mailto:calgames@wrrf.org') == 'mailto:calgames@wrrf.org'
    board = client.get('/board').get_data(as_text=True)
    if 'treasurer@wrrf.org' in board:
        assert 'href="mailto:treasurer@wrrf.org"' in board


def test_staff_see_the_one_switch_explained_in_website_content(app):
    ac = admin_client(app)
    html = ac.get('/staff/content?group=global').get_data(as_text=True)
    assert 'admin-hidden-banner' in html and 'One switch for every WRRF email address.' in html
    assert '#block-emails_live' in html
    _set(app, 'emails_live', 'on')
    html = ac.get('/staff/content?group=global').get_data(as_text=True)
    assert 'One switch for every WRRF email address.' not in html


def test_templates_build_no_mailto_by_hand():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / 'app' / 'templates'
    offenders = [p.relative_to(root).as_posix() for p in root.rglob('*.html')
                 if not p.relative_to(root).as_posix().startswith('admin/') and 'mailto:' in p.read_text(encoding='utf-8')]
    assert not offenders, offenders
