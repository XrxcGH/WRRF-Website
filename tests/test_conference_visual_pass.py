"""Conference pages: regression tests for the visual pass fixes (overview, 2025 sessions, past conferences).

Each test names the finding it pins. Rendered checks move the site clock with app.config['WRRF_NOW'] (see
app/data/conference_data.site_now); layout checks read public/assets/css/pages/conference.css as text.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from cms_support import admin_client, post  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'conference.css').read_text(encoding='utf-8')
FORM = 'https://docs.google.com/forms/d/e/1FAIpQLSff_flxV_uby4QFHxQHAOI3pMTqbE5UEfynbe6Uc1cDkqiEjA/viewform'

BEFORE = '2026-11-12T09:00:00-08:00'        # Hardware and Software proposals closed, Business still open
CALL_OVER = '2026-11-18T09:00:00-08:00'     # every proposal deadline has passed, no day has been held yet
LIVE = '2026-11-21T12:00:00-08:00'          # Hardware Day is on
SERIES_OVER = '2026-12-07T08:00:00-08:00'   # the day after the last day


def at(app, when: str):
    app.config['WRRF_NOW'] = when
    return app.test_client()


def page(client, path):
    r = client.get(path)
    assert r.status_code == 200, path
    return r.get_data(as_text=True)


def main_of(client, path):
    return re.search(r'<main\b[^>]*>(.*?)</main>', page(client, path), re.S).group(1)


def shown(fragment):
    """The text a visitor reads: tags out, nothing in their place."""
    return re.sub(r'<[^>]+>', '', re.sub(r'<svg\b.*?</svg>', '', fragment, flags=re.S))


def card(html, anchor):
    m = re.search(r'<article class="card [^"]*" id="' + anchor + r'".*?</article>', html, re.S)
    assert m, anchor
    return m.group(0)


def menu_labels(html):
    return re.findall(r'<a class="nav-menu-link" href="/conference[^"]*"[^>]*>([^<]+)', html)


def rule(selector: str) -> str:
    """The declarations of the first rule whose selector list holds `selector` exactly."""
    for m in re.finditer(r'(?<![\w-])([^{}@]+)\{([^{}]*)\}', re.sub(r'/\*.*?\*/', '', CSS, flags=re.S)):
        if selector in [s.strip() for s in m.group(1).split(',')]:
            return m.group(2)
    raise AssertionError(f'no rule for {selector}')


# ------------------------------------------------------------------ conf-01: the call for presenters ends by date
def test_proposals_closed_rule():
    from app.data import conference_data as cd
    day = lambda state, past=False: {'deadline': {'state': state}, 'past': past}
    assert cd.proposals_closed([day('closed'), day('closed'), day('open')]) is False
    assert cd.proposals_closed([day('closed'), day('closed'), day('closed')]) is True
    assert cd.proposals_closed([day('closed', True), day('open', True)]) is True          # the series is over
    assert cd.proposals_closed([day('closed'), day('')]) is False     # a coming day with no deadline typed stays open
    assert cd.proposals_closed([day(''), day('')]) is False           # no deadline anywhere: never "closed" on a guess
    assert cd.proposals_closed([]) is False
    at_ = lambda y, m, d: cd.proposals_closed(cd.series_days(now=datetime(y, m, d, 21, tzinfo=timezone.utc)))
    assert at_(2026, 11, 12) is False and at_(2026, 11, 17) is True and at_(2026, 11, 16) is False


def test_while_a_deadline_is_open_the_page_invites_presenters(app):
    full = page(at(app, BEFORE), '/conference')
    html = re.search(r'<main\b[^>]*>(.*?)</main>', full, re.S).group(1)
    present = card(html, 'present')
    assert f'href="{FORM}"' in present and 'Sign up to present' in present and 'chip--closed' not in present
    assert '<a class="btn btn--outline" href="#present">Volunteer or present</a>' in html
    assert 'Call for Presenters' in menu_labels(full)
    assert 'Both buttons open the Workshop Series 2026 Volunteer Registration form.' in html


def test_once_every_deadline_has_passed_the_page_stops_inviting_presenters(app):
    full = page(at(app, CALL_OVER), '/conference')
    html = re.search(r'<main\b[^>]*>(.*?)</main>', full, re.S).group(1)
    present = card(html, 'present')                                   # the card and its anchor stay
    # said as what happened (the call is complete, with thanks), never with the ember "Closed" chip
    assert 'The call for workshop proposals is complete.' in present and 'Thank you to everyone who offered a session.' in present
    assert 'chip--closed' not in present and '>Closed<' not in html
    # no form link is left; the one link shows what sessions look like (the 2025 list)
    assert FORM not in present and 'Sign up to present' not in html
    assert re.findall(r'<a [^>]*href="([^"]*)"', present) == ['/conference/2025'] and 'See the 2025 sessions' in present
    assert 'Lead a hands-on workshop' not in present
    # the hero no longer says "or present", and its second button lands on the Volunteer card
    assert 'Volunteer or present' not in html
    assert '<a class="btn btn--outline" href="#volunteer">Volunteer</a>' in html
    # volunteers are still wanted; the note about "both buttons" would now be wrong, so it is gone
    assert f'href="{FORM}"' in card(html, 'volunteer') and 'Both buttons' not in html
    # the header menu drops its Call for Presenters row; the other rows stay in order
    assert menu_labels(full) == ['Workshop Series 2026', '2025 Sessions', 'Past Conferences']
    for anchor in ('hardware', 'software', 'business'):               # and the day cards agree
        assert 'conference-deadline is-closed' in card(html, anchor)


def test_menu_row_is_also_gone_after_the_series_and_on_every_page(app):
    client = at(app, SERIES_OVER)
    for path in ('/', '/conference', '/conference/2025', '/calgames'):
        assert 'Call for Presenters' not in menu_labels(page(client, path)), path
    client = at(app, BEFORE)
    for path in ('/', '/conference/2025'):
        assert 'Call for Presenters' in menu_labels(page(client, path)), path


def test_2025_closing_band_follows_the_call(app):
    html = main_of(at(app, CALL_OVER), '/conference/2025')
    assert 'Volunteer or present' not in html
    assert '<a class="btn btn--outline" href="/conference#volunteer">Volunteer</a>' in html
    html = main_of(at(app, BEFORE), '/conference/2025')
    assert '<a class="btn btn--outline" href="/conference#present">Volunteer or present</a>' in html


def test_a_second_hero_button_staff_pointed_elsewhere_is_left_alone(app):
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_action': 'save:conference_head_cta2_url',
                                    'b.conference_head_cta2_url': '/calendar'}, page='/staff/content')
    assert r.status_code == 302
    html = main_of(at(app, CALL_OVER), '/conference')
    assert '<a class="btn btn--outline" href="/calendar">Volunteer or present</a>' in html


def test_link_gone_helper_only_speaks_about_the_overview_cards(app):
    from app.routes.conference import _series_helpers
    app.config['WRRF_NOW'] = CALL_OVER
    with app.test_request_context('/'):
        gone = _series_helpers()['conference_link_gone']
        assert gone('/conference#present') is True and gone('/conference/#present') is True
        assert gone('/conference#volunteer') is False and gone('/conference#attend') is False
        assert gone('/conference') is False and gone('/calgames#present') is False and gone('') is False
        assert gone('/conference/2025#present') is False and gone(None) is False
    app.config['WRRF_NOW'] = SERIES_OVER
    with app.test_request_context('/'):
        gone = _series_helpers()['conference_link_gone']
        assert all(gone(f'/conference#{a}') for a in ('attend', 'present', 'volunteer'))
        assert gone('/conference#days') is False and gone('/conference/archive') is False


# ------------------------------------------------------------------ conf-12: the countdown card follows the day
def test_countdown_card_has_a_heading_for_next_live_and_done(app):
    html = main_of(at(app, BEFORE), '/conference')
    status = re.search(r'<article class="card card--glass conference-status[^"]*" id="status".*?</article>', html, re.S).group(0)
    assert 'conference-status is-live' not in status
    assert '<span class="conference-status-when conference-status-when--next">Next Workshop Day</span>' in status
    assert '<span class="conference-status-when conference-status-when--live">Today</span>' in status
    assert '<span class="conference-status-when conference-status-when--done">Latest Workshop Day</span>' in status
    # only the "next" heading shows until the countdown (or the server) says the day is on
    assert 'display: none' in rule('.conference-status-when--live')
    hide = [m.group(1) for m in re.finditer(r'([^{}]+)\{\s*display: none;\s*\}', CSS) if 'conference-status-chip' in m.group(1)]
    assert hide and '.countdown.is-live' in hide[0] and '.countdown.is-done' in hide[0] and 'conference-status-when--next' in hide[0]
    # a countdown that is still running (the visitor's clock is behind the server's) wins over the server's is-live
    # mark: the card never says "Today" above a countdown, and the chip stays with the countdown
    show = [m.group(1) for m in re.finditer(r'([^{}]+)\{\s*display: inline;\s*\}', CSS) if 'conference-status-when--live' in m.group(1)]
    assert show and ':not(:has(.countdown:is(.is-running, .is-done))) .conference-status-when--live' in show[0]
    assert '.is-live:not(:has(.countdown.is-running))' in hide[0]


def test_server_marks_the_card_live_while_a_day_is_on(app):
    from app.data import conference_data as cd
    html = main_of(at(app, LIVE), '/conference')
    assert 'class="card card--glass conference-status is-live"' in html
    html = main_of(at(app, '2026-11-21T08:00:00-08:00'), '/conference')        # the morning before the 10 a.m. start
    assert 'conference-status is-live' not in html
    day = cd.first_upcoming_day(cd.series_days(now=datetime(2026, 11, 21, 20, tzinfo=timezone.utc)),
                                datetime(2026, 11, 21, 20, tzinfo=timezone.utc))
    assert cd.day_is_on(day, datetime(2026, 11, 21, 20, tzinfo=timezone.utc)) is True
    assert cd.day_is_on(day, datetime(2026, 11, 21, 17, tzinfo=timezone.utc)) is False and cd.day_is_on(None) is False


# ------------------------------------------------------------------ conf-14: recap wording
def test_recap_has_its_own_label_tense_and_description(app):
    full = page(at(app, SERIES_OVER), '/conference')
    html = re.search(r'<main\b[^>]*>(.*?)</main>', full, re.S).group(1)
    days = re.search(r'<section class="band band--fog" id="days".*?</section>', html, re.S).group(0)
    assert '<p class="eyebrow">Day by day</p>' in days and 'Three days, three themes' not in days
    text = shown(days)
    assert text.count('Started 10 a.m.') == 2 and 'Started about 9 a.m.' in text and 'Starts ' not in text
    assert 'Hands-on sessions are highly encouraged.' not in days      # an invitation, not a fact about a past day
    meta = re.search(r'<meta name="description" content="([^"]*)"', full).group(1)
    assert meta.startswith('The WRRF Workshop Series 2026 ran as three workshop days') and 'this year' not in meta
    live = page(at(app, BEFORE), '/conference')
    assert 'runs as three workshop days this year' in re.search(r'<meta name="description" content="([^"]*)"', live).group(1)
    assert 'Hands-on sessions are highly encouraged.' in live and 'Three days, three themes' in live


# ------------------------------------------------------------------ HS-09, conf-15: a sense of place on the 2025 page
def test_2025_page_marks_past_conferences_in_the_section_bar(client):
    html = page(client, '/conference/2025')
    nav = re.search(r'<nav class="subbrand-nav".*?</nav>', html, re.S).group(0)
    assert re.findall(r'<a href="([^"]*)" aria-current="page">([^<]*)</a>', nav) == [('/conference/archive', 'Past Conferences')]
    for path, current in (('/conference/archive', 'Past Conferences'), ('/conference', 'Overview')):
        nav = re.search(r'<nav class="subbrand-nav".*?</nav>', page(client, path), re.S).group(0)
        assert [label for _, label in re.findall(r'<a href="([^"]*)" aria-current="page">([^<]*)</a>', nav)] == [current]
    nav = re.search(r'<nav class="subbrand-nav".*?</nav>', page(client, '/calgames/2025'), re.S).group(0)
    assert 'aria-current="page">Recaps<' in nav                                   # the CalGames rule is unchanged


def test_2025_page_is_named_like_its_menu_row(client):
    html = page(client, '/conference/2025')
    assert '>2025 Sessions</a>' in re.search(r'<nav class="site-nav".*?</nav>', html, re.S).group(0)
    assert '<h1>2025 Sessions</h1>' in html
    crumb = re.search(r'<nav class="breadcrumb".*?</nav>', html, re.S).group(0)
    assert 'aria-current="page">2025 Sessions<' in crumb
    assert '<title>WRRF Conference 2025 Sessions | ' in html


def test_retired_2025_names_follow_on_existing_databases(make_app):
    from app import content, db
    from app.migrations import run_all
    app = make_app()
    old = {'conference_2025_title': 'Conference 2025', 'conference_2025_crumb': '2025',
           'meta_conference_2025_title': 'WRRF Conference 2025'}
    with app.app_context():
        for key, value in old.items():
            assert value in content.SUPERSEDED[key]
            db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [value, key])
        db.run("UPDATE content_blocks SET value = 'Sessions of 2025', updated_by = 1 WHERE key = 'conference_2025_eyebrow'")
        run_all(db.get_db())
        get = lambda k: db.scalar('SELECT value FROM content_blocks WHERE key = ?', [k])
        for key in old:
            assert get(key) == content.DEFAULTS[key], key
        assert get('conference_2025_eyebrow') == 'Sessions of 2025'               # real staff wording is kept


# ------------------------------------------------------------------ conf-05, conf-06: the day cards
def test_day_dates_and_places_only_break_between_their_parts(client):
    html = main_of(client, '/conference')
    # the weekday is its own part (hidden on the narrowest cards, see the test below); the date itself never splits
    assert ('<p class="conference-day-date"><span class="conference-day-weekday">Saturday, </span>'
            '<span class="nowrap">November 21, 2026</span></p>') in card(html, 'hardware')
    assert ('<p class="conference-day-date"><span class="conference-day-weekday">Sunday, </span>'
            '<span class="nowrap">December 6, 2026</span></p>') in card(html, 'business')
    assert 'Saturday, November 21, 2026' in shown(card(html, 'hardware'))       # reads as one date
    assert ('<span class="conference-place-part">Prospect High School,</span> '
            '<span class="conference-place-part">Saratoga</span>') in card(html, 'business')
    # Tile rule R3: the two parts are plain inline text now (the spans stay as hooks). As inline blocks the city
    # dropped to a second line while it still fitted on the first: an early wrap.
    assert '.conference-place-part {' not in CSS
    archive = main_of(client, '/conference/archive')
    assert ('<span class="conference-place-part">Notre Dame High School,</span> '
            '<span class="conference-place-part">San Jose, CA</span>') in archive


def test_narrow_day_card_drops_the_decorative_icon_by_its_own_width():
    # the size container is the card body, not the card: a size container cannot share its rows with its neighbors
    # (subgrid), and the cards do (test_day_cards_share_their_rows_so_the_rules_line_up)
    assert 'container: conference-day / inline-size' in rule('.conference-day-body')
    assert 'container' not in rule('.conference-day')
    # the step is in ch (it was 24.5rem): it follows the font the date is set in
    block = re.search(r'@container conference-day \(max-width: [\d.]+ch\) \{(.*?)\n\}', CSS, re.S).group(1)
    assert '.conference-day-head > :last-child:not(.conference-day-heading) { display: none; }' in block
    assert '@media (max-width: 419.98px) {\n  .conference-day-head' not in CSS      # no longer a viewport guess
    topics = rule('.conference-day-topics li')
    assert 'var(--radius-pill)' not in topics and 'border-radius: calc(' in topics    # a wrapped topic is not a blob


def test_propose_button_sits_above_the_rule_so_the_three_feet_line_up(app):
    html = main_of(at(app, BEFORE), '/conference')
    business = card(html, 'business')
    foot = re.search(r'<footer class="conference-day-foot">.*?</footer>', business, re.S).group(0)
    assert '<a ' not in foot and 'conference-deadline is-open' in foot
    action = re.search(r'<div class="conference-day-action">.*?</div>', business, re.S).group(0)
    assert f'href="{FORM}"' in action and 'Propose a workshop' in action
    assert business.index('conference-day-action') < business.index('conference-day-foot')
    assert 'conference-day-action' not in card(html, 'hardware')                    # closed days have no button
    assert 'margin-block-start: auto' in rule('.conference-day-action')         # pinned to the end of the body
    # the button belongs to the body row and the foot is the card's second row, so nothing in the foot depends on it
    body = re.search(r'<div class="conference-day-body">.*?</div>\s*<footer', business, re.S).group(0)
    assert 'conference-day-action' in body and 'margin-block-start' not in rule('.conference-day-foot')


def test_day_cards_share_their_rows_so_the_rules_line_up(app):
    """conf-06: at 1280 the two closed feet wrapped (chip over text) and their rules sat 32px above the open one;
    at 1024 the feet were three lines against two. The cards now share a body row and a foot row."""
    html = main_of(at(app, BEFORE), '/conference')
    for anchor in ('hardware', 'software', 'business'):
        c = card(html, anchor)
        inner = re.search(r'<article[^>]*>(.*)</article>', c, re.S).group(1).strip()
        # exactly two children: the body, then the foot
        assert inner.startswith('<div class="conference-day-body">') and inner.endswith('</footer>'), anchor
        assert inner.count('<div class="conference-day-body">') == 1 and inner.count('<footer class="conference-day-foot">') == 1
        body, foot = inner.split('<footer class="conference-day-foot">')
        assert body.rstrip().endswith('</div>')
        for part in ('conference-day-head', 'conference-day-facts', 'conference-day-topics'):
            assert part in body and part not in foot, (anchor, part)
        assert 'conference-deadline' in foot and 'conference-deadline' not in body
    block = re.search(r'@supports \(grid-template-rows: subgrid\) \{(.*?)\n\}', CSS, re.S).group(1)
    assert '.conference-days:not(:has(> :nth-child(4))) { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }' in block
    assert ('.conference-days:not(:has(> :nth-child(4))) > .conference-day { display: grid; grid-row: span 2; '
            'grid-template-rows: subgrid; row-gap: var(--space-3); }') in block
    # Tile rule R2: the steps follow the row's own width (a size container around it), in ch, where they used to
    # follow the viewport (600px and 960px, which put three 28ch cards across at 1000px). 74ch and 113ch are the
    # widths at which two and three cards of 32ch fit; below them the row is the fluid tile engine's.
    assert '@media' not in block
    assert '@container conference-days (min-width: 74ch)' in block and '@container conference-days (min-width: 113ch)' in block
    assert 'container: conference-days / inline-size' in rule('.conference-days-wrap')
    assert '<div class="conference-days-wrap">\n    <div class="grid grid--max-3 grid--center conference-days">' in html
    days = rule('.conference-days')
    assert '--tile-text: 32ch' in days and '--tile-max-cols: 3' in days
    assert 'grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr)' in block             # one row from 113ch
    # a lone last card is centered under the two at the column width (grid--center, lead's decision, repair round 2):
    # it spans both columns only to sit in the middle and is never stretched across the row
    assert ('.conference-day:last-child:nth-child(odd) { grid-column: 1 / -1; justify-self: center; '
            'inline-size: calc((100% - var(--grid-gap)) / 2); }') in block
    # without subgrid the card is the site's flex column and the body takes the spare height, so the foot is last
    assert 'flex: 1 1 auto' in rule('.conference-day-body') and 'flex-direction: column' in rule('.conference-day-body')


def test_narrowest_day_cards_keep_the_weekday_for_screen_readers_only():
    """conf-05: "Saturday, November 21, 2026" broke after the weekday at 320 and at 1024 (one card of three), which
    also pushed that card's title out of line. The date tile already says SAT, so the word is clipped, not removed."""
    block = re.search(r'@container conference-day \(max-width: 31ch\) \{(.*?)\n\}', CSS, re.S).group(1)    # was 17.5rem
    hide = re.search(r'\.conference-day-weekday \{([^}]*)\}', block).group(1)
    assert 'clip-path: inset(50%)' in hide and 'position: absolute' in hide and 'display: none' not in hide
    assert 'text-wrap' not in rule('.conference-day-date')      # tile text wraps greedily (tile rule R3)


# ------------------------------------------------------------------ conf-03: the Attend fact is centred with a gap
def test_attend_fact_is_centred_and_spaced_from_the_paragraph():
    fact = rule('.conference-way-fact')
    assert 'text-align: center' in fact and 'text-align: start' not in fact
    assert 'margin-block-start: var(--space-3)' in rule('.conference-way > .conference-way-fact')
    assert 'inline-block' in rule('.conference-way-fact .icon')        # the icon hugs the first centred word


# ------------------------------------------------------------------ conf-07: session rows without lone cards
@pytest.mark.parametrize('path', ['/conference/2025', '/conference/archive'])
def test_every_session_card_knows_the_size_of_its_block(client, path):
    html = main_of(client, path)
    # data-tone (purple, gold, or green) follows data-of: the topic's color on the card
    cards = re.findall(r'<article class="card card--compact conference-session" data-block="([^"]*)" data-topic="[^"]*" data-of="(\d+)" data-tone="(?:purple|gold|green)">', html)
    cards = [(block, of) for block, of in cards]
    assert cards and len(cards) == html.count('conference-session"')
    sizes = {}
    for block, _ in cards:
        sizes[block] = sizes.get(block, 0) + 1
    for block, of in cards:
        assert int(of) == sizes[block], (path, block)
    if path == '/conference/2025':
        assert sizes['lunch'] == 1 and sorted(set(sizes.values())) == [1, 4, 5]


def test_session_list_balances_rows_by_block_size():
    grid = rule('.conference-sessions')
    assert 'display: flex' in grid and 'flex-wrap: wrap' in grid and 'auto-fill' not in CSS
    assert 'container: conference-sessions / inline-size' in grid
    assert 'flex: 0 0 100%' in rule('.conference-block-head')                 # a heading is always its own row
    for n in range(1, 13):
        assert f'--n: {n};' in rule(f'.conference-session[data-of="{n}"]')
    supports = re.search(r'@supports \(width: round\(up, 1px, 1px\)\) \{(.*?)\n\}', CSS, re.S).group(1)
    assert '--rows: round(up, var(--n) / var(--cols), 1)' in supports
    assert '--per: round(up, var(--n) / var(--rows), 1)' in supports and 'flex-basis: calc(' in supports
    # a filtered list is one flat set: plain columns, and a short last row is not stretched
    assert 'flex-grow: 0' in rule('.conference-sessions:has(> .is-filtered-out) > .conference-session')


@pytest.mark.parametrize('n, cols, rows', [
    (5, 4, [3, 2]), (5, 3, [3, 2]), (5, 2, [2, 2, 1]), (5, 5, [5]), (4, 3, [2, 2]), (4, 4, [4]), (4, 5, [4]),
    (3, 5, [3]), (3, 2, [2, 1]), (1, 5, [1]), (6, 4, [3, 3]), (6, 5, [3, 3]), (7, 4, [4, 3]), (8, 5, [4, 4]),
    (5, 1, [1, 1, 1, 1, 1]),
])
def test_the_row_formula_never_strands_a_card_when_it_can_be_helped(n, cols, rows):
    """The arithmetic the stylesheet does (rows = ceil(n / cols), per row = ceil(n / rows)), checked in Python."""
    from math import ceil
    per = ceil(n / ceil(n / cols))
    got = [per] * (n // per) + ([n % per] if n % per else [])
    assert got == rows


# ------------------------------------------------------------------ conf-22: tight pairs stay on one line
def test_glue_keeps_session_numbers_and_compounds_together():
    from app.data import conference_data as cd
    assert cd.glue('A continuation of the Session 2 electronics workshop.') == 'A continuation of the Session 2 electronics workshop.'
    assert cd.glue('vision-language models') == 'vision-⁠language models'
    assert cd.glue('<a href="https://a-b.org/x-y">top-down</a>') == '<a href="https://a-b.org/x-y">top-⁠down</a>'    # links untouched
    assert cd.glue('') == '' and cd.glue(None) == '' and cd.glue('Sessions were not recorded') == 'Sessions were not recorded'
    assert cd.glue('10 - 12') == '10 - 12'                              # a spaced hyphen in a published title is not a compound


def test_summaries_are_glued_on_the_page_and_stored_as_typed(client, app):
    html = main_of(client, '/conference/2025')
    assert 'A continuation of the Session&nbsp;2 electronics workshop.' in html     # the sanitizer writes the entity
    assert 'vision-⁠language models' in html
    from app import content_store
    with app.app_context():
        stored = json.dumps(content_store.get_lists()['conference_2025_sessions'])
    assert '\\u2060' not in stored and '\\u00a0' not in stored


# ------------------------------------------------------------------ conf-24: buttons that leave the site say so
def test_form_buttons_show_the_external_icon_and_tell_screen_readers(app):
    html = main_of(at(app, BEFORE), '/conference')
    links = re.findall(r'<a class="([^"]*)" href="' + re.escape(FORM) + r'" rel="noopener">(.*?)</a>', html, re.S)
    assert len(links) == 3                                               # present, volunteer, propose a workshop
    for cls, inner in links:
        assert 'btn--arrow' not in cls.split(), cls                       # the arrow is for links inside the site
        assert '<span class="visually-hidden"> (opens Google Forms)</span>' in inner
        assert 'M14 5h5v5M19 5l-8 8M11 7H6v11h11v-5' in inner            # the sprite's external icon
    hero = re.search(r'<section class="page-head.*?</section>', html, re.S).group(0)
    assert 'btn--arrow' in hero and 'opens Google Forms' not in hero      # in-page buttons keep the arrow


def test_a_sign_up_link_inside_the_site_keeps_the_arrow(app):
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_action': 'save:conference_attend_signup_url',
                                    'b.conference_attend_signup_url': '/contact'}, page='/staff/content')
    assert r.status_code == 302
    attend = card(main_of(at(app, BEFORE), '/conference'), 'attend')
    assert '<a class="btn btn--purple btn--arrow" href="/contact" rel="noopener">Sign up to attend</a>' in attend


# ------------------------------------------------------------------ conf-08, conf-13: page head
def test_2025_head_sizes_the_facts_card_to_its_values():
    assert re.search(r'\.conference-head \.page-head-inner:has\(> \.page-head-aside > \.conference-facts\) \{ '
                     r'grid-template-columns: minmax\(0, 1fr\) fit-content\(\d+%\); \}', CSS)
    wide = re.search(r'@media \(min-width: 1200px\) \{\s*([^{}]+)\{ grid-template-columns: minmax\(0, 2\.1fr\)', CSS).group(1)
    assert ':not(:has(> .page-head-aside > .conference-facts))' in wide   # the wide title split is not for the facts card
    summary = rule('.conference-head .page-head-summary')
    # display text outside a tile may balance, through the shared switch; the status text sits in a card (a tile),
    # so it wraps greedily (tile rule R3)
    assert 'max-inline-size: none' in summary and 'text-wrap: var(--wrap-display, balance)' in summary
    assert 'text-wrap' not in rule('.conference-status-text')


# ------------------------------------------------------------------ conf-16, conf-20, conf-21: past conferences
def test_archive_lists_share_the_container_with_the_session_lists():
    assert 'max-width' not in rule('ol.conference-years') and 'max-width' not in rule('ol.conference-workshops')
    # Tile rule R2: the Workshops rows are a fluid tile row (two across when the band can give each a 30ch column
    # beside its year, chip, chevron, and padding; a lone last row takes the line: the engine does that). A 36ch
    # promise kept them one per line up to about 1450px, each closed row two thirds empty; a long session title in an
    # open row now wraps greedily at its edge instead (tile rule R4: the row's own text still fits on one line).
    rows = rule('ol.conference-workshops')
    assert '--tile-text: 30ch' in rows and '--tile-max-cols: 2' in rows and 'grid-template-columns' not in rows
    assert not re.search(r'@media[^{]*\{\s*ol\.conference-workshops', CSS)
    template = (ROOT / 'app' / 'templates' / 'pages' / 'conference-archive.html').read_text(encoding='utf-8')
    assert '<ol class="conference-workshops grid">' in template
    # the year tiles stay full rows sized to their content (two across left the short 2024 tile half empty or ragged)
    assert 'grid-template-columns' not in rule('ol.conference-years')
    assert not re.search(r'ol\.conference-years[^{}]*\{[^}]*grid-template-columns: repeat', CSS)


def test_2024_date_has_its_weekday_and_old_lists_follow(make_app):
    from app import content, db
    from app.data import conference_data as cd
    from app.migrations import run_all
    row = next(r for r in cd.ARCHIVE_YEARS if r['year'] == '2024')
    assert row['dates'] == 'Sunday, November 10, 2024' and cd.parse_day(row['start']).weekday() == 6
    old = json.dumps(cd.OLD_ARCHIVE_YEARS_NO_WEEKDAY)
    assert old in content.SUPERSEDED['conference_archive_years'] and '"November 10, 2024"' in old
    app = make_app()
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [old, 'conference_archive_years'])
        run_all(db.get_db())
        now = json.loads(db.scalar("SELECT value FROM content_blocks WHERE key = 'conference_archive_years'"))
        assert next(r for r in now if r['year'] == '2024')['dates'] == 'Sunday, November 10, 2024'


def test_series_card_lines_its_days_up_in_columns():
    rows = re.search(r'@media \(min-width: 1280px\) \{\s*\.conference-series-days \{(.*?)\n\}', CSS, re.S).group(0)
    assert 'grid-template-columns: max-content max-content minmax(0, 1fr)' in rows
    assert '.conference-series-days li { display: grid; grid-column: 1 / -1; grid-template-columns: subgrid; align-items: baseline; }' in rows


def test_workshop_rows_do_not_repeat_the_year_beside_the_badge(client):
    html = main_of(client, '/conference/archive')
    row = re.search(r'<li class="conference-workshop" id="y2014">.*?</li>', html, re.S).group(0)
    assert '<span class="conference-workshop-year" aria-hidden="true">2014</span>' in row
    assert '<strong>WRRF Robotics Workshops<span class="visually-hidden"> 2014</span></strong>' in row
    row = re.search(r'<li class="conference-workshop" id="y2008">.*?</li>', html, re.S).group(0)
    assert '<span class="conference-workshop-year">2008</span>' in row and '<strong>Fall 2008 Workshops</strong>' in row


def test_archive_years_head_has_its_label_and_hover_keeps_the_chip(client):
    html = main_of(client, '/conference/archive')
    head = re.search(r'<section class="band band--white" id="years".*?</header>', html, re.S).group(0)
    assert '<p class="eyebrow">Newest first</p>' in head
    # a hovered row keeps its white fill (lavender is the band and the count chip) and answers with its border
    assert 'background: var(--white)' in rule('.conference-workshop-row > summary:hover')
    assert 'border-color: var(--purple)' in rule('.conference-workshop-row:has(> summary:hover)')


# ------------------------------------------------------------------ conf-17, conf-18, conf-19, conf-23
def test_2025_schedule_band_aligns_heading_and_artwork_at_the_top(client):
    html = main_of(client, '/conference/2025')
    band = re.search(r'<section class="band band--white" id="schedule".*?</section>', html, re.S).group(0)
    assert '<div class="split split--7-5">' in band and 'split--center' not in band


def test_stacked_artwork_is_capped():
    block = re.search(r'@media \(max-width: 899\.98px\) \{\s*\.conference-about-media[^{]*\{([^}]*)\}', CSS).group(1)
    assert 'max-inline-size: 28rem' in block and 'margin-inline: auto' in block


def test_topic_chips_flow_in_balanced_rows_from_tablets_up():
    block = re.search(r'@media \(min-width: 560px\) \{\s*\.conference-filter-row \{.*?\n\}', CSS, re.S).group(0)
    group = re.search(r'\.conference-filter-row \.chip-group \{([^}]*)\}', block).group(1)
    # the chip rows stay balanced (5 + 4, never 8 + 1): equal rows of chips outside any tile, through the shared switch
    assert 'display: block' in group and 'text-wrap: var(--wrap-display, balance)' in group
    chip = re.search(r'\.conference-filter-row \.chip-filter \{([^}]*)\}', block).group(1)
    assert 'margin-block: 0 var(--space-3)' in chip                    # 12px between stacked chip rows


def test_pressed_topic_chip_keeps_its_width():
    """The site-wide pressed chip gives up side padding for its check icon. These chips have no check (a gold ring
    marks them), so they must keep the full padding: without it a pressed chip shrank by 21px and the rows shifted."""
    pressed = rule('.conference-filters .chip-filter[aria-pressed="true"]')
    assert 'padding-inline: var(--space-4)' in pressed and 'box-shadow: inset 0 0 0 2px var(--gold)' in pressed
    assert 'content: none' in rule('.conference-filters .chip-filter[aria-pressed="true"]::before')
    shared = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
    assert re.search(r'\.chip-filter \{[^}]*padding: 6px 16px;', shared)        # var(--space-4) is the unpressed padding
    assert re.search(r'--space-4: 16px;', shared)


def test_no_whitespace_between_topic_chips(client):
    """The chips flow as inline boxes spaced by margins: a stray space after the first one would widen one gap."""
    html = main_of(client, '/conference/2025')
    group = re.search(r'<div class="chip-group".*?</div>', html, re.S).group(0)
    assert '</button><button' in group and not re.search(r'</button>\s+<button', group)


def test_countdown_tiles_are_equal_at_every_width_and_the_day_link_is_a_touch_target():
    before_media = CSS.split('.conference-status .countdown.is-running {', 1)[0]
    assert before_media.rstrip().endswith('*/')                         # the rule is not inside a min-width guard
    assert 'grid-template-columns: repeat(4, minmax(0, 1fr))' in rule('.conference-status .countdown.is-running')
    touch = re.search(r'@media \(pointer: coarse\), \(max-width: 899\.98px\) \{\s*\.conference-status-event a \{([^}]*)\}', CSS).group(1)
    assert 'min-block-size: 44px' in touch


def test_no_results_state_is_centred():
    empty = rule('.conference-sessions ~ .empty')
    assert 'text-align: center' in empty and 'flex-direction: column' in empty
    assert 'margin: 0' in rule('.conference-sessions ~ .empty .link-arrow') and 'margin-inline-start' not in rule('.conference-sessions ~ .empty .link-arrow')
