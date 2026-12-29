"""Fluid tiles on the Volunteer and Conference pages.

Owner: "Why do some tiles wrap their text early?" (the Judge role card at about 1000px broke "Interview teams and" /
"choose awards." with room to spare) and then "Fix all tiles to have dynamic widths, flexible number of columns,
flexible sentence length without early wrapping".

What these tests hold in place on the two pages (the rendered pages are measured by the tile audit at 20 widths):
  R1  no tile keeps a pixel width or a width a viewport breakpoint sets;
  R2  the columns follow the row's own container, from a minimum declared in ch, up to a ceiling;
  R3  tile text wraps greedily: no balance or pretty, no per-sentence inline blocks, no ch cap on the text.
The engine itself is tested in tests/test_fluid_tiles.py; here its arithmetic is replayed for the role cards.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import pytest
from clock_support import freeze_today

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
STYLES = (CSS_DIR / 'styles.css').read_text(encoding='utf-8')
VOL = re.sub(r'/\*.*?\*/', '', (CSS_DIR / 'pages' / 'volunteer.css').read_text(encoding='utf-8'), flags=re.S)
CONF = re.sub(r'/\*.*?\*/', '', (CSS_DIR / 'pages' / 'conference.css').read_text(encoding='utf-8'), flags=re.S)


def _rule(css: str, selector: str) -> str:
    """The declarations of the first rule whose selector is exactly `selector` (at any nesting depth)."""
    m = re.search(r'(?:^|[{}])\s*' + re.escape(selector) + r'\s*\{([^{}]*)\}', css)
    assert m, f'no rule for {selector}'
    return m.group(1)


def _width_media_blocks(css: str):
    """The bodies of every @media block that tests the viewport width."""
    out, pos = [], 0
    for m in re.finditer(r'@media[^{]*\((?:min|max)-width[^{]*\{', css):
        depth, end = 1, m.end()
        while depth:
            depth += {'{': 1, '}': -1}.get(css[end], 0)
            end += 1
        out.append(css[m.end():end - 1])
    return out


# --------------------------------------------------------------------------------------- the engine, replayed
CH = 0.565          # the width of "0" in Barlow, in em (measured in Chrome: 28ch is 272px at a 17.2px font)
JUDGE = 'Interview teams and choose awards.'
JUDGE_CH = 28       # the sentence set on one line, in ch of its own font (measured by the tile audit)


def _tokens_match_the_stylesheet():
    assert '--fs-base: clamp(1rem, 0.9rem + 0.28vw, 1.3125rem);' in STYLES
    assert '--pad-card: clamp(18px, 1.7vw, 30px);' in STYLES
    assert '--grid-gap: clamp(14px, 1.6vw, 28px);' in STYLES


def _font(vw):
    return min(21.0, max(16.0, 14.4 + 0.0028 * vw))


def _pad(vw):
    return min(30.0, max(18.0, 0.017 * vw))


def _gap(vw):
    return min(28.0, max(14.0, 0.016 * vw))


def _columns(container, vw, text_ch, max_cols, n):
    """The engine's column count for n tiles: the largest k up to the ceiling for which k tiles of the minimum fit
    the container, skipping a count that adds no row (4 tiles sit 4 or 2 + 2, never 3 + 1)."""
    tile_min = text_ch * CH * _font(vw) + 2 * _pad(vw)
    best = 1
    for k in range(2, max_cols + 1):
        fits = k * tile_min + (k - 1) * _gap(vw) <= container
        adds_no_row = k <= n and math.ceil(n / (k - 1)) == math.ceil(n / k)
        if fits and not adds_no_row:
            best = k
    return best


def _text_column(container, vw, cols):
    return ((container - (cols - 1) * _gap(vw)) / cols - 2 * _pad(vw) - 2) / (CH * _font(vw))      # 2px of border


def _role_row():
    row = _rule(VOL, '.vol-panel > .grid')
    return int(re.search(r'--tile-text: (\d+)ch', row).group(1)), int(re.search(r'--tile-max-cols: (\d)', row).group(1))


def test_the_judge_card_fits_on_one_line_at_1000px(client):
    """The owner's screenshot. At a 1000px window the band is 920px wide: three cards across left a 258px text column
    for a 272px sentence, and the old no-widow rule then moved "choose" down as well. The role cards now promise a
    32ch text column, so the row holds two cards there and the sentence has room to spare."""
    _tokens_match_the_stylesheet()
    html = client.get('/volunteer').get_data(as_text=True)
    assert f'<p>{JUDGE}</p>' in html, 'plain text: no per-sentence spans'
    text_ch, max_cols = _role_row()
    assert text_ch >= JUDGE_CH + 2, 'the promise holds the sentence with room to spare'
    cols = _columns(920, 1000, text_ch, max_cols, 8)
    assert cols == 2
    assert _text_column(920, 1000, cols) >= text_ch >= JUDGE_CH
    # and at every width the row never squeezes a card under its promise while two or more are across
    for vw in range(320, 2561, 20):
        container = min(vw * 0.92, 2080) if vw >= 600 else vw - 32
        cols = _columns(container, vw, text_ch, max_cols, 8)
        if cols >= 2:
            assert _text_column(container, vw, cols) >= text_ch - 0.3, (vw, cols)


def test_role_cards_drop_to_two_columns_on_a_narrow_desktop_container():
    """R2: the tab panel decides, not the viewport. On a 1440px screen the full band (1320px) holds three cards; the
    same cards in a 900px panel sit two across, in a 500px panel one per row; a wide screen never goes past four."""
    _tokens_match_the_stylesheet()
    text_ch, max_cols = _role_row()
    assert max_cols == 4
    assert _columns(1320, 1440, text_ch, max_cols, 8) == 3
    assert _columns(900, 1440, text_ch, max_cols, 8) == 2
    assert _columns(500, 1440, text_ch, max_cols, 8) == 1
    assert _columns(2080, 2560, text_ch, max_cols, 8) == 4
    assert _columns(4000, 2560, text_ch, max_cols, 8) == 4


def _role_ceiling(n: int) -> int:
    """The ceiling a role tab of n cards gets: the count rules of volunteer.css, else the row's own ceiling."""
    rule = re.search(r'(?:^|[{}])\s*' + re.escape(f'.vol-panel > .grid:has(> :last-child:nth-child({n}))') + r'\s*\{([^{}]*)\}', VOL)
    return int(re.search(r'--tile-max-cols: (\d)', rule.group(1)).group(1)) if rule else _role_row()[1]


def test_a_tab_never_gets_more_columns_than_cards():
    """FB-02: in a centered row the cards do not grow, so on a 2560px screen the three Conference or Year-Round cards
    at four columns shrank (541px at 1920 to 499px) and sat inset, out of line with the Workshop Series card. A tab
    of exactly three cards caps the columns at three (a :has() count rule on the role grid, no query); a tab of one,
    two, or four or more keeps the ceiling of four (one or two cards stay at the card width, centered, not two very
    wide cards), so the eight CalGames cards still sit 4 + 4 at 2560 and 3 + 3 + 2 at 1280."""
    _tokens_match_the_stylesheet()
    text_ch, _max = _role_row()
    for n, want in ((1, 4), (2, 4), (3, 3), (4, 4), (8, 4)):
        assert _role_ceiling(n) == want, n
    assert _columns(2080, 2560, text_ch, _role_ceiling(3), 3) == 3       # the three cards fill the panel
    assert _columns(2080, 2560, text_ch, _role_ceiling(2), 2) == 4       # two cards keep the card width, centered
    assert _columns(2080, 2560, text_ch, _role_ceiling(8), 8) == 4       # CalGames: 4 x 2
    assert _columns(1178, 1280, text_ch, _role_ceiling(8), 8) == 3       # CalGames: 3 + 3 + 2
    for media in _width_media_blocks(VOL):
        assert '--tile-max-cols' not in media


def test_no_viewport_breakpoint_sets_a_column_count_on_these_pages():
    """R1 and R2: neither stylesheet sets a literal column count, a legacy --cap or --cols ceiling, or an engine
    property inside a viewport-width media query."""
    for name, css in (('volunteer.css', VOL), ('conference.css', CONF)):
        for body in _width_media_blocks(css):
            assert not re.search(r'grid-template-columns:\s*repeat\(\s*\d', body), f'{name}: a column count in a width media query'
            assert not re.search(r'--(?:cap|tile-text|tile-min|tile-max-cols|tile-max|tile-chrome):', body), name
            assert 'grid-auto-flow: column' not in body or '.vol-tab-list' in body, f'{name}: a row laid out by the viewport'
        assert '--cap' not in css, name
    assert '--cols: 5' not in CONF and '--cols: 6' not in CONF, 'the session list stops at four across'


def test_tile_text_on_these_pages_wraps_greedily():
    """R3: no balance or pretty left in either stylesheet except through the shared display switch (text outside
    tiles), no per-sentence inline blocks, and no ch cap on text that sits in a tile."""
    for name, css in (('volunteer.css', VOL), ('conference.css', CONF)):
        assert not re.search(r'text-wrap(?:-style)?:\s*(?:balance|pretty)', css), name
    assert 'vol-role-sentence' not in VOL and '.conference-place-part' not in CONF
    for selector in ('.vol-step p:not(.vol-step-title)', '.vol-load-days .timeline-item > p:not(.timeline-time)'):
        body = _rule(VOL, selector)
        assert 'max-width' not in body and 'text-wrap' not in body, selector
    assert '.vol-stats .stat-label' not in VOL, 'the label fills its tile'
    for selector in ('.conference-way > p', '.conference-way-fact', '.conference-way-note', '.conference-day-date',
                     '.conference-day-topics li', '.conference-status-text', '.conference-session-presenter',
                     '.conference-session-summary', '.conference-year-format'):
        assert 'text-wrap' not in _rule(CONF, selector), selector
    template = (ROOT / 'app' / 'templates' / 'pages' / 'volunteer.html').read_text(encoding='utf-8')
    assert 'vol-role-sentence' not in template and '<p>{{ r.text }}</p>' in template


def test_volunteer_rows_declare_their_minimum_in_font_units(client):
    """Each tile family on the Volunteer page states the text column it promises, in ch, on its row."""
    html = client.get('/volunteer').get_data(as_text=True)
    assert html.count('<div class="grid grid--center">') == 3 and '<ol class="vol-steps grid">' in html
    assert '<div class="grid grid--min-sm stats vol-stats">' in html
    stats = _rule(VOL, '.grid.vol-stats')
    assert '--tile-max: 36ch' in stats and 'var(--fs-stat)' in stats and 'px' not in stats.replace('--pad-card', '')
    assert 'grid-template-columns' not in VOL[VOL.index('.vol-stats'):VOL.index('.vol-tab-list')]
    steps = _rule(VOL, '.vol-steps')
    assert '--tile-text: 24ch' in steps and '--tile-max-cols: 4' in steps and 'overflow-x: clip' in steps
    # one unit for bounds that used to be pixels
    # VB-05: the Workshop Series card spans the role row (its 92ch cap left it 14px short of the cards near 1000px)
    assert 'max-width' not in _rule(VOL, '.vol-series') and 'max-width: 80ch' in _rule(VOL, '.vol-trust-card')
    assert not re.search(r'max-width: \d+px', _rule(VOL, '.vol-series') + _rule(VOL, '.vol-trust-card'))


def test_step_connectors_do_not_assume_a_column_count():
    """Each step draws its dash into the gap before it and the row clips what leaves it, so the first step of every
    row has none, whatever the number of columns. The old rule hid the dash of every even step."""
    dash = _rule(VOL, '.vol-step:not(:first-child)::before')
    # The dash fills the gap before its step except the last space-2, where the row's clip now sits (see the next test),
    # so the dash of the first step of a row still ends at the clip and is cut whole. (It was inset-inline-end: 100% and
    # width: var(--grid-gap) while the clip sat on the steps' own edges.)
    assert 'inset-inline-end: calc(100% + var(--space-2))' in dash
    assert 'width: calc(var(--grid-gap) - var(--space-2))' in dash and 'margin-inline' not in dash
    assert 'nth-child(even)' not in VOL and '.vol-step:not(:last-child)::after' not in VOL


def test_the_step_row_clips_a_space_2_outside_the_steps():
    """VA1-01: ol[class] { padding: 0; margin: 0 } in styles.css outranks a single class, so the clipping row sat flush
    on the first step (0 flush in the staff preview) and would cut its focus ring or shadow. Named "ol.vol-steps", as
    ol.trust-steps on Safety, the row pulls out by space-2 and pads back in: the steps keep their width, the clip moves out."""
    row = _rule(VOL, 'ol.vol-steps')
    assert 'margin-inline: calc(-1 * var(--space-2))' in row and 'padding-inline: var(--space-2)' in row
    assert 'overflow-x: clip' in _rule(VOL, '.vol-steps')
    assert VOL.index('ol.vol-steps {') > VOL.index('.vol-steps {'), 'after the family rule'


def test_the_load_days_lie_on_their_side_only_when_their_card_has_room():
    """The card is the size container. k shifts need k columns of 34ch and k - 1 gaps (24px, at most 2.7ch)."""
    assert 'container: vol-load / inline-size' in _rule(VOL, '.vol-load')
    days = _rule(VOL, '.vol-load-days')
    assert '--tile-text: 34ch' in days and '--tile-min: 34ch' in days
    steps = {int(k): float(w) for w, k in re.findall(
        r'@container vol-load \(min-width: ([\d.]+)ch\) \{\s*\.timeline\.vol-load-days(?::has\(> :nth-child\(\d\)\))?:not\(:has\(> :nth-child\((\d)\)\)\)', VOL)}
    assert sorted(steps) == [3, 4, 5], 'one step each for up to two, three, and four shifts'
    for first_missing, width in steps.items():
        shifts = first_missing - 1
        assert width >= shifts * 34 + (shifts - 1) * 2.4, (shifts, width)
        assert width <= shifts * 34 + (shifts - 1) * 2.7 + 2, 'no later than needed'
    assert '@media' not in VOL[VOL.index('.vol-load {'):VOL.index('.vol-steps {')]


def test_the_aside_cards_and_the_tab_bar_follow_their_own_width():
    aside = _rule(VOL, '.vol-aside')
    assert 'repeat(auto-fit, minmax(min(100%, 36ch), 1fr))' in aside
    tabs = [b for b in _width_media_blocks(VOL) if '.vol-tab-list {' in b]
    assert tabs and 'grid-auto-columns: minmax(0, 1fr)' in tabs[0] and 'repeat(3' not in tabs[0], 'equal tabs for any number of tabs'


def test_conference_day_and_way_cards_share_one_promise(client, monkeypatch):
    """The two rows of three cards change their columns at the same width: both promise 32ch, three at most."""
    freeze_today(monkeypatch)       # before the Workshop Series: its sign-up cards are on the page
    for selector in ('.conference-days', '.conference-ways'):
        row = _rule(CONF, selector)
        assert '--tile-text: 32ch' in row and '--tile-max-cols: 3' in row, selector
    html = client.get('/conference').get_data(as_text=True)
    # grid--center (lead's decision, repair round 2): a lone third card keeps the column width and sits centered
    assert re.search(r'<div class="conference-days-wrap">\s*<div class="grid grid--max-3 grid--center conference-days">', html)
    assert '<div class="grid grid--max-3 grid--center conference-ways">' in html
    # the shared-row (subgrid) steps never come before the engine's own: two and three cards of 32ch and their chrome
    _tokens_match_the_stylesheet()
    steps = [float(w) for w in re.findall(r'@container conference-days \(min-width: ([\d.]+)ch\)', CONF)]
    assert steps == sorted(steps) and len(steps) == 2
    for cols, width_ch in zip((2, 3), steps):
        for vw in range(320, 2561, 40):
            ch = CH * _font(vw)
            need = cols * (32 * ch + 2 * _pad(vw)) + (cols - 1) * _gap(vw)
            container = min(vw * 0.92, 2080) if vw >= 600 else vw - 32
            if container >= width_ch * ch:                       # the step is on at this width
                assert container >= need - 1, f'{cols} day cards would be under their minimum at {vw}px'


def test_the_number_band_reads_two_and_two_on_a_tablet():
    """VB-07: four numbers sat four across in 150px tiles at 768px. The band's container is a size container; from
    48ch the row asks for a 19ch label column: two across on a phone, 2 + 2 from about 600 to 900px, four across from
    about 960px (measured in Chrome)."""
    assert 'container: conference-stats / inline-size' in _rule(CONF, '.conference-stats-band > .container')
    body = CONF.split('@container conference-stats (min-width: 48ch) {', 1)[1].split('\n}', 1)[0]
    assert ('.conference-stats:has(> .stat:nth-child(4):last-child) { --tile-min: max(calc(19ch + var(--tile-chrome)), '
            'calc(3 * var(--fs-stat) + var(--tile-chrome))); }') in body


def test_the_session_list_steps_are_in_ch_and_stop_at_four():
    row = _rule(CONF, '.conference-sessions')
    assert '--tile-text: 32ch' in row and '--tile-min: 36ch' in row and '--tile-max-cols: 4' in row
    assert 'flex: 1 1 36ch' in _rule(CONF, '.conference-session')
    steps = {int(c): float(w) for w, c in re.findall(
        r'@container conference-sessions \(min-width: ([\d.]+)ch\) \{ \.conference-session \{ --cols: (\d); \} \}', CONF)}
    assert sorted(steps) == [2, 3, 4]
    for cols, width in steps.items():
        assert width == pytest.approx(cols * 36 + (cols - 1) * 2.5), cols      # k cards of 36ch and k - 1 gaps
    assert not re.search(r'@container conference-sessions \([^)]*rem\)', CONF), 'no rem steps: they ignored the font'


def test_the_workshop_rows_are_a_tile_row(client):
    row = _rule(CONF, 'ol.conference-workshops')
    assert '--tile-text: 30ch' in row and '--tile-chrome: 24ch' in row and '--tile-max-cols: 2' in row and 'display: grid' not in row
    # two across from about 1230px: a 1280px window (a 1178px band) holds two rows of 54ch and the gap
    _tokens_match_the_stylesheet()
    ch = CH * _font(1280)
    assert 2 * 54 * ch + _gap(1280) <= 1178
    assert 2 * 54 * CH * _font(1180) + _gap(1180) > 1086, 'a 1180px window keeps one row per line'
    assert not re.search(r'@media[^{]*\{\s*ol\.conference-workshops', CONF)
    assert '<ol class="conference-workshops grid">' in client.get('/conference/archive').get_data(as_text=True)


def test_the_countdown_and_the_stat_hairlines_follow_their_own_boxes():
    """The countdown labels left their tiles at 600 and 640px (the card is half width there, as narrow as on a phone):
    the tight variant now follows the card. The hairline between stats is drawn in the gap, so a stat that starts a
    row has none at any number of columns."""
    assert 'container: conference-status / inline-size' in _rule(CONF, '.conference-status')
    tight = re.search(r'@container conference-status \(max-width: [\d.]+rem\) \{(.*?)\n\}', CONF, re.S).group(1)
    assert '.conference-status .countdown-label { font-size: 0.6875rem; }' in tight
    assert '@media (max-width: 419.98px)' not in CONF
    assert 'overflow-x: clip' in _rule(CONF, '.conference-stats')
    line = _rule(CONF, '.conference-stats .stat + .stat::before')
    assert 'calc(var(--grid-gap) / -2)' in line and 'border-inline-start: 1px solid var(--line-dark)' in line
    assert '.conference-stats .stat + .stat {' not in CONF


def test_the_countdown_start_time_never_splits_from_its_hour(app):
    """At 600px the countdown card is half width and its date line broke as "Saturday, November 21, 2026, 10" /
    "a.m.". The line still wraps greedily, but the hour and "a.m." are one unit (a no-break space), whatever start
    time staff type."""
    app.config['WRRF_NOW'] = '2026-11-12T09:00:00-08:00'
    html = app.test_client().get('/conference').get_data(as_text=True)
    facts = re.search(r'<ul class="conference-status-facts">(.*?)</ul>', html, re.S).group(1)
    assert '2026, 10 a.m.' in facts and '10 a.m.' not in facts
