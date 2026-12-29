"""Spacing and wrapping regressions for the Volunteer, Calendar, Contact, Search and printable-sheet pages (final visual
pass). Static checks on the page stylesheets plus one behavioural check on the search indexer."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES_CSS = ROOT / 'public' / 'assets' / 'css' / 'pages'
RULE = re.compile(r'(?m)^[ \t]*([^{}@/\s][^{}]*)\{([^{}]*)\}')


def _css(name: str) -> str:
    return (PAGES_CSS / name).read_text(encoding='utf-8')


def _rule(css: str, selector: str) -> str:
    """The declarations of the first rule whose selector list contains `selector` exactly."""
    for m in RULE.finditer(css):
        if selector in [s.strip() for s in m.group(1).split(',')]:
            return m.group(2)
    raise AssertionError(f'no rule for {selector}')


def test_contact_topic_chips_are_sized_to_their_words():
    css = _css('contact.css')
    grid = _rule(css, '.contact-topic-grid')
    assert 'display: flex' in grid and 'flex-wrap: wrap' in grid and 'grid-template-columns' not in grid
    assert 'white-space: nowrap' in _rule(css, '.contact-topic-chip')
    assert 'flex-basis: 100%' in _rule(css, '.contact-topic-note')
    # only a phone-width form turns the chips into two columns (VC-04), and it does so in a container query
    phone = re.search(r'@container contact-form \(max-width: 519\.98px\) \{(.*?)\n\}', css, re.S).group(1)
    assert 'grid-template-columns: repeat(2, minmax(0, 1fr))' in phone and 'white-space: normal' in phone


def test_calendar_month_pills_have_room_and_a_box_radius():
    css = _css('calendar.css')
    # Fluid tiles (November 2026, owner: "dynamic widths ... without early wrapping"): the month tiles were
    # "flex: 1 1 300px; max-width: 440px" (one pixel width at every screen size, the tile audit's fixedpx finding) and
    # the pill balanced its two lines (an early wrap inside a tile, R3). The months are now a row on the tile engine
    # that promises a pill of typical length on ONE line, the row (not the tile) is capped in ch, and the pill
    # wraps greedily. Still pinned: the pill has room, and its radius is the box radius.
    month = _rule(css, '.cal-month')
    assert 'max-width' not in month and 'flex:' not in month and '440px' not in css and '300px' not in css
    months = _rule(css, '.cal-months')
    assert '--tile-text: 36ch' in months and '--cal-month-max: 46ch' in months
    pill = _rule(css, '.cal-pill')
    assert 'radius-pill' not in pill and 'text-wrap' not in pill
    assert 'max-width: 52ch' not in css


def test_calendar_countdown_stays_one_row_on_narrow_phones():
    css = _css('calendar.css')
    m = re.search(r'@media \(max-width: 399\.98px\) \{(.*?)\n\}', css, re.S)
    assert m and 'repeat(4, minmax(0, 1fr))' in m.group(1) and 'min-width: 0' in m.group(1)


def test_volunteer_steps_are_two_by_two_until_the_band_fits_four():
    """The steps used to take their columns from the viewport (two from 720px, four from 1024px, where a step had a
    16ch text column and "Complete the training for your role." was squeezed). They are a fluid tile row now: the band
    decides, with a 24ch text column per step and four at most; the engine keeps the rows equal (4, 2 + 2, or 1)."""
    css = _css('volunteer.css')
    steps = _rule(css, '.vol-steps')
    assert '--tile-text: 24ch' in steps and '--tile-max-cols: 4' in steps
    assert 'grid-template-columns' not in steps and 'display: grid' not in steps
    assert not re.search(r'@media[^{]*\{\s*\.vol-steps? ', css), 'no breakpoint lays the steps out'
    template = (ROOT / 'app' / 'templates' / 'pages' / 'volunteer.html').read_text(encoding='utf-8')
    assert '<ol class="vol-steps grid">' in template


def test_sheet_lead_is_not_held_to_a_narrow_cap():
    """The lede has no narrow cap: it has none at all now (VC-23: 60ch plus the corner padding still broke a line that
    fits the sheet), or one of at least 60ch."""
    lead = _rule(_css('collateral.css'), '.sheet-lead')
    cap = re.search(r'max-width: (\d+)ch', lead)
    # the sheet is a box of text: its lede wraps greedily now (tile rule R3, tests/test_fluid_tiles.py), not balanced
    assert (cap is None or int(cap.group(1)) >= 60) and 'text-wrap' not in lead


def test_every_scroller_in_these_stylesheets_keeps_padding_for_rings_and_lifts():
    """A rule that scrolls its contents must give them padding or scroll-padding, so focus rings, hover lifts and
    shadows are not cut at the edge."""
    bad = []
    for name in ('volunteer.css', 'calendar.css', 'contact.css', 'collateral.css', 'faq.css', 'sponsor.css', 'search.css'):
        for m in RULE.finditer(_css(name)):
            body = m.group(2)
            if re.search(r'overflow(-x|-y)?:\s*(auto|scroll)', body) and not re.search(r'(?<!-)padding|scroll-padding', body):
                bad.append(f'{name}: {m.group(1).strip()}')
    assert not bad, bad


def test_search_keeps_adjacent_buttons_apart():
    from app.search import visible_text
    page = ('<main><p>Intro line.</p><div><a class="btn btn--outline-purple" href="/a">Ask for an accommodation</a>'
            '<a class="btn btn--ghost" href="/b">CalGames venue details</a></div>'
            '<p>Read the <a href="/c">rules</a> before you register.</p></main>')
    fields = visible_text(page)['fields']
    assert 'Ask for an accommodation' in fields and 'CalGames venue details' in fields
    assert not any('accommodationCalGames' in f for f in fields)
    assert 'Read the rules before you register.' in fields   # an ordinary inline link stays inside its sentence
