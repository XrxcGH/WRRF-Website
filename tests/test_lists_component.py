"""Mailing lists, join-link mode: the `maillists` list block, the join component on Home and Volunteer, the footer
helper, the migration from the old join band, and the staff status page (app/routes/lists.py,
app/templates/partials/join-lists.html).

The list ships with an example row that has no join link and no group address (owner, November 2026: hide the
buttons until the real groups are added from the staff side), so a new site shows no join button. The tests about
the component save a list first (the `mailing_list` fixture in conftest.py); tests/test_hide_group_buttons.py covers
the hidden default on every page."""
from __future__ import annotations

import json
import re

import pytest

from conftest import do_login

from conftest import MAILING_LIST_URL as COMMUNITY   # the link of the list the `mailing_list` fixture saves

OLD_GROUP = 'https://groups.google.com/g/wrrf-community'   # the previous site's group: no default links it now


def _save_lists(app, rows):
    from app import cms_store
    with app.app_context():
        cms_store.save_list('maillists', rows, None)


def _row(**kw):
    row = {'label': 'Test List', 'description': 'News.', 'group_address': '', 'join_url': '', 'audience': '',
           'show_on': 'home, volunteer, footer', 'button': ''}
    row.update(kw)
    return row


def _section(html: str, sid: str) -> str:
    m = re.search(rf'<section[^>]*id="{sid}".*?</section>', html, flags=re.S)
    return m.group(0) if m else ''


# ------------------------------------------------------------------------------------------------ defaults
def test_default_row_is_an_example_with_no_link_and_no_invented_address():
    """Changed with the owner's "hide the buttons until the real groups are added": the row used to carry the join
    link of the previous site's group. It now ships with no link, so it cannot render anywhere."""
    from app import content
    rows = content.LISTS['maillists']
    assert len(rows) == 1
    assert rows[0]['join_url'] == '', 'the new Google Groups do not exist yet: no join link ships'
    assert rows[0]['group_address'] == '', 'no Workspace group exists yet: the address stays blank'
    assert rows[0]['label'] and rows[0]['description'], 'the example keeps its words, ready for staff to add the link'
    # Changed with the owner's "Join the mailing list" (one label for every join button): a row has no button text
    # of its own any more, and the example row that shipped with one follows at boot.
    assert 'button' not in rows[0] and all(f['name'] != 'button' for f in content.SCHEMAS['maillists'])
    assert json.dumps(dict(rows[0], button='Join the community group')) in [
        json.dumps(json.loads(old)[0]) for old in content.SUPERSEDED['maillists']]
    assert 'maillists_button_label' not in content.BY_KEY, 'the one label is layout_footer_join'
    assert OLD_GROUP not in json.dumps(content.LISTS) and OLD_GROUP not in json.dumps(content.DEFAULTS)
    assert any(OLD_GROUP in old for old in content.SUPERSEDED['maillists']), 'a saved copy of the old row follows'
    assert content.BY_KEY['maillists_api_enabled']['value'] == 'off'
    assert content.BY_KEY['maillists']['page'] == 'Global'


@pytest.mark.usefixtures('mailing_list')
def test_home_join_band_keeps_its_look_and_real_link(client):
    html = client.get('/').get_data(as_text=True)
    band = _section(html, 'contact')
    assert 'home-join' in band and 'band--gold-tint' in band
    assert re.search(rf'<a class="btn btn--purple btn--lg" href="{re.escape(COMMUNITY)}" rel="noopener"', band)
    # Changed with the owner's "Join the mailing list": the button carries the one join label, not words of its own
    # (the fixture's row still holds "Join the community group" from before; it is not read).
    from app import content
    assert content.DEFAULTS['layout_footer_join'] in band and 'Join the community group' not in html
    assert 'href="/contact"' in band
    assert 'Google handles joining and leaving' in band, 'honest note: Google runs the list'
    assert band.count('class="btn-row') == 1


def test_home_and_volunteer_buttons_set_no_cookie(client):
    r = client.get('/')
    assert 'Set-Cookie' not in r.headers, 'readers of Home get no cookie'
    assert '/lists/join' not in r.get_data(as_text=True)


@pytest.mark.usefixtures('mailing_list')
def test_volunteer_page_shows_a_compact_join_card(client):
    html = client.get('/volunteer').get_data(as_text=True)
    m = re.search(r'<div class="join-lists join-lists--compact">.*?</div>\s*</div>\s*', html, flags=re.S)
    assert m, 'compact join card in the Volunteer aside'
    card = m.group(0)
    assert 'WRRF Community Group' in card and f'href="{COMMUNITY}"' in card
    assert 'Event dates and registration news' not in card, 'compact cards leave the description out'


# ------------------------------------------------------------------------------------------- visibility rules
def test_a_row_without_link_or_address_stays_hidden_everywhere(app):
    _save_lists(app, [_row(label='Nothing Yet')])
    c = app.test_client()
    for path in ('/', '/volunteer'):
        html = c.get(path).get_data(as_text=True)
        assert 'Nothing Yet' not in html and 'join-lists' not in html, path
    # Changed twice by the owner. "Hide the buttons until the real groups are added": with no usable list nothing
    # about a list is printed. Then "keep a contact-only band by default that links to the contact form": Home
    # closes on the contact band (this used to assert that the section was gone altogether).
    home = c.get('/').get_data(as_text=True)
    band = _section(home, 'contact')
    assert 'home-contact' in band and 'href="/contact"' in band and band.count('<a ') == 1
    assert 'home-join' not in home and 'Google Groups runs' not in home and 'data-join-mode' not in home


def test_show_on_controls_each_page(app):
    _save_lists(app, [_row(label='Home Only', join_url='https://groups.google.com/g/home-only', show_on='home'),
                      _row(label='Volunteer Only', join_url='https://groups.google.com/g/vol-only', show_on='volunteer')])
    c = app.test_client()
    home = c.get('/').get_data(as_text=True)
    vol = c.get('/volunteer').get_data(as_text=True)
    assert 'home-only' in home and 'vol-only' not in home
    assert 'vol-only' in vol and 'home-only' not in vol


def test_address_only_row_uses_the_google_subscribe_email(app):
    _save_lists(app, [_row(label='Members', group_address='News@Example.org')])
    band = _section(app.test_client().get('/').get_data(as_text=True), 'contact')
    assert 'href="mailto:news+subscribe@example.org?subject=subscribe"' in band
    assert 'rel="noopener"' not in band.split('mailto:')[1].split('>')[0]


def test_several_lists_render_one_card_each_on_home(app):
    _save_lists(app, [_row(label='First List', join_url='https://groups.google.com/g/one', audience='Teams'),
                      _row(label='Second List', join_url='https://groups.google.com/g/two')])
    band = _section(app.test_client().get('/').get_data(as_text=True), 'contact')
    assert band.count('class="card card--accent-gold join-card') == 2
    assert 'First List' in band and 'Second List' in band and 'Teams' in band
    assert 'href="/contact"' in band, 'the contact button stays under the cards'


def test_unsafe_join_links_are_dropped(app):
    from page_support import set_list   # straight into the database: the staff form would refuse these
    set_list(app, 'maillists', [_row(label='Bad', join_url='javascript:alert(1)'), _row(label='Relative', join_url='/contact')])
    html = app.test_client().get('/').get_data(as_text=True)
    assert 'javascript:' not in html and 'Bad' not in _section(html, 'contact')
    assert 'Relative' not in _section(html, 'contact'), 'a join link must be a full https address'


def test_list_text_is_escaped(app):
    _save_lists(app, [_row(label='<b>Loud</b>', join_url='https://groups.google.com/g/x', show_on='volunteer')])
    html = app.test_client().get('/volunteer').get_data(as_text=True)
    assert '<b>Loud</b>' not in html and '&lt;b&gt;Loud&lt;/b&gt;' in html


def test_one_join_label_for_every_row_and_the_standard_fallback(app):
    """Changed with the owner's "Join the mailing list": this used to check a per-row button text with a fallback
    block (maillists_button_label, "Join the list"). Every button now reads the one block layout_footer_join."""
    from app import cms_store, content
    label = content.DEFAULTS['layout_footer_join']
    assert label == 'Join the mailing list'
    _save_lists(app, [_row(label='One', join_url='https://groups.google.com/g/one', button='Words of its own')])
    c = app.test_client()
    band = _section(c.get('/').get_data(as_text=True), 'contact')
    assert label in band and 'Words of its own' not in band and 'Join the list' not in band
    with app.app_context():
        cms_store.save_block('layout_footer_join', 'Get the news', None)
    for path in ('/', '/volunteer'):
        html = c.get(path).get_data(as_text=True)
        assert 'Get the news' in html and label not in html, path
    with app.app_context():
        cms_store.save_block('layout_footer_join', '', None)
    band = _section(c.get('/').get_data(as_text=True), 'contact')
    assert label in band, 'a blank label never leaves a button without a name'


# ------------------------------------------------------------------------------------------- footer helper
@pytest.mark.usefixtures('mailing_list')
def test_join_button_macro_for_the_footer(app):
    from flask import render_template_string
    tpl = '{% from "partials/join-lists.html" import join_button with context %}{{ join_button("footer") }}'
    with app.test_request_context('/'):
        out = render_template_string(tpl)
    assert f'href="{COMMUNITY}"' in out and 'btn btn--gold btn--sm' in out
    _save_lists(app, [_row(label='Home only', join_url='https://groups.google.com/g/h', show_on='home')])
    with app.test_request_context('/'):
        assert render_template_string(tpl).strip() == ''


@pytest.mark.usefixtures('mailing_list')
def test_include_form_renders_cards(app):
    from flask import render_template_string
    with app.test_request_context('/'):
        out = render_template_string('{% with join_where="home" %}{% include "partials/join-lists.html" %}{% endwith %}')
    assert 'join-card' in out and COMMUNITY in out


# ------------------------------------------------------------------------------------------- migration path
def _migrate(app):
    from app import db
    from app.migrations import run_all
    with app.app_context():
        run_all(db.get_db())


def test_migration_carries_an_edited_join_band_into_the_list(make_app):
    from app import content, content_store, db
    app = make_app()
    with app.app_context():
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:maillists-from-join-band-v1'")
        db.run('INSERT OR REPLACE INTO content_blocks (key, page, label, type, value, updated_by) VALUES (?,?,?,?,?,?)',
               ['home_join_button_label', 'Home', 'Join: button text', 'text', 'Get the news', 1])
        links = [{'label': 'Our list', 'url': 'https://groups.google.com/g/other-list', 'icon': 'group'}]
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?',
               [json.dumps(links), 'layout_footer_community'])
        db.run('UPDATE content_blocks SET value = ?, updated_by = NULL WHERE key = ?',
               [json.dumps(content.LISTS['maillists']), 'maillists'])
    _migrate(app)
    with app.app_context():
        content_store.invalidate()
        row = json.loads(db.get("SELECT value FROM content_blocks WHERE key = 'maillists'")['value'])[0]
        edited = db.get("SELECT updated_by FROM content_blocks WHERE key = 'maillists'")['updated_by']
    assert row['join_url'] == 'https://groups.google.com/g/other-list'
    assert edited == 1, 'kept as a staff edit so later default updates do not overwrite it'
    band = _section(app.test_client().get('/').get_data(as_text=True), 'contact')
    # Changed with the owner's "Join the mailing list": the link still carries over, and the button reads the one
    # join label (the old band's own button words are kept in the row but no longer printed).
    assert 'other-list' in band and content.DEFAULTS['layout_footer_join'] in band and 'Get the news' not in band


def test_migration_leaves_a_fresh_site_alone_and_runs_once(make_app):
    from app import content, db
    app = make_app()
    with app.app_context():
        value = db.get("SELECT value, updated_by FROM content_blocks WHERE key = 'maillists'")
        assert json.loads(value['value']) == content.LISTS['maillists'] and value['updated_by'] is None
        assert db.get("SELECT 1 AS x FROM wrrf_meta WHERE key = 'once:maillists-from-join-band-v1'")


# ------------------------------------------------------------------------------------------- staff status
@pytest.mark.usefixtures('mailing_list')
def test_status_page_is_staff_only_and_shows_join_link_mode(app):
    c = app.test_client()
    assert c.get('/staff/lists').status_code in (302, 303)
    do_login(c)
    r = c.get('/staff/lists')
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and 'noindex' in body
    assert 'Join links (Google Groups pages)' in body and 'WRRF Community Group' in body
    assert 'Mailing Lists' in body and 'href="/staff/lists"' in body, 'in the staff navigation'
    assert 'GOOGLE_GROUPS_SERVICE_ACCOUNT_FILE' in body


def test_hidden_signup_pages_are_404_for_visitors(client):
    for path in ('/lists/join', '/lists/confirm'):
        assert client.get(path).status_code == 404, path
    token = re.search(r'name="_csrf" value="([^"]+)"', client.get('/contact').get_data(as_text=True)).group(1)
    assert client.post('/lists/join', data={'_csrf': token, 'email': 'a@example.org'}).status_code == 404
    assert client.post('/lists/confirm', data={'_csrf': token, 't': 'x'}).status_code == 404


@pytest.mark.usefixtures('mailing_list')
@pytest.mark.parametrize('path', ['/', '/volunteer'])
def test_pages_with_the_component_have_no_dashes_or_inline_script(client, path):
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'class="[^"]*join-lists.*?</p>', html, flags=re.S)
    assert m
    assert not re.search(r'[–—]', m.group(0))
    assert not re.search(r'\son[a-z]+=', m.group(0))
