"""CalGames spacing standard (static checks on public/assets/css/pages/calgames.css and the CalGames templates).

Covers the final visual sweep: scrolling strips keep padding and scroll-padding so a tile's focus ring and hover lift are
never clipped (the archive season strip on phones), the results card does not turn its flex basis into a fixed height on
phones, the archive table's Teams header fits its column, short notes are not capped into needless wraps, the recap
stats centre in their tiles, the glance tiles sit on an opaque plate over the band art, and the year plate sits in the
corner the bracket art leaves empty."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = re.sub(r'/\*.*?\*/', '', (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8'), flags=re.S)
PAGES = ROOT / 'app' / 'templates' / 'pages'


def rules(selector: str) -> list[str]:
    """The declarations of every rule whose selector list contains `selector` exactly (media blocks included)."""
    found = []
    for m in re.finditer(r'([^{};]+)\{([^{}]*)\}', CSS):
        sel = re.sub(r'^.*?@media[^{]*$', '', m.group(1).strip())
        if selector in [s.strip() for s in sel.split(',')]:
            found.append(m.group(2))
    assert found, f'no rule for {selector}'
    return found


def media_block(query: str, needle: str) -> str:
    """The text of the @media block with exactly this query that contains `needle`."""
    for start in [m.start() for m in re.finditer(re.escape('@media ' + query + ' {'), CSS)]:
        depth, i = 0, CSS.index('{', start)
        for j in range(i, len(CSS)):
            depth += {'{': 1, '}': -1}.get(CSS[j], 0)
            if depth == 0:
                break
        if needle in CSS[i + 1:j]:
            return CSS[i + 1:j]
    raise AssertionError(f'{query} holding {needle}')


def test_every_scroller_declares_padding_and_scroll_padding():
    scrollers = list(re.finditer(r'([^{}@]+)\{([^{}]*overflow(?:-x|-y)?:\s*(?:auto|scroll)[^{}]*)\}', CSS))
    assert scrollers, 'the season strip scrolls sideways on phones'
    for m in scrollers:
        body = m.group(2)
        assert re.search(r'(?<![-\w])padding:', body), m.group(1).strip()
        assert 'scroll-padding-inline' in body, m.group(1).strip()


def test_season_strip_leaves_room_for_the_ring_and_lift_and_fades_only_at_the_end():
    strip = media_block('(max-width: 599.98px)', 'ol.calgames-seasons')
    body = re.search(r'ol\.calgames-seasons \{([^}]*)\}', strip).group(1)
    # 8px top padding: a 3px lift plus a 3px ring at a 2px offset
    assert re.search(r'padding:\s*var\(--space-2\)', body)
    assert 'margin-inline: calc(-1 * var(--gutter))' in body
    assert 'scroll-padding-inline: var(--gutter)' in body
    # the mask is solid at the start (the first tile is never faded) and fades only at the end
    mask = re.search(r'(?<!-)mask-image:\s*linear-gradient\(90deg,\s*([^,]+),', body).group(1)
    assert 'transparent' not in mask


def test_season_tile_name_starts_below_the_corner_badge():
    # cg-r1-01: the badge sits absolutely in the tile's top end corner; the year row is at least as tall as the badge
    # and the badge's top inset equals the tile's top padding, so the game name always starts below the badge
    tile = ' '.join(rules('.calgames-season > a'))
    assert '--cg-badge: 28px' in tile
    assert re.search(r'(?<![-\w])padding:\s*var\(--space-3\)\s*;', tile)
    badge = ' '.join(rules('.calgames-season-game .calgames-game-badge'))
    assert 'position: absolute' in badge and 'inset-block-start: var(--space-3)' in badge
    year = ' '.join(rules('.calgames-season-year'))
    assert 'min-height: var(--cg-badge)' in year
    # the year itself never runs under the badge either
    assert 'padding-inline-end: calc(var(--cg-badge) + var(--space-2))' in year
    sizes = ' '.join(rules('.calgames-game-badge'))
    assert 'width: var(--cg-badge, 28px)' in sizes and 'height: var(--cg-badge, 28px)' in sizes


def test_short_fact_and_notice_text_wraps_greedily_inside_its_tile():
    # Tile rule R3 (owner: "flexible sentence length without early wrapping") replaces the old no-widow policy: these
    # blocks sit inside tiles (the status card, the notes strip, a registration fact, a recap fact), so they fill each
    # line before breaking. A one-word last line is acceptable; a balanced line that breaks early is not.
    for sel in ('.calgames-status-text', '.calgames-reg-fact dd', '.calgames-recap-facts dd'):
        assert 'text-wrap' not in ' '.join(rules(sel)), sel
    assert not re.search(r'text-wrap(?:-style)?:\s*(?:balance|pretty)', CSS), 'no balance or pretty left in calgames.css'
    # the CalGames boxes whose class is not on the shared tile list declare the greedy switch themselves
    roots = re.search(r':where\(([^)]*\.calgames-note\b[^{]*)\) \{([^}]*)\}', CSS)
    assert roots, 'the CalGames tile roots rule'
    for name in ('.calgames-panel', '.calgames-note', '.calgames-reg-fact', '.calgames-award', '.calgames-more-body'):
        assert name in [s.strip() for s in roots.group(1).split(',')], name
    assert '--wrap-display: wrap' in roots.group(2) and 'text-wrap: wrap' in roots.group(2) and '--text-cap: none' in roots.group(2)


def test_game_badge_and_name_sit_on_the_fact_label_line():
    # the inline-flex badge + name would otherwise put its baseline at the badge's bottom edge, dropping the dt label
    assert 'vertical-align: middle' in ' '.join(rules('.calgames-game'))


def test_results_body_drops_its_basis_in_the_phone_column():
    phone = media_block('(max-width: 479.98px)', '.calgames-results-body')
    assert re.search(r'\.calgames-results \{[^}]*flex-direction:\s*column', phone)
    assert re.search(r'\.calgames-results-body \{[^}]*flex:\s*none', phone)


def _rem_columns(block: str) -> list[str]:
    cols = re.search(r'\.calgames-table tr \{[^}]*grid-template-columns:\s*([^;]+);', block).group(1)
    return re.findall(r'minmax\([^)]*\)|[\d.]+rem', cols)


def test_archive_table_teams_column_fits_its_sort_button():
    wide = media_block('(min-width: 1024px)', '.calgames-table tr')
    small = media_block('(min-width: 1024px) and (max-width: 1279.98px)', '.calgames-table tr')
    for block, least in ((wide, 6.0), (small, 5.5)):
        cols = _rem_columns(block)
        assert len(cols) == 7
        assert float(cols[4].removesuffix('rem')) >= least, cols
    # a date range never wraps on desktop: its track is at least 10.75rem wide
    assert 'white-space: nowrap' in re.search(r'\.calgames-table td time \{([^}]*)\}', wide).group(1)
    for block in (wide, small):
        assert _rem_columns(block)[1].startswith('minmax(10.75rem')


def test_short_notes_are_not_capped_into_needless_wraps():
    # the note inside a format card is tile text: no cap and no text-wrap rule (greedy, tile rule R3)
    card = ' '.join(rules('.calgames-expect-card > p:last-child'))
    assert '28ch' not in card and 'text-wrap' not in card
    # the centered lead of the watch band is display text outside a tile: it may balance, through the shared switch
    watch = ' '.join(rules('.calgames-watch-text'))
    assert '46ch' not in watch and 'text-wrap: var(--wrap-display, balance)' in watch
    overview = (PAGES / 'calgames.html').read_text(encoding='utf-8')
    # the container may carry an attribute (data-stagger, for the scroll reveal); its classes are what is checked
    band = re.search(r'<section [^>]*calgames-watch[^>]*>\s*<div class="([^"]+)"[^>]*>', overview).group(1)
    assert 'container--narrow' not in band


def test_status_title_keeps_extra_space_above_what_follows():
    # 8px gap + 4px + the next line's leading: at least 20px from the title to the chip at every width (audit: tight)
    assert 'margin-block-start: var(--space-1)' in ' '.join(rules('.calgames-status > .calgames-status-title + *'))
    assert 'gap: var(--space-2)' in rules('.calgames-status')[0]


def test_recap_stats_use_the_tile_treatment_and_share_one_line():
    year = (PAGES / 'calgames-year.html').read_text(encoding='utf-8')
    assert 'stats stats--tiles calgames-recap-stats' in year and 'card=true' not in year
    # Fable visual pass FV-CG-04: the tiles were centered top to bottom, so a figure without a note ("3 Days") sat 14px
    # lower than its neighbour with one ("17 Events Held to Date"). Every stat tile is top-aligned by the shared rule in
    # styles.css now, and no page rule may center the recap tiles again.
    assert not re.search(r'\.calgames-recap-stats > \.stat\s*\{[^}]*justify-content:\s*center', CSS)
    shared = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
    assert re.search(r'\.stats--band > \.stat, \.stats--tiles > \.stat \{[^}]*justify-content: flex-start', shared)


def test_glance_tiles_sit_on_an_opaque_plate_over_the_band_art():
    overview = (PAGES / 'calgames.html').read_text(encoding='utf-8')
    assert 'band--art-soft calgames-glance' in overview
    assert 'stats stats--band calgames-glance-grid' in overview
    assert 'var(--night)' in ' '.join(rules('.calgames-glance-grid > .stat'))


def test_year_plate_sits_in_the_corner_the_bracket_leaves_empty():
    num = rules('.calgames-year-num')[0]
    assert 'inset-inline-end' in num and 'inset-inline-start' not in num
    assert 'inset-inline:' in ' '.join(rules('.calgames-year-plate--flip .calgames-year-num'))


def test_off_season_compound_never_breaks_at_its_hyphen():
    overview = (PAGES / 'calgames.html').read_text(encoding='utf-8')
    assert '<span class="nowrap">Off-Season</span>' in overview


def test_off_season_compound_renders_unbroken(client):
    body = client.get('/calgames').get_data(as_text=True)
    assert '<span class="nowrap">Off-Season</span> Event Notice' in body
