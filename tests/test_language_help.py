"""Language help: the contact topic, the validated page prefill, the list that stays hidden while empty, the quiet
page-bottom link, the optional footer link, the page language attribute, and no cookies for any of it."""
from __future__ import annotations

import re
from urllib.parse import quote

import pytest

from cms_support import admin_client
from page_support import main_html, no_inline_handlers, save_block, set_list, undefined_blocks, visible_text

BOTTOM_PAGES = ['/volunteer', '/calgames', '/calgames/2026', '/conference']


def _get(client, path):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


def _contact(client, query=''):
    return _get(client, '/contact' + query)


def _subject(html):
    m = re.search(r'id="c-subject"[^>]*value="([^"]*)"', html)
    assert m, 'no subject field'
    return m.group(1)


def _picked(html):
    m = re.search(r'<input class="contact-topic-input"[^>]*id="topic-([a-z-]+)"[^>]*checked', html)
    return m.group(1) if m else None


# ---- blocks and topic ------------------------------------------------------------------------------------------

def test_blocks_are_defined_and_the_templates_read_only_defined_keys():
    from app import content
    assert content.PROBLEMS == []
    for key in ('language_help_show', 'language_note_title', 'language_note_text', 'language_note_button',
                'language_browser_hint', 'language_page_prompt', 'language_page_link', 'language_request_subject',
                'language_list_title', 'language_list', 'language_footer_link', 'language_footer_label'):
        assert key in content.BY_KEY, key
        assert content.BY_KEY[key]['page'] == 'Contact'
    assert content.BY_KEY['language_list']['value'] == [], 'WRRF claims no language until staff add one'
    assert content.BY_KEY['language_footer_link']['value'] == 'off'
    assert content.BY_KEY['language_help_show']['value'] == 'on'
    assert undefined_blocks('contact.html', 'volunteer.html', 'calgames.html', 'calgames-year.html', 'conference.html') == []
    from pathlib import Path
    partial = (Path(__file__).resolve().parent.parent / 'app' / 'templates' / 'partials' / 'language-help.html').read_text(encoding='utf-8')
    for key in set(re.findall(r'(?:blocks|lists)\.([a-z0-9_]+)', partial)):
        assert key in content.BY_KEY, key


def test_default_note_wording_and_no_dashes():
    from app import content
    assert content.BY_KEY['language_note_title']['value'] == 'Need help in another language?'
    assert content.BY_KEY['language_note_text']['value'] == 'Tell us which language and what you need.'
    assert content.BY_KEY['language_page_prompt']['value'] == 'Need this page in another language?'
    assert "browser's built-in translation" in content.BY_KEY['language_browser_hint']['value']
    for key, b in content.BY_KEY.items():
        if key.startswith('language_') and b['type'] in ('text', 'textarea'):
            assert '—' not in b['value'] and '–' not in b['value'], key


def test_the_language_topic_is_in_the_contact_topics_and_the_form(client):
    from app import content
    topics = {t['key']: t for t in content.BY_KEY['contact_form_topics']['value']}
    assert topics['language']['label'] == 'Language help'
    html = _contact(client)
    assert 'id="topic-language" value="Language help"' in main_html(html)


def test_topic_link_preselects_the_topic(client):
    html = _contact(client, '?topic=language')
    assert _picked(html) == 'language'
    assert _subject(html) == ''


# ---- the page prefill ------------------------------------------------------------------------------------------

@pytest.mark.parametrize('page', ['/volunteer', '/calgames', '/calgames/2026', '/conference', '/', '/merch'])
def test_a_real_public_page_prefills_the_subject(client, page):
    html = _contact(client, f'?topic=language&page={quote(page, safe="")}')
    assert _picked(html) == 'language'
    assert _subject(html) == f'Language help: {page}'


@pytest.mark.parametrize('bad', [
    '', 'volunteer', 'http://evil.example/', '//evil.example', '/\\evil', '/../etc/passwd', '/volunteer/../contact',
    '/staff', '/staff/login', '/media/x.png', '/assets/css/styles.css', '/contact', '/nope', '/volunteer/',
    '/volunteer?x=1', '/volunteer#frag', '/vol unteer', '/volunteer\n', '<script>alert(1)</script>', '/%2e%2e/staff',
    '/volunteer%00', '/café', 'javascript:alert(1)', '/' + 'a' * 200, '/healthz', '/search',
])
def test_bad_pages_are_ignored_not_trusted(client, bad):
    html = _contact(client, f'?topic=language&page={quote(bad, safe="")}')
    assert _picked(html) == 'language', 'the topic still works'
    assert _subject(html) == '', bad
    assert '<script>alert' not in html


def test_repeated_or_odd_page_parameters_never_raise(client):
    for q in ('?topic=language&page=/volunteer&page=/calgames', '?topic=language&page[]=/x', '?page=/volunteer',
              '?topic=Language%20help&page=/volunteer', '?topic=LANGUAGE&page=/calendar'):
        r = client.get('/contact' + q)
        assert r.status_code == 200, q
    # without the language topic the page is not used
    assert _subject(_contact(client, '?page=/volunteer')) == ''
    assert _subject(_contact(client, '?topic=sponsor&page=/volunteer')) == ''
    # the topic label also works
    assert _subject(_contact(client, '?topic=Language%20help&page=/calendar')) == 'Language help: /calendar'


def test_the_subject_is_escaped(client, app):
    admin = admin_client(app)
    save_block(admin, 'language_request_subject', 'Help "now" <b>{page}</b>', 'Contact')
    html = _contact(client, '?topic=language&page=/volunteer')
    assert '&lt;b&gt;/volunteer&lt;/b&gt;' in html and '<b>/volunteer</b>' not in html


def test_the_subject_template_is_staff_editable(client, app):
    admin = admin_client(app)
    save_block(admin, 'language_request_subject', 'Translation: {page}', 'Contact')
    assert _subject(_contact(client, '?topic=language&page=/volunteer')) == 'Translation: /volunteer'
    save_block(admin, 'language_request_subject', 'Language help', 'Contact')
    assert _subject(_contact(client, '?topic=language&page=/volunteer')) == 'Language help'


def test_removing_the_topic_row_disables_the_prefill_without_errors(client, app):
    rows = [{'label': 'General question', 'key': 'general', 'icon': 'question', 'note': '', 'email': ''}]
    set_list(app, 'contact_form_topics', rows)
    html = _contact(client, '?topic=language&page=/volunteer')
    assert _subject(html) == ''


def test_a_prefilled_message_posts_normally(client, app):
    from conftest import get_csrf
    token = get_csrf(client)
    data = {'_csrf': token, 'form': 'contact', 'name': 'Ana', 'email': 'ana@example.org', 'topic': 'Language help',
            'subject': 'Language help: /volunteer', 'message': 'Spanish, please. I need the volunteer page.'}
    r = client.post('/contact', data=data)
    assert r.status_code == 302
    from app import db
    with app.app_context():
        row = db.get('SELECT topic, subject FROM contact_messages ORDER BY id DESC')
    assert row['topic'] == 'Language help' and row['subject'] == 'Language help: /volunteer'


# ---- the quiet page-bottom link -------------------------------------------------------------------------------

@pytest.mark.parametrize('path', BOTTOM_PAGES)
def test_the_page_bottom_link_points_to_the_form_with_the_current_page(client, path):
    html = _get(client, path)
    body = main_html(html)
    assert 'Need this page in another language?' in body
    href = re.search(r'<a href="(/contact\?[^"]+)">Ask for help</a>', body)
    assert href, path
    url = href.group(1).replace('&amp;', '&')
    assert url == f'/contact?topic=language&page={quote(path, safe="")}#message'
    # the link round-trips: the contact page it opens pre-fills this very page
    assert _subject(_contact(client, url.replace('#message', '').replace('/contact', ''))) == f'Language help: {path}'
    no_inline_handlers(html)
    assert body.count('Need this page in another language?') == 1
    assert len(visible_text(body.split('language-help', 1)[1])) < 220, 'the link stays small and quiet'


def test_the_link_is_one_quiet_line_at_the_bottom_of_main(client):
    for path in BOTTOM_PAGES:
        body = main_html(_get(client, path)).rstrip()
        tail = body.split('class="band band--white band--tight language-help"')[-1]
        assert tail.count('<p ') == 1 and 'btn' not in tail, path


def test_the_page_language_stays_english_and_translation_is_not_blocked(client):
    for path in ['/'] + BOTTOM_PAGES + ['/contact']:
        html = _get(client, path)
        assert re.search(r'<html lang="en">', html), path
        assert 'notranslate' not in html and 'translate="no"' not in html, path


def test_the_toggle_hides_every_note_and_link(client, app):
    admin = admin_client(app)
    save_block(admin, 'language_help_show', 'off', 'Contact')
    for path in BOTTOM_PAGES + ['/contact']:
        html = _get(client, path)
        assert 'language-help' not in html and 'Need this page in another language?' not in html, path
    assert 'id="topic-language"' in _contact(client), 'the topic stays in the form'


def test_the_link_and_hint_wording_is_editable(client, app):
    admin = admin_client(app)
    save_block(admin, 'language_page_prompt', 'Do you need this in another language?', 'Contact',
               language_page_link='Write to us', language_browser_hint='Try your browser translate tool.')
    body = main_html(_get(client, '/volunteer'))
    assert 'Do you need this in another language?' in body and '>Write to us</a>' in body
    assert 'Try your browser translate tool.' in main_html(_contact(client)), 'the tip lives on the Contact page'
    assert 'Try your browser' not in body, 'the page-bottom line stays short'


# ---- the Contact page band and the list that stays hidden while empty ----------------------------------------

def test_contact_shows_the_note_and_no_list_while_the_list_is_empty(client):
    body = main_html(_contact(client))
    assert 'id="language"' in body
    assert 'Need help in another language?' in body and 'Tell us which language and what you need.' in body
    assert 'Ask for language help' in body and 'href="/contact?topic=language#message"' in body
    # "built-in" sits in a no-wrap span now, so the balanced caption cannot break after its hyphen (visual pass VC-16)
    assert "browser&#39;s <span class=\"nowrap\">built-in</span> translation" in body
    assert 'Languages we can help with' not in body and 'language-help-list' not in body


def test_no_language_is_claimed_anywhere_by_default(client):
    for path in ['/contact'] + BOTTOM_PAGES:
        text = visible_text(main_html(_get(client, path)))
        for name in ('Spanish', 'Chinese', 'Vietnamese', 'Mandarin', 'Hindi', 'Tagalog', 'Korean', 'Cantonese', 'Espa'):
            assert name not in text, (path, name)


def test_a_listed_language_appears_with_its_own_lang_attribute(client, app):
    set_list(app, 'language_list', [
        {'language': 'Spanish', 'native': 'Español', 'code': 'es', 'note': 'Email replies'},
        {'language': 'Bad Code', 'native': 'Xx', 'code': '"><script>', 'note': ''},
        {'language': '', 'native': 'Hidden', 'code': 'zz', 'note': 'no name, so no row'},
    ])
    body = main_html(_contact(client))
    assert 'Languages we can help with' in body and 'language-help-list' in body
    assert '<dt>Spanish</dt><dd><span lang="es">Español</span>. Email replies</dd>' in body
    assert '<dt>Bad Code</dt><dd><span>Xx</span></dd>' in body, 'an invalid code adds no lang attribute'
    assert '<script>' not in body and 'Hidden' not in body
    # the list is shown on the Contact page only; the quiet links never claim languages
    assert 'Spanish' not in main_html(_get(client, '/volunteer'))


def test_the_list_heading_and_list_hide_again_when_emptied(client, app):
    set_list(app, 'language_list', [{'language': 'Spanish', 'native': '', 'code': '', 'note': ''}])
    assert 'Languages we can help with' in main_html(_contact(client))
    set_list(app, 'language_list', [])
    assert 'Languages we can help with' not in main_html(_contact(client))


def test_the_list_is_an_editable_staff_list(app):
    admin = admin_client(app)
    html = admin.get('/staff/content?group=contact').get_data(as_text=True)
    assert 'language_list' in html and 'language_footer_link' in html and 'language_help_show' in html


# ---- optional footer link (off by default) --------------------------------------------------------------------

def test_the_footer_link_is_off_by_default(client):
    for path in ('/', '/volunteer', '/contact'):
        footer = _get(client, path).split('<footer', 1)[1]
        assert 'topic=language' not in footer and 'Language Help' not in footer


def test_the_footer_link_when_on_carries_the_current_page(client, app):
    admin = admin_client(app)
    save_block(admin, 'language_footer_link', 'on', 'Contact')
    footer = _get(client, '/volunteer').split('<footer', 1)[1]
    assert re.search(r'<a href="/contact\?topic=language&amp;page=%2Fvolunteer#message">.*?Language Help</span></a>', footer, re.S)
    assert 'Language Help' in _get(client, '/').split('<footer', 1)[1]
    save_block(admin, 'language_footer_label', 'Help in Other Languages', 'Contact')
    assert 'Help in Other Languages' in _get(client, '/calgames').split('<footer', 1)[1]
    # the footer link from the Contact page itself ignores that page (no self reference)
    assert _subject(_contact(client, '?topic=language&page=%2Fcontact')) == ''


# ---- no cookies ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize('path', ['/calgames', '/calgames/2026', '/conference'])
def test_pages_with_the_link_set_no_cookie(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert not r.headers.getlist('Set-Cookie'), path
    assert 'language-help' in r.get_data(as_text=True)


def test_the_prefill_stores_nothing_and_adds_no_cookie(app):
    client, other = app.test_client(), app.test_client()
    plain = other.get('/contact')
    plain_cookies = sorted(c.split('=', 1)[0] for c in plain.headers.getlist('Set-Cookie'))
    prefilled = client.get('/contact?topic=language&page=/volunteer')
    cookies = sorted(c.split('=', 1)[0] for c in prefilled.headers.getlist('Set-Cookie'))
    assert cookies == plain_cookies, 'only the form security cookie that every contact page already sets'
    assert not any('lang' in c.lower() for c in cookies)
    # stateless: the next plain visit shows nothing from the earlier prefill
    again = client.get('/contact')
    assert _subject(again.get_data(as_text=True)) == '' and _picked(again.get_data(as_text=True)) == 'general'
    assert client.get('/volunteer').status_code == 200
