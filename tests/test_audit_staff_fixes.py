"""Audit findings in the staff area: pictures that did not save, stored date text, hidden photos, sign-in limits,
stale account forms, the last administrator, countdowns, and page order. All data here is made up."""
from __future__ import annotations

import re

from clock_support import freeze_today
from cms_support import admin_id, editor_client, file, make_editor, png_bytes, post, text
from test_cms_routes import ac, rapp  # noqa: F401  (fixtures)
from test_cms_store import test_blocks  # noqa: F401  (fixture used by rapp)


def _one(app, sql, params=None):
    from app import db
    with app.app_context():
        rows = db.all(sql, params)
        return rows[0] if rows else None


def _run(app, sql, params=None):
    from app import db
    with app.app_context():
        db.run(sql, params)


def test_failed_save_does_not_leave_the_form_pointing_at_a_deleted_picture(ac, rapp):  # noqa: F811
    r = post(ac, '/staff/content', {'_group': 'cms-test', '_action': 'save', 'b.test_cms_image': '', 'b.test_cms_image_alt': ''},
             {'b.test_cms_image.file': file(png_bytes(), 'x.png')}, page='/staff/content')
    body = text(r)
    assert r.status_code == 400 and 'choose the picture again' in body
    assert not re.search(r'value="/media/[0-9a-f]{32}', body)
    assert 'aria-describedby="h-f-b-test_cms_image_alt e-f-b-test_cms_image_alt"' in body


def test_media_address_without_a_file_is_refused(ac, rapp):  # noqa: F811
    r = post(ac, '/staff/content', {'_action': 'save', 'b.test_cms_image': '/media/' + 'a' * 32 + '.png',
                                    'b.test_cms_image_alt': 'A robot'}, page='/staff/content')
    assert r.status_code == 400 and 'there is no picture at that address' in text(r)
    assert not _one(rapp, "SELECT 1 AS x FROM content_blocks WHERE key = 'test_cms_image' AND value <> ''")
    # an address that was already stored does not keep staff from saving the other fields
    old = '/media/' + 'b' * 32 + '.png'
    _run(rapp, "UPDATE content_blocks SET value = ? WHERE key = 'test_cms_image'", [old])
    r = post(ac, '/staff/content', {'_action': 'save', 'b.test_cms_image': old, 'b.test_cms_image_alt': 'A field'},
             page='/staff/content')
    assert r.status_code < 400


def test_automatic_date_text_is_never_stored(rapp):  # noqa: F811
    from app import cms_store, search
    with rapp.test_request_context('/'):
        who = admin_id(rapp)
        form = {'title': 'Practice Day', 'starts_on': '2027-03-06', 'date_label': ''}
        eid = cms_store.create_event(form, who)
        assert cms_store.get_event(eid)['date_label'] == ''
        assert any('March 6, 2027' in str(item) for item in search._record_index(False))

        def save(**changes):
            stored = cms_store.get_event(eid)
            cms_store.update_event(eid, {**form, 'date_label': stored['date_label'], **changes}, who)
            return cms_store.get_event(eid)['date_label']

        assert save(starts_on='', date_label='2027 dates to be announced') == '2027 dates to be announced'
        assert save(starts_on='2027-03-13') == ''                    # undated gets dates: old words go
        assert save(starts_on='2027-03-13', date_label='Saturday morning') == 'Saturday morning'
        assert save(starts_on='2027-03-13') == 'Saturday morning'    # same dates: kept
        assert save(starts_on='2027-03-20') == ''                    # new dates, text not edited
        assert save(starts_on='2027-03-27', date_label='Spring session') == 'Spring session'


def test_hidden_photo_is_not_public(ac, rapp):  # noqa: F811
    post(ac, '/staff/photos', {'alt': 'A practice field', 'section': 'general', 'active': 'on',
                               'release_confirmed': 'on'},
         {'image_file': file(png_bytes(), 'field.png')}, page='/staff/photos')
    url = _one(rapp, "SELECT image FROM gallery_photos WHERE alt = 'A practice field'")['image']
    visitor = rapp.test_client()
    assert visitor.get(url).headers['Cache-Control'] == 'public, max-age=3600'
    _run(rapp, 'UPDATE gallery_photos SET active = 0 WHERE image = ?', [url])
    assert visitor.get(url).status_code == 404
    seen = ac.get(url)
    assert seen.status_code == 200 and 'no-store' in seen.headers['Cache-Control']
    post(ac, '/staff/content', {'_action': 'save', 'b.test_cms_image': url, 'b.test_cms_image_alt': 'A field'},
         page='/staff/content')
    assert visitor.get(url).status_code == 200                       # also a picture block: the page keeps it


def test_allow_sign_in_and_reset_clear_that_address_only(ac, rapp):  # noqa: F811
    from app.security import LIMITERS
    eid = make_editor(rapp)
    mine, other = 'editor@example.test', 'other@example.test'
    for action in ('unlock', 'reset'):
        for email in (mine, other):
            for _ in range(10):
                LIMITERS['login_email'].hit(email)
                LIMITERS['login_fail'].hit(f'{email}|203.0.113.5')
        post(ac, f'/staff/users/{eid}/{action}', page='/staff/users')
        assert LIMITERS['login_email'].peek(mine) == 0 and LIMITERS['login_fail'].peek(f'{mine}|203.0.113.5') == 0
        assert LIMITERS['login_email'].peek(other) and LIMITERS['login_fail'].peek(f'{other}|203.0.113.5')


def test_an_old_accounts_page_cannot_reactivate(ac, rapp):  # noqa: F811
    from app import cms_store
    eid = make_editor(rapp)
    with rapp.app_context():
        old = cms_store.row_version('users', eid)
    _run(rapp, 'UPDATE users SET active = 0 WHERE id = ?', [eid])
    r = post(ac, f'/staff/users/{eid}', {'name': 'Eddie Editor', 'email': 'editor@example.test', 'role': 'editor',
                                         'active': 'on', '_version': old}, page='/staff/users')
    assert r.status_code == 400 and 'Someone else saved this account' in text(r)
    assert _one(rapp, 'SELECT active FROM users WHERE id = ?', [eid])['active'] == 0


def test_last_admin_is_counted_inside_the_write(ac, rapp, monkeypatch):  # noqa: F811
    from app import cms_store, db
    me = admin_id(rapp)
    other = make_editor(rapp, email='second@example.test', role='admin')
    real, calls = cms_store.check_version, []

    def demoted_meanwhile(table, record_id, form):
        calls.append(1)
        if len(calls) == 2:            # inside the transaction: the other administrator's change has just landed
            db.run("UPDATE users SET role = 'editor' WHERE id = ?", [me])
        real(table, record_id, form)

    monkeypatch.setattr(cms_store, 'check_version', demoted_meanwhile)
    r = post(ac, f'/staff/users/{other}', {'name': 'Second Admin', 'email': 'second@example.test', 'role': 'editor',
                                           'active': 'on'}, page='/staff/users')
    assert r.status_code == 302
    assert _one(rapp, 'SELECT role FROM users WHERE id = ?', [other])['role'] == 'admin'


def test_countdowns_agree(rapp, monkeypatch):  # noqa: F811
    freeze_today(monkeypatch)
    _run(rapp, "DELETE FROM events WHERE title <> 'CalGames 2027'")
    _run(rapp, "UPDATE events SET starts_on = '2027-10-15', ends_on = '2027-10-17' WHERE title = 'CalGames 2027'")
    client = rapp.test_client()
    for path in ('/', '/calendar', '/calgames'):
        body = text(client.get(path))
        assert 'data-countdown="2027-10-15T08:00:00-07:00"' in body, path
        assert 'data-countdown-end="2027-10-17T18:00:00-07:00"' in body, path


def test_page_arrows_follow_the_listed_order_when_numbers_tie(rapp):  # noqa: F811
    from app import cms_store
    with rapp.test_request_context('/'):
        who = admin_id(rapp)
        _run(rapp, 'DELETE FROM pages')
        for title in ('Cedar', 'Alder', 'Birch'):
            cms_store.create_page({'title': title, 'sort': '0'}, {}, who)
        cedar = next(p['id'] for p in cms_store.list_pages_admin() if p['title'] == 'Cedar')
        cms_store.move_record('pages', cedar, 'up', who)
        assert [p['title'] for p in cms_store.list_pages_admin()] == ['Alder', 'Cedar', 'Birch']


def test_failed_save_of_a_list_picture_restores_the_row(ac, rapp):  # noqa: F811
    key = 'test_cms_list'
    fields = ('title', 'body', 'rich', 'url', 'image', 'image_alt', 'shown')
    data = {'_group': 'cms-test', '_action': 'save', f'l.{key}.present': '1', f'l.{key}._row.0': '1',
            **{f'l.{key}.{n}': '' for n in fields}, f'l.{key}.title': 'One'}
    r = post(ac, '/staff/content', data, {f'l.{key}.image.file.0': file(png_bytes(), 'x.png')}, page='/staff/content')
    body = text(r)
    assert r.status_code == 400 and 'choose the picture again' in body
    assert f'id="e-f-l-{key}-image-file-0"' in body
    assert not re.search(r'value="/media/[0-9a-f]{32}', body)


def test_one_is_singular(rapp):  # noqa: F811
    _run(rapp, "DELETE FROM people WHERE kind = 'intern'")
    _run(rapp, "INSERT INTO people (kind, name, role) VALUES ('intern', 'Test Person', 'Intern')")
    assert '<strong class="about-count">1</strong> intern.' in text(rapp.test_client().get('/about'))


def test_an_ended_event_is_listed_with_the_past_ones(ac, rapp):  # noqa: F811
    _run(rapp, "INSERT INTO events (title, starts_on, status) VALUES ('Ended workshop day', '2020-02-01', 'upcoming')")
    html = text(ac.get('/staff/events'))
    upcoming, past = html.split('<summary class="admin-panel-head">', 1)
    assert 'Ended workshop day' not in upcoming and 'Ended workshop day' in past
    assert 'Mark as past' in past                                    # staff can still settle it


def test_editors_cannot_open_safety_messages(ac, rapp, monkeypatch):  # noqa: F811
    from app import cms_store
    visitor = rapp.test_client()
    for topic, subject in (('Safety concern', 'A private report'), ('Media and press', 'Safety at load-in'), ('Sponsorship', 'A gift')):
        assert post(visitor, '/contact', {'name': 'Pat Sender', 'email': 'pat@example.test', 'topic': topic,
                                          'subject': subject, 'message': f'Made-up text: {subject}.'},
                    page='/contact').status_code == 302
    private = [_one(rapp, 'SELECT id FROM contact_messages WHERE subject = ?', [s])['id']
               for s in ('A private report', 'Safety at load-in')]
    ed = editor_client(rapp)
    for view in ('', '?view=unread', '?view=archived'):
        page = text(ed.get('/staff/messages' + view))
        assert 'A private report' not in page and 'Safety at load-in' not in page
    assert 'A gift' in text(ed.get('/staff/messages')) and 'administrators only' in text(ed.get('/staff/messages'))
    home = text(ed.get('/staff'))
    assert 'A private report' not in home and 'Safety at load-in' not in home and 'A gift' in home
    with rapp.app_context():
        assert cms_store.message_counts(True)['unread'] - cms_store.message_counts()['unread'] == 2
    for mid in private:
        for action in ('read', 'unread', 'archive', 'restore', 'delete'):
            assert post(ed, f'/staff/messages/{mid}/{action}', {}, page='/staff/messages').status_code == 403
        assert _one(rapp, 'SELECT is_read, is_archived FROM contact_messages WHERE id = ?', [mid]) == {'is_read': 0, 'is_archived': 0}
    assert 'A private report' in text(ac.get('/staff/messages')) and 'A private report' in text(ac.get('/staff'))
    monkeypatch.setattr(cms_store, 'SAFETY_READERS', ('admin', 'editor'))     # the one place to change it
    assert 'A private report' in text(ed.get('/staff/messages'))


def test_older_safety_messages_are_flagged_once(rapp):  # noqa: F811
    import importlib
    from app import db
    with rapp.app_context():
        for topic, subject in (('Safety concern', 'x1'), ('General', 'About SAFETY'), ('General', 'x3')):
            db.run('INSERT INTO contact_messages (name, email, topic, subject, message, created_at) '
                   "VALUES ('A', 'a@x.test', ?, ?, 'm', ?)", [topic, subject, db.now_iso()])
        db.run("DELETE FROM wrrf_meta WHERE key LIKE '%safety-messages-v1%'")
        importlib.import_module('app.migrations.195_safety_messages').run(db.get_db())
        assert [r['safety'] for r in db.all('SELECT safety FROM contact_messages ORDER BY id DESC LIMIT 3')] == [0, 1, 1]


def _safety_setting_forms():
    from app import content
    topics = {'l.contact_form_topics.present': '1'}
    for i, row in enumerate(content.default_list('contact_form_topics')):
        topics[f'l.contact_form_topics._row.{i}'] = '1'
        for name, value in dict(row, key='general' if row['key'] == 'safety' else row['key']).items():
            topics.setdefault(f'l.contact_form_topics.{name}', []).append(value)
    return {
        'contact_safety_email': {'b.contact_safety_email': 'other@example.test'},
        'safety_address_live': {'b.safety_address_live': 'on', 'b.safety_address_live.present': '1'},
        'contact_email': {'b.contact_email': 'other@example.test'},
        'emails_live': {'b.emails_live': 'on', 'b.emails_live.present': '1'},
        'contact_form_topics': topics,
    }


def test_only_administrators_change_the_contact_settings(ac, rapp):  # noqa: F811
    from app import cms_store
    ed = editor_client(rapp)
    forms = _safety_setting_forms()
    assert set(forms) == set(cms_store.SAFETY_SETTINGS)

    def stored(key):
        return _one(rapp, 'SELECT value FROM content_blocks WHERE key = ?', [key])['value']

    def logged(action, key):
        return _one(rapp, 'SELECT COUNT(*) AS n FROM audit_log WHERE action = ? AND detail = ?', [action, key])['n']

    for key, data in forms.items():
        before = stored(key)
        r = post(ed, '/staff/content', {'_action': 'save', 'b.contact_sent_title': 'Mixed in', **data}, page='/staff/content')
        assert r.status_code == 400 and 'only administrators can change this' in text(r), key
        assert stored(key) == before and stored('contact_sent_title') != 'Mixed in', key
        assert logged('content_updated', key) == 0, key
        assert post(ac, '/staff/content', {'_action': 'save', **data}, page='/staff/content').status_code == 302, key
        changed = stored(key)
        assert changed != before and logged('content_updated', key) == 1, key
        post(ed, '/staff/content', {'_action': f'reset:{key}'}, page='/staff/content')
        assert stored(key) == changed and logged('content_reset', key) == 0, key
        post(ac, '/staff/content', {'_action': f'reset:{key}'}, page='/staff/content')
        assert stored(key) == before and logged('content_reset', key) == 1, key


def test_editors_see_the_contact_settings_without_fields(ac, rapp):  # noqa: F811
    ed = editor_client(rapp)
    pages = ''.join(text(ed.get(f'/staff/content?group={g}')) for g in ('global', 'contact'))
    assert pages.count('Only administrators can change this') == 5
    for name in ('b.contact_safety_email', 'b.safety_address_live', 'b.contact_email', 'b.emails_live', 'l.contact_form_topics.'):
        assert f'name="{name}' not in pages, name
    assert '<li>Safety concern</li>' in pages and 'You can change any other address in this group.' in pages
    assert 'You can change any other address' not in text(ac.get('/staff/content?group=global'))
    for client, words in ((ed, 'See the setting'), (ac, 'Switch it on')):
        dash = text(client.get('/staff'))
        for key in ('emails_live', 'safety_address_live'):
            assert words in dash.split(f'id="hidden-{key}"', 1)[1].split('</li>', 1)[0], (words, key)
    assert post(ed, '/staff/content', {'_action': 'save', 'b.contact_sent_title': 'Sent'}, page='/staff/content').status_code == 302
    assert 'name="b.contact_safety_email"' in text(ac.get('/staff/content?group=global'))
