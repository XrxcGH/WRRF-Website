"""Calendar page (/calendar) and its iCalendar downloads (/calendar/<id>.ics, /calendar.ics)."""
from __future__ import annotations

import re
from datetime import date, timedelta

import pytest

from clock_support import SERIES_TITLES, TODAY, freeze_today
from cms_support import admin_client
from page_support import undefined_blocks, check_images, main_html, no_inline_handlers, save_block, visible_text, visual_count, word_count


@pytest.fixture(autouse=True)
def _frozen_clock(monkeypatch):
    """Every test here runs on November 12, 2026: the three Workshop Series 2026 days are upcoming and dated."""
    freeze_today(monkeypatch)


def _page(client, path='/calendar'):
    r = client.get(path)
    assert r.status_code == 200
    return r.get_data(as_text=True)


def _add_event(app, title, starts, ends=None, kind='other', status='upcoming', **extra):
    from app import db
    with app.app_context():
        cur = db.run('INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, kind, sort) '
                     'VALUES (?,?,?,?,?,?,?,?,?,50)',
                     [title, starts, ends or starts, extra.get('label', ''), extra.get('location', 'Gym, Town'),
                      extra.get('description', 'Plain words'), extra.get('url', '/calgames'), status, kind])
        return cur.lastrowid


def _clear_events(app):
    from app import db
    with app.app_context():
        db.run('DELETE FROM events')


def _soon(days=40):
    return (TODAY + timedelta(days=days)).isoformat()


def _drop_series(app):
    """Remove the three seeded Workshop Series days, for a test that needs a different starting calendar."""
    from app import db
    with app.app_context():
        db.run('DELETE FROM events WHERE title IN (?,?,?)', list(SERIES_TITLES))


def _add_undated_event(app, title='Spring Showcase', kind='other'):
    return _add_event(app, title, None, None, kind=kind, label='Date to be announced', location='Venue to be announced')


def _event_id(app, title):
    from app import db
    with app.app_context():
        return db.all('SELECT id FROM events WHERE title = ?', [title])[0]['id']


# ----------------------------------------------------------------------------- the page
def test_fresh_database_page(app, client):
    html = _page(client)
    body = main_html(html)
    assert '<h1>Calendar</h1>' in body
    # the Workshop Series 2026 days are dated and upcoming: the feature card is the first of them, counting down
    hardware = _event_id(app, SERIES_TITLES[0])
    nxt = re.search(r'<section class="band[^"]*cal-next-band" id="next">.*?</section>', body, re.S).group(0)
    assert 'Next up' in nxt and SERIES_TITLES[0] in nxt and SERIES_TITLES[1] not in nxt
    # a Workshop Series day counts to its own start time (Hardware Day, 10 a.m.), the instant /conference counts to
    assert 'data-countdown="2026-11-21T10:00:00-08:00"' in nxt and 'data-countdown-end="2026-11-21T23:59:00-08:00"' in nxt
    assert f'href="/calendar/{hardware}.ics"' in nxt
    # the year band shows only the two busy months (November and December 2026), never twelve tiles reading "Nothing set"
    assert 'id="year"' in body and 'Nothing set' not in body
    assert len(re.findall(r'<li class="cal-month\b', body)) == 2
    assert body.count('data-live-filter="#cal-events"') == 1
    assert body.count('data-filter-group="#cal-events"') == 2      # when, and type
    # three Series days, CalGames 2027 (no date yet), and three past events
    assert len(re.findall(r'<li class="event-item cal-row', body)) == 7
    assert 'Venue to be announced' in body                                          # the undated CalGames 2027 row
    assert len(re.findall(r'>Subscribe<', body)) == 1                              # one Subscribe action, in the closing band
    assert 'id="subscribe"' in body and 'data-copy="http://localhost/calendar.ics"' in body
    assert 'href="webcal://localhost/calendar.ics"' in body
    assert word_count(html) < 340, word_count(html)
    assert visual_count(html) >= 2
    check_images(html)
    no_inline_handlers(html)


def test_a_calendar_with_nothing_dated_yet_stays_calm(app, client):
    """The starting state before any date is set: no feature card repeating the first list row, no twelve tiles
    reading "Nothing set", and the undated events still listed."""
    _drop_series(app)
    html = _page(client)
    body = main_html(html)
    assert '<h1>Calendar</h1>' in body
    assert 'cal-next' not in body and 'data-countdown=' not in body and 'Next up' not in body
    assert 'cal-months' not in body and 'Nothing set' not in body and 'id="year"' not in body
    assert body.count('data-live-filter="#cal-events"') == 1
    assert body.count('data-filter-group="#cal-events"') == 2
    assert len(re.findall(r'<li class="event-item cal-row', body)) == 4         # CalGames 2027 and three past events
    assert 'Date to be announced' not in body and 'Venue to be announced' in body   # the date tile says TBA; not repeated
    assert len(re.findall(r'>Subscribe<', body)) == 1
    assert word_count(html) < 340, word_count(html)


def test_an_undated_event_has_a_tba_tile_a_year_band_chip_and_no_calendar_link(app, client):
    body = main_html(_page(client))
    cg = _event_id(app, 'CalGames 2027')
    row = re.search(rf'<li class="event-item cal-row[^"]*" id="event-{cg}".*?</li>', body, re.S).group(0)
    assert 'data-when="upcoming" data-kind="calgames"' in row
    assert '<span class="month">TBA</span><span class="year">2027</span>' in row and '<time' not in row
    assert 'Venue to be announced' in row and '.ics' not in row
    assert f'href="#event-{cg}"' in body and 'cal-undated' in body and 'Dates still to come' in body
    assert body.index(f'id="event-{cg}"') > body.index(f'id="event-{_event_id(app, SERIES_TITLES[2])}"'), \
        'undated events follow the dated ones'


def test_rows_carry_filter_attributes_and_each_dated_row_has_a_calendar_link(app, client):
    soon = _add_event(app, 'Spring Workshop', _soon(), kind='workshop')
    body = main_html(_page(client))
    assert re.search(rf'<li class="event-item cal-row[^"]*" id="event-{soon}" data-when="upcoming" data-kind="other"', body)
    assert f'href="/calendar/{soon}.ics"' in body
    assert 'data-when="past" data-kind="calgames"' in body        # the seeded CalGames 2026
    for title in SERIES_TITLES:
        ev = _event_id(app, title)
        assert re.search(rf'<li class="event-item cal-row[^"]*" id="event-{ev}" data-when="upcoming" data-kind="conference"', body)
        assert f'href="/calendar/{ev}.ics"' in body
    assert 'data-when="upcoming" data-kind="calgames"' in body    # the undated CalGames 2027
    # the next-event card repeats the first Series day's link, then one link per dated upcoming row; undated and past have none
    assert len(re.findall(r'href="/calendar/\d+\.ics"', body)) == 5


def test_next_event_shows_a_countdown_and_the_year_ribbon_places_it(app, client):
    hardware = _event_id(app, SERIES_TITLES[0])
    body = main_html(_page(client))
    from app.views import pacific_offset   # California time with its offset, so other time zones count right
    day = date(2026, 11, 21)
    # Hardware Day starts at 10 a.m.; with no end time typed it stays live until 23:59 (conference_data.day_end)
    assert f'data-countdown="{day.isoformat()}T10:00:00{pacific_offset(day)}"' in body
    assert f'data-countdown-end="{day.isoformat()}T23:59:00{pacific_offset(day)}"' in body
    assert re.search(rf'class="cal-pill cal-pill--conference" href="#event-{hardware}"', body)
    assert 'Date to be announced' not in body.split('id="events"')[0]


def test_a_multi_day_next_event_counts_down_to_its_first_and_last_day(app, client):
    _drop_series(app)
    start = TODAY + timedelta(days=45)
    end = start + timedelta(days=2)
    ev = _add_event(app, 'CalGames Preview', start.isoformat(), end.isoformat(), kind='calgames', label='Soon')
    body = main_html(_page(client))
    from app.views import pacific_offset
    assert f'data-countdown="{start.isoformat()}T00:00:00{pacific_offset(start)}"' in body
    assert f'data-countdown-end="{end.isoformat()}T23:59:59{pacific_offset(end)}"' in body
    assert re.search(rf'class="cal-pill cal-pill--calgames" href="#event-{ev}"', body)
    assert 'Date to be announced' not in body.split('id="events"')[0]


def test_year_band_shows_only_months_with_events(app, client):
    body = main_html(_page(client))
    assert 'id="year"' in body and 'Nothing set' not in body
    months = re.findall(r'<p class="cal-month-name">(\w+) <span class="cal-month-year">(\d{4})</span>', body)
    assert months == [('November', '2026'), ('December', '2026')]                # two busy months, not twelve tiles
    for title in SERIES_TITLES:
        assert f'href="#event-{_event_id(app, title)}"' in body
    assert 'cal-undated' in body and 'Dates still to come' in body              # the undated events still get their chips here


def test_year_band_with_one_busy_month_has_one_tile(app, client):
    _drop_series(app)
    soon = _add_event(app, 'Spring Workshop', _soon(40), kind='workshop')
    body = main_html(_page(client))
    assert 'id="year"' in body and 'Nothing set' not in body
    assert len(re.findall(r'<li class="cal-month\b', body)) == 1              # one busy month, not twelve tiles
    assert f'href="#event-{soon}"' in body
    assert 'cal-undated' in body and 'Dates still to come' in body


def test_a_dated_event_in_each_of_two_months_gives_two_tiles(app, client):
    _drop_series(app)
    _add_event(app, 'One', _soon(35))
    _add_event(app, 'Two', _soon(110))
    body = main_html(_page(client))
    assert len(re.findall(r'<li class="cal-month\b', body)) == 2


def test_event_rows_do_not_repeat_the_date_the_tile_shows(client):
    body = main_html(_page(client))
    past = re.search(r'<li class="event-item cal-row is-past".*?</li>', body, re.S).group(0)
    assert '<time class="event-date" datetime="2026-10-16">' in past
    assert 'October 16 to 18, 2026' not in past and 'event-meta' in past      # only the place sits under the description


def test_filter_groups_have_visible_names(client):
    body = main_html(_page(client))
    assert body.count('class="cal-group-label"') == 2
    assert 'aria-labelledby="cal-group-when"' in body and 'aria-labelledby="cal-group-kind"' in body
    assert re.search(r'id="cal-group-when">When<', body) and re.search(r'id="cal-group-kind">Type<', body)


def test_one_wording_for_where_new_dates_appear(client):
    html = _page(client)
    assert 'the same day' in html and 'posted here first' not in html and 'come here first' not in html


def test_filter_defaults_to_all_when_there_is_nothing_upcoming(app, client):
    from app import db
    with app.app_context():
        db.run("UPDATE events SET status = 'past' WHERE status = 'upcoming'")
    body = main_html(_page(client))
    assert re.search(r'aria-pressed="true" data-filter-value="">All</button>', body)
    assert 'aria-pressed="true" data-filter-value="upcoming"' not in body


def test_no_events_at_all_shows_the_designed_empty_state(app, client):
    _clear_events(app)
    html = _page(client)
    body = main_html(html)
    assert 'Be the first to see the next date' in body and 'cal-empty' in body
    assert 'id="cal-events"' not in body and 'data-countdown' not in body
    assert 'webcal://' in body
    assert word_count(html) < 340


def test_only_past_events_still_works(app, client):
    from app import db
    with app.app_context():
        db.run("DELETE FROM events WHERE status <> 'past'")
    body = main_html(_page(client))
    assert 'Be the first to see the next date' in body and 'id="cal-events"' in body


def test_cancelled_event_gets_a_chip_and_no_calendar_link(app, client):
    ev = _add_event(app, 'Called off', _soon(60), status='cancelled')
    body = main_html(_page(client))
    assert 'chip--closed' in body and f'/calendar/{ev}.ics' not in body


def test_cms_text_edits_show_up(app, client):
    admin = admin_client(app)
    save_block(admin, 'calendar_hero_title', 'Dates and deadlines', 'Calendar',
               calendar_show_year='off', calendar_show_subscribe='off')
    body = main_html(_page(client))
    assert '<h1>Dates and deadlines</h1>' in body and 'cal-months' not in body and 'id="subscribe"' not in body


def test_event_text_is_escaped(app, client):
    _add_event(app, '<script>alert(1)</script> Cup', _soon(), description='<img src=x onerror=alert(1)>')
    html = _page(client)
    assert '<script>alert(1)</script>' not in html and '<img src=x' not in html


def test_no_dashes_in_visible_copy(client):
    text = visible_text(main_html(_page(client)))
    assert '\u2013' not in text and '\u2014' not in text


# ----------------------------------------------------------------------------- iCalendar
def _ics_lines(body: str):
    assert body.endswith('\r\n') and '\n' not in body.replace('\r\n', '')
    return body.split('\r\n')[:-1]


def _unfold(lines):
    out = []
    for line in lines:
        if line.startswith(' ') and out:
            out[-1] += line[1:]
        else:
            out.append(line)
    return out


def test_single_event_download(app, client):
    ev = _add_event(app, 'Bay, Area; Cup', '2027-10-15', '2027-10-17', location='Woodside High School, Woodside, CA',
                    description='Line one\nLine two, with; punctuation', url='/calgames/2027')
    r = client.get(f'/calendar/{ev}.ics')
    assert r.status_code == 200
    assert r.headers['Content-Type'] == 'text/calendar; charset=utf-8'
    assert r.headers['Content-Disposition'] == 'attachment; filename="wrrf-bay-area-cup.ics"'
    assert r.headers['X-Content-Type-Options'] == 'nosniff'
    lines = _ics_lines(r.get_data(as_text=True))
    assert lines[0] == 'BEGIN:VCALENDAR' and lines[-1] == 'END:VCALENDAR' and 'VERSION:2.0' in lines
    assert all(len(line.encode('utf-8')) <= 75 for line in lines)
    flat = _unfold(lines)
    assert f'UID:wrrf-event-{ev}@localhost' in flat
    assert 'DTSTART;VALUE=DATE:20271015' in flat and 'DTEND;VALUE=DATE:20271018' in flat    # all day, end is exclusive
    assert 'SUMMARY:Bay\\, Area\\; Cup' in flat
    assert 'LOCATION:Woodside High School\\, Woodside\\, CA' in flat
    assert any(x.startswith('DESCRIPTION:Line one\\nLine two\\, with\\; punctuation\\nhttp://localhost/calgames/2027')
               for x in flat)
    assert 'URL:http://localhost/calgames/2027' in flat and 'STATUS:CONFIRMED' in flat
    stamps = [x for x in flat if x.startswith('DTSTAMP:')]
    assert len(stamps) == 1 and re.fullmatch(r'DTSTAMP:\d{8}T\d{6}Z', stamps[0])


def test_single_day_event_ends_the_next_day_and_cancelled_is_marked(app, client):
    ev = _add_event(app, 'One day', '2027-03-04', None, status='cancelled')
    flat = _unfold(_ics_lines(client.get(f'/calendar/{ev}.ics').get_data(as_text=True)))
    assert 'DTSTART;VALUE=DATE:20270304' in flat and 'DTEND;VALUE=DATE:20270305' in flat and 'STATUS:CANCELLED' in flat


def test_unknown_and_undated_events_have_no_download(app, client):
    assert client.get('/calendar/99999.ics').status_code == 404
    assert client.get(f'/calendar/{_event_id(app, "CalGames 2027")}.ics').status_code == 404   # no date yet
    assert client.get('/calendar/abc.ics').status_code == 404


def test_long_lines_fold_without_splitting_characters(app, client):
    ev = _add_event(app, 'Caf\u00e9 ' + 'Zeta \u03a9 ' * 40, '2027-05-05', description='x' * 400)
    lines = _ics_lines(client.get(f'/calendar/{ev}.ics').get_data(as_text=True))
    assert all(len(line.encode('utf-8')) <= 75 for line in lines)
    flat = _unfold(lines)
    assert any(x.startswith('SUMMARY:Caf\u00e9 Zeta \u03a9 Zeta') for x in flat)
    assert any(x == 'DESCRIPTION:' + 'x' * 400 + '\\nhttp://localhost/calgames' for x in flat)


def test_feed_has_dated_events_only(app, client):
    keep = _add_event(app, 'Feed Cup', '2027-06-01')
    gone = _add_event(app, 'Cancelled Cup', '2027-06-02', status='cancelled')
    r = client.get('/calendar.ics')
    assert r.status_code == 200 and r.headers['Content-Type'].startswith('text/calendar')
    assert r.headers['Content-Disposition'].startswith('inline;')
    flat = _unfold(_ics_lines(r.get_data(as_text=True)))
    uids = [x for x in flat if x.startswith('UID:')]
    assert f'UID:wrrf-event-{keep}@localhost' in uids and f'UID:wrrf-event-{gone}@localhost' not in uids
    undated = _event_id(app, 'CalGames 2027')
    assert f'UID:wrrf-event-{undated}@localhost' not in uids       # no date, no entry
    for title in SERIES_TITLES:                                    # the three Workshop Series days are dated
        assert f'UID:wrrf-event-{_event_id(app, title)}@localhost' in uids
    assert 'X-WR-CALNAME:WRRF Events' in flat
    assert f'UID:wrrf-event-{_event_id(app, "CalGames 2026")}@localhost' in uids   # past events stay in the feed


def test_empty_feed_is_still_a_valid_calendar(app, client):
    _clear_events(app)
    lines = _ics_lines(client.get('/calendar.ics').get_data(as_text=True))
    assert lines[0] == 'BEGIN:VCALENDAR' and lines[-1] == 'END:VCALENDAR'
    assert not any(x.startswith('BEGIN:VEVENT') for x in lines)


def test_fold_and_escape_helpers():
    from app.routes.calendar_ics import _esc, _fold
    assert _esc('a;b,c\\d\ne') == 'a\\;b\\,c\\\\d\\ne'
    folded = _fold('X:' + '\u00e9' * 100)
    parts = folded.split('\r\n ')
    assert all(len(p.encode('utf-8')) <= 75 - (1 if i else 0) for i, p in enumerate(parts))
    assert ''.join(parts) == 'X:' + '\u00e9' * 100


def test_content_defines_every_block_the_template_reads():
    from app import content
    assert undefined_blocks('calendar.html') == []
    assert not [p for p in content.PROBLEMS if 'calendar' in p]


def test_the_three_pages_count_down_to_the_same_instant_for_a_workshop_day(client):
    """Home, Calendar, and Conference show one countdown for the next Workshop Series day: its start time, not
    midnight (final review, November 29, 2026: Home and Calendar ran nine hours ahead of Conference)."""
    marks = {}
    for path in ('/', '/calendar', '/conference'):
        html = client.get(path).get_data(as_text=True)
        marks[path] = (re.search(r'data-countdown="([^"]+)"', html).group(1),
                       re.search(r'data-countdown-end="([^"]+)"', html).group(1))
    assert marks['/'] == marks['/calendar'] == marks['/conference'], marks
    assert 'T00:00:00' not in marks['/'][0]
