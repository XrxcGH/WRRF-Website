"""WRRF Workshop Series 2026 on the Conference overview, the calendar, Home and About.

Deadline status is worked out on the server from the editable deadline date and time in California time; the tests
move the clock with app.config['WRRF_NOW'] (see app/data/conference_data.site_now).
"""
from __future__ import annotations

import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from clock_support import freeze_today  # noqa: E402
from cms_support import admin_client, post  # noqa: E402


@pytest.fixture(autouse=True)
def _frozen_clock(monkeypatch):
    """Every test here starts on November 12, 2026 (all three days upcoming and dated), so no test depends on the
    day it runs. A test that needs another moment still moves the Workshop Series clock with at()."""
    freeze_today(monkeypatch)


FORM = 'https://docs.google.com/forms/d/e/1FAIpQLSff_flxV_uby4QFHxQHAOI3pMTqbE5UEfynbe6Uc1cDkqiEjA/viewform'


def main_of(client, path):
    r = client.get(path)
    assert r.status_code == 200, path
    m = re.search(r'<main\b[^>]*>(.*?)</main>', r.get_data(as_text=True), re.S)
    return m.group(1)


def at(app, when: str):
    """Set the site clock (an ISO date-time with its offset) and return a fresh client."""
    app.config['WRRF_NOW'] = when
    return app.test_client()


def day_card(html, anchor):
    m = re.search(r'<article class="card [^"]*conference-day[^"]*" id="' + anchor + r'".*?</article>', html, re.S)
    assert m, anchor
    return m.group(0)


def deadline_states(html):
    return {a: ('open' if 'conference-deadline is-open' in day_card(html, a)
                else 'closed' if 'conference-deadline is-closed' in day_card(html, a) else '')
            for a in ('hardware', 'software', 'business')}


# ------------------------------------------------------------------ the clock and the deadline rule
def test_deadline_status_unit_uses_california_noon():
    from app.data import conference_data as cd
    before = datetime(2026, 11, 10, 19, 59, tzinfo=timezone.utc)     # 11:59 a.m. PST
    after = datetime(2026, 11, 10, 20, 0, tzinfo=timezone.utc)       # noon PST
    assert cd.deadline_status('2026-11-10', '12:00', before)['state'] == 'open'
    assert cd.deadline_status('2026-11-10', '12:00', after)['state'] == 'closed'
    assert cd.deadline_status('2026-11-17', '12:00', after) == {
        'state': 'open', 'until': 'November 17 at noon', 'iso': '2026-11-17T12:00:00-08:00'}
    assert cd.deadline_status('', '12:00', after)['state'] == ''                 # no date: no chip
    assert cd.deadline_status('2026-11-17', '17:30', after)['until'] == 'November 17 at 5:30 p.m.'
    # daylight time is respected too
    assert cd.deadline_status('2026-07-01', '12:00', datetime(2026, 7, 1, 18, 59, tzinfo=timezone.utc))['state'] == 'open'
    assert cd.deadline_status('2026-07-01', '12:00', datetime(2026, 7, 1, 19, 0, tzinfo=timezone.utc))['state'] == 'closed'


def test_clock_helpers():
    from app.data import conference_data as cd
    assert cd.parse_clock('10 a.m.') == '10:00' and cd.parse_clock('about 9 a.m.') == '09:00'
    assert cd.parse_clock('noon') == '12:00' and cd.parse_clock('4:30 p.m.') == '16:30' and cd.parse_clock('') == '09:00'
    assert cd.clock_words('12:00') == 'noon' and cd.clock_words('09:00') == '9 a.m.' and cd.clock_words('13:15') == '1:15 p.m.'


@pytest.mark.parametrize('when, expected', [
    ('2026-11-09T09:00:00-08:00', {'hardware': 'open', 'software': 'open', 'business': 'open'}),       # before both
    ('2026-11-12T09:00:00-08:00', {'hardware': 'closed', 'software': 'closed', 'business': 'open'}),   # between
    ('2026-11-18T09:00:00-08:00', {'hardware': 'closed', 'software': 'closed', 'business': 'closed'}),  # after both
])
def test_deadline_status_is_computed_for_before_between_and_after(app, when, expected):
    html = main_of(at(app, when), '/conference')
    assert deadline_states(html) == expected
    for anchor, state in expected.items():
        card = day_card(html, anchor)
        has_button = 'Propose a workshop' in card
        assert has_button == (state == 'open'), anchor        # proposing is offered only while open
    if expected['business'] == 'open':
        assert 'Proposals until November 17 at noon' in day_card(html, 'business')
    if expected['hardware'] == 'closed':
        card = day_card(html, 'hardware')
        assert 'Received by November 10 at noon' in card
        # D12: one chip is enough; the text keeps the full date without repeating the chip. The same fact is now
        # said as good news ("Proposals in"), so the word "closed" is not on the card at all.
        words = re.sub(r'<[^>]+>', ' ', card)
        assert len(re.findall(r'(?i)\bproposals in\b', words)) == 1, words
        assert not re.findall(r'(?i)\bclosed\b', words) and 'chip--closed' not in card, words


def test_status_is_never_typed_staff_change_the_date(app):
    ac = admin_client(app)
    from app import content
    rows = [dict(r) for r in content.LISTS['conference_series_days']]
    rows[0]['deadline_date'] = '2026-11-30'
    fields = [f['name'] for f in content.SCHEMAS['conference_series_days']]
    data = {'l.conference_series_days.present': '1', **{f'l.conference_series_days._row.{i}': '1' for i in range(3)}}
    for f in fields:
        data[f'l.conference_series_days.{f}'] = [r.get(f, '') for r in rows]
    r = post(ac, '/staff/content', {'_action': 'save:conference_series_days', **data}, page='/staff/content')
    assert r.status_code == 302
    states = deadline_states(main_of(at(app, '2026-11-12T09:00:00-08:00'), '/conference'))
    assert states == {'hardware': 'open', 'software': 'closed', 'business': 'open'}


# ------------------------------------------------------------------ the three days, countdown, forms
def test_three_days_with_dates_venues_and_starts(app):
    html = main_of(at(app, '2026-11-12T09:00:00-08:00'), '/conference')
    # the shown text: the date and the place carry spans so they only break after the weekday and after the venue
    hw, sw, bz = (re.sub(r'<(?!/?(?:time|article)\b)[^>]+>', '', day_card(html, a)) for a in ('hardware', 'software', 'business'))
    assert 'Saturday, November 21, 2026' in hw and 'Maker Nexus, Sunnyvale' in hw and 'Starts 10 a.m.' in hw
    assert 'Sunday, November 22, 2026' in sw and 'Maker Nexus, Sunnyvale' in sw and 'Starts 10 a.m.' in sw
    assert 'Sunday, December 6, 2026' in bz and 'Prospect High School, Saratoga' in bz and 'Starts about 9 a.m.' in bz
    for card, dt in ((hw, '2026-11-21'), (sw, '2026-11-22'), (bz, '2026-12-06')):
        assert f'<time class="conference-date-tile" datetime="{dt}">' in card
    assert 'Soldering, wiring, and crimping' in hw and 'Vision' in sw and 'Finance' in bz
    assert 'End times are to be announced.' in html                 # said once, not per card
    assert 'Admission is planned to be free; details to be confirmed.' in html


def test_countdown_runs_to_the_next_day(app):
    html = main_of(at(app, '2026-11-12T09:00:00-08:00'), '/conference')
    head = re.search(r'<section class="page-head.*?</section>', html, re.S).group(0)
    assert 'data-countdown="2026-11-21T10:00:00-08:00"' in head and 'Hardware Day' in head
    html = main_of(at(app, '2026-11-21T18:00:00-08:00'), '/conference')     # Hardware Day is today: still next
    assert 'data-countdown="2026-11-21T10:00:00-08:00"' in html
    html = main_of(at(app, '2026-11-22T08:00:00-08:00'), '/conference')
    assert 'data-countdown="2026-11-22T10:00:00-08:00"' in html and 'conference-day is-past' in html
    html = main_of(at(app, '2026-12-07T08:00:00-08:00'), '/conference')
    assert 'data-countdown' not in html and 'The 2026 workshop days are over.' in html


def test_live_window_does_not_assume_an_end_time(app):
    """D10: with the end time still to be announced, a day stays live until 23:59 Pacific time that day."""
    from app.data import conference_data as cd
    day = cd.parse_day('2026-11-21')
    assert cd.day_end(day, '').isoformat() == '2026-11-21T23:59:00-08:00'
    assert cd.day_end(day, '   ').isoformat() == '2026-11-21T23:59:00-08:00'
    assert cd.day_end(day, 'to be announced').isoformat() == '2026-11-21T23:59:00-08:00'
    assert cd.day_end(day, '4 p.m.').isoformat() == '2026-11-21T16:00:00-08:00'      # a typed end time is used
    assert cd.day_end(cd.parse_day('2026-07-04'), '').isoformat() == '2026-07-04T23:59:00-07:00'   # daylight time
    html = main_of(at(app, '2026-11-21T18:00:00-08:00'), '/conference')              # 6 p.m., after the old 17:00
    assert 'data-countdown-end="2026-11-21T23:59:00-08:00"' in html
    assert 'data-countdown-end="2026-11-21T17:00' not in html
    for day_row in cd.series_days(now=datetime(2026, 11, 12, tzinfo=timezone.utc)):
        assert day_row['end_iso'].endswith('T23:59:00-08:00'), day_row['name']


def test_one_form_two_editable_links(app):
    from app import content
    assert content.DEFAULTS['conference_present_form_url'] == FORM == content.DEFAULTS['conference_volunteer_form_url']
    html = main_of(at(app, '2026-11-12T09:00:00-08:00'), '/conference')
    present = re.search(r'id="present".*?</article>', html, re.S).group(0)
    volunteer = re.search(r'id="volunteer".*?</article>', html, re.S).group(0)
    assert f'href="{FORM}"' in present and 'Sign up to present' in present
    assert f'href="{FORM}"' in volunteer and 'Sign up to volunteer' in volunteer
    assert 'Volunteer or present' in html and 'href="#present"' in html
    # split them later: only the volunteer card follows the volunteer link
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_action': 'save:conference_volunteer_form_url',
                                    'b.conference_volunteer_form_url': 'https://example.org/volunteer'}, page='/staff/content')
    assert r.status_code == 302
    html = main_of(app.test_client(), '/conference')
    assert 'href="https://example.org/volunteer"' in re.search(r'id="volunteer".*?</article>', html, re.S).group(0)
    assert f'href="{FORM}"' in re.search(r'id="present".*?</article>', html, re.S).group(0)


def test_attend_card_promises_no_signup_and_offers_the_calendar_until_a_link_is_set(app):
    # Owner, November 2026: there is still no attendee sign-up link, so the card must not promise one. It used to
    # carry a "soon" chip reading "Attendee sign-up opens soon", then a line saying no sign-up was posted; it now
    # offers what a visitor can do today (save the date on the Calendar), which is not a sign-up.
    html = main_of(app.test_client(), '/conference')
    attend = re.search(r'id="attend".*?</article>', html, re.S).group(0)
    assert '<a class="btn btn--outline-purple btn--arrow" href="/calendar">Save the date</a>' in attend
    assert attend.count('<a ') == 1 and FORM not in attend and 'Sign up' not in attend
    assert 'conference-way-note' not in attend and 'No attendee sign-up' not in html
    assert 'opens soon' not in html and 'chip--soon' not in attend
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_action': 'save:conference_attend_signup_url',
                                    'b.conference_attend_signup_url': 'https://example.org/attend'}, page='/staff/content')
    assert r.status_code == 302
    attend = re.search(r'id="attend".*?</article>', main_of(app.test_client(), '/conference'), re.S).group(0)
    assert 'href="https://example.org/attend"' in attend and 'Save the date' not in attend


# ------------------------------------------------------------------ no undated Conference as the next event
UNDATED = ('Next Conference', 'Not announced yet', 'Date and venue to be announced', 'next Conference has no date')


def test_events_table_has_the_three_days_and_no_undated_conference(app):
    from app import db
    with app.app_context():
        rows = db.all("SELECT * FROM events WHERE kind = 'conference' AND status <> 'past' ORDER BY starts_on")
    assert [(r['title'], r['starts_on'], r['date_label'], r['location'], r['url']) for r in rows] == [
        ('WRRF Workshop Series 2026: Hardware Day', '2026-11-21', 'Saturday, November 21, 2026', 'Maker Nexus, Sunnyvale, CA', '/conference'),
        ('WRRF Workshop Series 2026: Software Day', '2026-11-22', 'Sunday, November 22, 2026', 'Maker Nexus, Sunnyvale, CA', '/conference'),
        ('WRRF Workshop Series 2026: Business Day', '2026-12-06', 'Sunday, December 6, 2026', 'Prospect High School, Saratoga, CA', '/conference')]
    assert all(r['description'] for r in rows)


@pytest.mark.parametrize('path', ['/', '/calendar', '/about', '/conference', '/conference/archive'])
def test_no_page_presents_an_undated_conference_as_next(client, path):
    html = main_of(client, path)
    for phrase in UNDATED:
        assert phrase not in html, (path, phrase)
    assert not re.search(r'>\s*Next\s*<', html)                       # no undated "Next" entry or tile


def test_calendar_and_home_show_the_dated_days(client):
    cal = main_of(client, '/calendar')
    rows = re.findall(r'<li class="event-item cal-row[^"]*"[^>]*data-kind="conference">.*?</li>', cal, re.S)
    upcoming = [r for r in rows if 'is-past' not in r.split('>', 1)[0]]
    assert len(upcoming) == 3 and all('<time class="event-date"' in r for r in upcoming)
    home = main_of(client, '/')
    tile = home.split('home-tile--conference', 1)[1].split('</article>', 1)[0]
    assert 'Hardware Day' in tile and 'data-countdown=' in tile


def test_about_timeline_names_the_workshop_series(client):
    # The year is the entry's label (.timeline-time) and the title no longer repeats it (about-24, pinned by
    # test_about_visual_pass.test_timeline_entry_does_not_repeat_its_year), so the name is read as year plus title.
    html = main_of(client, '/about')
    entries = re.findall(r'<li class="timeline-item ([^"]*)">\s*<p class="timeline-time">([^<]*)</p>\s*'
                         r'<h3 class="timeline-title">([^<]*)</h3>', html)
    assert ('is-current', '2026', 'WRRF Workshop Series') in entries, entries
    assert [e for e in entries if e[0] == 'is-current'] == [('is-current', '2026', 'WRRF Workshop Series')]
    assert all(year not in title for _, year, title in entries), entries
    assert 'Not announced yet' not in html


# ------------------------------------------------------------------ migration 121 on an existing database
def _boot(make_app, data):
    return make_app(seed=False, data=data)


def test_migration_replaces_the_undated_row_once_and_keeps_staff_edits(make_app, tmp_path):
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        conn.run("DELETE FROM wrrf_meta WHERE key = 'once:workshop-series-2026-events'")
        conn.run("DELETE FROM events WHERE title LIKE 'WRRF Workshop Series 2026%'")
        conn.run("INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, featured, sort, kind) "
                 "VALUES ('WRRF Conference', NULL, NULL, 'Date and venue to be announced', 'Venue to be announced', 'x', '/conference', 'upcoming', 1, 1, 'conference')")
        conn.run("INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, featured, sort, kind, updated_by) "
                 "VALUES ('WRRF Conference 2026', NULL, NULL, 'Staff note', '', 'kept', '/conference', 'upcoming', 0, 1, 'conference', 1)")
        run_all(conn)
        run_all(conn)                                                    # idempotent
        titles = [r['title'] for r in conn.all('SELECT title FROM events ORDER BY id')]
    assert 'WRRF Conference' not in titles                               # the untouched undated row is gone
    assert 'WRRF Conference 2026' in titles                              # a staff-edited row is never touched
    for name in ('Hardware', 'Software', 'Business'):
        assert titles.count(f'WRRF Workshop Series 2026: {name} Day') == 1


def test_migration_respects_days_staff_deleted_later(make_app):
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        conn.run("DELETE FROM events WHERE title = 'WRRF Workshop Series 2026: Software Day'")
        run_all(conn)
        assert not conn.get("SELECT 1 AS x FROM events WHERE title = 'WRRF Workshop Series 2026: Software Day'")



def test_migration_150_puts_the_day_names_in_title_case_only_where_the_old_text_is(make_app):
    """Hardware Day, Software Day, Business Day are names (owner's revised rule). Migration 150 renames a row that
    still holds the exact old title and the saved "{name} day" heading pattern; staff wording is kept."""
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        conn = db.get_db()
        conn.run("DELETE FROM wrrf_meta WHERE key = 'once:copy-leftovers-v1'")
        conn.run("UPDATE events SET title = 'WRRF Workshop Series 2026: Hardware day' "
                 "WHERE title = 'WRRF Workshop Series 2026: Hardware Day'")
        conn.run("UPDATE events SET title = 'Staff: Software day' WHERE title = 'WRRF Workshop Series 2026: Software Day'")
        conn.run("UPDATE content_blocks SET value = '{name} day', updated_by = 1 WHERE key = 'conference_days_name_pattern'")
        run_all(conn)
        run_all(conn)                                                    # idempotent
        titles = [r['title'] for r in conn.all("SELECT title FROM events WHERE kind = 'conference' ORDER BY id")]
        pattern = conn.scalar("SELECT value FROM content_blocks WHERE key = 'conference_days_name_pattern'")
    assert titles.count('WRRF Workshop Series 2026: Hardware Day') == 1 and 'WRRF Workshop Series 2026: Hardware day' not in titles
    assert 'Staff: Software day' in titles                               # not the exact old text: kept
    assert titles.count('WRRF Workshop Series 2026: Business Day') == 1
    assert pattern == '{name} Day'

@pytest.mark.parametrize('mode', ['migrated', 'premigration'])
def test_old_databases_get_the_series_and_lose_the_undated_row(make_app, old_db, mode):
    app = _boot(make_app, old_db(mode))
    from app import db
    with app.app_context():
        rows = db.all("SELECT title, starts_on FROM events WHERE kind = 'conference' AND status <> 'past'")
    assert sorted(r['title'] for r in rows) == sorted(f'WRRF Workshop Series 2026: {n} Day' for n in ('Business', 'Hardware', 'Software'))
    assert all(r['starts_on'] for r in rows)
    client = app.test_client()
    for path in ('/', '/calendar', '/about', '/conference'):
        html = main_of(client, path)
        for phrase in UNDATED:
            assert phrase not in html, (mode, path, phrase)


# ------------------------------------------------------------------ D11: after the last day the series is a recap
SIGNUPS = ('See the three days', 'Volunteer or present', 'Save the date', 'opens soon', 'Sign up to present',
           'Sign up to volunteer', 'Sign up to attend', 'Propose a workshop', 'id="take-part"', 'conference-ways')


def test_series_is_live_until_the_last_day_is_over(app):
    # Before the first day, and on the last day itself. The presenter sign-up is no longer part of "live": it ends
    # when the last proposal deadline passes (November 17 at noon), which test_call_for_presenters_* cover, so on
    # December 6 the second hero button reads Volunteer and the Present card says proposals are closed.
    for when, calling in (('2026-11-12T09:00:00-08:00', True), ('2026-12-06T23:30:00-08:00', False)):
        html = main_of(at(app, when), '/conference')
        for phrase in ('See the three days', 'Save the date', 'Sign up to volunteer', 'conference-ways'):
            assert phrase in html, (when, phrase)
        for phrase in ('Volunteer or present', 'Sign up to present'):
            assert (phrase in html) == calling, (when, phrase)
        assert 'Recap' not in html and 'Past Conferences' not in html


def test_after_the_last_day_sign_ups_are_off_and_the_series_reads_as_past(app):
    html = main_of(at(app, '2026-12-07T08:00:00-08:00'), '/conference')
    for phrase in SIGNUPS:
        assert phrase not in html, phrase
    assert FORM not in html                                                    # no live form link survives
    head = re.search(r'<section class="page-head.*?</section>', html, re.S).group(0)
    assert 'Recap' in head and 'Thank you' in head and 'The 2026 workshop days are over.' in head
    assert 'data-countdown' not in html
    assert head.count('<a class="btn') == 1 and 'href="/conference/archive">Past Conferences<' in head
    assert 'The Three Days' in html and 'All three days have been held.' in html and 'Pick your day' not in html
    for anchor in ('hardware', 'software', 'business'):
        card = day_card(html, anchor)
        assert 'chip--open">Held<' in card and 'conference-deadline is-' not in card, anchor       # held, in green
    assert 'Admission is planned to be free' not in html                       # the attend card is gone too
    assert 'Host or sponsor a Conference' in html                              # the next Conference still has its call


def test_other_conference_pages_follow_the_recap_state(app):
    client = at(app, '2026-12-07T08:00:00-08:00')
    page = main_of(client, '/conference/2025')
    assert 'See every past Conference' in page and 'href="/conference/archive">Past Conferences<' in page
    for phrase in ('This year: the WRRF Workshop Series 2026', 'Join the WRRF Workshop Series 2026',
                   'See the three days', 'Volunteer or present'):
        assert phrase not in page, phrase
    archive = main_of(client, '/conference/archive')
    card = re.search(r'<li class="card card--accent-gold conference-year[^"]*">.*?</li>', archive, re.S).group(0)
    assert 'Held in 2026' in card and 'This year' not in card and 'is-next' not in card
    live = main_of(at(app, '2026-11-12T09:00:00-08:00'), '/conference/archive')
    assert 'This year' in live and 'conference-year is-next' in live and 'Held in 2026' not in live


def test_series_over_helper_needs_dated_days_that_are_all_past(app):
    from app.data import conference_data as cd
    days = cd.series_days(now=datetime(2026, 12, 7, 12, tzinfo=timezone.utc))
    assert cd.series_over(days) is True
    assert cd.series_over(cd.series_days(now=datetime(2026, 12, 6, 12, tzinfo=timezone.utc))) is False
    assert cd.series_over([]) is False and cd.series_over([{'day': None, 'past': False}]) is False


# ------------------------------------------------------------------ the Conference sub-brand bar
BAR_FIXED = ['Overview', 'Workshop Days', 'Past Conferences']
BAR_SIGNUPS = ['Attend', 'Present', 'Volunteer']


def bar_of(client, path='/conference'):
    html = client.get(path).get_data(as_text=True)
    nav = re.search(r'<nav class="subbrand-nav".*?</nav>', html, re.S).group(0)
    return re.findall(r'<a href="([^"]*)"[^>]*>([^<]*)</a>', nav)


def test_bar_lists_the_workshop_rows_in_order_while_the_series_runs(app):
    for when in ('2026-11-12T09:00:00-08:00', '2026-12-06T23:30:00-08:00'):     # before, and on the last day itself
        assert bar_of(at(app, when)) == [
            ('/conference', 'Overview'), ('/conference#days', 'Workshop Days'), ('/conference#attend', 'Attend'),
            ('/conference#present', 'Present'), ('/conference#volunteer', 'Volunteer'),
            ('/conference/archive', 'Past Conferences')], when


def test_bar_drops_attend_present_and_volunteer_after_the_last_day_on_every_conference_page(app):
    client = at(app, '2026-12-07T09:00:00-08:00')
    for path in ('/conference', '/conference/2025', '/conference/archive'):
        labels = [label for _, label in bar_of(client, path)]
        assert labels == BAR_FIXED, path


def test_bar_rows_follow_the_hide_after_field_staff_set(app):
    from app import cms_store, content
    rows = [dict(r) for r in content.LISTS['layout_nav_conference']]
    assert [r['hide_after'] for r in rows] == ['off', 'off', 'on', 'on', 'on', 'off']
    rows[1]['hide_after'] = 'on'                      # staff also hide Workshop Days after the series
    rows[2]['hide_after'] = 'off'                     # and keep Attend
    with app.app_context():
        cms_store.save_list('layout_nav_conference', rows, None)
        from app import content_store
        content_store.invalidate()
    assert [l for _, l in bar_of(at(app, '2026-12-07T09:00:00-08:00'))] == ['Overview', 'Attend', 'Past Conferences']
    assert 'Workshop Days' in [l for _, l in bar_of(at(app, '2026-11-12T09:00:00-08:00'))]


def test_calgames_bar_is_unaffected_by_the_series_clock(app):
    html = at(app, '2026-12-07T09:00:00-08:00').get('/calgames').get_data(as_text=True)
    nav = re.search(r'<nav class="subbrand-nav".*?</nav>', html, re.S).group(0)
    assert 'Register' in nav and 'Volunteer' in nav and 'Rules and Schedule' in nav
