"""Regression tests for the December 2026 audit, batch 1 (stale staff edits, the Pacific date, the search index,
image deletion, and old Conference links)."""
from __future__ import annotations

import html
import re
import sqlite3
import threading
import time

import pytest

from cms_support import admin_client, post
from test_staff_content_editor import _multipart

GROUP = '/staff/content?group=merch'


def fields(page: str) -> dict:
    """What a browser would post from the content form on this page (no list rows needed on Merch text blocks)."""
    form = page[page.index('id="content-form"'):]
    out = {}
    for tag in re.findall(r'<input\b[^>]*>', form):
        name, value = re.search(r'\bname="([^"]*)"', tag), re.search(r'\bvalue="([^"]*)"', tag)
        if not name or 'type="file"' in tag or ('type="checkbox"' in tag and ' checked' not in tag):
            continue
        out.setdefault(html.unescape(name.group(1)), []).append(html.unescape(value.group(1)) if value else '')
    for name, value in re.findall(r'<textarea\b[^>]*\bname="([^"]*)"[^>]*>(.*?)</textarea>', form, re.S):
        out.setdefault(html.unescape(name), []).append(html.unescape(value))
    for name, body in re.findall(r'<select\b[^>]*\bname="([^"]*)"[^>]*>(.*?)</select>', form, re.S):
        picked = re.search(r'value="([^"]*)" selected', body)
        out.setdefault(html.unescape(name), []).append(picked.group(1) if picked else '')
    return {k: v for k, v in out.items() if '__INDEX__' not in k}


def open_form(client, url=GROUP) -> dict:
    page = re.sub(r'<template\b.*?</template>', '', client.get(url).get_data(as_text=True), flags=re.S)
    return fields(page)


def send(client, data, **changes):
    data = {**data, **{k.replace('__', '.', 1): v for k, v in changes.items()}}
    data['_action'] = data.get('_action') if isinstance(data.get('_action'), str) else 'save'
    # Built the way a browser does: the test client leaves out a line break after an empty field, and a long form is then
    # misread when that field sits at a 64 KB read edge.
    body, ctype = _multipart([(k, x) for k, v in data.items() for x in (v if isinstance(v, list) else [v])])
    return client.post('/staff/content', data=body, content_type=ctype)


def value(app, key):
    from app import content_store
    with app.app_context():
        content_store.invalidate()
        return content_store.block(key)


# ------------------------------------------------------------------------------------------------ A1
def test_a_later_save_keeps_what_only_the_other_person_changed(app):
    c = admin_client(app)
    a, b = open_form(c), open_form(c)
    assert send(c, a, b__merch_crumb_home='Start').status_code == 302
    assert send(c, b, b__merch_eyebrow='Shop WRRF').status_code == 302
    assert value(app, 'merch_crumb_home') == 'Start'
    assert value(app, 'merch_eyebrow') == 'Shop WRRF'


def test_the_same_field_changed_twice_is_a_conflict_that_keeps_the_typed_text(app):
    c = admin_client(app)
    a, b = open_form(c), open_form(c)
    send(c, a, b__merch_eyebrow='First version')
    r = send(c, b, b__merch_eyebrow='Second version', b__merch_crumb_home='Start')
    page = r.get_data(as_text=True)
    assert r.status_code == 400
    assert 'someone else changed this' in page and 'First version' in page and 'Second version' in page
    assert value(app, 'merch_eyebrow') == 'First version' and value(app, 'merch_crumb_home') != 'Start'
    # the page that came back carries the new fingerprint: saving it again is a decision, not an accident
    again = fields(re.sub(r'<template\b.*?</template>', '', page, flags=re.S))
    assert send(c, again).status_code == 302
    assert value(app, 'merch_eyebrow') == 'Second version' and value(app, 'merch_crumb_home') == 'Start'


def test_an_untouched_page_saves_nothing_in_any_group(app):
    from app import content
    from app.cms_store import slugify
    from app.routes.admin_content import FORM_PARTS_MAX
    c = admin_client(app)
    for group in content.pages():
        form = open_form(c, f'/staff/content?group={slugify(group)}')
        parts = sum(len(v) for v in form.values())
        assert parts < FORM_PARTS_MAX / 2, f'{group}: {parts} fields, too close to the limit the server accepts'
        r = send(c, open_form(c, f'/staff/content?group={slugify(group)}'))
        assert r.status_code == 302, group
    from app import cms_store
    with app.app_context():
        assert cms_store.edited_block_count() == 0


def test_lists_and_row_buttons_are_covered(app):
    from app import cms_store, content
    key = next(b['key'] for b in content.CONTENT_BLOCKS if b['type'] == 'list' and len(content.default_list(b['key'])) > 1
               and b['page'] == 'Contact' and any(f['name'] == 'text' for f in b['schema']))
    with app.app_context():
        rows = cms_store._stored_list(key)
        base = {key: cms_store.block_base(key, rows)}
        theirs = [dict(rows[0], text='Changed by A'), *rows[1:]]
        cms_store.save_list(key, theirs, 1)
        # untouched by B: left alone
        assert cms_store.concurrent_changes({}, {key: rows}, base) == ({key}, {})
        # B removed or moved a row: both changed the list
        for mine in (rows[1:], [rows[1], rows[0], *rows[2:]]):
            _, conflicts = cms_store.concurrent_changes({}, {key: mine}, base)
            assert 'l.' + key in conflicts
            with pytest.raises(cms_store.ValidationError):
                cms_store.save_blocks({}, 1, {key: mine}, base)
        assert cms_store._stored_list(key)[0]['text'] == 'Changed by A'


def test_reset_does_not_drop_a_newer_version(app):
    c = admin_client(app)
    a, b = open_form(c), open_form(c)
    send(c, a, b__merch_eyebrow='First version')
    r = c.post('/staff/content', data={**b, '_action': 'reset:merch_eyebrow'}, content_type='multipart/form-data')
    assert r.status_code == 400 and value(app, 'merch_eyebrow') == 'First version'


RECORDS = {
    'events': ('/staff/events/{id}', 'title', {'title': 'Test Event', 'status': 'upcoming', 'kind': 'other'}),
    'people': ('/staff/people/{id}', 'name', {'name': 'Test Person', 'kind': 'board'}),
    'pages': ('/staff/pages/{id}', 'title', {'title': 'Test Page', 'slug': 'test-page'}),
    'sponsors': ('/staff/sponsors/{id}', 'name', {'name': 'Test Sponsor', 'kind': 'sponsor'}),
    'gallery_photos': ('/staff/photos/{id}', 'alt', {'alt': 'A test robot', 'section': 'general'}),
    'documents': ('/staff/documents/{id}', 'title', {'title': 'Test Document', 'visibility': 'staff'}),
}


@pytest.mark.parametrize('table', RECORDS)
def test_record_forms_refuse_a_stale_save_and_keep_the_text(app, table):
    from app import cms_store, db
    c = admin_client(app)
    path, main, data = RECORDS[table]
    with app.app_context():
        if table == 'events':
            rid = cms_store.create_event(data, 1)
        elif table == 'people':
            rid = cms_store.create_person(data, {}, 1)
        elif table == 'pages':
            rid = cms_store.create_page(data, {}, 1)
        elif table == 'sponsors':
            rid = cms_store.create_sponsor(data, {}, 1)
        elif table == 'gallery_photos':
            rid = db.run("INSERT INTO gallery_photos (image, alt, section, sort, active, created_at) VALUES "
                         "('/assets/img/x.png', 'A test robot', 'general', 0, 1, '2026-12-01')").lastrowid
        else:
            rid = db.run("INSERT INTO documents (title, stored_name, original_name, mime, size, visibility, uploaded_at) "
                         "VALUES ('Test Document', 'x.pdf', 'x.pdf', 'application/pdf', 1, 'staff', '2026-12-01')").lastrowid
        old = cms_store.row_version(table, rid)
    url = path.format(id=rid)
    shown = c.get(url if table in ('events', 'people', 'pages') else url.rsplit('/', 1)[0]).get_data(as_text=True)
    assert f'name="_version" value="{old}"' in shown
    assert post(c, url, {**data, main: 'Saved First', '_version': old}).status_code == 302
    r = post(c, url, {**data, main: 'Typed Second', '_version': old})
    page = r.get_data(as_text=True)
    assert r.status_code == 400 and 'after you opened it' in page and 'Typed Second' in page
    with app.app_context():
        assert db.scalar(f'SELECT {main} FROM {table} WHERE id = ?', [rid]) == 'Saved First'
        new = cms_store.row_version(table, rid)
    assert f'value="{new}"' in page
    assert post(c, url, {**data, main: 'Typed Second', '_version': new}).status_code == 302


@pytest.mark.parametrize('table, extra, column', [
    ('events', {'starts_on': '2027-01-09', 'ends_on': '2027-01-10'}, 'starts_on'),
    ('documents', {'status': 'adopted', 'adopted_on': '2026-06-01'}, 'adopted_on'),
    ('gallery_photos', {'taken_on': '2026-10-17'}, 'taken_on')])
def test_forms_save_a_real_date_and_refuse_an_impossible_one(app, table, extra, column):
    from app import cms_store, db
    c = admin_client(app)
    path, _main, data = RECORDS[table]
    with app.app_context():
        if table == 'events':
            rid = cms_store.create_event(data, 1)
        elif table == 'documents':
            rid = db.run("INSERT INTO documents (title, stored_name, original_name, mime, size, visibility, uploaded_at) "
                         "VALUES ('Test Document', 'x.pdf', 'x.pdf', 'application/pdf', 1, 'staff', '2026-12-01')").lastrowid
        else:
            rid = db.run("INSERT INTO gallery_photos (image, alt, section, sort, active, created_at) VALUES "
                         "('/assets/img/x.png', 'A test robot', 'general', 0, 1, '2026-12-01')").lastrowid
    url = path.format(id=rid)
    assert post(c, url, {**data, **extra}).status_code == 302
    with app.app_context():
        assert db.scalar(f'SELECT {column} FROM {table} WHERE id = ?', [rid]) == extra[column]
    assert post(c, url, {**data, **extra, column: '2026-02-30'}).status_code == 400


# ------------------------------------------------------------------------------------------------ A2
def test_the_last_evening_is_still_today_on_a_utc_server(client, monkeypatch):
    monkeypatch.setenv('WRRF_NOW', '2026-12-07T01:00:00+00:00')     # 5 p.m. Pacific on Business Day, December 6
    assert 'Business Day is today' in client.get('/conference').get_data(as_text=True)
    from app.queries import past_events, upcoming_events
    with client.application.app_context():
        assert any('Business Day' in e['title'] for e in upcoming_events())
        assert not any('Business Day' in e['title'] for e in past_events())
    assert 'Last event: Sunday, December 6' not in client.get('/').get_data(as_text=True)
    monkeypatch.setenv('WRRF_NOW', '2026-12-07T09:00:00+00:00')     # 1 a.m. Pacific, the day after
    with client.application.app_context():
        assert any('Business Day' in e['title'] for e in past_events())


def test_no_page_reads_the_servers_own_date():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / 'app'
    allowed = {'retention.py', '000_base.py'}      # housekeeping and a finished migration
    found = [p.name for p in root.rglob('*.py') if 'date.today()' in p.read_text(encoding='utf-8')]
    assert set(found) <= allowed, found


# ------------------------------------------------------------------------------------------------ A3
def wait_for(check, seconds=60):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.02)
    return False


def test_a_search_never_waits_and_never_shows_text_that_was_just_hidden(app, monkeypatch):
    from app import cms_store, search
    app.config['SEARCH_BACKGROUND'] = True
    gate = threading.Event()
    gate.set()
    real = search._rendered_pages

    def slow(into=None):
        assert gate.wait(60)
        return real(into)
    monkeypatch.setattr(search, '_rendered_pages', slow)
    with app.app_context():
        key = str(app.config['DB_PATH'])
        cms_store.save_block('merch_eyebrow', 'Zanzibar shop', 1)
        gate.clear()
        monkeypatch.setattr(search, 'COLD_WAIT', 0.2)
        started = time.monotonic()
        search.search('zanzibar')                       # just started: no index yet, and no long wait for one
        assert time.monotonic() - started < 5
        gate.set()
        assert wait_for(lambda: key not in search._threads)
        assert [r for r in search.search('zanzibar') if r['url'] == '/merch']
        gate.clear()
        cms_store.save_block('merch_eyebrow', 'Quokka shop', 1)
        started = time.monotonic()
        assert search.search('zanzibar') == []          # the build is held back, and the old text is not served
        assert time.monotonic() - started < 5
        gate.set()
        assert wait_for(lambda: key not in search._threads)
        assert [r for r in search.search('quokka') if r['url'] == '/merch']
        # only time has passed: the old index answers while the refresh is held back
        gate.clear()
        monkeypatch.setattr(search, 'INDEX_TTL', 0)
        assert [r for r in search.search('quokka') if r['url'] == '/merch']
        gate.set()
        assert wait_for(lambda: key not in search._threads)


def test_an_unfinished_index_says_so_instead_of_nothing_found(app, monkeypatch):
    """A11: right after a start and right after a save, "nothing found" would be wrong."""
    from app import cms_store, content, search
    app.config['SEARCH_BACKGROUND'] = True
    monkeypatch.setattr(search, 'COLD_WAIT', 0.1)
    gate = threading.Event()
    real = search._rendered_pages

    def slow(into=None):
        assert gate.wait(60)
        return real(into)
    monkeypatch.setattr(search, '_rendered_pages', slow)
    key, c = str(app.config['DB_PATH']), app.test_client()
    nothing, updating = content.DEFAULTS['search_empty_title'], content.DEFAULTS['search_updating_title']

    def while_building(word):
        page = c.get(f'/search?q={word}')
        text = page.get_data(as_text=True)
        assert updating in text and nothing not in text and 'no-store' in page.headers['Cache-Control']
        box = c.get(f'/search/suggest?q={word}')
        assert box.json['partial'] is True and box.headers['Cache-Control'] == 'no-store'
        some = c.get('/search?q=calgames').get_data(as_text=True)       # live events answer, and there may be more
        assert 'id="search-results"' in some and content.DEFAULTS['search_updating_more'] in some

    def once_built(word):
        gate.set()
        assert wait_for(lambda: key not in search._threads)
        text = c.get(f'/search?q={word}').get_data(as_text=True)
        assert 'id="search-results"' in text and content.DEFAULTS['search_updating_more'] not in text
        box = c.get(f'/search/suggest?q={word}')
        assert box.json['results'] and box.json['partial'] is False and 'max-age=60' in box.headers['Cache-Control']
        assert nothing in c.get('/search?q=zzzzqqq').get_data(as_text=True)

    while_building('accessibility')              # just started
    once_built('accessibility')
    gate.clear()
    with app.app_context():
        cms_store.save_block('merch_eyebrow', 'Quokka shop', 1)
    while_building('accessibility')              # just saved
    once_built('quokka')


def test_a_failed_build_shows_the_error_state_and_recovers(app, monkeypatch):
    from app import content, search
    app.config['SEARCH_BACKGROUND'] = True
    real = search._rendered_pages

    def boom(into=None):
        raise RuntimeError('no index')
    monkeypatch.setattr(search, '_rendered_pages', boom)
    key, c = str(app.config['DB_PATH']), app.test_client()
    c.get('/search?q=accessibility')
    assert wait_for(lambda: key in search._failed and key not in search._threads)
    page = c.get('/search?q=accessibility').get_data(as_text=True)
    assert content.DEFAULTS['search_error_title'] in page and content.DEFAULTS['search_empty_title'] not in page
    box = c.get('/search/suggest?q=accessibility')
    assert box.status_code == 503 and box.headers['Cache-Control'] == 'no-store'
    monkeypatch.setattr(search, '_rendered_pages', real)
    monkeypatch.setattr(search, 'BUILD_RETRY', 0)
    c.get('/search?q=accessibility')
    assert wait_for(lambda: key in search._cache and key not in search._threads)
    assert 'id="search-results"' in c.get('/search?q=accessibility').get_data(as_text=True)


# ------------------------------------------------------------------------------------------------ A4
def test_an_image_is_kept_when_the_use_check_fails(app, monkeypatch):
    from app import db, media
    with app.app_context():
        def broken(sql, params=()):
            raise sqlite3.OperationalError('database is locked')
        monkeypatch.setattr(media.db, 'get', broken)
        assert media.media_in_use('/media/' + 'a' * 32 + '.png') is True

        def no_table(sql, params=()):
            raise sqlite3.OperationalError('no such table: sponsors')
        monkeypatch.setattr(media.db, 'get', no_table)
        assert media.media_in_use('/media/' + 'a' * 32 + '.png') is False
    assert db


# ------------------------------------------------------------------------------------------------ A5, A8
@pytest.mark.parametrize('day', ['2026-11-12', '2026-12-27'])
def test_old_conference_links_land_before_and_after_the_series(client, monkeypatch, day):
    monkeypatch.setenv('WRRF_NOW', f'{day}T09:00:00')
    page = client.get('/conference').get_data(as_text=True)
    for anchor in ('attend', 'present', 'volunteer', 'partner', 'about'):
        assert len(re.findall(rf'\bid="{anchor}"', page)) == 1, (day, anchor)


@pytest.mark.parametrize('path', ['/board', '/search', '/search?q=a', '/search?q=zzzzqqq', '/search?q=calgames'])
def test_headings_never_skip_a_level(client, path):
    page = client.get(path).get_data(as_text=True)
    levels = [int(n) for n in re.findall(r'<h([1-6])\b', page[page.index('<main'):page.index('</main>')])]
    assert levels[0] == 1 and all(b - a <= 1 for a, b in zip(levels, levels[1:])), levels
