"""Review fixes in core: FIRST in italics, countdown time zone, html defaults that saves do not 'change',
dash rule on save, consistent event locations, staff-readable activity, staff-edited Conference archive."""
from __future__ import annotations

import json
from datetime import date

import pytest
from markupsafe import Markup

from app import content, db
from cms_support import admin_client, post


# ------------------------------------------------------------------ AB-06 / VC-05 FIRST
def test_brand_text_italicises_first_and_escapes():
    from app.views import brand_text
    out = brand_text('A longtime FIRST® mentor <script>x</script>; first FIRSTS FIRST.')
    assert isinstance(out, Markup)
    assert '<em>FIRST</em>®' in out and '&lt;script&gt;' in out
    assert out.count('<em>') == 2            # 'first' and 'FIRSTS' stay as they are
    assert brand_text(None) == '' and brand_text('no brand word') == 'no brand word'


def test_rich_and_nl2br_italicise_first_once():
    from app.views import nl2br, rich
    assert str(rich('<p><em>FIRST</em>&reg; and FIRST</p>')) == '<p><em>FIRST</em>® and <em>FIRST</em></p>'
    assert str(rich('<a href="/x" title="FIRST">FIRST</a>')).count('<em>FIRST</em>') == 1
    assert 'title="FIRST"' in str(rich('<a href="/x" title="FIRST">go</a>'))     # attributes untouched
    assert str(nl2br('FIRST\nline')) == '<em>FIRST</em><br>\nline'


def test_bios_and_event_descriptions_render_first_in_italics(app, client):
    with app.app_context():
        db.run("UPDATE people SET bio = 'A longtime FIRST® mentor.' WHERE kind = 'board'")
        db.run("UPDATE events SET description = 'Our flagship FIRST® Robotics Competition event.'")
    for path in ('/board', '/calendar'):
        html = client.get(path).get_data(as_text=True)
        assert '<em>FIRST</em>®' in html, path
        assert 'FIRST®' not in html.replace('<em>FIRST</em>®', ''), path


# --------------------------------------------------------------------- CG-13 countdown
def test_countdown_carries_the_california_offset():
    from app.views import event_countdown, pacific_iso, pacific_offset
    assert pacific_offset(date(2027, 10, 15)) == '-07:00'
    assert pacific_offset(date(2027, 1, 15)) == '-08:00'
    assert pacific_offset(date(2026, 3, 8)) == '-07:00' and pacific_offset(date(2026, 3, 7)) == '-08:00'
    assert pacific_offset(date(2026, 11, 1)) == '-08:00' and pacific_offset(date(2026, 10, 31)) == '-07:00'
    assert pacific_iso('2027-10-15', '08:00:00') == '2027-10-15T08:00:00-07:00'
    assert pacific_iso('', '08:00:00') == '' and event_countdown({'starts_on': None}) is None
    cd = event_countdown({'starts_on': '2027-10-15', 'ends_on': '2027-10-17'}, '08:00:00', '18:00:00')
    assert cd == {'start': '2027-10-15T08:00:00-07:00', 'end': '2027-10-17T18:00:00-07:00'}


# ------------------------------------------------------- STAFF-09 untouched saves change nothing
def test_html_defaults_are_stored_as_a_save_would_store_them():
    from app.cms_store import validate_field
    for b in content.CONTENT_BLOCKS:
        if b['type'] == 'html' and b['value']:
            assert validate_field('html', b['value'], b['label'], key=b['key']) == b['value'], b['key']
    assert '&reg;' not in json.dumps([b['value'] for b in content.CONTENT_BLOCKS if b['type'] == 'html'])


def test_saving_an_untouched_html_block_marks_nothing_edited(app):
    key = next(b['key'] for b in content.CONTENT_BLOCKS if b['type'] == 'html' and '®' in b['value'])
    ac = admin_client(app)
    with app.app_context():
        shown = db.scalar('SELECT value FROM content_blocks WHERE key = ?', [key])
    r = post(ac, '/staff/content', {'_action': 'save', f'b.{key}': shown}, page='/staff/content')
    assert r.status_code == 302
    with app.app_context():
        assert db.scalar('SELECT updated_by FROM content_blocks WHERE key = ?', [key]) is None


def test_rows_wrongly_marked_edited_are_released_once(app):
    from app.migrations import run_all
    key = next(b['key'] for b in content.CONTENT_BLOCKS if b['type'] == 'html' and b['value'])
    with app.app_context():
        db.run('UPDATE content_blocks SET updated_by = 1 WHERE key = ?', [key])
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:content-unchanged-saves-v1'")
        run_all(db.get_db())
        assert db.scalar('SELECT updated_by FROM content_blocks WHERE key = ?', [key]) is None


# ------------------------------------------------------------------ STAFF-20 dash rule
@pytest.mark.parametrize('typed,stored', [
    ('Tue – Thu, 9–12 — test', 'Tue to Thu, 9 to 12, test'),
    ('Oct 3–5, 2025', 'Oct 3 to 5, 2025'),
    ('Robots—and people—build', 'Robots, and people, build'),
    ('plain - hyphen stays', 'plain - hyphen stays'),
])
def test_no_dashes(typed, stored):
    from app.sanitize import no_dashes
    assert no_dashes(typed) == stored


def test_no_dashes_in_html_leaves_tags_alone():
    from app.sanitize import no_dashes
    out = no_dashes('<p>Mon–Fri <strong>9–5</strong> — open</p><p>— lead</p>'
                    '<a href="/a-b" title="x–y">go</a>', html=True)
    assert out.startswith('<p>Mon to Fri <strong>9 to 5</strong>, open</p><p>lead</p>')
    assert 'title="x–y"' in out


def test_staff_saves_replace_dashes(app):
    key = next(b['key'] for b in content.CONTENT_BLOCKS if b['type'] == 'text' and b['page'] == 'Home'
               and not b['key'].endswith(('_url', '_href', '_email', '_alt')))
    ac = admin_client(app)
    post(ac, '/staff/content', {'_action': 'save', f'b.{key}': 'Tue – Thu, 9–12'}, page='/staff/content')
    with app.app_context():
        assert db.scalar('SELECT value FROM content_blocks WHERE key = ?', [key]) == 'Tue to Thu, 9 to 12'


# ---------------------------------------------------------- XS-28 event locations
def test_event_locations_read_venue_and_city(app):
    with app.app_context():
        assert not db.scalar("SELECT COUNT(*) FROM events WHERE location LIKE '%Churchill%'")
        db.run("UPDATE events SET location = 'Woodside High School, 199 Churchill Ave, Woodside, CA' "
               "WHERE title = 'CalGames 2026'")
        db.run("DELETE FROM wrrf_meta WHERE key = 'once:events-location-venue-city'")
        from app.migrations import run_all
        run_all(db.get_db())
        assert db.scalar("SELECT location FROM events WHERE title = 'CalGames 2026'") == 'Woodside High School, Woodside, CA'


# ------------------------------------------------------ STAFF-17 readable activity feed
def test_activity_shows_block_labels_not_keys(app):
    from app.routes.admin import audit_detail
    b = content.BY_KEY['home_hero_image'] if 'home_hero_image' in content.BY_KEY else content.CONTENT_BLOCKS[0]
    assert audit_detail({'action': 'content_updated', 'detail': b['key']}) == f"{b['page']}: {b['label']}"
    assert audit_detail({'action': 'login', 'detail': '127.0.0.1'}) == '127.0.0.1'
    ac = admin_client(app)
    post(ac, '/staff/content', {'_action': 'save', f"b.{b['key']}": ''}, page='/staff/content')
    html = ac.get('/staff/activity').get_data(as_text=True)
    assert b['key'] not in html.split('<main', 1)[-1] or b['label'] in html


# ------------------------------------------------ STAFF-18 Conference archive is staff data
def test_conference_history_reads_the_staff_list(app):
    from app.data.history import conference_history
    from page_support import set_list
    rows = [{'year': '2024', 'status': 'held', 'dates': 'March 2, 2024', 'venue': 'Test Hall', 'notes': '', 'page': ''}]
    set_list(app, 'conference_archive_years', rows)
    with app.test_request_context('/'):
        hist = conference_history()
    assert [h['year'] for h in hist] == [2024] and hist[0]['venue'] == 'Test Hall'
    assert app.test_client().get('/conference/2024').status_code in (301, 302, 308)
