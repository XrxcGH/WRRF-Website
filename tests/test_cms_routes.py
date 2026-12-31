"""Staff CMS over HTTP: sign-in gate, roles, CSRF, every form, no-JavaScript list editing, public pages update at once."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from clock_support import freeze_today
from cms_support import (EDITOR_EMAIL, EDITOR_PASSWORD, XSS, admin_client, editor_client, file, make_editor, png_bytes,
                         post, text, token)
from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, do_login
from test_cms_store import _with_partials, test_blocks  # noqa: F401  (fixture)

STAFF_PAGES = ['/staff', '/staff/content', '/staff/events', '/staff/events/new', '/staff/people', '/staff/people/new',
               '/staff/documents', '/staff/photos', '/staff/sponsors', '/staff/pages', '/staff/pages/new',
               '/staff/messages', '/staff/account']
ADMIN_ONLY = ['/staff/users', '/staff/activity']


@pytest.fixture
def rapp(make_app, test_blocks):  # noqa: F811
    return _with_partials(make_app())


@pytest.fixture
def ac(rapp):
    return admin_client(rapp)


def _db(app, sql, params=None):
    from app import db
    with app.app_context():
        return db.all(sql, params)


def _one(app, sql, params=None):
    rows = _db(app, sql, params)
    return rows[0] if rows else None


# ------------------------------------------------------------------------- access
@pytest.mark.parametrize('path', STAFF_PAGES + ADMIN_ONLY + ['/staff/content?group=home'])
def test_anonymous_is_sent_to_sign_in(rapp, path):
    r = rapp.test_client().get(path)
    assert r.status_code == 302 and '/staff/login' in r.headers['Location']


@pytest.mark.parametrize('path', STAFF_PAGES + ADMIN_ONLY)
def test_admin_sees_every_staff_page(ac, path):
    r = ac.get(path)
    assert r.status_code == 200, path
    assert r.headers['Cache-Control'] == 'no-store'
    body = text(r)
    assert 'admin-shell' in body and 'aria-current="page"' in body


def test_editor_cannot_reach_admin_pages(rapp):
    c = editor_client(rapp)
    for path in ADMIN_ONLY:
        assert c.get(path).status_code == 403
    assert c.get('/staff').status_code == 200
    nav = text(c.get('/staff'))
    assert '/staff/users' not in nav and '/staff/activity' not in nav
    # admin-only actions
    assert post(c, '/staff/users', {'name': 'X', 'email': 'x@wrrf.org'}).status_code == 403
    assert post(c, '/staff/documents/folders', {'name': 'New folder'}, page='/staff/documents').status_code == 403
    with rapp.app_context():
        from app import db
        db.run("INSERT INTO contact_messages (name, email, message, created_at) VALUES ('A','a@x.test','m',?)", [db.now_iso()])
        mid = db.scalar('SELECT MAX(id) FROM contact_messages')
    assert post(c, f'/staff/messages/{mid}/delete', page='/staff/messages').status_code == 403
    assert post(c, f'/staff/messages/{mid}/archive', page='/staff/messages').status_code == 302


@pytest.mark.parametrize('path,data', [
    ('/staff/content', {'b.test_cms_text': 'csrf'}), ('/staff/events', {'title': 'x'}), ('/staff/people', {'name': 'x'}),
    ('/staff/documents', {}), ('/staff/photos', {'alt': 'x'}), ('/staff/sponsors', {'name': 'x'}),
    ('/staff/pages', {'title': 'x'}), ('/staff/users', {'name': 'x', 'email': 'x@wrrf.org'}),
])
def test_every_post_requires_csrf(ac, rapp, path, data):
    r = ac.post(path, data=data)
    assert r.status_code == 403
    r = ac.post(path, data={**data, '_csrf': 'forged'})
    assert r.status_code == 403
    assert _one(rapp, "SELECT value FROM content_blocks WHERE key = 'test_cms_text'")['value'] == 'Plain default'


def test_cross_site_post_rejected_even_with_token(ac):
    tok = token(ac, '/staff/content')
    r = ac.post('/staff/content', data={'_csrf': tok, 'b.test_cms_text': 'x'}, headers={'Origin': 'https://evil.example'})
    assert r.status_code == 403


# ------------------------------------------------------------------ website content
def test_content_page_groups_search_and_blocks(ac):
    body = text(ac.get('/staff/content?group=cms-test'))
    for key in ('test_cms_text', 'test_cms_html', 'test_cms_list', 'test_cms_image', 'test_cms_toggle'):
        assert f'id="block-{key}"' in body
    assert 'id="block-test_cms_image_alt"' not in body        # alt text sits inside its image block
    assert 'name="b.test_cms_image_alt"' in body
    assert 'data-unsaved-guard' in body and 'data-live-filter="#blocks"' in body
    body = text(ac.get('/staff/content?q=Test+toggle'))
    assert 'id="block-test_cms_toggle"' in body and 'id="block-test_cms_text"' not in body
    assert 'Nothing matches' in text(ac.get('/staff/content?q=zzzz-no-such-thing'))


def test_content_save_shows_on_public_page_immediately(ac, rapp):
    from flask import render_template_string
    r = post(ac, '/staff/content', {'_group': 'cms-test', '_action': 'save:test_cms_text', 'b.test_cms_text': 'Fresh words'},
             page='/staff/content?group=cms-test')
    assert r.status_code == 302 and '#block-test_cms_text' in r.headers['Location'] and 'saved=test_cms_text' in r.headers['Location']
    with rapp.test_request_context('/'):
        assert render_template_string('{{ blocks.test_cms_text }}') == 'Fresh words'
    page = text(ac.get(r.headers['Location']))
    assert 'Saved' in page and 'Last edited by' in page


def test_real_public_page_reflects_edit(ac, rapp):
    from app import content
    home = open(rapp.root_path + '/templates/pages/home.html', encoding='utf-8').read()
    keys = [k for k in re.findall(r'\{\{\s*blocks\.([a-z0-9_]+)\s*\}\}', home)
            if k in content.BY_KEY and content.BY_KEY[k]['type'] == 'text' and not k.endswith(('_url', '_email'))]
    if not keys:
        pytest.skip('home page prints no plain text block yet')
    key = keys[0]
    payload = 'Edited <script>alert(1)</script> & co'
    post(ac, '/staff/content', {'_action': f'save:{key}', f'b.{key}': payload}, page='/staff/content')
    body = text(rapp.test_client().get('/'))
    assert 'Edited &lt;script&gt;alert(1)&lt;/script&gt; &amp; co' in body
    assert '<script>alert(1)</script>' not in body


def test_content_validation_error_rerenders_and_saves_nothing(ac, rapp):
    r = post(ac, '/staff/content', {'_group': 'cms-test', '_action': 'save', 'b.test_cms_text': 'Changed',
                                    'b.test_cms_url': 'javascript:alert(1)'}, page='/staff/content')
    assert r.status_code == 400
    body = text(r)
    assert 'error-summary' in body and 'href="#f-b-test_cms_url"' in body and 'aria-invalid="true"' in body
    assert 'value="Changed"' in body                              # what the person typed is kept
    assert _one(rapp, "SELECT value FROM content_blocks WHERE key = 'test_cms_text'")['value'] == 'Plain default'


@pytest.mark.parametrize('payload', XSS)
def test_content_form_escapes_payloads(ac, payload):
    post(ac, '/staff/content', {'_group': 'cms-test', '_action': 'save', 'b.test_cms_text': payload,
                                'b.test_cms_area': payload, 'b.test_cms_html': payload}, page='/staff/content')
    body = text(ac.get('/staff/content?group=cms-test'))
    assert '<script>alert(1)</script>' not in body and 'onerror=alert(1)>' not in body and '<svg onload' not in body
    assert '<iframe src=//evil' not in body


def _list_form(rows, key='test_cms_list'):
    data = {f'l.{key}.present': '1', **{f'l.{key}._row.{i}': '1' for i in range(len(rows))},
            **{f'l.{key}.{n}': [] for n in ('title', 'body', 'rich', 'url', 'image', 'image_alt', 'shown')}}
    for i, r in enumerate(rows):
        for n in ('title', 'body', 'rich', 'url', 'image', 'image_alt', 'shown'):
            data[f'l.{key}.{n}'].append(r.get(n, ''))
    return data


def _titles(app):
    import json
    raw = _one(app, "SELECT value FROM content_blocks WHERE key = 'test_cms_list'")['value']
    return [r['title'] for r in json.loads(raw)]


def test_list_editor_works_without_javascript(ac, rapp):
    rows = [{'title': 'One', 'shown': 'on'}, {'title': 'Two', 'shown': 'off'}, {'title': 'Three', 'shown': 'on'}]
    # move "Three" up
    r = post(ac, '/staff/content', {'_group': 'cms-test', '_action': 'up:test_cms_list:2', **_list_form(rows)}, page='/staff/content')
    assert r.status_code == 302 and '#test_cms_list-row-1' in r.headers['Location']
    assert _titles(rapp) == ['One', 'Three', 'Two']
    rows = [{'title': t} for t in _titles(rapp)]
    post(ac, '/staff/content', {'_action': 'down:test_cms_list:0', **_list_form(rows)}, page='/staff/content')
    assert _titles(rapp) == ['Three', 'One', 'Two']
    rows = [{'title': t} for t in _titles(rapp)]
    post(ac, '/staff/content', {'_action': 'remove:test_cms_list:1', **_list_form(rows)}, page='/staff/content')
    assert _titles(rapp) == ['Three', 'Two']
    rows = [{'title': 'Three edited'}, {'title': 'Two'}]
    r = post(ac, '/staff/content', {'_action': 'add:test_cms_list', **_list_form(rows)}, page='/staff/content')
    assert _titles(rapp) == ['Three edited', 'Two', '']          # the edit was saved before the row was added
    page = text(ac.get(r.headers['Location']))
    assert 'id="test_cms_list-row-2"' in page and 'data-list-template' in page
    # reset puts the default list back
    post(ac, '/staff/content', {'_action': 'reset:test_cms_list'}, page='/staff/content')
    assert _titles(rapp) == ['One', 'Two', 'Three']


def test_list_field_validation_points_at_the_row(ac):
    rows = [{'title': 'ok', 'url': '/fine'}, {'title': 'bad', 'url': 'javascript:alert(1)'}]
    r = post(ac, '/staff/content', {'_action': 'save', **_list_form(rows)}, page='/staff/content')
    assert r.status_code == 400 and 'href="#f-l-test_cms_list-1-url"' in text(r)


def test_toggle_unchecked_saves_off(ac, rapp):
    post(ac, '/staff/content', {'_action': 'save', 'b.test_cms_toggle.present': '1'}, page='/staff/content')
    assert _one(rapp, "SELECT value FROM content_blocks WHERE key = 'test_cms_toggle'")['value'] == 'off'
    post(ac, '/staff/content', {'_action': 'save', 'b.test_cms_toggle.present': '1', 'b.test_cms_toggle': 'on'}, page='/staff/content')
    assert _one(rapp, "SELECT value FROM content_blocks WHERE key = 'test_cms_toggle'")['value'] == 'on'


def test_image_block_upload_through_form(ac, rapp):
    r = post(ac, '/staff/content', {'_action': 'save:test_cms_image', 'b.test_cms_image_alt': 'Purple square'},
             {'b.test_cms_image.file': file(png_bytes(), 'photo.png')}, page='/staff/content')
    assert r.status_code == 302
    val = _one(rapp, "SELECT value FROM content_blocks WHERE key = 'test_cms_image'")['value']
    assert re.fullmatch(r'/media/[0-9a-f]{32}\.png', val)
    assert rapp.test_client().get(val).status_code == 200
    # missing alt text on upload is refused, and the stored file is cleaned up
    from app import media
    with rapp.app_context():
        before = set(p.name for p in media.media_dir().iterdir())
    r = post(ac, '/staff/content', {'_action': 'save', 'b.test_cms_image_alt': ''},
             {'b.test_cms_image.file': file(png_bytes(), 'x.png')}, page='/staff/content')
    assert r.status_code == 400
    with rapp.app_context():
        assert set(p.name for p in media.media_dir().iterdir()) == before
    # an SVG through the content form is refused with a message
    r = post(ac, '/staff/content', {'_action': 'save', 'b.test_cms_image_alt': 'x'},
             {'b.test_cms_image.file': file(b'<svg xmlns="http://www.w3.org/2000/svg"/>', 'x.svg')}, page='/staff/content')
    assert r.status_code == 400 and 'SVG' in text(r)
    # remove image
    post(ac, '/staff/content', {'_action': 'clear:test_cms_image', 'b.test_cms_image': val, 'b.test_cms_image_alt': 'Purple square'},
         page='/staff/content')
    assert _one(rapp, "SELECT value FROM content_blocks WHERE key = 'test_cms_image'")['value'] == ''
    with rapp.app_context():
        assert not (media.media_dir() / val.rsplit('/', 1)[1]).exists()


def test_enter_key_default_button_is_save(ac):
    body = text(ac.get('/staff/content?group=cms-test'))
    form = body[body.index('id="content-form"'):]
    first_submit = re.search(r'<button[^>]*type="submit"[^>]*>', form).group(0)
    assert 'value="save"' in first_submit


# ------------------------------------------------------------------- collections
def test_events_flow(ac, rapp, monkeypatch):
    freeze_today(monkeypatch)    # the public calendar's upcoming list does not depend on the day the suite runs
    r = post(ac, '/staff/events', {'title': '', 'starts_on': '2027-02-30'}, page='/staff/events/new')
    assert r.status_code == 400 and 'error-summary' in text(r)
    r = post(ac, '/staff/events', {'title': 'CalGames 2027', 'kind': 'calgames', 'starts_on': '2027-10-15', 'ends_on': '2027-10-17',
                                   'url': '/calgames', 'featured': 'on', 'status': 'upcoming'}, page='/staff/events/new')
    assert r.status_code == 302
    ev = _one(rapp, "SELECT * FROM events WHERE title = 'CalGames 2027' AND starts_on = '2027-10-15'")
    assert ev['date_label'] == ''       # automatic text is built when shown, never stored
    # on the public calendar the new dated event sits in its own row (the date tile shows the range), after the three
    # Workshop Series 2026 days; the feature card at the top is still the first Series day
    cal = text(rapp.test_client().get('/calendar'))
    row = re.search(rf'<li class="event-item cal-row[^"]*" id="event-{ev["id"]}".*?</li>', cal, re.S)
    assert row, 'the new event is listed on /calendar'
    assert '<time class="event-date" datetime="2027-10-15">' in row.group(0) and '<span class="day is-range">15 to 17</span>' in row.group(0)
    assert f'href="/calendar/{ev["id"]}.ics"' in row.group(0)
    form = text(ac.get(f'/staff/events/{ev["id"]}'))
    assert 'data-date-preview="#date-preview"' in form and 'id="date-preview"' in form
    r = post(ac, f'/staff/events/{ev["id"]}', {'title': 'CalGames 2027', 'url': 'javascript:alert(1)'}, page='/staff/events')
    assert r.status_code == 400
    r = post(ac, f'/staff/events/{ev["id"]}/delete', page='/staff/events')
    assert r.status_code == 302 and not _one(rapp, 'SELECT 1 AS x FROM events WHERE id = ?', [ev['id']])
    r = post(ac, '/staff/events/99999/delete', page='/staff/events', follow=True)
    assert 'no longer exists' in text(r)
    assert ac.get('/staff/events/99999', follow_redirects=True).status_code == 200


def test_people_flow_with_photo(ac, rapp):
    r = post(ac, '/staff/people', {'name': 'Grace Hopper', 'kind': 'board', 'role': 'Director', 'active': 'on',
                                   'email': 'director@wrrf.org'},
             {'photo_file': file(png_bytes(), 'grace.jpg')}, page='/staff/people/new')
    assert r.status_code == 302
    p = _one(rapp, "SELECT * FROM people WHERE name = 'Grace Hopper'")
    assert p['photo'].startswith('/media/')
    assert 'Grace Hopper' in text(rapp.test_client().get('/board'))
    r = post(ac, '/staff/people', {'name': 'Bad Photo', 'kind': 'board'},
             {'photo_file': file(b'<html><script>alert(1)</script>', 'x.png')}, page='/staff/people/new')
    assert r.status_code == 400 and 'Photo' in text(r)
    assert not _one(rapp, "SELECT 1 AS x FROM people WHERE name = 'Bad Photo'")
    new_form = text(ac.get('/staff/people/new?kind=intern'))
    assert 'name="active"' in new_form and re.search(r'name="active" value="on"(?! checked)', new_form)
    post(ac, f'/staff/people/{p["id"]}/move', {'dir': 'up'}, page='/staff/people')
    post(ac, f'/staff/people/{p["id"]}/delete', page='/staff/people')
    assert not _one(rapp, 'SELECT 1 AS x FROM people WHERE id = ?', [p['id']])
    assert rapp.test_client().get(p['photo']).status_code == 404


def test_documents_flow_edit_button_works_without_js(ac, rapp):
    r = post(ac, '/staff/documents', {'visibility': 'public'}, {'file': file(b'%PDF-1.4\nhello', 'Packet.pdf')},
             page='/staff/documents')
    assert r.status_code == 302
    d = _one(rapp, "SELECT * FROM documents WHERE original_name = 'Packet.pdf'")
    page = text(ac.get('/staff/documents'))
    # The edit control still works without JavaScript, by a different route since the Fable 5.2 visual pass (SB-01,
    # SB-18): it was a <details> disclosure inside the row; it is now the row pattern of Staff Accounts and Sponsors,
    # an in-page link to the row's own form, which the stylesheet opens with :target when no script is running.
    link = f'href="#edit-doc-{d["id"]}" data-reveal="#edit-doc-{d["id"]}"'
    assert link in page, 'the Edit control is a real link to the form (works without JavaScript)'
    assert re.search(r'<form id="edit-doc-%d" class="form admin-inline-form"[^>]* hidden>' % d['id'], page)
    staff_css = (Path(__file__).resolve().parent.parent / 'public' / 'assets' / 'css' / 'pages' / 'staff.css').read_text(encoding='utf-8')
    assert 'html:not(.js) .admin-inline-form[hidden]:target { display: block !important; }' in staff_css
    assert 'onclick' not in page
    r = post(ac, f'/staff/documents/{d["id"]}', {'title': 'Team packet', 'visibility': 'staff', 'original_name': 'team-packet'},
             page='/staff/documents')
    d2 = _one(rapp, 'SELECT * FROM documents WHERE id = ?', [d['id']])
    assert d2['title'] == 'Team packet' and d2['visibility'] == 'staff' and d2['original_name'] == 'team-packet.pdf'
    r = post(ac, '/staff/documents', {}, {'file': file(b'<html>x</html>', 'page.html')}, page='/staff/documents')
    assert r.status_code == 400 and 'not allowed' in text(r)
    # folders: admins can add, rename, reorder and remove empty ones
    post(ac, '/staff/documents/folders', {'name': 'Sponsor Decks'}, page='/staff/documents')
    cat = _one(rapp, "SELECT * FROM doc_categories WHERE name = 'Sponsor Decks'")
    assert cat
    post(ac, f'/staff/documents/folders/{cat["id"]}', {'name': 'Sponsor Materials'}, page='/staff/documents')
    assert _one(rapp, 'SELECT name FROM doc_categories WHERE id = ?', [cat['id']])['name'] == 'Sponsor Materials'
    post(ac, f'/staff/documents/folders/{cat["id"]}/delete', page='/staff/documents')
    assert not _one(rapp, 'SELECT 1 AS x FROM doc_categories WHERE id = ?', [cat['id']])
    post(ac, f'/staff/documents/{d["id"]}/delete', page='/staff/documents')
    assert not _one(rapp, 'SELECT 1 AS x FROM documents WHERE id = ?', [d['id']])


def test_gallery_and_sponsors_flow(ac, rapp):
    r = post(ac, '/staff/photos', {'alt': 'Teams at the pit', 'section': 'calgames', 'active': 'on', 'release_confirmed': 'on'},
             {'image_file': file(png_bytes(), 'pit.jpg')}, page='/staff/photos')
    assert r.status_code == 302
    ph = _one(rapp, "SELECT * FROM gallery_photos WHERE alt = 'Teams at the pit'")
    with rapp.test_request_context('/'):
        from app import cms_store
        assert [p['id'] for p in cms_store.get_gallery('calgames')] == [ph['id']]
    r = post(ac, '/staff/photos', {'alt': ''}, {'image_file': file(png_bytes(), 'x.png')}, page='/staff/photos')
    assert r.status_code == 400
    post(ac, f'/staff/photos/{ph["id"]}', {'alt': 'Teams in the pit area', 'section': 'general', 'active': 'on'}, page='/staff/photos')
    assert _one(rapp, 'SELECT alt, section FROM gallery_photos WHERE id = ?', [ph['id']]) == {'alt': 'Teams in the pit area',
                                                                                              'section': 'general'}
    post(ac, f'/staff/photos/{ph["id"]}/delete', page='/staff/photos')
    assert rapp.test_client().get(ph['image']).status_code == 404

    r = post(ac, '/staff/sponsors', {'name': 'Acme', 'url': 'https://acme.example', 'kind': 'partner', 'active': 'on'},
             {'logo_file': file(png_bytes(mode='RGBA'), 'acme.png')}, page='/staff/sponsors')
    assert r.status_code == 302
    sp = _one(rapp, "SELECT * FROM sponsors WHERE name = 'Acme'")
    assert sp['logo'].startswith('/media/') and sp['logo'].endswith('.png')
    r = post(ac, '/staff/sponsors', {'name': 'Evil', 'url': 'javascript:alert(1)'}, page='/staff/sponsors')
    assert r.status_code == 400
    post(ac, f'/staff/sponsors/{sp["id"]}', {'name': 'Acme', 'url': 'https://acme.example', 'kind': 'partner', 'remove_logo': 'on',
                                            'active': 'on'}, page='/staff/sponsors')
    assert _one(rapp, 'SELECT logo FROM sponsors WHERE id = ?', [sp['id']])['logo'] is None


def test_custom_pages_flow_and_public_route(ac, rapp):
    r = post(ac, '/staff/pages', {'title': 'Sponsor Thanks', 'summary': 'Thank you.', 'body': '<h2>Thanks</h2><script>x()</script>',
                                  'published': ''}, page='/staff/pages/new')
    assert r.status_code == 302
    p = _one(rapp, "SELECT * FROM pages WHERE slug = 'sponsor-thanks'")
    anon = rapp.test_client()
    assert anon.get('/p/sponsor-thanks').status_code == 404              # draft
    staff_view = ac.get('/p/sponsor-thanks')
    assert staff_view.status_code == 200 and 'Draft' in text(staff_view)
    post(ac, f'/staff/pages/{p["id"]}', {'title': 'Sponsor Thanks', 'slug': 'sponsor-thanks', 'body': p['body'], 'published': 'on',
                                         'show_in_footer': 'on'}, page='/staff/pages')
    r = anon.get('/p/sponsor-thanks')
    body = text(r)
    assert r.status_code == 200 and re.search(r'<h2 id="sec-thanks">Thanks</h2>', body) and '<script>x()' not in body
    r = post(ac, '/staff/pages', {'title': 'Clash', 'slug': 'sponsor-thanks'}, page='/staff/pages/new')
    assert r.status_code == 400 and 'already uses' in text(r)
    assert anon.get('/p/..%2f..%2fetc').status_code == 404
    post(ac, f'/staff/pages/{p["id"]}/delete', page='/staff/pages')
    assert anon.get('/p/sponsor-thanks').status_code == 404


def test_messages_flow(ac, rapp):
    with rapp.app_context():
        from app import db
        db.run("INSERT INTO contact_messages (name, email, subject, topic, message, created_at) VALUES "
               "('Sam <b>', 'sam@example.test?bcc=evil@example.test', '<script>alert(1)</script>', 'Teams', 'Line 1\nLine 2', ?)",
               [db.now_iso()])
        mid = db.scalar('SELECT MAX(id) FROM contact_messages')
    page = text(ac.get('/staff/messages'))
    assert '<script>alert(1)</script>' not in page and 'Sam &lt;b&gt;' in page and 'Line 1<br>' in page
    assert 'bcc=' not in re.sub(r'<p[^>]*>.*?</p>', '', page) or 'mailto:sam@example.test?bcc' not in page
    post(ac, f'/staff/messages/{mid}/read', page='/staff/messages')
    assert _one(rapp, 'SELECT is_read FROM contact_messages WHERE id = ?', [mid])['is_read'] == 1
    post(ac, f'/staff/messages/{mid}/archive', page='/staff/messages')
    assert 'Move to inbox' in text(ac.get('/staff/messages?view=archived'))
    post(ac, f'/staff/messages/{mid}/restore', {'view': 'archived'}, page='/staff/messages')
    assert _one(rapp, 'SELECT is_archived FROM contact_messages WHERE id = ?', [mid])['is_archived'] == 0
    post(ac, f'/staff/messages/{mid}/delete', page='/staff/messages')
    assert not _one(rapp, 'SELECT 1 AS x FROM contact_messages WHERE id = ?', [mid])


def test_reply_link_cannot_inject_headers(rapp):
    from app.routes.admin_messages import reply_href
    assert reply_href({'email': 'sam@example.test', 'subject': 'Hi & bye'}) == 'mailto:sam@example.test?subject=Re%3A%20Hi%20%26%20bye'
    assert reply_href({'email': 'a@b.test?bcc=evil@example.test'}) == ''
    assert reply_href({'email': 'a@b.test\r\nBcc: x@y.test'}) == ''


# ------------------------------------------------------------------------- users
def test_user_create_reset_and_session_invalidation(ac, rapp):
    r = post(ac, '/staff/users', {'name': 'New Person', 'email': 'NEW@wrrf.org', 'role': 'editor'}, page='/staff/users')
    assert r.status_code == 200
    body = text(r)
    pw = re.search(r'id="temp-pw" type="text" value="([^"]+)"', body).group(1)
    assert len(pw) >= 12
    u = _one(rapp, "SELECT * FROM users WHERE email = 'new@wrrf.org'")
    assert u['must_change_password'] == 1
    # the temporary password works, but only the account page is reachable until it is changed
    c = rapp.test_client()
    r = do_login(c, 'new@wrrf.org', pw)
    assert r.headers['Location'].endswith('/staff/account')
    assert c.get('/staff/content').status_code == 302
    # admin resets it: the old session is signed out everywhere
    r = post(ac, f'/staff/users/{u["id"]}/reset', page='/staff/users')
    new_pw = re.search(r'id="temp-pw" type="text" value="([^"]+)"', text(r)).group(1)
    assert new_pw != pw
    assert '/staff/login' in c.get('/staff/account').headers.get('Location', '')
    # duplicate and invalid emails
    assert post(ac, '/staff/users', {'name': 'Dup', 'email': 'new@wrrf.org'}, page='/staff/users').status_code == 400
    assert post(ac, '/staff/users', {'name': 'Bad', 'email': 'nope'}, page='/staff/users').status_code == 400
    assert 'value="' + pw not in text(ac.get('/staff/users'))       # shown once only


def test_deactivate_signs_user_out_and_last_admin_guard(ac, rapp):
    eid = make_editor(rapp)
    c = rapp.test_client()
    do_login(c, EDITOR_EMAIL, EDITOR_PASSWORD)
    assert c.get('/staff').status_code == 200
    post(ac, f'/staff/users/{eid}', {'name': 'Eddie Editor', 'email': EDITOR_EMAIL, 'role': 'editor', 'active': ''}, page='/staff/users')
    assert c.get('/staff').status_code == 302                     # signed out at once
    assert do_login(c, EDITOR_EMAIL, EDITOR_PASSWORD).status_code == 401
    admin = _one(rapp, 'SELECT id FROM users WHERE email = ?', [ADMIN_EMAIL])['id']
    r = post(ac, f'/staff/users/{admin}', {'name': 'Me', 'email': ADMIN_EMAIL, 'role': 'editor', 'active': 'on'},
             page='/staff/users', follow=True)
    assert 'cannot remove your own' in text(r)
    assert _one(rapp, 'SELECT role FROM users WHERE id = ?', [admin])['role'] == 'admin'


def test_account_page_password_rules(ac):
    body = text(ac.get('/staff/account'))
    assert 'data-password-rules="#pw-rules"' in body and 'data-match="#pw-new"' in body and 'data-password-toggle' in body
    r = post(ac, '/staff/account/password', {'current_password': ADMIN_PASSWORD, 'new_password': 'short',
                                             'confirm_password': 'short'}, page='/staff/account')
    assert r.status_code == 400 and 'was not changed' in text(r)


def test_login_page_and_error(rapp):
    c = rapp.test_client()
    body = text(c.get('/staff/login'))
    assert 'autocomplete="current-password"' in body and 'name="next"' in body
    tok = token(c, '/staff/login')
    r = c.post('/staff/login', data={'_csrf': tok, 'email': ADMIN_EMAIL, 'password': 'wrong'})
    assert r.status_code == 401 and 'role="alert"' in text(r) and 'aria-invalid="true"' in text(r)


def test_dashboard_counts_and_activity(ac, rapp):
    post(ac, '/staff/content', {'_action': 'save', 'b.test_cms_text': 'Dashboard check'}, page='/staff/content')
    body = text(ac.get('/staff'))
    assert 'Edited content' in body and 'admin-tile' in body
    assert 'Edited content' in text(ac.get('/staff/activity'))


def test_error_pages_have_search_and_links(rapp):
    r = rapp.test_client().get('/no-such-page-here')
    body = text(r)
    assert r.status_code == 404 and 'action="/search"' in body and 'name="q"' in body
    assert 'id="error-q"' in body and 'value="no such page here"' not in body  # empty box with a placeholder (H12)
    assert 'href="/calendar"' in body
