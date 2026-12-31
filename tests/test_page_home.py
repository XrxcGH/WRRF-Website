"""Home page (app/templates/pages/home.html, app/content/home.py, app/routes/home.py, css/pages/home.css).

Covers: it renders in the site order, every string is an editable block (checked through the staff save path),
toggles and empty collections leave no empty box, the next events tiles and the calendar preview follow the
events table (status chips, live countdown), the page stays concise and visual, images carry alt text, and the
page stylesheet stays inside the brand rules.
"""
from __future__ import annotations

import html as html_lib
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

from clock_support import SERIES_TITLES, TODAY, freeze_today
from cms_support import admin_client, post

ROOT = Path(__file__).resolve().parent.parent
HOME_CSS = ROOT / 'public' / 'assets' / 'css' / 'pages' / 'home.css'
SECTION_ORDER = ['next', 'about', 'calgames', 'conference', 'resources', 'volunteer', 'calendar', 'merch', 'contact']


@pytest.fixture(autouse=True)
def _frozen_clock(monkeypatch):
    """Every test here runs on November 12, 2026: the three Workshop Series 2026 days are upcoming and dated."""
    freeze_today(monkeypatch)


def page(client, path='/') -> str:
    resp = client.get(path)
    assert resp.status_code == 200, resp.status_code
    return resp.get_data(as_text=True)


def main_of(html: str) -> str:
    m = re.search(r'<main\b[^>]*>(.*?)</main>', html, flags=re.S)
    assert m, 'no <main>'
    return m.group(1)


def visible_text(fragment: str) -> str:
    fragment = re.sub(r'<(script|style|noscript|svg|template)\b.*?</\1>', ' ', fragment, flags=re.S)
    fragment = re.sub(r'<[^>]+class="[^"]*visually-hidden[^"]*"[^>]*>.*?</[a-z0-9]+>', ' ', fragment, flags=re.S)
    return ' '.join(html_lib.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def section(html: str, sid: str) -> str:
    m = re.search(rf'<section\b[^>]*\bid="{sid}"[^>]*>.*?</section>', html, flags=re.S)
    return m.group(0) if m else ''


def run_sql(app, sql: str, params=()):
    from app import cms_store, db
    with app.app_context():
        db.run(sql, list(params))
        cms_store.invalidate()


def set_block(app, key: str, value: str):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def add_event(app, title, starts_on=None, ends_on=None, kind='other', location='', url='', label='', status='upcoming'):
    run_sql(app, 'INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, featured, '
                 'sort, kind) VALUES (?,?,?,?,?,?,?,?,0,5,?)',
            [title, starts_on, ends_on, label, location, 'A long description that the home page does not print.', url,
             status, kind])


def drop_series(app):
    """Remove the three seeded Workshop Series 2026 days, for a test that needs a different starting calendar."""
    run_sql(app, 'DELETE FROM events WHERE title IN (?,?,?)', list(SERIES_TITLES))


def undated_conference(app):
    """Swap the Series days for one undated Conference row (the page's state before any date is set)."""
    drop_series(app)
    add_event(app, 'WRRF Conference', None, None, kind='conference', location='',
              label='Date and venue to be announced')


# ----------------------------------------------------------------------------- it renders, in the site order
@pytest.mark.usefixtures('mailing_list')   # the join band exists only while a mailing list is set
def test_home_renders_every_section_in_the_site_order(client):
    html = page(client)
    main = main_of(html)
    assert main.count('<h1') == 1
    assert 'class="hero hero--art home-hero"' in main and 'data-hero-art' in main
    positions = [main.find(f'id="{sid}"') for sid in SECTION_ORDER]
    assert all(p > 0 for p in positions), dict(zip(SECTION_ORDER, positions))
    assert positions == sorted(positions), 'home sections follow the navigation order'
    assert '/assets/css/pages/home.css' in html and '/assets/css/pages/shell.css' in html
    # default copy from the blocks
    from app import content
    for key in ('home_hero_title', 'home_hero_title_accent', 'home_next_title', 'home_about_title', 'home_calgames_title',
                'home_conference_title', 'home_resources_title', 'home_volunteer_title', 'home_calendar_title',
                'home_merch_title', 'home_join_title'):
        assert html_lib.escape(content.DEFAULTS[key], quote=False) in main, key


def test_hero_has_two_actions_and_the_page_illustration(client):
    hero = re.search(r'<section class="hero hero--art home-hero">.*?</section>', page(client), flags=re.S).group(0)
    assert len(re.findall(r'<a class="btn ', hero)) == 2
    assert 'href="#next"' in hero and 'href="/contact/sponsor"' in hero
    assert re.search(r'<img class="media media--art[^"]*" src="/assets/img/art/hero-home\.svg[^"]*" alt="" aria-hidden="true"', hero)
    assert 'class="display"' in hero and '<em>' in hero


def test_phones_keep_the_hero_illustration_and_equal_stacked_buttons():
    """The front door is never the least visual page on a phone: the illustration is cropped, not hidden, and the
    two stacked hero buttons share one width."""
    css = re.sub(r'/\*.*?\*/', '', HOME_CSS.read_text(encoding='utf-8'), flags=re.S)
    assert not re.search(r'home-hero-aside[^{]*\{[^}]*display:\s*none', css), 'the hero art is not hidden on small screens'
    small = re.search(r'@media \(max-width: 1023\.98px\) \{(.*?)\n\}', css, flags=re.S).group(1)
    assert re.search(r'\.home-hero-frame \{[^}]*aspect-ratio', small), 'a shorter, wide crop below 1024px'
    phone = re.search(r'@media \(max-width: 559\.98px\) \{(.*?)\n\}', css, flags=re.S).group(1)
    assert re.search(r'\.home-hero \.btn-row > \.btn[^{]*\{[^}]*flex: 1 1 100%', phone)
    assert re.search(r'\.home-join \.btn-row > \.btn[^{]*\{[^}]*flex: 1 1 100%', phone), 'the join band buttons too'


def test_next_tile_chip_stays_with_its_plate_at_every_width():
    css = re.sub(r'/\*.*?\*/', '', HOME_CSS.read_text(encoding='utf-8'), flags=re.S)
    rules = re.findall(r'\.home-tile-top \{([^}]*)\}', css)
    assert len(rules) == 1, 'one rule, no width-dependent override'
    assert 'flex-direction: column' in rules[0] and 'space-between' not in rules[0]


def test_home_blocks_are_defined_for_staff():
    from app import content
    # only this page's and the shell's modules: another test feeds the loader a deliberately bad row
    mine = [p for p in content.PROBLEMS if p.startswith(('home:', 'layout:')) or 'home_' in p or 'layout_' in p]
    assert not mine, mine
    home = [b for b in content.CONTENT_BLOCKS if b['key'].startswith('home_')]
    assert len(home) >= 70
    assert {b['page'] for b in home} == {'Home'}, 'every home block sits in the Home group'
    for b in home:
        assert b['label'] and b['label'] != b['key'], b['key']
        if b['type'] == 'image':
            assert content.BY_KEY.get(b['key'] + '_alt', {}).get('type') == 'text', f"{b['key']} needs an alt text block"
        if b['type'] == 'list':
            assert b['schema'], b['key']
    assert content.BY_KEY['meta_home_title']['page'] == 'Home'
    assert content.BY_KEY['home_hero_text']['module'] == 'home', 'the page module owns the legacy hero keys'


def test_template_has_no_hard_coded_copy():
    text = (ROOT / 'app' / 'templates' / 'pages' / 'home.html').read_text(encoding='utf-8')
    text = re.sub(r'\{#.*?#\}', '', text, flags=re.S)
    text = re.sub(r'\{%.*?%\}', '', text, flags=re.S)
    text = re.sub(r'\{\{.*?\}\}', '', text, flags=re.S)
    words = re.findall(r'[A-Za-z]{3,}', re.sub(r'<[^>]+>', ' ', text))
    assert not words, f'visitor copy belongs in content blocks, found: {words[:12]}'


# ----------------------------------------------------------------------------- editable through the staff area
@pytest.mark.usefixtures('mailing_list')   # the join band exists only while a mailing list is set
def test_text_blocks_save_through_the_staff_form_and_show_on_the_page(app):
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_group': 'home', '_action': 'save', 'b.home_hero_title': 'Robots welcome,',
                                    'b.home_hero_title_accent': 'every season.', 'b.home_join_title': 'Stay close',
                                    'b.home_volunteer_text': 'Bring a friend.', 'b.home_hero_primary_url': '/calendar'},
             page='/staff/content?group=home')
    assert r.status_code in (302, 303), r.get_data(as_text=True)[:400]
    main = main_of(page(app.test_client()))
    assert 'Robots welcome, <em>every season.</em>' in main
    assert 'Stay close' in main and 'Bring a friend.' in main
    assert 'Student robotics,' not in main
    assert re.search(r'<a class="btn btn--gold btn--lg btn--arrow" href="/calendar">', main)


def test_list_blocks_save_through_the_staff_form(app):
    ac = admin_client(app)
    data = [('_group', 'home'), ('_action', 'save'), ('l.home_stats.present', '1'),
            ('l.home_stats._row.a', '1'), ('l.home_stats.number', '2003'), ('l.home_stats.label', 'Founded on paper'),
            ('l.home_stats.note', ''),
            ('l.home_stats._row.b', '1'), ('l.home_stats.number', '12'), ('l.home_stats.label', 'Test tiles'),
            ('l.home_stats.note', 'a note')]
    from werkzeug.datastructures import MultiDict

    from cms_support import token
    data.append(('_csrf', token(ac, '/staff/content?group=home')))
    r = ac.post('/staff/content', data=MultiDict(data))
    assert r.status_code in (302, 303), r.get_data(as_text=True)[:400]
    about = section(page(app.test_client()), 'about')
    assert about.count('class="stat home-stat"') == 2
    assert 'Founded on paper' in about and 'Test tiles' in about and 'First CalGames' not in about
    assert 'data-count-to="12"' in about


def test_html_block_is_sanitised(app):
    set_block(app, 'home_calgames_text', '<p>Safe <strong>words</strong><script>alert(1)</script><img src=x onerror=alert(1)></p>')
    part = section(page(app.test_client()), 'calgames')
    assert '<strong>words</strong>' in part
    assert '<script' not in part and 'onerror' not in part


def test_uploaded_image_replaces_the_brand_artwork_and_carries_alt_text(app):
    set_block(app, 'home_calgames_image_alt', 'Two robots at midfield during a CalGames match')
    set_block(app, 'home_calgames_image', '/assets/img/social-avatar.png')
    part = section(page(app.test_client()), 'calgames')
    assert re.search(r'<img class="media" src="/assets/img/social-avatar\.png" alt="Two robots at midfield during a CalGames match"', part)
    assert 'hero-calgames.svg' not in part
    set_block(app, 'home_calgames_image', '')
    assert 'hero-calgames.svg' in section(page(app.test_client()), 'calgames')


@pytest.mark.usefixtures('mailing_list')   # the join band exists only while a mailing list is set
@pytest.mark.parametrize('key,sid', [('home_next_show', 'next'), ('home_about_show', 'about'), ('home_calgames_show', 'calgames'),
                                     ('home_conference_show', 'conference'), ('home_resources_show', 'resources'),
                                     ('home_volunteer_show', 'volunteer'), ('home_calendar_show', 'calendar'),
                                     ('home_merch_show', 'merch'), ('home_join_show', 'contact')])
def test_each_section_has_a_toggle(app, key, sid):
    assert section(page(app.test_client()), sid)
    set_block(app, key, 'off')
    html = page(app.test_client())
    assert not section(html, sid), f'{key} = off hides #{sid}'
    assert main_of(html).count('<h1') == 1


def test_empty_lists_render_nothing(app):
    from app import cms_store
    with app.app_context():
        for key in ('home_stats', 'home_calgames_points', 'home_conference_points', 'home_resources_links',
                    'home_volunteer_roles'):
            cms_store.save_list(key, [], None)
    html = page(app.test_client())
    main = main_of(html)
    assert 'home-stats' not in main and 'home-points' not in main and 'home-roles' not in main
    assert not section(html, 'resources'), 'no quick links, no empty band'
    assert not re.search(r'<(ul|div)\b(?![^>]*aria-hidden)[^>]*>\s*</\1>', main), 'no empty list or grid is left behind'


# ----------------------------------------------------------------------------- events table drives the dated parts
def tile_html(nxt: str, kind: str) -> str:
    return nxt.split(f'home-tile--{kind}', 1)[1].split('</article>', 1)[0]


def test_fresh_database_shows_the_workshop_series_days(client):
    """A new database carries the three dated Workshop Series 2026 days: the Conference tile is the first of them,
    counting down, and the calendar preview lists the other two. CalGames 2027 has no date yet and says so."""
    html = page(client)
    nxt = section(html, 'next')
    assert nxt.count('class="card ') == 2
    assert nxt.index('CalGames-Logo-Color.svg') < nxt.index('Conference-Logo-Color.svg'), 'CalGames tile first'
    assert nxt.count('data-countdown="') == 1, 'only the dated tile counts down'
    assert re.search(r'<img class="plate-logo[^"]*" src="/assets/img/CalGames-Logo-Color\.svg[^"]*" alt="CalGames" width="218"', nxt)
    cg, cf = tile_html(nxt, 'calgames'), tile_html(nxt, 'conference')
    # CalGames 2027 is undated: it says so, and still says when the last one was held
    assert 'CalGames 2027' in cg and 'chip chip--past' in cg and 'Date to be announced' in cg and 'data-countdown' not in cg
    assert 'Last event: October 16 to 18, 2026' in cg and 'CalGames 2025' not in cg
    # the Conference tile is the first Series day
    assert SERIES_TITLES[0] in cf and SERIES_TITLES[1] not in cf
    assert 'chip chip--soon' in cf and 'Saturday, November 21, 2026' in cf and 'Maker Nexus, Sunnyvale, CA' in cf
    # a Workshop Series day counts to its own start time (Hardware Day, 10 a.m.), the instant /conference counts to
    assert 'data-countdown="2026-11-21T10:00:00-08:00"' in cf and 'data-countdown-end="2026-11-21T23:59:00-08:00"' in cf
    assert 'home-tile--counting' in nxt and 'Last event:' not in cf, 'a dated tile shows its own date only'
    # the calendar preview lists the next two Series days; the first one is the tile above, never repeated
    cal = section(html, 'calendar')
    assert 'home-calendar--quiet' not in cal and 'section-head--split' in cal and content_default('home_calendar_title') in cal
    rows = re.findall(r'<h3 class="event-title">(.*?)</h3>', cal, flags=re.S)
    assert len(rows) == 2 and SERIES_TITLES[1] in rows[0] and SERIES_TITLES[2] in rows[1]
    assert SERIES_TITLES[0] not in cal and 'CalGames' not in cal
    assert '<time class="event-date" datetime="2026-11-22">' in cal and '<time class="event-date" datetime="2026-12-06">' in cal
    assert 'chip--past' not in cal and 'home-dates--2' in cal and cal.count('chip chip--soon') == 2
    assert 'href="/conference"' in rows[0], 'a row links to its event'
    assert 'Hands-on workshops' not in main_of(html), 'event descriptions stay on the calendar page'


def test_nothing_dated_says_what_is_not_decided(app, client):
    """The starting state before any date is set (an undated Conference row and an undated CalGames 2027): nothing
    counts down, each tile says what is known, and the calendar preview stays a quiet subscribe band."""
    undated_conference(app)
    html = page(client)
    nxt = section(html, 'next')
    assert nxt.count('class="card ') == 2
    assert nxt.index('CalGames-Logo-Color.svg') < nxt.index('Conference-Logo-Color.svg'), 'CalGames tile first'
    assert 'CalGames 2027' in nxt and 'WRRF Conference' in nxt
    assert nxt.count('chip chip--past') == 2 and 'data-countdown' not in nxt, 'nothing is dated, so nothing counts down'
    assert re.search(r'<img class="plate-logo[^"]*" src="/assets/img/CalGames-Logo-Color\.svg[^"]*" alt="CalGames" width="218"', nxt)
    # an undated tile still says what is known: when the last one of its kind was held
    cg = tile_html(nxt, 'calgames')
    cf = tile_html(nxt, 'conference')
    assert 'Last event: October 16 to 18, 2026' in cg and 'CalGames 2025' not in cg
    assert 'Last event: September 7, 2025' in cf
    cal = section(html, 'calendar')
    assert 'event-item' not in cal and 'chip--past' not in cal, 'no stale past-event cards under a calendar heading'
    assert 'home-calendar--quiet' in cal and content_default('home_calendar_quiet_title') in cal
    assert re.search(r'<a class="btn btn--purple" href="webcal://localhost/calendar\.ics">', cal), 'subscribe to the feed'
    assert 'href="/calendar"' in cal
    assert 'A day of presentations' not in main_of(html), 'event descriptions stay on the calendar page'


def content_default(key):
    from app import content
    return html_lib.escape(content.DEFAULTS[key], quote=False)


def test_dated_event_gets_a_save_the_date_chip_and_a_live_countdown(app):
    drop_series(app)      # CalGames 2027 and the two ordinary dates are then the only upcoming events
    run_sql(app, "UPDATE events SET starts_on = '2027-10-15', ends_on = '2027-10-17', date_label = '', "
                 "location = 'Woodside High School' WHERE title = 'CalGames 2027'")
    add_event(app, 'Kickoff watch party', '2027-01-09', kind='meeting', location='Online', url='/calendar')
    add_event(app, 'CalGames registration opens', '2027-05-01', kind='other')
    html = page(app.test_client())
    nxt = section(html, 'next')
    tile = tile_html(nxt, 'calgames')
    assert 'chip chip--soon' in tile and 'October 15 to 17, 2027' in tile and 'Woodside High School' in tile
    assert 'data-countdown="2027-10-15T08:00:00-07:00"' in tile and 'data-countdown-end="2027-10-17T18:00:00-07:00"' in tile
    assert 'home-tile--counting' in nxt
    assert 'CalGames 2027' in tile, 'a deadline filed under "other" does not take over the CalGames tile'
    assert 'Last event:' not in tile, 'a dated tile shows its own date only'
    cal = section(html, 'calendar')
    assert 'home-calendar--quiet' not in cal and 'section-head--split' in cal
    rows = re.findall(r'<h3 class="event-title">(.*?)</h3>', cal, flags=re.S)
    assert len(rows) == 2, 'upcoming dates only: no past events are topped up'
    assert 'Kickoff watch party' in rows[0] and 'CalGames registration opens' in rows[1]
    assert 'chip--past' not in cal and 'home-dates--2' in cal
    assert '<time class="event-date" datetime="2027-01-09">' in cal
    assert 'CalGames 2027' not in cal
    assert 'href="/calendar"' in rows[0], 'a row links to its event'


def test_calendar_preview_follows_the_tiles_and_stops_at_its_row_limit(app):
    from app.routes.home import CALENDAR_ROWS
    add_event(app, 'Kickoff watch party', '2027-01-09', kind='meeting', location='Online', url='/calendar')
    add_event(app, 'CalGames registration opens', '2027-05-01', kind='other')
    cal = section(page(app.test_client()), 'calendar')
    rows = re.findall(r'<h3 class="event-title">(.*?)</h3>', cal, flags=re.S)
    assert len(rows) == CALENDAR_ROWS == 3, 'a short list, not the whole calendar'
    assert [bool(re.search(t, r)) for r, t in zip(rows, (SERIES_TITLES[1], SERIES_TITLES[2], 'Kickoff watch party'))] == [True] * 3
    assert SERIES_TITLES[0] not in cal, 'the Conference tile already shows the first Series day'
    assert 'CalGames registration opens' not in cal and 'home-dates--3' in cal


def test_event_in_progress_is_marked_live(app):
    run_sql(app, "UPDATE events SET starts_on = ?, ends_on = ? WHERE title = ?",
            [(TODAY - timedelta(days=1)).isoformat(), (TODAY + timedelta(days=1)).isoformat(), SERIES_TITLES[0]])
    tile = tile_html(section(page(app.test_client()), 'next'), 'conference')
    assert 'chip chip--live' in tile and 'data-countdown' not in tile and SERIES_TITLES[0] in tile


def test_the_live_series_day_follows_the_clock(app, monkeypatch):
    """On Sunday, November 22, 2026 the Hardware Day is over and the Software Day is happening now."""
    freeze_today(monkeypatch, date(2026, 11, 22))
    html = page(app.test_client())
    tile = tile_html(section(html, 'next'), 'conference')
    assert SERIES_TITLES[1] in tile and 'chip chip--live' in tile and 'data-countdown' not in tile
    assert SERIES_TITLES[0] not in tile and SERIES_TITLES[0] not in section(html, 'calendar'), 'a day that is over is not upcoming'
    cal = section(html, 'calendar')
    assert SERIES_TITLES[2] in cal and SERIES_TITLES[1] not in cal


def test_after_the_last_series_day_the_tile_falls_back_to_what_was_held(app, monkeypatch):
    freeze_today(monkeypatch, date(2026, 12, 7))
    nxt = section(page(app.test_client()), 'next')
    cf = tile_html(nxt, 'conference')
    assert not any(t in nxt for t in SERIES_TITLES), 'nothing upcoming under a title that has finished'
    assert 'Last event: Sunday, December 6, 2026' in cf and content_default('home_next_none') in cf
    assert 'data-countdown' not in cf


def test_no_events_at_all_leaves_a_designed_compact_state(app):
    run_sql(app, 'DELETE FROM events')
    html = page(app.test_client())
    nxt = section(html, 'next')
    from app import content
    assert nxt.count(content.DEFAULTS['home_next_none']) == 2
    assert content.DEFAULTS['home_next_calgames_name'] in nxt and 'href="/calgames"' in nxt and 'href="/conference"' in nxt
    assert 'Last event:' not in nxt, 'nothing was ever held, so nothing is claimed'
    cal = section(html, 'calendar')
    assert 'home-calendar--quiet' in cal and content_default('home_calendar_quiet_title') in cal
    assert 'event-item' not in cal


def test_pacific_offset_follows_daylight_time():
    from app.views import pacific_offset
    assert pacific_offset(date(2027, 10, 15)) == '-07:00'
    assert pacific_offset(date(2026, 12, 5)) == '-08:00'
    assert pacific_offset(date(2027, 3, 13)) == '-08:00' and pacific_offset(date(2027, 3, 14)) == '-07:00'
    assert pacific_offset(date(2027, 11, 6)) == '-07:00' and pacific_offset(date(2027, 11, 7)) == '-08:00'


# ----------------------------------------------------------------------------- collections: only when they have rows
@pytest.mark.usefixtures('mailing_list')   # the join band exists only while a mailing list is set
def test_gallery_and_sponsors_appear_only_when_they_have_entries(app):
    html = page(app.test_client())
    assert not section(html, 'photos') and not section(html, 'sponsors')
    assert 'From the Field' not in main_of(html)
    run_sql(app, "INSERT INTO gallery_photos (image, alt, caption, section, sort, active, created_at) VALUES "
                 "('/media/0123456789abcdef0123456789abcdef.jpg', 'A robot lifts a game piece', 'Match 12', 'calgames', 1, 1, 'now')")
    run_sql(app, "INSERT INTO sponsors (name, kind, url, sort, active, created_at) VALUES ('Example Supply', 'sponsor', "
                 "'https://example.org', 1, 1, 'now')")
    html = page(app.test_client())
    photos = section(html, 'photos')
    assert 'From the Field' in photos
    assert re.search(r'<a class="gallery-item" href="/media/0123456789abcdef0123456789abcdef\.jpg" data-lightbox="home-field" '
                     r'data-caption="Match 12"><img src="[^"]+" alt="A robot lifts a game piece"', photos)
    sponsors = section(html, 'sponsors')
    assert 'Example Supply' in sponsors and 'href="https://example.org" rel="noopener"' in sponsors
    main = main_of(html)
    assert main.index('id="conference"') < main.index('id="photos"') < main.index('id="resources"')
    assert main.index('id="merch"') < main.index('id="sponsors"') < main.index('id="contact"')
    set_block(app, 'home_gallery_show', 'off')
    set_block(app, 'home_sponsors_show', 'off')
    html = page(app.test_client())
    assert not section(html, 'photos') and not section(html, 'sponsors')


def test_join_button_uses_the_one_community_group_link(app, mailing_list):
    # the join buttons are the mailing lists (list block maillists, app/content/lists.py; more in test_lists_*.py)
    from app import cms_store
    join = section(page(app.test_client()), 'contact')
    assert f'href="{mailing_list["join_url"]}" rel="noopener"' in join and 'href="/contact"' in join
    with app.app_context():
        cms_store.save_list('maillists', [], None)
    # Changed with the owner's "hide the buttons until the real groups are added", then "keep a contact-only band by
    # default that links to the contact form": with no list the join band gives way to the contact band (this
    # used to assert that the section was gone), which names no list and links to the contact form only.
    html = page(app.test_client())
    band = section(html, 'contact')
    assert 'home-contact' in band and 'href="/contact"' in band and 'home-join' not in html
    assert 'groups.google.com' not in html and 'data-join-mode' not in html


# ----------------------------------------------------------------------------- concise, visual, accessible
def test_fresh_home_page_is_under_400_visible_words(client):
    words = visible_text(main_of(page(client))).split()
    assert 150 < len(words) < 400, f'{len(words)} visible words in <main>'
    # no block of copy is a wall of text
    from app import content
    for b in content.CONTENT_BLOCKS:
        if b['key'].startswith('home_') and b['type'] in ('text', 'textarea', 'html'):
            n = len(visible_text(b['value']).split())
            assert n <= 40, f"{b['key']} has {n} words"


@pytest.mark.usefixtures('mailing_list')   # the join band exists only while a mailing list is set
def test_home_has_many_visual_moments(client):
    main = main_of(page(client))
    art = re.findall(r'<img class="media media--art[^"]*" src="/assets/img/art/([\w-]+)\.svg', main)
    assert {'hero-home', 'hero-calgames', 'hero-conference', 'hero-merch'} <= set(art)
    assert main.count('class="icon-tile') >= 10
    assert main.count('class="stat home-stat"') == 4
    assert main.count('class="plate-logo') == 2
    assert len(re.findall(r'band--art-', main)) >= 3 and main.count('class="divider ') == 2
    # at least three different compositions
    for needle in ('section-head--center', 'split--center', 'split--reverse', 'home-dates', 'home-center'):
        assert needle in main, needle
    # no two neighbouring bands share a background
    bands = re.findall(r'<section class="band (band--[\w-]+)', main)
    assert all(a != b for a, b in zip(bands, bands[1:])), bands


def test_every_image_has_alt_text_and_decorative_ones_are_hidden(app):
    run_sql(app, "INSERT INTO gallery_photos (image, alt, caption, section, sort, active, created_at) VALUES "
                 "('/media/0123456789abcdef0123456789abcdef.jpg', 'A robot lifts a game piece', '', 'general', 1, 1, 'now')")
    main = main_of(page(app.test_client()))
    imgs = re.findall(r'<img\b[^>]*>', main)
    assert len(imgs) >= 7
    for tag in imgs:
        alt = re.search(r'\balt="([^"]*)"', tag)
        assert alt is not None, f'missing alt: {tag[:120]}'
        if alt.group(1) == '':
            assert 'aria-hidden="true"' in tag and '/assets/img/art/' in tag, f'only brand artwork may be decorative: {tag[:120]}'


def test_rendered_home_follows_the_brand_voice_rules(client):
    html = page(client)
    main = main_of(html)
    assert not re.search(r'[–—]|&mdash;|&ndash;', main), 'no em or en dashes in copy'
    assert not re.search(r'''\son[a-z]+\s*=\s*["']''', html), 'no inline handlers'
    assert not re.search(r'style="[^"]*(color|background|font)', main), 'no inline colours or fonts'
    first = re.search(r'.{4}FIRST.{11}', main, flags=re.S)
    assert first and first.group(0).replace('®', '&reg;').startswith('<em>FIRST</em>&reg;'), \
        'FIRST is italic with the registered mark on first use'
    assert len(re.findall(r'FIRST', main)) == len(re.findall(r'<em>FIRST</em>', main)), 'FIRST is always italic'
    assert len(re.findall(r'<script\b', html)) == 1


@pytest.mark.usefixtures('mailing_list')   # the join band exists only while a mailing list is set
def test_no_fact_is_typed_twice_on_the_page(client):
    text = visible_text(main_of(page(client)))
    from app import content
    assert content.DEFAULTS['contact_email'] not in text, 'contact details live on Contact and in the footer'
    assert '2530 Berryessa' not in text and content.DEFAULTS['tax_id'] not in text
    assert text.count('2003') == 1 and text.count('2008') == 1
    for label in ('home_calgames_button_label', 'home_conference_button_label', 'home_volunteer_button_label',
                  'home_merch_button_label', 'home_hero_primary_label'):
        assert text.count(content.DEFAULTS[label]) == 1, f'{label} appears once'
    from conftest import MAILING_LIST_ROW
    # Changed with the owner's "Join the mailing list": the button reads the one join label, not the row's old words
    assert text.count(content.DEFAULTS['layout_footer_join']) == 1, 'the join button appears once'
    assert MAILING_LIST_ROW['button'] not in text


# ----------------------------------------------------------------------------- the page stylesheet stays on brand
def test_page_stylesheets_stay_inside_the_brand_rules():
    for path in (HOME_CSS, HOME_CSS.with_name('shell.css')):
        css = path.read_text(encoding='utf-8')
        body = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
        assert 'letter-spacing' not in body, path.name
        assert not re.search(r'#[0-9A-Fa-f]{3,8}\b', body), f'{path.name}: colours come from tokens'
        assert not re.search(r'rgba?\(\s*\d', body), f'{path.name}: write rgb(var(--token-rgb) / alpha)'
        assert not re.search(r':\s*(red|blue|black|gray|grey|orange|yellow|pink|teal)\s*[;}]', body), path.name
        assert 'font-family' not in body, f'{path.name}: Barlow comes from the design system'
        for weight in re.findall(r'font-weight\s*:\s*(\d+)', body):
            assert int(weight) in (400, 500, 600, 700, 800), f'{path.name}: weight {weight} is not shipped'
        assert body.count('{') == body.count('}'), f'{path.name}: unbalanced braces'
        for ref in re.findall(r'url\(([^)]+)\)', body):
            assert False, f'{path.name}: no file references expected, found {ref}'
    home = re.sub(r'/\*.*?\*/', '', HOME_CSS.read_text(encoding='utf-8'), flags=re.S)
    selectors = re.findall(r'(?:^|\})\s*([^{}@]+)\{', home)
    for sel in selectors:
        for part in sel.split(','):
            part = part.strip()
            if part and not part.startswith(('from', 'to')) and not re.match(r'^\d+%$', part):
                assert 'home-' in part, f'home.css selector without the home- prefix: {part}'


def test_strip_off_moves_its_events_into_the_calendar_preview(app):
    set_block(app, 'home_next_show', 'off')
    cal = section(page(app.test_client()), 'calendar')
    rows = re.findall(r'<h3 class="event-title">(.*?)</h3>', cal, flags=re.S)
    assert len(rows) == 3 and all(t in r for r, t in zip(rows, SERIES_TITLES)), 'the Series day that was a tile joins the list'
    assert cal.count('class="event-item home-date') == 3 and cal.count('chip chip--soon') == 3 and 'chip--past' not in cal
    assert 'CalGames 2026' not in cal, 'no past events are topped up'


def test_strip_off_lists_undated_events_with_to_be_announced_chips(app):
    undated_conference(app)
    set_block(app, 'home_next_show', 'off')
    cal = section(page(app.test_client()), 'calendar')
    assert 'CalGames 2027' in cal and 'WRRF Conference' in cal
    assert cal.count('class="event-item home-date') == 2 and 'chip--past' in cal, 'two undated events, TBA chips'
    assert 'CalGames 2026' not in cal, 'no past events are topped up'


@pytest.mark.usefixtures('mailing_list')   # the join band exists only while a mailing list is set
def test_closing_band_edge_matches_the_band_above_it(app):
    join = section(page(app.test_client()), 'contact')
    assert 'divider divider--top divider--to-fog' in join, 'the merch strip (fog) sits above the join band'
    set_block(app, 'home_merch_show', 'off')
    assert 'divider--to-white' in section(page(app.test_client()), 'contact'), 'now the calendar (white) is above'
    set_block(app, 'home_calendar_show', 'off')
    assert 'divider--to-green' in section(page(app.test_client()), 'contact'), 'now the volunteer band (green) is above'


def test_volunteer_band_does_not_retype_the_volunteer_page_summary(client):
    """Neighbouring pages never carry the same sentence: the band has its own line, /volunteer the full one."""
    from app import content
    band = visible_text(section(page(client), 'volunteer'))
    summary = content.DEFAULTS['volunteer_hero_summary']
    for sentence in [x.strip() for x in summary.split('.') if x.strip()]:
        head = ' '.join(sentence.split()[:5])
        assert head not in band, f'home volunteer band repeats "{head}"'


def test_resource_cards_carry_one_short_line_each():
    """Equal one-line metas keep the four quick-link cards the same height (no lone short line beside two-line ones)."""
    from app import content
    links = content.LISTS['home_resources_links']
    assert len(links) == 4
    for r in links:
        assert 1 <= len(r['text'].split()) <= 4 and not r['text'].endswith('.'), r


def test_calendar_preview_lists_upcoming_dates_only():
    from app.routes.home import calendar_rows
    rows = calendar_rows([{'id': 1, 'title': 'A'}, {'id': 2, 'title': 'B'}], [{'event': {'id': 1}}])
    assert [r['event']['title'] for r in rows] == ['B'] and not any(r['past'] for r in rows)
    assert calendar_rows([], []) == []


# ----------------------------------------------------------------------------- final visual pass (spacing sweep)
def _home_css() -> str:
    return re.sub(r'/\*.*?\*/', '', HOME_CSS.read_text(encoding='utf-8'), flags=re.S)


def test_hero_title_follows_its_column_without_a_ch_cap():
    """'Empowering Robotics' shares one line wherever the column holds it: no ch cap on the display title, whose size
    follows the hero column (container query units) instead."""
    css = _home_css()
    assert re.search(r'\.home-hero \.hero-main \{[^}]*container-type: inline-size', css)
    rule = re.search(r'\.home-hero \.display \{([^}]*)\}', css).group(1)
    assert 'max-width: none' in rule and 'cqi' in rule
    assert not re.search(r'\.home-hero \.display \{[^}]*max-width:\s*\d+ch', css)


def test_hero_title_floor_lets_the_tagline_hold_two_lines_at_320():
    """At a 320 viewport the hero column is 288px; 'Empowering Robotics' is about 9.77em wide, so the font must reach
    29.4px or less there. The clamp floor must not exceed 10cqi of that column, or the floor wins and the heading
    breaks into three lines (Empowering / Robotics / Communities)."""
    rule = re.search(r'\.home-hero \.display \{([^}]*)\}', _home_css()).group(1)
    m = re.search(r'font-size:\s*clamp\(\s*([\d.]+)rem,\s*([\d.]+)cqi,\s*([\d.]+)rem\s*\)', rule)
    assert m, 'the hero title size is a clamp(rem, cqi, rem)'
    floor_px, cqi, column_320 = float(m.group(1)) * 16, float(m.group(2)), 320 - 2 * 16
    size_at_320 = max(floor_px, column_320 * cqi / 100)
    assert size_at_320 * 9.77 <= column_320, f'{size_at_320:.1f}px at 320 wraps "Empowering Robotics"'


def test_hero_title_keeps_the_owner_tagline_split(client):
    """The owner's heading: 'Empowering Robotics' (white) then 'Communities' (gold accent)."""
    hero = re.search(r'<section class="hero hero--art home-hero">.*?</section>', page(client), flags=re.S).group(0)
    assert re.search(r'<h1 class="display">Empowering Robotics <em>Communities</em></h1>', hero)


def test_centred_band_headings_have_no_ch_cap():
    css = _home_css()
    rule = re.search(r'\.home-center > h2 \{([^}]*)\}', css).group(1)
    assert not re.search(r'max-width:\s*\d+ch', rule)


def test_tile_link_is_the_last_child_so_both_actions_share_the_bottom_line(client):
    nxt = section(page(client), 'next')
    for kind in ('calgames', 'conference'):
        tile = tile_html(nxt, kind).rstrip()
        assert tile.endswith('</a>') and 'class="card-link' in tile.rsplit('<a ', 1)[1], f'{kind}: the card link closes the tile'
        assert tile.index('home-tile-side') < tile.index('class="card-link'), kind
    css = _home_css()
    assert re.search(r'\.home-tile > \.card-link \{[^}]*margin-block-start: auto', css)


def test_countdown_units_wrap_to_two_rows_when_their_row_is_narrow():
    """Four units in a narrow row cut MINUTES and SECONDS at their unit's edge: a container query wraps them 2 x 2."""
    css = _home_css()
    assert re.search(r'\.home-tile-countdown \{[^}]*container-type: inline-size', css)
    narrow = re.search(r'@container \(max-width: [\d.]+px\) \{(.*?)\n\}', css, flags=re.S).group(1)
    assert re.search(r'\.countdown\.is-running \{[^}]*flex-wrap: wrap', narrow)


def test_feature_panels_keep_the_illustrations_own_shape():
    """The feature illustrations are drawn at 3:2; a 4:3 or 16:9 frame cut their shapes at the frame edge."""
    tpl = (ROOT / 'app' / 'templates' / 'pages' / 'home.html').read_text(encoding='utf-8')
    frame = re.search(r'class="media-frame [^"]*home-feature-media"', tpl).group(0)
    assert 'media-frame--3x2' in frame
    assert not re.search(r'\.home-feature-media \{[^}]*aspect-ratio', _home_css())


def test_quick_link_text_clears_its_arrow_by_the_spacing_standard():
    assert re.search(r'\.home-quick > p \{[^}]*margin-block-end: var\(--space-5\)', _home_css())


# ----------------------------------------------------------------------------- From the Field fills the container
def _media_blocks(css: str, query: str, at: str = '@media') -> str:
    """The bodies of every top-level @media (or `at`) block whose query is exactly `query`, joined."""
    out, needle = [], f'{at} {query} {{'
    start = css.find(needle)
    while start != -1:
        depth, i = 1, start + len(needle)
        while depth and i < len(css):
            depth += {'{': 1, '}': -1}.get(css[i], 0)
            i += 1
        out.append(css[start + len(needle):i - 1])
        start = css.find(needle, i)
    return '\n'.join(out)


def test_photo_band_fills_the_container_and_never_strands_a_tile():
    """Four photos once made a strip of 208px thumbnails using 874 of 1320px at 1440, and three plus a lone fourth at
    768. The tiles grow to fill their row; four sit two by two on tablets and four across from 1024."""
    css = _home_css()
    grid = re.search(r'\.home-photos \{([^}]*)\}', css).group(1)
    assert 'display: flex' in grid and 'flex-wrap: wrap' in grid and '--n: 2' in grid
    item = re.search(r'\.home-photos > \.gallery-item \{([^}]*)\}', css).group(1)
    assert re.search(r'flex:\s*1 1 calc\(\(100% - \(var\(--n\) - 1\) \* var\(--gap\)\) / var\(--n\)', item), \
        'tiles share the row by --n and grow, so a short last row still spans the container'
    assert not re.search(r'\.home-photos[^{]*\{[^}]*max-(?:inline-size|width):\s*\d+(?:px|rem)', css), \
        'no fixed cap on the tiles (only a photo on its own is capped)'
    # was: @media (min-width: 600px) / (min-width: 1024px) / (max-width: 599.98px). Tile rule R2 counts columns by the
    # container, so the same steps are container queries on the band's container at the container widths of a 600px
    # and a 1024px window (34.5rem and 58.5rem).
    assert '.home-gallery > .container { container: home-field / inline-size; }' in css
    assert not re.search(r'@media[^{]*\{[^@]*\.home-photos[^{]*\{[^}]*--n:', css), 'no viewport query sets the count'
    tablet_up = _media_blocks(css, 'home-field (min-width: 34.5rem)', at='@container')
    assert re.search(r'\.home-photos \{ --n: 3; \}', tablet_up)
    assert re.search(r'\.home-photos:has\(> :last-child:nth-child\(4\)\) \{ --n: 2; \}', tablet_up), 'four make 2 by 2'
    desktop = _media_blocks(css, 'home-field (min-width: 58.5rem)', at='@container')
    assert re.search(r'\.home-photos:has\(> :last-child:nth-child\(4\)\) \{ --n: 4; \}', desktop), 'four across from 1024'
    phones = _media_blocks(css, 'home-field (max-width: 34.49rem)', at='@container')
    assert re.search(r'\.home-photos > \.gallery-item:first-child:nth-last-child\(odd\) \{[^}]*flex-basis: 100%', phones), \
        'an odd count on phones leads with one full-width photo, so no tile is left alone under the rest'


def test_photo_captions_show_without_a_pointer_and_keep_their_contrast():
    """Captions waited for hover (opacity 0) on desktop. On the home band they are always on the photo, over a scrim
    that reaches full strength above the first line, and a long caption keeps two lines on the tile."""
    css = _home_css()
    rules = re.findall(r'\.home-photos \.gallery-caption \{([^}]*)\}', css)
    assert rules, 'the home band styles its captions'
    base = rules[0]
    assert re.search(r'opacity:\s*1\b', base) and re.search(r'transform:\s*none', base)
    assert re.search(r'-webkit-line-clamp:\s*2', base) and 'overflow: hidden' in base
    scrim = re.search(r'background:\s*linear-gradient\(180deg, rgb\(var\(--night-rgb\) / 0\), '
                      r'rgb\(var\(--night-rgb\) / (0\.\d+)\) var\(--fade\), var\(--night\)\) border-box', base)
    assert scrim, 'the scrim is built from the night token and covers the border foot too'
    assert float(scrim.group(1)) >= 0.8, 'white on 80% night or more keeps well over 4.5:1 on a white photo'
    assert re.search(r'padding:\s*var\(--fade\) ', base), 'the text starts where the scrim reaches full strength'
    assert re.search(r'--fade:\s*var\(--space-\d\)', base), 'the fade is a spacing token'
    for query in ('(hover: hover)', '(hover: none)', '(pointer: fine)'):
        assert '.gallery-caption' not in _media_blocks(css, query), 'caption visibility does not depend on the pointer'
    assert not re.search(r'\.home-photos[^{]*:(?:hover|focus-visible)[^{]*\.gallery-caption', css)


def test_home_shows_six_photos_at_most_with_their_captions(app):
    for i in range(7):
        run_sql(app, "INSERT INTO gallery_photos (image, alt, caption, section, sort, active, created_at) VALUES (?, ?, ?, 'general', ?, 1, 'now')",
                (f'/media/{i:032x}.jpg', f'Students at a practice field, photo {i + 1}', '' if i == 3 else f'Match {i + 1}', i + 1))
    photos = section(page(app.test_client()), 'photos')
    assert photos.count('class="gallery-item"') == 6, 'the arrangements cover one to six photos'
    assert photos.count('<span class="gallery-caption">') == 5, 'a photo without a caption gets no empty bar'
    assert 'class="home-photos"' in photos and 'data-lightbox="home-field"' in photos


def test_lightbox_scales_a_tall_photo_to_the_screen():
    """A photo opened from the band (uploads keep up to 2400px on the long side) ran under its caption and off the
    page: max-height: 100% on the picture meant nothing while the stage's grid track was auto. The stage has one
    definite track each way."""
    css = re.sub(r'/\*.*?\*/', '', (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8'), flags=re.S)
    stage = re.search(r'\.lightbox-stage \{([^}]*)\}', css).group(1)
    assert re.search(r'grid-template:\s*minmax\(0, 1fr\) / minmax\(0, 1fr\)', stage) and 'min-height: 0' in stage
    img = re.search(r'\.lightbox-stage img \{([^}]*)\}', css).group(1)
    assert 'max-height: 100%' in img and 'max-width: 100%' in img and 'object-fit: contain' in img
    assert re.search(r'\.lightbox\[open\] \{[^}]*grid-template-rows: auto minmax\(0, 1fr\) auto', css)


# ----------------------------------------------------------------------------- final quality pass: wording and motion
def test_an_empty_tile_says_where_the_next_date_will_appear():
    """Positive wording: the tile of a kind with nothing scheduled invites the visitor back instead of naming what is
    missing. A row staff saved with the old sentence follows (SUPERSEDED)."""
    from app import content
    from app.content import home
    assert content.DEFAULTS['home_next_none'] == 'The next date will be posted here.'
    assert 'not announced' not in content.DEFAULTS['home_next_none'].lower()
    assert 'The next date is not announced yet.' in home.SUPERSEDED['home_next_none']


def test_bands_without_a_section_head_carry_the_reveal_hook_themselves(app):
    """main.js reveals section heads, tile rows and splits by itself. The volunteer band, the quiet calendar row and
    the closing band have none of those around their words, so they carry the hook: no band sits still while its
    neighbours settle in. The hooks only mark the block, so nothing is hidden with JavaScript off."""
    html = page(app.test_client())
    vol = section(html, 'volunteer')
    assert '<p class="eyebrow" data-reveal-on-scroll>' in vol and '<h2 data-reveal-on-scroll>' in vol
    assert '<div class="container container--narrow home-center" data-stagger>' in section(html, 'contact')
    run_sql(app, 'DELETE FROM events')      # nothing beyond the strip: the calendar band is its quiet row
    assert '<div class="container home-cal-quiet" data-stagger>' in section(page(app.test_client()), 'calendar')
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert "'[data-reveal-on-scroll]'" in js and "'[data-stagger] > *'" in js


def test_hero_plate_drifts_and_the_page_css_stops_its_own_motion_when_asked(client):
    hero = re.search(r'<section class="hero hero--art home-hero">.*?</section>', page(client), flags=re.S).group(0)
    assert 'class="media-frame media-frame--3x2 media-frame--plate home-hero-frame media--float"' in hero
    site = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
    assert '.media--float { animation: none !important; }' in site, 'the shared idle float is off under reduced motion'
    css = HOME_CSS.read_text(encoding='utf-8')
    calm = css.split('@media (prefers-reduced-motion: reduce) {')[-1]
    assert '.home-cal-quiet:hover .home-cal-quiet-icon' in calm


def test_closing_band_opens_with_a_decorative_plate_in_both_states(app, mailing_list):
    """Text never stands alone: the closing band (contact or join) pairs its words with the mail plate, an icon tile
    that is hidden from assistive technology and adds no words."""
    band = section(page(app.test_client()), 'contact')
    assert 'home-join' in band, 'the mailing_list fixture switches the band to its join state'
    tile = re.search(r'<span class="icon-tile icon-tile--purple icon-tile--lg icon-tile--plate home-band-icon" aria-hidden="true">', band)
    assert tile and band.index(tile.group(0)) < band.index('<h2>')
    from app import cms_store
    with app.app_context():
        cms_store.save_list('maillists', [], None)
    band = section(page(app.test_client()), 'contact')
    assert 'home-contact' in band and band.count('home-band-icon') == 1
    css = HOME_CSS.read_text(encoding='utf-8')
    assert '.home-band-icon { margin-block-end: var(--space-4); }' in css
    assert '.home-cta:hover .home-band-icon' in css.split('@media (prefers-reduced-motion: reduce) {')[-1]
