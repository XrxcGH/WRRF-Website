"""Contact page (/contact): form with topic quick-switch, direct addresses, #sponsor, #press, success state, security."""
from __future__ import annotations

import re
from pathlib import Path

from cms_support import admin_client
from conftest import get_csrf
from page_support import undefined_blocks, check_images, main_html, no_inline_handlers, save_block, set_list, visible_text, visual_count, word_count


def _page(client, path='/contact'):
    r = client.get(path)
    assert r.status_code == 200
    return r.get_data(as_text=True)


def _messages(app):
    from app import db
    with app.app_context():
        return db.all('SELECT * FROM contact_messages ORDER BY id')


def _form(token, **extra):
    data = {'_csrf': token, 'form': 'contact', 'name': 'Ada Lovelace', 'email': 'ada@example.org', 'topic': 'Sponsorship',
            'subject': 'Hello', 'message': 'A question about sponsoring.'}
    data.update(extra)
    return data


def test_page_structure(client):
    html = _page(client)
    body = main_html(html)
    assert '<h1>Contact WRRF</h1>' in body
    from app import content
    shown = [t for t in content.LISTS['contact_form_topics'] if t.get('label') and not t.get('feature_key')]  # gated topics hide
    assert body.count('type="radio" name="topic"') == len(shown)
    assert len(re.findall(r'<input class="contact-topic-input"[^>]* checked', body)) == 1   # a topic is always picked
    assert re.search(r'id="topic-general" value="General question" checked', body)
    for slug in ('general', 'calgames', 'registration', 'conference', 'volunteer', 'sponsor', 'press', 'language'):
        assert f'id="topic-{slug}"' in body, slug
    assert 'id="message"' in body and 'id="sponsor"' in body and 'id="press"' in body
    # press has its own band with the address in full, so the address list holds the other six (sponsorship included:
    # its band is one line and a button to /contact/sponsor)
    # While no address is live the six rows are proposals (VC-07): no copy button, and each row is one link that opens
    # the form with its topic picked. The copy buttons come back with 'emails_live' (test below).
    assert body.count('class="contact-method"') == 6 and 'data-copy="' not in body
    assert body.count('class="contact-method-link"') == 6 and 'href="/contact?topic=registration#message"' in body
    assert 'contact-methods--pending' in body and '>Proposed</span>' in body
    assert 'info@wrrf.org' in body and 'wrrf.info@' not in body and 'sponsors@wrrf.org' in body
    # while no address is live the press button reads 'Media inquiries' and opens the form (tests/test_emails_live.py)
    assert 'media@wrrf.org' not in body and 'Media inquiries' in body
    methods = body[body.index('contact-methods'):body.index('contact-info')]
    assert 'sponsors@wrrf.org' in methods and 'media@wrrf.org' not in methods
    assert '2530 Berryessa Road' in body   # the EIN lives on About (#facts) and the Sponsor WRRF page
    assert word_count(html) < 400, word_count(html)
    assert visual_count(html) >= 2
    check_images(html)
    no_inline_handlers(html)
    assert 'style=' not in body


def test_form_field_names_and_security_fields(client):
    form = re.search(r'<form[^>]*id="contact-form".*?</form>', main_html(_page(client)), re.S).group(0)
    # the fragment brings a page that comes back with errors (400) into view at the error box; a send redirects instead
    assert 'action="/contact#form-errors"' in form and 'method="post"' in form and 'data-validate' in form
    for name in ('_csrf', 'form', 'name', 'email', 'team', 'subject', 'topic', 'message', 'leave_blank'):
        assert f'name="{name}"' in form, name
    assert 'value="contact"' in form and 'maxlength="5000"' in form and 'data-char-count' in form and 'class="hp"' in form
    assert '<div class="hp" inert>' in form and 'aria-hidden' not in form.split('class="hp"')[1].split('</div>')[0]


def test_topic_query_string_preselects_a_topic(client):
    body = main_html(_page(client, '/contact?topic=sponsor'))
    assert re.search(r'id="topic-sponsor" value="Sponsorship" checked', body)
    body = main_html(_page(client, '/contact?topic=Media%20and%20press'))
    assert re.search(r'value="Media and press" checked', body)
    for odd in ('nonsense', 'x' * 5000, '', '%00', 'sponsor%20OR%201=1'):
        body = main_html(_page(client, '/contact?topic=' + odd))
        assert len(re.findall(r'<input class="contact-topic-input"[^>]* checked', body)) == 1   # falls back to the first topic
        assert re.search(r'id="topic-general" value="General question" checked', body)
    assert re.search(r'id="topic-press" value="Media and press" checked', main_html(_page(client, '/contact?topic=PRESS')))


def test_posting_stores_and_shows_the_sent_state_once(app, client, monkeypatch):
    sent = []
    monkeypatch.setattr('app.routes.contact.notify_contact', lambda *a, **k: sent.append(a) or True)
    token = get_csrf(client)
    r = client.post('/contact', data=_form(token))
    assert r.status_code == 302 and r.headers['Location'].endswith('/contact#form-sent')
    html = _page(client)
    assert 'class="form-sent"' in html and 'Message sent' in html and 'Send another message' in html
    assert 'id="contact-form"' in html                      # the form is still there, inside the disclosure
    assert 'class="form-sent"' not in _page(client)         # shown once
    rows = _messages(app)
    assert len(rows) == 1 and rows[0]['topic'] == 'Sponsorship' and len(sent) == 1


def test_validation_errors_keep_values_and_escape(app, client):
    token = get_csrf(client)
    r = client.post('/contact', data=_form(token, email='nope', name='<b>Bob</b>', topic='Not a topic'))
    body = r.get_data(as_text=True)
    assert r.status_code == 400 and 'id="form-errors"' in body and 'valid email' in body and 'Choose a topic' in body
    assert '&lt;b&gt;Bob&lt;/b&gt;' in body and '<b>Bob</b>' not in body
    assert not _messages(app)


def test_security_behaviour_is_unchanged(app, client):
    assert client.post('/contact', data=_form('garbage')).status_code == 403        # CSRF
    token = get_csrf(client)
    r = client.post('/contact', data=_form(token, leave_blank='http://spam.example'))
    assert r.status_code == 302 and not _messages(app)                                # honeypot: silent, stored nowhere
    client.post('/contact', data=_form(token))
    client.post('/contact', data=_form(token))
    assert len(_messages(app)) == 1                                                   # duplicate within 10 minutes


def test_cms_edits_show_up_and_toggles_hide_sections(app, client):
    admin = admin_client(app)
    save_block(admin, 'contact_hero_title', 'Talk to us', 'Contact', contact_show_sponsor='off', contact_show_press='off',
               contact_sponsor_email='giving@example.org')
    body = main_html(_page(client))
    assert '<h1>Talk to us</h1>' in body and 'id="sponsor"' not in body and 'id="press"' not in body
    assert 'giving@example.org' in body                           # the sponsorship row reads its block


def test_email_override_per_topic_and_unknown_keys(app, client):
    set_list(app, 'contact_form_topics', [
        {'label': 'Grants', 'key': 'grants', 'icon': 'gift', 'note': 'Grant questions.', 'email': 'grants@example.org'},
        {'label': 'Odd one', 'key': 'odd', 'icon': '', 'note': '', 'email': ''},      # no address anywhere: no row
        {'label': 'Old style'},                                                      # a list saved before the new fields
    ])
    body = main_html(_page(client))
    assert body.count('type="radio" name="topic"') == 3
    assert body.count('class="contact-method"') == 1 and 'grants@example.org' in body
    assert 'id="topic-old-style"' in body


def test_no_topics_still_renders_a_working_form(app, client):
    set_list(app, 'contact_form_topics', [])
    body = main_html(_page(client))
    assert 'type="radio"' not in body and 'id="contact-form"' in body


def test_address_and_tax_id_come_from_their_blocks(app, client):
    admin = admin_client(app)
    save_block(admin, 'contact_address', 'Line A\nLine B', 'Global', tax_id='99-0000000')
    body = main_html(_page(client))
    assert 'Line A<br>' in body and 'Line B' in body
    assert '99-0000000' in main_html(_page(client, '/contact/sponsor'))   # the tax ID card on the Sponsor WRRF page


def test_contact_details_are_not_repeated_in_full_on_neighbouring_pages(client):
    for path in ('/volunteer', '/calendar'):
        text = visible_text(main_html(_page(client, path)))
        assert 'info@wrrf.org' not in text and '2530 Berryessa' not in text and 'sponsors@wrrf.org' not in text


def test_no_dashes_in_visible_copy(client):
    text = visible_text(main_html(_page(client)))
    assert '–' not in text and '—' not in text


def test_content_defines_every_block_the_template_reads():
    from app import content
    assert undefined_blocks('contact.html', '_form_parts.html') == []
    assert not [p for p in content.PROBLEMS if 'contact' in p]


def test_each_address_is_written_in_full_once_in_its_own_place(app, client):
    from app import cms_store
    with app.app_context():   # WRRF addresses are proposals: links show only once 'emails_live' is on (cms)
        cms_store.save_block('emails_live', 'on', None)
    body = main_html(_page(client))
    sponsor = body[body.index('id="sponsor"'):body.index('id="press"')]
    press = body[body.index('id="press"'):]
    methods = body[body.index('contact-methods'):body.index('contact-info')]
    assert 'sponsors@wrrf.org' not in sponsor and 'href="/contact/sponsor"' in sponsor   # one line and a button
    assert 'sponsors@wrrf.org' in methods
    assert 'href="mailto:media@wrrf.org"' in press and 'media@wrrf.org</a>' in press
    assert visible_text(body).count('sponsors@wrrf.org') == 1 and visible_text(body).count('media@wrrf.org') == 1


def test_a_hidden_band_puts_its_topic_back_in_the_address_list(app, client):
    admin = admin_client(app)
    save_block(admin, 'contact_show_sponsor', 'off', 'Contact', contact_show_press='off')
    body = main_html(_page(client))
    assert body.count('class="contact-method"') == 7 and 'sponsors@wrrf.org' in body and 'media@wrrf.org' in body


def test_topic_chips_are_a_balanced_grid_with_a_state_that_is_not_only_colour():
    css = (Path(__file__).resolve().parent.parent / 'public/assets/css/pages/contact.css').read_text(encoding='utf-8')
    # chips are sized to their words and wrap as whole chips (no fixed 4-column grid that broke labels). The rows start
    # at the left edge like the legend and the fields (VC-03: centered rows made a lopsided pyramid in a left-aligned form)
    assert 'container: contact-form / inline-size' in css and 'repeat(4, minmax(0, 1fr))' not in css
    assert re.search(r'\.contact-topic-grid \{[^}]*display: flex; flex-wrap: wrap; justify-content: flex-start', css)
    assert re.search(r'@media \(forced-colors: active\)\s*\{[^}]*checked \+ \.contact-topic-chip \{[^}]*background: Highlight', css)
    # a tick in every mode: it takes the place of the topic icon, so picking a topic no longer widens the chip
    assert '.contact-topic-input:checked + .contact-topic-chip .contact-topic-tick { opacity: 1' in css
    assert '.contact-topic-chip::after' not in css


def test_sent_state_for_contact_takes_focus_and_is_announced_once(client):
    token = get_csrf(client)
    client.post('/contact', data=_form(token))
    html = _page(client)
    tag = re.search(r'<div class="form-sent"[^>]*>', html).group(0)
    assert 'data-focus-on-load' in tag and 'tabindex="-1"' in tag and 'data-covers-flash' in tag and 'role="status"' not in tag


def test_topic_chips_keep_their_word_width_and_rows_are_spaced():
    """vol-r1-01: a chip alone on a row must not stretch into a full-width bar; rows sit at least space-3 apart."""
    css = (Path(__file__).resolve().parent.parent / 'public/assets/css/pages/contact.css').read_text(encoding='utf-8')
    chip = re.search(r'^\.contact-topic-chip \{([^}]*)\}', css, re.M).group(1)
    assert 'flex: 0 1 auto' in chip and 'flex: 1 1 auto' not in chip
    assert re.search(r'\.contact-topic-grid \{[^}]*gap: var\(--space-3\)', css)
