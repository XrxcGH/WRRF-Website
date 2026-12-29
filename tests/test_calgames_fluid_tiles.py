"""CalGames pages on the fluid tile system (/calgames, /calgames/2026, /calgames/2025, /calgames/archive).

Owner: "Fix all tiles to have dynamic widths, flexible number of columns, flexible sentence length without early
wrapping". These checks hold the CalGames conversion in place (the rendered pages are measured by the tile audit at 20
widths on a fresh and a current database):

  R1  no CalGames tile row keeps a width or a column count because a viewport breakpoint says so;
  R2  every row is on the shared engine (tests/test_fluid_tiles.py) or is an intrinsic row with a minimum in font
      units, and where a tile's inner layout must follow the columns, both read one container query;
  R3  no text inside a CalGames tile balances, prettifies, or is moved down as an inline-block sentence;
  R4  each family's promise (--tile-text) gives the columns the owner should see at the usual screens: replayed
      here from the stylesheet's own numbers and the site's type scale.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest

from conftest import do_login

ROOT = Path(__file__).resolve().parent.parent
RAW = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8')
CSS = re.sub(r'/\*.*?\*/', '', RAW, flags=re.S)
PAGES_DIR = ROOT / 'app' / 'templates' / 'pages'


def _blocks(css: str, ctx: str = ''):
    """(at-rule context, selector, declarations) for every style rule; @media, @container, and @supports are context."""
    pos = 0
    while True:
        start = css.find('{', pos)
        if start < 0:
            return
        prelude = ' '.join(css[pos:start].split(';')[-1].split())
        depth, end = 1, start + 1
        while depth:
            depth += {'{': 1, '}': -1}.get(css[end], 0)
            end += 1
        body = css[start + 1:end - 1]
        if prelude.startswith(('@media', '@container', '@supports')):
            yield from _blocks(body, f'{ctx} {prelude}'.strip())
        elif not prelude.startswith('@'):
            yield ctx, prelude, body
        pos = end


RULES = list(_blocks(CSS))


def rule(selector: str, ctx: str = '') -> str:
    found = [body for c, sel, body in RULES if sel == selector and c == ctx]
    assert found, f'no rule for {selector} in "{ctx}"'
    return ' '.join(found)


def set_block(app, key: str, value: str) -> None:
    from app import content_store, db
    with app.app_context():
        assert db.get('SELECT key FROM content_blocks WHERE key = ?', [key]), key
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [value, db.now_iso(), key])
        content_store.invalidate()


def main_html(body: str) -> str:
    m = re.search(r'<main\b.*?</main>', body, re.S)
    assert m, 'no <main>'
    return m.group(0)


# ------------------------------------------------------------------------------------------- the site's type scale
def clamp(lo, v, hi):
    return max(lo, min(v, hi))


def screen(vw: float) -> dict:
    """The tokens of styles.css at one viewport width, default type size: the band container, 1ch of body text, the
    grid gap, and the card padding."""
    gutter = 80 if vw >= 2400 else 64 if vw >= 1920 else clamp(16, 0.04 * vw, 56)
    cap = 2080 if vw >= 2400 else 1680 if vw >= 1920 else 1440 if vw >= 1536 else 1320
    font = clamp(16, 14.4 + 0.0028 * vw, 21)
    return {'c': min(vw - 2 * gutter, cap), 'ch': 0.566 * font, 'gap': clamp(14, 0.016 * vw, 28),
            'pad': clamp(18, 0.017 * vw, 30), 'vw': vw}


def columns(n: int, container: float, tile_min: float, gap: float, ceiling: int) -> int:
    """The engine's column count for n tiles: the largest k that fits, is under the ceiling, and adds a row's worth
    (a count that adds no row is switched off: four tiles sit 4 or 2 + 2, never 3 + 1)."""
    ok = [k for k in range(1, min(ceiling, n) + 1)
          if k * tile_min + (k - 1) * gap <= container and (k == 1 or math.ceil(n / (k - 1)) > math.ceil(n / k))]
    return max(ok or [1])


def ch_of(body: str, prop: str = '--tile-text') -> float:
    m = re.search(re.escape(prop) + r': ([\d.]+)ch', body)
    assert m, f'{prop} in ch'
    return float(m.group(1))


# --------------------------------------------------------------------------------------------- R3: wrapping policy
def test_no_calgames_text_balances_prettifies_or_moves_as_a_sentence_block():
    assert not re.search(r'text-wrap(?:-style)?:\s*(?:balance|pretty)', CSS)
    # the one balanced text left is the centered lead of the watch band: display text outside a tile, through the switch
    assert re.findall(r'text-wrap:\s*([^;}]+)', CSS).count('var(--wrap-display, balance)') == 1
    assert 'text-wrap: var(--wrap-display, balance)' in rule('.calgames-watch-text')
    # no sentence is an inline-block (the canceled year's planned dates were), and no ch cap sits on text in a tile
    assert 'inline-block' not in rule('.calgames-cancel-dates')
    for _ctx, sel, body in RULES:
        if re.search(r'\.calgames-(step|expect-card|watch-item|note|panel|award|recap|link-card)\b[^,{]*\bp\b', sel):
            assert not re.search(r'max-(?:width|inline-size):\s*\d+ch', body), sel
    parts = (PAGES_DIR / '_calgames_parts.html').read_text(encoding='utf-8')
    assert "planned|replace('{dates}', ('<span class=\"nowrap\">'|safe) ~ e.dates ~ ('</span>'|safe))" in parts


def test_calgames_boxes_outside_the_shared_tile_list_declare_the_greedy_switch():
    roots = [(sel, body) for _ctx, sel, body in RULES if '--wrap-display: wrap' in body]
    assert len(roots) == 1
    sel, body = roots[0]
    assert sel.startswith(':where('), 'zero specificity, like the shared rule'
    listed = [s.strip() for s in sel[len(':where('):-1].split(',')]
    for name in ('.calgames-panel', '.calgames-note', '.calgames-watch-item', '.calgames-award', '.calgames-season',
                 '.calgames-more-body', '.calgames-reg-fact'):
        assert name in listed, name
    assert 'text-wrap: wrap' in body and '--text-cap: none' in body


# ----------------------------------------------------------------------------- R1 and R2: no viewport-driven columns
def test_no_calgames_tile_row_follows_a_viewport_breakpoint():
    assert '--cap' not in CSS and '--cols' not in CSS and '--cg-cols' not in CSS
    rows = ('.calgames-steps', '.calgames-expect-grid', '.calgames-teams-split', 'ul.calgames-watch-row',
            '.calgames-host-lists', '.calgames-recaps', '.calgames-recap-alliances', 'dl.calgames-awards',
            'dl.calgames-awards--grid', '.calgames-link-cards', '.calgames-notes-strip', 'ul.calgames-docs',
            '.calgames-alliances', '.calgames-semi-groups', '.calgames-reg-fact')
    for ctx, sel, body in RULES:
        if '@media' in ctx and re.search(r'\((?:min|max)-width', ctx):
            for name in rows:
                assert name not in [s.strip() for s in sel.split(',')], f'{ctx} {{ {sel} }}'
            assert not re.search(r'--tile-(text|min|max-cols|chrome|max):', body), f'{ctx} {{ {sel} }}'
        for value in re.findall(r'grid-template-columns:\s*([^;]+)', body):
            if any(name in sel for name in rows):
                assert not re.search(r'repeat\(\s*\d', value), f'{sel}: a literal column count'
    # every minimum is in font units
    for _ctx, sel, body in RULES:
        for value in re.findall(r'--tile-text:\s*([^;]+)', body):
            assert re.fullmatch(r'[\d.]+ch', value.strip()), (sel, value)


def test_every_calgames_container_query_has_its_container():
    declared = set(re.findall(r'container:\s*([\w-]+)\s*/\s*inline-size', CSS))
    used = set(re.findall(r'@container\s+([a-z][\w-]*)\s*\(', CSS))
    assert used == {'cg-how', 'cg-expect', 'cg-teams', 'cg-notes', 'cg-seasons', 'cg-recap'} and used <= declared
    assert 'container: cg-recap / inline-size' in rule('.calgames-recap-main > .container')
    assert 'container: cg-how / inline-size' in rule('.calgames-how > .container')
    assert 'container: cg-expect / inline-size' in rule('.calgames-expect > .container')
    assert 'container: cg-teams / inline-size' in rule('.calgames-teams > .container')
    assert 'container: cg-notes / inline-size' in rule('.calgames-notes > .container')
    # the document names sit two across only while the two panels are stacked: under 95ch the engine cannot yet fit two
    # panels of 43ch (86ch of text, their padding, and the gap), so a panel beside its neighbor keeps one list
    assert 'grid-template-columns: minmax(0, 1fr)' in rule('ul.calgames-docs')
    assert 'repeat(auto-fit, minmax(min(100%, max(var(--tile-min), 40%)), 1fr))' in rule('ul.calgames-docs', '@container cg-teams (max-width: 95ch)')
    for vw in range(320, 2561, 20):
        s = screen(vw)
        if s['c'] <= 95 * s['ch']:
            assert columns(2, s['c'], 43 * s['ch'] + 2 * clamp(20, 0.024 * vw, 44) + 2, s['gap'], 2) == 1, vw
    # thresholds are in font units, so zoom and a large base font move them with the text
    for name, unit in re.findall(r'@container\s+([\w-]+)\s*\((?:min|max)-width:\s*[\d.]+([a-z]+)\)', CSS):
        assert unit in ('ch', 'rem'), (name, unit)


# ------------------------------------------------------------------------------------------------- rendered markup
ROW_CLASSES = {'tiles', 'grid', 'card-grid', 'social-grid', 'person-grid', 'stat-strip', 'gallery', 'sponsor-grid',
               'faq-grid', 'admin-grid'}


def _class_lists(html: str, needle: str) -> list[set[str]]:
    return [set(v.split()) for v in re.findall(r'class="([^"]*)"', html) if needle in v.split()]


@pytest.fixture
def overview_all_on(app):
    """The overview with the two bands that are off by default switched on: the steps and the hosting band."""
    set_block(app, 'calgames_show_how', 'on')
    set_block(app, 'calgames_host_show', 'on')
    return main_html(app.test_client().get('/calgames').get_data(as_text=True))


def test_overview_rows_are_engine_rows(overview_all_on):
    main = overview_all_on
    for name, extra in (('calgames-steps', set()), ('calgames-glance-grid', {'grid--min-sm'}), ('calgames-expect-grid', set()),
                        ('calgames-teams-split', {'grid--max-2'}), ('calgames-watch-row', set()),
                        ('calgames-host-lists', {'grid--max-2'}), ('calgames-recaps', {'grid--center'})):
        found = _class_lists(main, name)
        assert len(found) == 1, name
        assert 'grid' in found[0] and extra <= found[0], (name, found[0])
        assert 'split' not in found[0], name
    # the two panels are the row's direct children, each the target of a sub-brand bar link
    assert re.search(r'<div class="grid grid--max-2 calgames-teams-split">\s*<article class="calgames-panel" id="registration"', main)
    assert main.count('<li class="calgames-step">') == 4
    # the hosting band is one centered column: heading and sentence, the two lists as a tile row, then the button
    host = re.search(r'<section [^>]*id="host".*?</section>', main, re.S).group(0)
    assert 'split' not in host
    assert host.index('section-head--center') < host.index('calgames-host-lists') < host.index('calgames-host-actions')
    assert host.count('class="card card--flat calgames-host-card"') == 2


def test_staff_preview_of_the_hosting_band_is_an_engine_row_too(app, client):
    do_login(client)
    main = main_html(client.get('/calgames').get_data(as_text=True))
    assert 'staff-hint' in main and '<div class="grid grid--max-2 calgames-host-lists">' in main


@pytest.mark.parametrize('year, cards', [(2026, 4), (2025, 2)])
def test_recap_alliances_are_one_card_each_in_an_engine_row(client, year, cards):
    main = main_html(client.get(f'/calgames/{year}').get_data(as_text=True))
    row = re.search(r'<div class="grid calgames-recap-alliances">(.*?)\n    </div>', main, re.S)
    assert row, 'the alliances row'
    arts = re.findall(r'<article class="card [^"]*calgames-recap-alliance[^"]*">', row.group(1))
    assert len(arts) == cards, arts
    # every card lists its teams the same way (the large team list), so the cards of a row match
    assert row.group(1).count('<ol class="calgames-teams calgames-teams--lg">') == cards
    assert 'calgames-recap-semi-groups' not in main
    # the awards are a centered engine row
    awards = _class_lists(main, 'calgames-awards')
    assert awards and {'grid', 'grid--center', 'calgames-awards--grid'} <= awards[0]


def test_archive_awards_and_link_cards_are_engine_rows(client):
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    panels = _class_lists(main, 'calgames-awards--panel')
    assert panels and all('grid' in c for c in panels)
    links = re.search(r'<div class="grid grid--max-2 calgames-link-cards">(.*?)</div>\s*</div>', main, re.S)
    assert links and links.group(1).count('calgames-link-card"') == 2
    # the visually hidden heading is NOT a child of the row (the engine counts children to balance its rows)
    assert '<h2' not in links.group(1)
    assert main.index('<h2 class="visually-hidden">Results Elsewhere') < main.index('calgames-link-cards')


# ------------------------------------------------------------------------- R4: the columns each promise produces
def test_registration_and_rules_panels_sit_side_by_side_only_where_a_fact_fits_on_one_line():
    """The owner's kind of defect, on this page: at 900 to 1000px the two panels sat side by side and the 37ch fact
    "Slots follow the order registrations are complete." broke in a 218px column. A panel now promises 43ch."""
    row = rule('.calgames-teams-split')
    text = ch_of(row)
    assert text >= 43 and '--tile-chrome: calc(2 * clamp(20px, 2.4vw, 44px) + 2px)' in row
    def cols(vw):
        s = screen(vw)
        return columns(2, s['c'], text * s['ch'] + 2 * clamp(20, 0.024 * vw, 44) + 2, s['gap'], 2)
    assert [cols(vw) for vw in (390, 768, 900, 1000, 1100, 1280, 1440, 1920, 2560)] == [1, 1, 1, 1, 2, 2, 2, 2, 2]
    # a fact asks for the longest fact's width (never more than the panel's text column): beside its term while
    # that fits, under it (the whole line) otherwise
    assert 'flex-wrap: wrap' in rule('.calgames-reg-fact')
    basis = float(re.search(r'flex: 1 1 ([\d.]+)ch', rule('.calgames-reg-fact dd')).group(1))
    assert 40 <= basis <= text
    assert 'grid-template-columns' not in rule('.calgames-reg-fact')


def test_recap_alliance_cards_sit_in_equal_rows():
    row = rule('.calgames-recap-alliances')
    text = ch_of(row)
    def cols(n, vw):
        s = screen(vw)
        return columns(n, s['c'], text * s['ch'] + 2 * s['pad'] + 2, s['gap'], 4)
    # 2026 (four alliances): one column on a phone, two by two on tablets and desktops, four across on a 2560px monitor
    assert [cols(4, vw) for vw in (390, 768, 1000, 1280, 1440, 1920, 2560)] == [1, 2, 2, 2, 2, 2, 4]
    # 2025 (two alliances): side by side from tablets up
    assert [cols(2, vw) for vw in (390, 768, 1440, 2560)] == [1, 2, 2, 2]
    # one or two cards never stretch across a very wide band
    assert re.search(r'--tile-max: \d+ch', rule('.calgames-recap-alliances:has(> :last-child:nth-child(-n + 2))'))


def test_recap_awards_fill_equal_rows_and_five_share_a_row_on_a_large_monitor():
    base, grid = rule('dl.calgames-awards'), rule('dl.calgames-awards--grid')
    text = ch_of(base)
    assert '--tile-max-cols: 5' in grid and '--tile-chrome: calc(2 * var(--space-4) + 5px)' in grid
    def cols(n, vw):
        s = screen(vw)
        return columns(n, s['c'], text * s['ch'] + 37, s['gap'], 5)
    assert [cols(8, vw) for vw in (390, 768, 1280, 1440, 1920, 2560)] == [1, 2, 4, 4, 4, 4]      # 2026: eight awards
    assert [cols(5, vw) for vw in (390, 768, 1280, 1440, 1920, 2560)] == [1, 2, 3, 3, 5, 5]      # 2025: five awards


def test_watch_items_and_host_lists_hold_their_sentence_on_one_line_or_stack():
    watch = rule('ul.calgames-watch-row')
    assert '--tile-max-cols: 2' in watch and re.search(r'--tile-max: \d+ch', watch)
    text = ch_of(watch)
    def watch_cols(vw):
        s = screen(vw)
        return columns(2, s['c'], text * s['ch'] + 2 * 24 + clamp(44, 0.034 * vw, 64) + 16 + 2, s['gap'], 2)
    assert [watch_cols(vw) for vw in (390, 768, 1000, 1280, 1440, 2560)] == [1, 1, 1, 2, 2, 2]
    host = rule('.calgames-host-lists')
    text = ch_of(host)
    assert re.search(r'--tile-max: \d+ch', host)
    def host_cols(vw):
        s = screen(vw)
        return columns(2, s['c'], text * s['ch'] + 2 * s['pad'] + 28, s['gap'], 2)
    assert [host_cols(vw) for vw in (390, 768, 1100, 1440, 2560)] == [1, 1, 2, 2, 2]


def test_year_recap_facts_and_picture_split_by_the_container_not_the_viewport(client):
    """At 1000px the shared split (5fr / 7fr from a 900px viewport) gave the facts 367px, so every value broke beside
    its label while the picture took the rest. The recap split now follows its container: the facts keep 50ch and the
    picture at least 36ch, side by side from 90ch, stacked (a centered 16:9 strip) below that."""
    for year in (2026, 2025):
        main = main_html(client.get(f'/calgames/{year}').get_data(as_text=True))
        assert '<div class="split split--center calgames-recap-split">' in main
        assert 'split--5-7' not in main
    assert 'grid-template-columns: minmax(0, 1fr)' in rule('.split.calgames-recap-split')
    side = rule('.split.calgames-recap-split', '@container cg-recap (min-width: 90ch)')
    assert 'grid-template-columns: minmax(50ch, 5fr) minmax(0, 7fr)' in side
    stacked = rule('.calgames-recap-media .media-frame', '@container cg-recap (min-width: 56ch) and (max-width: 89.99ch)')
    assert 'aspect-ratio: var(--ratio-16-9)' in stacked
    # the facts, their 50ch, the gap, and a picture of at least 36ch fit wherever the query puts them side by side
    for vw in range(320, 2561, 10):
        s = screen(vw)
        if s['c'] >= 90 * s['ch']:
            assert s['c'] - 50 * s['ch'] - clamp(22, 0.034 * vw, 64) >= 36 * s['ch'], vw
    # the owner's screenshot width class: side by side at 1000px
    s = screen(1000)
    assert s['c'] >= 90 * s['ch']


def test_steps_and_expect_cards_tie_their_list_layout_to_the_single_column():
    """A tile's inner layout (the compact list row) and the column count read ONE container query, so a list-style
    card is never one of two columns and a centered card is never a lone wide row on a phone."""
    steps = rule('.calgames-steps')
    assert '--tile-max-cols: 2' in steps and ch_of(steps) == 18
    wide = '@container cg-how (min-width: 93ch)'
    narrow = '@container cg-how (max-width: 60ch)'
    assert '--tile-max-cols: 4' in rule('.calgames-steps', wide)
    assert '--tile-max-cols: 1' in rule('.calgames-steps', narrow)
    assert 'grid-template-columns: var(--head) minmax(0, 1fr)' in rule('.calgames-step', narrow)
    # the badge-to-badge dashes are drawn only where the steps (four or fewer) share one row
    assert rule('.calgames-steps:has(> :last-child:nth-child(-n + 4)) > .calgames-step:not(:last-child)::after', wide)
    # four steps of 18ch and their padding (plus their 1px borders) fit the container wherever it is 93ch wide
    # (default type, every width from 320 to 2560px)
    for vw in range(320, 2561):
        s = screen(vw)
        if s['c'] >= 93 * s['ch']:
            assert columns(4, s['c'], 18 * s['ch'] + 2 * s['pad'] + 2, s['gap'], 4) == 4, vw
    # a 1000px window (the owner's screenshot width class) gets one row of four, not two half-empty rows of two
    s = screen(1000)
    assert s['c'] >= 93 * s['ch'] and columns(4, s['c'], 18 * s['ch'] + 2 * s['pad'] + 2, s['gap'], 4) == 4
    for vw in range(320, 2561, 20):
        s = screen(vw)
        if s['c'] >= 93 * s['ch']:
            continue
        elif s['c'] > 60 * s['ch']:
            assert columns(4, s['c'], 18 * s['ch'] + 2 * s['pad'], s['gap'], 2) == 2, vw
    # the format cards: above 73ch two cards always fit, so the list layout and one column always go together
    expect = rule('.calgames-expect-grid')
    assert '--tile-max-cols: 1' in rule('.calgames-expect-grid', '@container cg-expect (max-width: 73ch)')
    for vw in range(320, 2561, 20):
        s = screen(vw)
        if s['c'] > 73 * s['ch']:
            assert columns(4, s['c'], ch_of(expect) * s['ch'] + 34, s['gap'], 4) >= 2, vw


def test_templates_keep_every_calgames_block_editable():
    """R5: the conversion changed classes and structure only. Every text of the converted bands is still a content
    block or list that staff edit (no literal copy was typed into a template)."""
    from app import content
    overview = (PAGES_DIR / 'calgames.html').read_text(encoding='utf-8')
    host = overview[overview.index('id="host">') + len('id="host">'):overview.index('{#- History teaser')]
    visible = re.sub(r'\{#.*?#\}|\{%.*?%\}|\{\{.*?\}\}|<[^>]+>', ' ', host, flags=re.S)
    assert not re.search(r'[A-Za-z]{3,}', visible), visible.split()
    for key in ('calgames_host_title', 'calgames_host_text', 'calgames_host_cta', 'calgames_host_provides', 'calgames_host_wrrf',
                'calgames_archive_h_semis', 'calgames_archive_planned'):
        assert key in content.BY_KEY, key
    assert json.dumps(content.default_list('calgames_host_provides'))       # still a list staff edit row by row
