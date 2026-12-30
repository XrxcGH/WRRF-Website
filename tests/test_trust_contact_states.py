"""Where the Safety and Accessibility pages send people, in each email state (verifier B2, L4, L8).

Owner decisions: no WRRF email address is live yet (every address is a proposal, 'emails_live' off), and the safety
address is a further proposal behind 'safety_address_live'. So:
    emails_live off, safety_address_live off: no address is offered; the note says to use the contact form and the
        button opens it with the Safety topic picked (the same as the Contact page);
    emails_live on, safety_address_live off: the primary address as a mailto link, "use this one" note;
    safety_address_live on: the dedicated safety address as a mailto link, with its "reaches three people" line.
The Accessibility page prints its address only while emails_live is on (the buttons are the contact form). Safety and
Accessibility link to each other.
"""
from __future__ import annotations

import re

from app import content
from page_support import main_html, visible_text


def _set(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def _main(client, path):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return main_html(r.get_data(as_text=True))


def _step3(body: str) -> str:
    """Where the "Tell WRRF" reporting step sends people (the address, or the contact form button).

    Since the Fable visual pass (fv-trust-hidden-07) this is ONE centred row right under the three step cards, not a
    block inside the third card: inside the card it made that card half as tall again as the other two. The row
    still exists exactly once, directly after the steps list, and no step card carries an address any more."""
    steps = re.findall(r'<li class="trust-step">(.*?)</li>', body, re.S)
    assert len(steps) == 3 and not any('trust-address' in s for s in steps)
    hits = re.findall(r'</ol>\s*<div class="trust-tell trust-address[^"]*" id="tell-wrrf"[^>]*>(.*?)</div>', body, re.S)
    assert len(hits) == 1, len(hits)
    return hits[0]


def test_safety_topic_exists_in_the_contact_form():
    topics = {t['key']: t for t in content.LISTS['contact_form_topics']}
    assert 'safety' in topics and topics['safety']['label'] and not topics['safety']['feature_key']
    assert not topics['safety']['email']          # no address of its own: messages go where every message goes


def test_contact_form_preselects_the_safety_topic(client):
    body = client.get('/contact?topic=safety').get_data(as_text=True)
    label = next(t['label'] for t in content.LISTS['contact_form_topics'] if t['key'] == 'safety')
    assert re.search(rf'id="topic-safety" value="{re.escape(label)}" checked', body)


def test_state_1_no_address_is_live(client):
    body = _main(client, '/safety')
    step = _step3(body)
    assert content.DEFAULTS['safety_address_pending_form'] in visible_text(step)
    assert content.DEFAULTS['safety_address_pending'] not in visible_text(step)
    assert 'href="/contact?topic=safety#message"' in step and content.DEFAULTS['emails_form_button'] in step
    for address in ('info@wrrf.org', 'safety@wrrf.org', content.DEFAULTS['contact_email']):
        assert address not in body
    assert 'mailto:' not in body
    # the Contact page says the same and its button opens the same form
    contact = _main(client, '/contact')
    callout = contact[contact.index('id="safety"'):contact.index('id="safety"') + 2500]
    assert content.DEFAULTS['safety_address_pending_form'] in callout
    assert 'href="/contact?topic=safety#message"' in callout


def test_state_2_wrrf_addresses_live(app, client):
    _set(app, 'emails_live', 'on')
    step = _step3(_main(client, '/safety'))
    primary = content.DEFAULTS['contact_email']
    assert f'href="mailto:{primary}">{primary}</a>' in step
    assert content.DEFAULTS['safety_address_pending'] in visible_text(step)
    assert content.DEFAULTS['safety_address_pending_form'] not in visible_text(step)
    assert 'safety@wrrf.org' not in step and '/contact?topic=safety' not in step


def test_state_3_safety_address_live(app, client):
    _set(app, 'safety_address_live', 'on')
    for emails in ('off', 'on'):
        _set(app, 'emails_live', emails)
        step = _step3(_main(client, '/safety'))
        assert 'href="mailto:safety@wrrf.org">safety@wrrf.org</a>' in step, emails
        assert content.DEFAULTS['safety_contact_live_text'] in visible_text(step)
        assert content.DEFAULTS['safety_address_pending'] not in visible_text(step)
        assert content.DEFAULTS['safety_address_pending_form'] not in visible_text(step)
        assert content.DEFAULTS['contact_email'] not in step


def test_safety_contact_helper_states(app):
    from app.routes.trust import safety_contact
    with app.test_request_context('/'):
        sc = safety_contact()
        assert not sc['linked'] and not sc['dedicated'] and sc['href'] == '/contact?topic=safety#message'
        assert sc['note'] == content.DEFAULTS['safety_address_pending_form']
    _set(app, 'emails_live', 'on')
    with app.test_request_context('/'):
        sc = safety_contact()
        assert sc['linked'] and sc['href'] == 'mailto:' + content.DEFAULTS['contact_email']
    _set(app, 'safety_address_live', 'on')
    with app.test_request_context('/'):
        sc = safety_contact()
        assert sc['dedicated'] and sc['href'] == 'mailto:safety@wrrf.org' and sc['note'] == ''


def test_without_a_safety_topic_the_button_opens_the_plain_form(app, client):
    from page_support import set_list
    set_list(app, 'contact_form_topics', [t for t in content.LISTS['contact_form_topics'] if t['key'] != 'safety'])
    step = _step3(_main(client, '/safety'))
    assert 'href="/contact#message"' in step


def test_accessibility_prints_no_address_until_emails_are_live(app, client):
    body = _main(client, '/accessibility')
    assert content.DEFAULTS['contact_email'] not in body and 'mailto:' not in body
    assert content.DEFAULTS['accessibility_address_label'] not in visible_text(body)
    assert 'href="/contact?topic=accessibility#message"' in body      # the contact form is the way
    _set(app, 'emails_live', 'on')
    body = _main(client, '/accessibility')
    primary = content.DEFAULTS['contact_email']
    assert f'href="mailto:{primary}">{primary}</a>' in body


def test_safety_and_accessibility_link_to_each_other(client):
    safety = _main(client, '/safety')
    assert re.search(r'<a class="link-arrow" href="/accessibility#accommodations">'
                     + re.escape(content.DEFAULTS['safety_accessibility_link']) + '</a>', safety)
    access = _main(client, '/accessibility')
    assert re.search(r'<a class="link-arrow" href="/safety">' + re.escape(content.DEFAULTS['safety_link_label']) + '</a>',
                     access)
    assert 'id="accommodations"' in access


def test_cross_links_hide_when_blank(app, client):
    _set(app, 'safety_accessibility_link', '')
    assert 'href="/accessibility#accommodations"' not in _main(client, '/safety')
