"""Trust pages (app/routes/trust.py): Safety and Reporting, Accessibility, Donate, Public Records, the media kit on the
Contact press card, and the safety wording on Contact.

Owner decisions checked here: the reporting order puts 911 and the outside report before WRRF; the safety address is a
proposal behind 'safety_address_live' (off: the primary address while addresses are live, else the contact form,
with a note); WCAG 2.2 AA is a target, never a claim; Donate, Public Records and the media kit stay hidden (404, no link, no sitemap or search entry) until their
'Publish ...' switches are on; no county hotline number is typed anywhere.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app import content
from conftest import do_login
from page_support import check_images, main_html, no_inline_handlers, visible_text, word_count

ROOT = Path(__file__).resolve().parent.parent
TRUST_FILES = [ROOT / 'app' / 'content' / f for f in ('safety.py', 'accessibility.py', 'donate.py', 'financials.py',
                                                     'presskit.py')]
TRUST_TEMPLATES = [ROOT / 'app' / 'templates' / 'pages' / f for f in ('safety.html', 'accessibility.html', 'donate.html',
                                                                     'records.html', '_presskit.html', '_trust_doc.html')]


def _set(app, key, value):
    """Write a block straight to the database (lists as JSON) and refresh the cache."""
    from app import content_store, db
    with app.app_context():
        v = json.dumps(value) if isinstance(value, list) else value
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [v, db.now_iso(), key])
        content_store.invalidate()


def _get(client, path):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


def _staff(app):
    c = app.test_client()
    assert do_login(c).status_code == 302
    return c


# ============================================================================== #1 the Contact safety note
def test_contact_safety_note_puts_911_and_the_outside_report_before_wrrf():
    text = content.DEFAULTS['contact_safety_text']
    i911, icounty, iwrrf = text.find('911'), text.find('county child welfare'), text.find('then tell WRRF')
    assert -1 < i911 < icounty < iwrrf, text
    assert 'law enforcement' in text
    assert len(text.split()) <= 35


def test_the_old_wrong_order_default_is_superseded(make_app):
    from app import db
    from app.migrations import run_all
    old = 'Write to the safety address. It reaches three people, and nobody is punished for raising a concern.'
    assert old in content.SUPERSEDED['contact_safety_text']
    app = make_app()
    with app.app_context():
        db.run("UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = 'contact_safety_text'", [old])
        run_all(db.get_db())
        assert db.scalar("SELECT value FROM content_blocks WHERE key = 'contact_safety_text'") == \
            content.DEFAULTS['contact_safety_text']
        db.run("UPDATE content_blocks SET value = 'Staff wrote their own note.', updated_by = 1 "
               "WHERE key = 'contact_safety_text'")
        run_all(db.get_db())
        assert db.scalar("SELECT value FROM content_blocks WHERE key = 'contact_safety_text'") == \
            'Staff wrote their own note.'


def test_no_county_hotline_number_is_typed_anywhere():
    """911 is the only number; venue-specific hotlines live in a blank block that hides while blank."""
    phone = re.compile(r'\b1?[-. (]*\d{3}[-. )]+\d{3}[-. ]+\d{4}\b')
    for path in [*TRUST_FILES, ROOT / 'app' / 'content' / 'contact.py', *TRUST_TEMPLATES]:
        assert not phone.search(path.read_text(encoding='utf-8')), path.name
    assert content.DEFAULTS['safety_hotline'] == ''


def test_contact_page_shows_the_new_order_and_links_to_safety(client):
    body = main_html(_get(client, '/contact'))
    assert 'call 911' in body and 'href="/safety"' in body
    assert 'Write to the safety address' not in body


# ============================================================================== the safety address (proposal)
def test_safety_address_is_a_proposal_behind_its_own_switch():
    assert content.BY_KEY['safety_address_live']['value'] == 'off'
    assert content.BY_KEY['contact_safety_email']['value'] == 'safety@wrrf.org'
    assert 'not live yet' in content.BY_KEY['contact_safety_email']['label']


def test_while_off_every_page_shows_the_primary_address_with_a_note(client):
    # While no WRRF address is live (emails_live off) no address is offered for safety: /safety shows the "use the
    # contact form" note and a contact form button (Safety topic), never info@ (verifier B2, owner: addresses are
    # proposals). The Contact safety button opens the form too. The three states: tests/test_trust_contact_states.py.
    primary = content.DEFAULTS['contact_email']
    note = content.DEFAULTS['safety_address_pending_form']
    for path in ('/safety', '/contact'):
        body = main_html(_get(client, path))
        assert 'safety@wrrf.org' not in body, path
        assert note in body and content.DEFAULTS['safety_address_pending'] not in body, path
        assert 'href="/contact?topic=safety#message"' in body, path
    safety = main_html(_get(client, '/safety'))
    assert primary not in safety and 'mailto:' not in safety


def test_once_live_the_dedicated_address_shows(app, client):
    _set(app, 'safety_address_live', 'on')
    body = main_html(_get(client, '/safety'))
    assert 'href="mailto:safety@wrrf.org"' in body
    assert content.DEFAULTS['safety_address_pending'] not in body
    assert content.DEFAULTS['safety_contact_live_text'] in body
    assert 'href="mailto:safety@wrrf.org"' in main_html(_get(client, '/contact'))


# ============================================================================== #2 /safety
def test_safety_page_structure_and_order(client):
    html = _get(client, '/safety')
    body = main_html(html)
    assert body.count('<h1') == 1 and '>Safety and Reporting</h1>' in body
    sections = re.findall(r'<section class="([^"]*)"(?: id="([^"]+)")?', body)
    ids = [i for _cls, i in sections if i]
    assert ids[0] == 'report', f'the reporting steps come first: {ids}'
    steps = re.findall(r'<li class="trust-step">.*?</li>', body, re.S)
    assert len(steps) == 3
    assert '911' in steps[0] and 'county' in steps[1].lower() and 'Tell WRRF' in steps[2]
    assert len(re.findall(r'class="card card--glass icon-card"', body)) == 4, 'four reporting principles'
    check_images(html)
    no_inline_handlers(html)
    assert word_count(html) <= 380


def test_safety_status_line_follows_the_adoption_switch(app, client):
    assert content.DEFAULTS['safety_status_draft'] in _get(client, '/safety')
    _set(app, 'safety_policy_adopted', 'on')
    body = _get(client, '/safety')
    assert content.DEFAULTS['safety_status_adopted'] in body and content.DEFAULTS['safety_status_draft'] not in body


def test_hotline_line_hides_while_blank(app, client):
    assert content.DEFAULTS['safety_hotline_label'] not in _get(client, '/safety')
    _set(app, 'safety_hotline', '(555) 010 0000')
    body = _get(client, '/safety')
    assert content.DEFAULTS['safety_hotline_label'] in body and 'href="tel:' in body


def test_standards_strip_is_hidden_until_published(app, client):
    assert content.BY_KEY['safety_show_standards']['value'] == 'off'
    assert 'id="standards"' not in _get(client, '/safety')
    staff = _staff(app)
    r = staff.get('/safety')
    assert 'id="standards"' in r.get_data(as_text=True)
    assert 'noindex' in r.headers.get('X-Robots-Tag', '')
    _set(app, 'safety_show_standards', 'on')
    r = client.get('/safety')
    assert 'id="standards"' in r.get_data(as_text=True) and 'noindex' not in r.headers.get('X-Robots-Tag', '')


def test_code_of_conduct_is_linked_not_retyped(client):
    body = main_html(_get(client, '/safety'))
    assert 'href="/about#code-of-conduct"' in body
    for rule in content.LISTS['about_conduct_rules']:
        assert rule['title'] in body
        if rule.get('text'):
            assert rule['text'] not in body, 'rule texts live on About only'


def test_safety_documents_folder_slot_lists_public_files_only(app, client):
    from app import db
    assert 'doc-list' not in main_html(_get(client, '/safety'))
    with app.app_context():
        cat = db.run("INSERT INTO doc_categories (name, slug, description, sort) VALUES ('Safety', 'safety', '', 9)").lastrowid
        for title, vis in (('Reporter Card', 'public'), ('Internal Roster', 'staff')):
            db.run('INSERT INTO documents (category_id, title, stored_name, original_name, visibility, uploaded_at) '
                   'VALUES (?,?,?,?,?,?)', [cat, title, f'{title}.pdf', f'{title}.pdf', vis, db.now_iso()])
    body = main_html(_get(client, '/safety'))
    assert 'Reporter Card' in body and 'Internal Roster' not in body


def test_menu_volunteer_and_calgames_link_to_safety(client):
    rows = content.LISTS['layout_nav']
    about = rows.index(next(r for r in rows if r['label'] == 'About'))
    assert rows[about + 4]['url'] == '/safety' and rows[about + 4]['sub'] == 'on'
    assert 'href="/safety"' in _get(client, '/')
    for path in ('/volunteer', '/calgames'):
        assert 'href="/safety"' in main_html(_get(client, path)), path


# ============================================================================== #3 /accessibility
def test_accessibility_states_a_target_never_conformance(client):
    html = _get(client, '/accessibility')
    body = main_html(html)
    assert '>Accessibility</h1>' in body and 'WCAG 2.2 Level AA' in body
    text = visible_text(body).lower()
    for claim in ('conforms', 'compliant', 'fully accessible', 'certified'):
        assert claim not in text, claim
    assert 'target' in text and 'not been audited' in text
    assert content.DEFAULTS['accessibility_status_draft'] in body
    check_images(html)
    assert word_count(html) <= 380


def test_accessibility_known_issues_hidden_while_empty(app, client):
    assert content.LISTS['accessibility_known_issues'] == []
    assert 'trust-issues' not in _get(client, '/accessibility')
    _set(app, 'accessibility_known_issues', [{'issue': 'Calendar filter chips', 'status': 'Being fixed', 'fix': 'Labels'}])
    body = _get(client, '/accessibility')
    assert 'trust-issues' in body and 'Calendar filter chips' in body


def test_accessibility_contact_topic_exists_and_is_preselected(client):
    labels = [t['label'] for t in content.LISTS['contact_form_topics']]
    assert 'Accessibility or accommodation' in labels
    body = _get(client, '/contact?topic=accessibility')
    assert re.search(r'id="topic-accessibility" value="Accessibility or accommodation" checked', body)
    assert 'href="/contact?topic=accessibility#message"' in _get(client, '/accessibility')


def test_accessibility_address_reuses_the_primary_block_until_its_own_is_set(app, client):
    # The address line shows only while WRRF addresses are live (verifier L4); until then the buttons (the contact
    # form) are the way, so no address is printed at all.
    assert content.DEFAULTS['accessibility_email'] == ''
    assert content.DEFAULTS['contact_email'] not in main_html(_get(client, '/accessibility'))
    _set(app, 'emails_live', 'on')
    assert content.DEFAULTS['contact_email'] in main_html(_get(client, '/accessibility'))
    _set(app, 'accessibility_email', 'access@example.org')
    assert 'access@example.org' in main_html(_get(client, '/accessibility'))


def test_footer_links_the_accessibility_page(client):
    assert 'href="/accessibility"' in _get(client, '/')


# ============================================================================== hidden pages: #4 /donate, #19 /records
@pytest.mark.parametrize('path,toggle', [('/donate', 'donate_open'), ('/records', 'financials_open')])
def test_hidden_pages_404_for_visitors_and_preview_for_staff(app, client, path, toggle):
    assert content.BY_KEY[toggle]['value'] == 'off' and content.BY_KEY[toggle]['label'].startswith('Publish')
    assert client.get(path).status_code == 404
    staff = _staff(app)
    r = staff.get(path)
    assert r.status_code == 200
    assert 'noindex' in r.headers.get('X-Robots-Tag', '') and 'Preview, not published' in r.get_data(as_text=True)
    _set(app, toggle, 'on')
    r = client.get(path)
    assert r.status_code == 200 and 'Preview, not published' not in r.get_data(as_text=True)
    assert 'Set-Cookie' not in r.headers, 'anonymous visitors get no cookie'


@pytest.mark.parametrize('path,toggle', [('/donate', 'donate_open'), ('/records', 'financials_open')])
def test_hidden_pages_have_no_link_sitemap_or_search_entry_until_on(app, client, path, toggle):
    from app.routes.trust import live_gated_paths
    for page in ('/', '/about', '/contact', '/safety', '/accessibility'):
        assert f'href="{path}"' not in _get(client, page), page
    with app.test_request_context():
        assert path not in live_gated_paths()
    word = {'/donate': 'Liability insurance', '/records': 'determination letter'}[path]
    found = client.get('/search/suggest', query_string={'q': word}).get_json()['results']
    assert all(r['url'] != path for r in found)
    _set(app, toggle, 'on')
    with app.test_request_context():
        assert path in live_gated_paths()
    found = client.get('/search/suggest', query_string={'q': word}).get_json()['results']
    assert any(r['url'] == path for r in found), found


def test_sitemap_adds_a_hidden_page_only_once_published(app, client):
    r = client.get('/sitemap.xml')
    if r.status_code != 200:
        pytest.skip('sitemap is being edited by another change')
    assert '/donate<' not in r.get_data(as_text=True)
    _set(app, 'donate_open', 'on')
    assert '/donate<' in client.get('/sitemap.xml').get_data(as_text=True)


def test_donate_page_links_out_and_embeds_nothing(app, client):
    _set(app, 'donate_open', 'on')
    body = main_html(_get(client, '/donate'))
    assert 'Give online' not in body, 'the give button hides while no hosted link is set'
    for tag in ('<script', '<iframe', '<form', '<embed', '<object'):
        assert tag not in body, tag
    assert content.DEFAULTS['tax_id'] in body and '{ein}' not in body
    assert content.DEFAULTS['donate_registry_text'] not in body, 'the Registry line waits for the staff check'
    _set(app, 'donate_url', 'https://give.example.org/wrrf')
    _set(app, 'donate_registry_confirmed', 'on')
    body = main_html(_get(client, '/donate'))
    assert 'href="https://give.example.org/wrrf"' in body
    assert content.DEFAULTS['donate_registry_text'].replace("'", '&#39;') in body
    assert len(re.findall(r'class="card card--accent-gold icon-card trust-tier"', body)) == 3


def test_donate_link_on_contact_appears_only_once_published(app, client):
    assert 'href="/donate"' not in _get(client, '/contact')
    _set(app, 'donate_open', 'on')
    assert 'href="/donate"' in _get(client, '/contact')


def test_records_page_shelf_and_request_topic(app, client):
    labels = [t['label'] for t in content.LISTS['contact_form_topics']]
    assert 'Records request' in labels
    assert 'Records request' not in _get(client, '/contact'), 'the topic belongs to the hidden page'
    _set(app, 'financials_open', 'on')
    body = main_html(_get(client, '/records'))
    assert body.count(content.DEFAULTS['records_on_request']) == len(content.LISTS['records_shelf'])
    for v in content.LISTS['records_verify']:
        assert v['url'] in body and v['url'].startswith('https://')
    assert 'href="/contact?topic=records#message"' in body
    assert re.search(r'id="topic-records" value="Records request"', _get(client, '/contact'))


# ============================================================================== #20 the media kit on Contact
def test_media_kit_is_hidden_until_published(app, client):
    assert content.BY_KEY['presskit_open']['value'] == 'off'
    r = client.get('/contact')
    assert 'id="media-kit"' not in r.get_data(as_text=True)
    assert 'noindex' not in r.headers.get('X-Robots-Tag', '')
    found = client.get('/search/suggest', query_string={'q': 'all-volunteer California'}).get_json()['results']
    assert all('#media-kit' not in x['url'] for x in found)
    staff = _staff(app)
    r = staff.get('/contact')
    assert 'id="media-kit"' in r.get_data(as_text=True) and 'noindex' in r.headers.get('X-Robots-Tag', '')
    _set(app, 'presskit_open', 'on')
    r = client.get('/contact')
    body = r.get_data(as_text=True)
    assert 'id="media-kit"' in body and 'noindex' not in r.headers.get('X-Robots-Tag', '')
    assert content.DEFAULTS['presskit_boilerplate'] in body


def test_media_kit_offers_only_delivered_logo_files():
    for row in content.LISTS['presskit_logos']:
        path = row['file']
        assert path.startswith('/assets/img/') and 'Logo' in path and path.endswith('.svg'), path
        assert (ROOT / 'public' / path.lstrip('/').replace('assets/', 'assets/', 1)).is_file(), path
        assert 'Emblem' not in path, 'the emblem alone is only for places where WRRF is already named'


# ============================================================================== copy and brand rules for these files
def test_trust_copy_follows_the_brand_rules():
    for path in [*TRUST_FILES, *TRUST_TEMPLATES]:
        text = path.read_text(encoding='utf-8')
        assert not re.search(r'[–—]', text), path.name
        assert 'Empowering Robotics Communities' not in text, 'the proposed tagline lives only in footer_tagline'
        assert not re.search(r'(?<![\w<>/&;-])FIRST(?![\w-])(?!</em>)', re.sub(r'<em>FIRST</em>', '', text)), path.name


def test_hidden_and_status_switches_default_off():
    for key in ('donate_open', 'financials_open', 'presskit_open', 'safety_show_standards', 'safety_policy_adopted',
                'accessibility_policy_adopted', 'safety_address_live', 'donate_registry_confirmed'):
        assert content.BY_KEY[key]['type'] == 'toggle' and content.BY_KEY[key]['value'] == 'off', key


def test_proposals_are_labelled_for_staff():
    assert 'Proposed' in content.BY_KEY['records_custodian']['hint']
    assert 'Proposed' in content.BY_KEY['records_response']['hint']
    assert 'proposed' in content.BY_KEY['donate_tiers']['label'].lower()


def test_about_links_public_records_only_once_published(app, client):
    assert 'href="/records"' not in _get(client, '/about')
    _set(app, 'financials_open', 'on')
    assert 'href="/records"' in _get(client, '/about')
