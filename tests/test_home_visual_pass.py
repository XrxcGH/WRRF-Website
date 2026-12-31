"""Home page: regression tests for the visual pass findings HS-02, HS-03, HS-13, HS-14, HS-15, HS-16, and HS-17.

Each test pins the root-cause fix (markup, stylesheet rule, or content default), so the defect cannot come back
without a test failing:
  HS-02  three quick-link cards stranded one card on a row of its own on tablets
  HS-03  the tile without a countdown held an empty block above its link, with the picture floating or cut to a strip
  HS-13  the stat label "First CalGames", set in capitals, read as the FIRST organization's name
  HS-14  a line ended in "K-" or "low-"
  HS-15  cards stretched across very wide screens with their content in one corner
  HS-16  one button role had two widths on a phone
  HS-17  the join band and the footer under it offered the same list under two names
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from clock_support import freeze_today

ROOT = Path(__file__).resolve().parent.parent
HOME_CSS = ROOT / 'public' / 'assets' / 'css' / 'pages' / 'home.css'
SITE_CSS = ROOT / 'public' / 'assets' / 'css' / 'styles.css'
TEMPLATE = ROOT / 'app' / 'templates' / 'pages' / 'home.html'


@pytest.fixture(autouse=True)
def _frozen_clock(monkeypatch):
    """November 12, 2026: the Conference tile counts down to the first Series day and CalGames 2027 has no date."""
    freeze_today(monkeypatch)


# Container thresholds written with the design tokens spelled out (a container query cannot read a custom property).
PAD_CARD, GRID_GAP, ICON_TILE = 'clamp(18px, 1.7vw, 30px)', 'clamp(14px, 1.6vw, 28px)', 'clamp(44px, 3.4vw, 64px)'
QUICK_ROWS = f'@container home-quick (max-width: calc(63ch + 6 * {PAD_CARD} + 2 * {GRID_GAP} - 0.02px)) {{'
POINTS_LIST = f'@container home-copy (max-width: calc(72ch + 3 * ({ICON_TILE} + 16px) + 2 * {GRID_GAP} - 0.02px)) {{'


def test_container_thresholds_use_the_design_tokens_as_styles_css_defines_them():
    site = SITE_CSS.read_text(encoding='utf-8')
    assert f'--pad-card: {PAD_CARD};' in site and f'--grid-gap: {GRID_GAP};' in site
    assert f'.icon-tile {{ --tile: {ICON_TILE};' in site
    assert QUICK_ROWS in css() and POINTS_LIST in css()


def css() -> str:
    return re.sub(r'/\*.*?\*/', '', HOME_CSS.read_text(encoding='utf-8'), flags=re.S)


def block(text: str, head: str, having: str = '') -> str:
    """The body of the first at-rule that starts with `head` and holds `having` (the media and container queries in
    this stylesheet hold flat rules only, so a body ends at the first closing brace on a line of its own)."""
    found = [part.split('\n}', 1)[0] for part in text.split(head)[1:]]
    found = [body for body in found if having in body]
    assert found, (head, having)
    return found[0]


def page(client) -> str:
    resp = client.get('/')
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def section(html: str, sid: str) -> str:
    return re.search(rf'<section\b[^>]*\bid="{sid}"[^>]*>.*?</section>', html, flags=re.S).group(0)


def tile(html: str, kind: str) -> str:
    return section(html, 'next').split(f'home-tile--{kind}', 1)[1].split('</article>', 1)[0]


# ----------------------------------------------------------------------------- HS-02 and HS-15: quick links
def test_three_or_five_quick_links_never_strand_one_card_on_tablets():
    # The fluid tile engine (tests/test_fluid_tiles.py) replaced the viewport grid: this test used to pin a tablet
    # media query that set --cols: 3 for three or five cards. The count now follows the band's container. A card
    # promises 21ch of text; a container too narrow for three cards across shows compact rows, one per line (so a
    # third card is never left alone under two), and from there the engine's equal rows apply (3, 2 + 2, 3 + 2).
    text = css()
    assert '--cols' not in text and '--cap' not in text
    assert '.home-resources > .container { container: home-quick / inline-size; }' in text
    grid = re.search(r'^\.home-quick-grid \{([^}]*)\}', text, flags=re.M).group(1)
    assert '--tile-text: 21ch' in grid
    rows = block(text, QUICK_ROWS, '.home-quick-grid')
    assert re.search(r'\.home-quick-grid \{[^}]*--tile-max-cols: 1;', rows), 'compact rows are one per line'
    assert re.search(r'\.home-quick \{[^}]*grid-template-columns: auto minmax\(0, 1fr\) auto', rows)
    # no viewport breakpoint decides the columns or the card layout
    for part in text.split('@media ')[1:]:
        query, body = part.split('{', 1)
        if 'width' in query:
            assert '.home-quick' not in body.split('\n}', 1)[0], f'@media {query.strip()} styles the quick links'


def test_quick_link_cards_stop_growing_and_center_on_wide_screens():
    # was: max-inline-size: 26rem on the card inside a 600px media query (a fixed width set by a viewport breakpoint).
    # Now the engine's own upper bound, in ch, which centers a row that cannot fill; compact rows stay full width.
    text = css()
    grid = re.search(r'^\.home-quick-grid \{([^}]*)\}', text, flags=re.M).group(1)
    assert '--tile-max: 48ch' in grid
    assert not re.search(r'\.home-quick \{[^}]*max-inline-size', text), 'no width on the card itself'
    rows = block(text, QUICK_ROWS, '.home-quick-grid')
    assert re.search(r'\.home-quick-grid \{[^}]*--tile-max: none', rows)


def test_fresh_home_shows_the_quick_links_that_have_a_page(client):
    cards = re.findall(r'<a class="card card--hover icon-card home-quick"', section(page(client), 'resources'))
    assert len(cards) in (3, 4), 'the Document Library card joins when the library is published'


# ----------------------------------------------------------------------------- HS-03: the tile without a countdown
def test_quiet_tile_seats_its_facts_and_picture_in_one_row_in_the_countdown_slot(client):
    html = page(client)
    quiet, counting = tile(html, 'calgames'), tile(html, 'conference')
    assert 'home-tile--quiet' in section(html, 'next') and 'home-tile--counting' in section(html, 'next')
    row = quiet.split('class="home-tile-quiet-row"', 1)[1]
    assert 'class="home-tile-side home-tile-quiet"' in quiet
    assert row.index('home-tile-facts') < row.index('class="media-frame home-tile-art"'), 'facts first, then the picture'
    assert 'Last event: October 16 to 18, 2026' in row and 'card-2.svg' in row
    main = quiet.split('class="home-tile-main"', 1)[1].split('home-tile-side', 1)[0]
    assert 'home-tile-facts' not in main, 'the facts are not repeated above the row'
    assert quiet.count('home-tile-facts') == 1
    # the counting tile keeps its facts under the title and has no picture
    cmain = counting.split('class="home-tile-main"', 1)[1].split('home-tile-side', 1)[0]
    assert 'home-tile-facts' in cmain and 'home-tile-art' not in counting and 'home-tile-quiet' not in counting
    # the picture is decorative
    assert re.search(r'<img class="media media--art media--art-card" [^>]*alt="" aria-hidden="true"', row)


def test_quiet_tile_row_takes_the_spare_height_so_no_tile_holds_an_empty_block():
    text = css()
    quiet = re.search(r'\.home-tile-quiet \{([^}]*)\}', text).group(1)
    assert 'container: home-quiet / inline-size' in quiet and 'flex: 1 1 auto' in quiet
    row = re.search(r'\.home-tile-quiet-row \{([^}]*)\}', text).group(1)
    assert 'flex: 1 1 auto' in row and 'flex-direction: column' in row
    assert 'gap: var(--space-5)' in row, 'the facts clear the picture under them by the spacing standard'
    # the picture follows the row instead of setting its height, and is never cut thinner than 16:9
    shown = block(text, '@media (min-width: 600px) {', '.home-tile-art {')
    assert re.search(r'\.home-tile-art \{[^}]*flex: 1 1 auto[^}]*aspect-ratio: var\(--ratio-16-9\)', shown)
    assert re.search(r'\.home-tile-art > \.media \{[^}]*position: absolute[^}]*inset: 0', shown)
    assert not re.search(r'aspect-ratio:\s*(2 / 1|21 / 9)', text), 'no thin strip: it cut the field drawing'
    assert 'width: min(100%, 280px)' not in text and 'clamp(132px, 12vw, 260px)' not in text, 'no fixed-size picture'


def test_quiet_tile_picture_moves_beside_the_facts_where_a_countdown_fits_one_row():
    text = css()
    countdown = re.search(r'@container \(max-width: ([\d.]+)px\)', text).group(1)
    beside = re.search(r'@container home-quiet \(min-width: (\d+)px\) \{(.*?)\n\}', text, flags=re.S)
    assert beside and float(countdown) == int(beside.group(1)) - 0.02, 'one breakpoint for both tiles'
    body = beside.group(2)
    assert re.search(r'\.home-tile-quiet-row \{[^}]*flex-direction: row[^}]*align-items: center', body)
    art = re.search(r'\n  \.home-tile-art \{([^}]*)\}', body).group(1)
    assert 'order: -1' in art and 'align-self: stretch' in art and 'flex: 1 1 0' in art
    assert 'min-inline-size: 10.5rem' in art and 'max-inline-size: min(21rem, 60%)' in art
    # two quiet tiles: equal pictures with a frame of their own
    assert re.search(r'\.home-next-grid:not\(:has\(\.home-tile--counting\)\) \.home-tile-art \{[^}]*aspect-ratio: var\(--ratio-4-3\)', body)


def test_a_tile_fact_keeps_its_line_and_never_breaks_early():
    # was: .home-tile-facts > li > span { text-wrap: balance } (a two-line fact broke evenly). Tile rule R3 replaces
    # that policy: tile text wraps greedily, so no line ends while the next word still fits. The fact gets its one
    # line instead: the tiles sit side by side only where each has a 30ch text column, and in a narrow quiet row the
    # picture gives way (a 4.5rem frame) before the facts are squeezed.
    text = css()
    assert not re.search(r'\.home-tile-facts[^{]*\{[^}]*text-wrap', text)
    assert '.home-next-grid { --tile-text: 30ch; }' in text
    narrow = block(text, '@container home-quiet (min-width: 344px) and (max-width: 28rem) {', '.home-tile-art')
    assert re.search(r'\.home-tile-art \{ min-inline-size: 4\.5rem; \}', narrow)


def test_two_quiet_tiles_render_the_same_row(app):
    from app import cms_store, db
    with app.app_context():
        db.run("UPDATE events SET status = 'past' WHERE kind = 'conference'")
        cms_store.invalidate()
    html = page(app.test_client())
    assert 'home-tile--counting' not in section(html, 'next')
    for kind, art in (('calgames', 'card-2.svg'), ('conference', 'card-3.svg')):
        t = tile(html, kind)
        row = t.split('class="home-tile-quiet-row"', 1)[1]
        assert art in row and 'home-tile-facts' in row, kind
        assert t.rstrip().endswith('</a>'), f'{kind}: the card link still closes the tile'


# ----------------------------------------------------------------------------- HS-13: the 2008 stat label
def test_the_2008_stat_cannot_be_read_as_the_first_organization():
    from app import content
    from app.content import home
    row = next(r for r in content.default_list('home_stats') if r['number'] == '2008')
    assert row['label'] == 'Earliest Results' and row['note'] == 'in our CalGames archive'
    assert not any('first' in r['label'].lower() for r in content.default_list('home_stats'))
    # (the retired default also had the sentence-case "Conference sessions" label that VB-11 retired)
    old = [dict(r, label='First CalGames', note='our off-season competition') if r['number'] == '2008' else
           dict(r, label='Conference sessions') if r['label'] == 'Conference Sessions' else dict(r)
           for r in content.default_list('home_stats')]
    assert old in home.SUPERSEDED['home_stats'], 'the retired default is listed so existing databases follow'


def test_every_stat_label_is_title_case_and_existing_databases_follow(make_app):
    """VB-11: the sponsor one-pager ("WRRF at a Glance") prints the Home stat labels as typed, and "Conference sessions"
    stood in sentence case beside "CalGames Began" and "Teams at CalGames". Labels are Title Case; the retired default
    is SUPERSEDED, so a row nobody edited moves to it, and a list staff changed keeps its wording."""
    from app import content, db
    from app.content import home
    from app.migrations import run_all
    labels = [r['label'] for r in content.default_list('home_stats')]
    assert labels == ['Incorporated', 'Earliest Results', 'Teams at CalGames', 'Conference Sessions']
    retired = [dict(r, label='First CalGames', note='our off-season competition') if r['number'] == '2008' else
               dict(r, label='Conference sessions') if r['label'] == 'Conference Sessions' else dict(r)
               for r in content.default_list('home_stats')]
    assert retired in home.SUPERSEDED['home_stats']
    app = make_app()
    with app.app_context():
        get = lambda: db.scalar('SELECT value FROM content_blocks WHERE key = ?', ['home_stats'])
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [json.dumps(retired), 'home_stats'])
        run_all(db.get_db())
        assert get() == content.stored_default('home_stats') and '"Conference Sessions"' in get()
        mine = [dict(r) for r in retired]
        mine[0]['note'] = 'staff note'
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [json.dumps(mine), 'home_stats'])
        run_all(db.get_db())
        assert json.loads(get()) == mine, 'a list staff edited keeps its wording, old label included'


def test_four_numbers_read_two_and_two_on_a_tablet():
    """VB-07: at 768px the four numbers sat four across in 150px tiles and their labels broke ("CONFERENCE /
    SESSIONS"). The section's container is a size container; from 48ch the row asks for a 19ch label column, so it reads
    two across on a phone, 2 + 2 from about 600 to 900px, and four across from about 960px (measured in Chrome)."""
    text = css()
    assert '.home-about > .container { container: home-about / inline-size; }' in text
    body = block(text, '@container home-about (min-width: 48ch) {')
    assert ('.home-stats:has(> .stat:nth-child(4):last-child) { --tile-min: max(calc(19ch + var(--tile-chrome)), '
            'calc(3 * var(--fs-stat) + var(--tile-chrome))); }') in body
    assert not re.search(r'@media[^{]*\{[^}]*home-stats', text), 'no viewport breakpoint sets the columns'


def test_home_shows_the_new_stat_label(client):
    about = section(page(client), 'about')
    assert '<span class="stat-label">Earliest Results</span>' in about and 'First CalGames' not in about


# ----------------------------------------------------------------------------- HS-14: hyphenated terms stay whole
def test_hyphenated_terms_are_kept_on_one_line(client):
    html = page(client)
    assert '<span class="nowrap">K-16</span>' in section(html, 'about')
    calgames = section(html, 'calgames')
    assert '<span class="nowrap">low-pressure</span>' in calgames and '<span class="nowrap">off-season</span>' in calgames
    hero = re.search(r'<section class="hero hero--art home-hero">.*?</section>', html, flags=re.S).group(0)
    assert '<span class="nowrap">volunteer-run</span>' in hero
    assert re.search(r'^\.nowrap \{ white-space: nowrap; \}', SITE_CSS.read_text(encoding='utf-8'), flags=re.M)
    # no non-breaking hyphen character anywhere: Barlow has no glyph for it, so it would fall back to another typeface
    assert '‑' not in html


def test_keep_compounds_touches_text_only_and_escapes_plain_text():
    from markupsafe import Markup
    from app.routes.home import COMPOUND_MAX, keep_compounds
    assert keep_compounds('') == '' and keep_compounds(None) == ''
    # plain staff text is escaped, then wrapped
    out = keep_compounds('A volunteer-run <b>nonprofit</b> & more')
    assert out == 'A <span class="nowrap">volunteer-run</span> &lt;b&gt;nonprofit&lt;/b&gt; &amp; more'
    assert isinstance(out, Markup)
    # safe markup keeps its tags; a hyphen inside a class name or a link address is never wrapped
    rich = Markup('<p>For K-16 students: <a class="link-arrow" href="/calgames-2026#top-8">an off-season event</a>.</p>')
    out = str(keep_compounds(rich))
    assert '<a class="link-arrow" href="/calgames-2026#top-8">an <span class="nowrap">off-season</span> event</a>' in out
    assert 'For <span class="nowrap">K-16</span> students' in out and out.count('<span class="nowrap">') == 2
    # a spaced hyphen is not a compound, and a very long run may still break (it can never push a phone layout wide)
    assert 'nowrap' not in keep_compounds('9 a.m. - noon')
    long_run = '-'.join(['word'] * 6)
    assert len(long_run) > COMPOUND_MAX and 'nowrap' not in keep_compounds(long_run)


def test_staff_text_with_a_new_compound_is_kept_whole_too(app):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('home_conference_text', '<p>A hands-on day for <a href="/conference#day-one">first-year</a> teams.</p>', None)
    conf = section(page(app.test_client()), 'conference')
    assert '<span class="nowrap">hands-on</span>' in conf
    assert re.search(r'<a [^>]*href="/conference#day-one"[^>]*><span class="nowrap">first-year</span></a>', conf)
    assert 'day-<' not in conf and 'conference#<' not in conf, 'the link address is not touched'


def test_feature_paragraphs_fill_their_measure():
    # was: .home-feature-text p { text-wrap: balance }. Running text is no longer balanced or prettified (tile rule
    # R3 and the wrapping policy in tests/test_fluid_tiles.py): balance ended every line short of the measure, the
    # early break the owner reported. A one-word last line is accepted; the 58ch measure stays.
    assert not re.search(r'\.home-feature-text[^{]*\{[^}]*text-wrap', css())
    assert re.search(r'\.home-feature-text \{[^}]*max-width: 58ch', css())


def test_the_three_points_are_a_fluid_tile_row(client):
    # was a fixed three across from 640px (and a 144px text column for a 250px line on a small desktop)
    html = page(client)
    assert html.count('<ul class="icon-row grid home-points">') == 2
    text = css()
    points = re.search(r'^ul\.home-points \{([^}]*)\}', text, flags=re.M).group(1)
    assert '--tile-text: 24ch' in points and '--tile-max-cols: 3' in points
    assert 'grid-template-columns' not in points and not re.search(r'\.home-points[^{]*\{[^}]*grid-template-columns', text)
    assert '.home-points > li:not(:last-child)::after' not in text, 'no connector that assumes three across'
    # the copy column is the container; three points read as a list until all three fit one row (never two and one)
    assert '.home-feature-copy { container: home-copy / inline-size; }' in text
    odd = block(text, POINTS_LIST, '.home-points')
    assert 'ul.home-points:has(> :last-child:nth-child(odd)) { --tile-max-cols: 1; }' in odd


def test_the_volunteer_roles_are_equal_tiles_in_a_centered_row(client):
    # was a flex row with min-width: 104px (roles of 104, 104, 118, and 104px) and a two-column grid under 480px
    assert '<ul class="grid grid--center home-roles">' in section(page(client), 'volunteer')
    text = css()
    roles = re.search(r'^ul\.home-roles \{([^}]*)\}', text, flags=re.M).group(1)
    assert '--tile-text: 13.5ch' in roles and '--tile-chrome: 0px' in roles and '--tile-max-cols: 5' in roles
    assert not re.search(r'\.home-roles[^{]*\{[^}]*(min-width|grid-template-columns)', text)


# ----------------------------------------------------------------------------- HS-15: date cards on wide rows
def test_a_wide_date_card_moves_its_chip_to_the_end_of_the_row():
    text = css()
    assert re.search(r'\.home-date \{ container: home-date / inline-size; \}', text)
    wide = re.search(r'@container home-date \(min-width: 44rem\) \{(.*?)\n\}', text, flags=re.S).group(1)
    assert re.search(r'\.home-date \.event-body \{[^}]*grid-template-columns: minmax\(0, 1fr\) auto', wide)
    assert re.search(r'\.home-date \.home-date-chip \{[^}]*grid-column: 2[^}]*grid-row: 1 / span 2', wide)


def test_three_dates_read_as_rows_on_tablets():
    # was: a tablet media query that set --cols: 1 for three dates. The container decides now: a date card promises
    # 36ch of text beside its date plate, so on a tablet (and any row too narrow for two such cards) the dates read
    # as a list of rows, whatever their number.
    text = css()
    dates = re.search(r'^\.home-dates \{([^}]*)\}', text, flags=re.M).group(1)
    assert '--tile-text: 36ch' in dates
    assert re.search(r'--tile-chrome: calc\(2 \* clamp\(12px, 1\.2vw, 20px\) \+ clamp\(84px, 7vw, 124px\) \+ clamp\(14px, 1\.6vw, 28px\)\)', dates), \
        'the date plate, its gap, and the card padding are the chrome, as styles.css sizes them'
    assert '.home-dates--3' not in text


def test_a_sponsor_shown_by_name_gets_a_text_column(app):
    """The sponsor row is sized for logos (the shared 15ch). A sponsor without a logo is shown by name, and three
    names sat three across in 132px columns on a phone, breaking "Sample Partner Three" mid-name. A row that holds a
    name asks for 22ch of text inside the tile's padding and border; a row of logos keeps the logo size."""
    text = css()
    assert '.home-sponsor-grid:has(.home-sponsor-name) { --tile-min: calc(22ch + 2 * var(--space-4) + 2px); }' in text
    assert '.home-sponsor-grid .sponsor-logo:has(> .home-sponsor-name) { min-height: 0; }' in text, \
        'a name is not boxed in a logo-height frame (three stacked names were 96px tiles on a phone)'
    styles = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
    assert re.search(r'\.sponsor-logo \{[^}]*padding: var\(--space-4\); border: 1px solid', styles), \
        'the chrome in the minimum is the logo frame styles.css draws'
    tpl = (ROOT / 'app' / 'templates' / 'pages' / 'home.html').read_text(encoding='utf-8')
    assert '<ul class="sponsor-grid home-sponsor-grid">' in tpl and 'class="home-sponsor-name"' in tpl


def test_the_photo_band_counts_columns_by_its_container():
    """Tile rule R2: the From the Field photos were arranged by viewport breakpoints (600 and 1024px). They follow
    the band's container now, so a narrow window or a zoomed page steps down like every other tile row."""
    text = css()
    assert '.home-gallery > .container { container: home-field / inline-size; }' in text
    for head in ('@container home-field (max-width: 34.49rem) {', '@container home-field (min-width: 34.5rem) {',
                 '@container home-field (min-width: 34.5rem) and (max-width: 58.49rem) {',
                 '@container home-field (min-width: 58.5rem) {'):
        assert head in text, head
    for part in text.split('@media')[1:]:
        body = part.split('\n}', 1)[0]
        assert not ('.home-photos' in body and '--n:' in body), 'no viewport query sets the photo count'
        assert '.gallery-item:first-child:nth-last-child(odd)' not in body


# ----------------------------------------------------------------------------- HS-16: one button width on a phone
def test_every_band_action_is_full_width_on_a_phone():
    phone = block(css(), '@media (max-width: 559.98px) {', '.home-hero .btn-row')
    rules = re.findall(r'([^{}]+)\{[^}]*flex: 1 1 100%; justify-content: center;', phone)
    selectors = ' '.join(rules)
    for sel in ('.home-hero .btn-row > .btn', '.home-join .btn-row > .btn', '.home-about .btn-row > .btn',
                '.home-feature .btn-row > .btn', '.home-volunteer .btn-row > .btn', '.home-merch-copy > .btn',
                '.home-cal-quiet-actions > .btn'):
        assert sel in selectors, sel


def test_the_phone_button_rule_matches_the_markup(client):
    html = page(client)
    for sid, needle in (('about', 'class="btn-row home-center-row"><a class="btn '), ('calgames', '<div class="btn-row"><a class="btn '),
                        ('conference', '<div class="btn-row"><a class="btn '), ('volunteer', 'class="btn-row home-center-row"><a class="btn ')):
        assert needle in section(html, sid), sid
    merch = section(html, 'merch')
    assert re.search(r'<div class="home-merch-copy">.*</div>\s*<a class="btn btn--purple btn--arrow"', merch, flags=re.S)
    tpl = TEMPLATE.read_text(encoding='utf-8')
    assert 'class="band band--purple band--art band--art-network band--art-sides home-about"' in tpl
    assert 'home-feature home-feature--{{ slug }}' in tpl and 'home-cta home-volunteer' in tpl


# ----------------------------------------------------------------------------- HS-17: one join action on the page
@pytest.mark.usefixtures('mailing_list')   # the join band exists only while a mailing list is set
def test_home_asks_once_to_join_the_list(client):
    html = page(client)
    join = section(html, 'contact')
    footer = html.split('<footer class="site-footer">', 1)[1]
    band_link = re.search(r'<a class="btn btn--purple btn--lg" href="([^"]+)"[^>]*data-join-mode="link"', join)
    foot_link = re.search(r'<li class="footer-join"><a class="btn btn--gold btn--sm" href="([^"]+)"', footer)
    assert band_link and foot_link and band_link.group(1) == foot_link.group(1), 'both open the same group'
    # so, while the band shows its join button, the page stylesheet leaves the footer's copy out on this page only
    shell = HOME_CSS.with_name('shell.css').read_text(encoding='utf-8')      # a footer rule lives with the footer
    assert re.search(r'^\.footer-inner--band-join \.footer-join \{ display: none; \}', shell, flags=re.M)
    assert 'css/pages/home.css' in html


@pytest.mark.usefixtures('mailing_list')   # the join band exists only while a mailing list is set
def test_other_pages_keep_the_footer_join_button(client):
    html = client.get('/calendar').get_data(as_text=True)
    assert 'class="footer-join"' in html and 'css/pages/home.css' not in html, 'the rule ships with the Home stylesheet only'


def test_footer_join_returns_on_home_when_the_band_has_no_join_button(app):
    from app import cms_store
    with app.app_context():
        cms_store.save_list('maillists', [{'label': 'WRRF Community Group', 'description': '', 'group_address': '',
                                           'join_url': 'https://groups.google.com/g/wrrf-community', 'audience': '',
                                           'show_on': 'footer', 'button': ''}], None)
    html = page(app.test_client())
    # Changed with the owner's "keep a contact-only band by default that links to the contact form": a list that is
    # not shown on Home leaves the contact band (this used to assert no closing band at all). It holds no join
    # button, so the selector that hides the footer copy still cannot match.
    assert 'home-contact" id="contact"' in html and 'home-join' not in html.replace('home.css', '')
    assert 'data-join-mode' not in html.split('<footer', 1)[0]
    assert 'class="footer-join"' in html


# ----------------------------------------------------------------------------- existing databases follow
def test_a_row_saved_with_the_retired_stat_default_moves_to_the_new_one(make_app):
    from app import content, db
    from app.content import home
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        old_stats = home.SUPERSEDED['home_stats'][-1]
        assert any(r['label'] == 'First CalGames' for r in old_stats)
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [json.dumps(old_stats), 'home_stats'])
        db.run("UPDATE content_blocks SET value = 'Staff wording', updated_by = 1 WHERE key = 'home_about_title'")
        run_all(db.get_db())
        get = lambda k: db.scalar('SELECT value FROM content_blocks WHERE key = ?', [k])
        assert get('home_stats') == content.stored_default('home_stats')
        assert 'Earliest Results' in get('home_stats') and 'First CalGames' not in get('home_stats')
        # a list staff really changed keeps its rows, old label included
        mine = [{'number': '2008', 'label': 'First CalGames', 'note': 'staff note'}]
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [json.dumps(mine), 'home_stats'])
        run_all(db.get_db())
        assert json.loads(get('home_stats')) == mine
        assert get('home_about_title') == 'Staff wording', 'real staff edits are kept'
