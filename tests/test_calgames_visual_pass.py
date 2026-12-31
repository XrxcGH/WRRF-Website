"""CalGames pages: the fixes of the visual pass of 2026-11-12 (findings FV-CG-02 to FV-CG-26), pinned.

Static checks read public/assets/css/pages/calgames.css and the CalGames templates; rendered checks use a fresh
database through the test client. Each test names the finding it pins and would fail without that fix.
"""
from __future__ import annotations

import html as _html
import re
from pathlib import Path

import pytest

from page_support import set_list

ROOT = Path(__file__).resolve().parent.parent
RAW_CSS = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8')
CSS = re.sub(r'/\*.*?\*/', '', RAW_CSS, flags=re.S)
PAGES_DIR = ROOT / 'app' / 'templates' / 'pages'
PAGES = ['/calgames', '/calgames/2026', '/calgames/2025', '/calgames/archive']
EXTERNAL_ICON = '<path d="M14 5h5v5M19 5l-8 8M11 7H6v11h11v-5"/>'


def main_html(body: str) -> str:
    m = re.search(r'<main\b.*?</main>', body, re.S)
    assert m, 'no <main>'
    return m.group(0)


def rules(selector: str) -> list[str]:
    """The declarations of every rule whose selector list contains `selector` exactly (media blocks included)."""
    found = []
    for m in re.finditer(r'([^{};]+)\{([^{}]*)\}', CSS):
        sel = re.sub(r'^.*?@(?:media|supports)[^{]*$', '', m.group(1).strip())
        if selector in [s.strip() for s in sel.split(',')]:
            found.append(m.group(2))
    assert found, f'no rule for {selector}'
    return found


def block(at_rule: str, needle: str) -> str:
    """The text of the block that starts with exactly `at_rule` and contains `needle`."""
    for start in [m.start() for m in re.finditer(re.escape(at_rule + ' {'), CSS)]:
        depth, i = 0, CSS.index('{', start)
        for j in range(i, len(CSS)):
            depth += {'{': 1, '}': -1}.get(CSS[j], 0)
            if depth == 0:
                break
        if needle in CSS[i + 1:j]:
            return CSS[i + 1:j]
    raise AssertionError(f'{at_rule} holding {needle}')


# ------------------------------------------------------------------ FV-CG-02: the archive hero shows real seasons
def test_archive_hero_shows_real_season_pieces_never_an_invented_field():
    svg = (ROOT / 'public' / 'assets' / 'img' / 'art' / 'hero-archive.svg').read_text(encoding='utf-8')
    note = re.search(r'<!--(.*?)-->', svg, re.S).group(1)
    assert 'Each stop shows one FRC season' in note and 'never two seasons in one tile' in note
    seasons = re.findall(r'FRC (20\d\d) ', note)
    assert len(set(seasons)) >= 6, seasons
    for year in set(seasons):       # every stop is a season that has a badge drawn from its game manual
        assert (ROOT / 'public' / 'assets' / 'img' / 'art' / 'game' / f'game-{year}.svg').is_file(), year
    assert note.count('firstfrc.blob.core.windows.net') >= len(set(seasons))
    assert 'generic' not in note.lower() and 'centre circle' not in note.lower() and 'center circle' not in note.lower()


# ------------------------------------------------------------------ FV-CG-05: most wins, one set of tracks
def test_leader_names_share_one_content_sized_track():
    sub = block('@supports (grid-template-columns: subgrid)', 'calgames-leader')
    assert re.search(r'ol\.calgames-leader-list \{[^}]*grid-template-columns: fit-content\(24rem\) minmax\(4rem, 1fr\) auto', sub)
    assert re.search(r'\.calgames-leader \{[^}]*grid-column: 1 / -1;[^}]*grid-template-columns: subgrid', sub)
    assert '(min-width: 480px)' in sub          # phones keep the bar on its own row


# ------------------------------------------------------------------ FV-CG-06: tablet head with one picture
def test_tablet_head_with_one_picture_is_two_columns():
    tablet = block('@media (min-width: 600px) and (max-width: 899.98px)', '.calgames-head-aside')
    assert re.search(r'\.calgames-head-inner:has\(> \.calgames-head-aside > :only-child\) \{[^}]*grid-template-columns: '
                     r'minmax\(0, 1\.4fr\) minmax\(0, 1fr\);[^}]*align-items: center', tablet)
    assert re.search(r'\.calgames-head-aside:has\(> :only-child\) \{[^}]*grid-template-columns: minmax\(0, 1fr\)', tablet)
    for name in ('calgames-year.html', 'calgames-archive.html'):     # these heads hold exactly one child in the aside
        tpl = (PAGES_DIR / name).read_text(encoding='utf-8')
        aside = re.search(r'<div class="page-head-aside calgames-head-aside">(.*?)\n    </div>', tpl, re.S).group(1)
        assert len(re.findall(r'^      <(?:div|article)\b', aside, re.M)) == 1, name


# ------------------------------------------------------------------ FV-CG-07 and FV-CG-26: split pictures
def test_tablet_splits_keep_short_text_beside_its_picture_and_the_recap_picture_is_a_strip():
    tablet = block('@media (min-width: 600px) and (max-width: 899.98px)', '.calgames-about .split')
    assert re.search(r'\.calgames-about \.split \{[^}]*grid-template-columns: minmax\(0, 7fr\) minmax\(0, 5fr\)', tablet)
    assert re.search(r'\.calgames-volunteer \.split \{[^}]*grid-template-columns: minmax\(0, 5fr\) minmax\(0, 7fr\)', tablet)
    assert re.search(r'\.calgames-volunteer \.split > :first-child \{[^}]*order: 2', tablet)
    assert re.search(r'\.calgames-recap-media \.media-frame \{[^}]*aspect-ratio: var\(--ratio-16-9\)', tablet)


def test_widest_monitors_fill_the_picture_track_of_the_first_split():
    wide = block('@media (min-width: 2400px)', '.calgames-about')
    assert re.search(r'\.calgames-about-media \{[^}]*max-width: 100%;[^}]*justify-self: stretch', wide)
    assert re.search(r'\.calgames-about \.split \{[^}]*grid-template-columns: minmax\(0, 1fr\) minmax\(0, 1fr\)', wide)


# ------------------------------------------------------------------ FV-CG-08: the results band uses the container
def test_recap_results_run_to_the_page_container():
    for sel in ('.calgames-recap-alliances', '.calgames-recap-awards', '.calgames-recap-results .calgames-results'):
        assert 'max-width' not in rules(sel)[0], sel
    assert '1180px' not in ' '.join(re.findall(r'[^{}]*calgames-recap[^{}]*\{[^{}]*\}', CSS))
    # The fluid tile package (owner: "dynamic widths, flexible number of columns") replaces the 1920px three-track row
    # (1fr 1fr 1.3fr) this test pinned: the alliances are a tile row on the shared engine, one card per alliance, so
    # the columns follow the band's container at every width (four across on large monitors, two by two, one column).
    tpl = (PAGES_DIR / 'calgames-year.html').read_text(encoding='utf-8')
    assert '<div class="grid calgames-recap-alliances">' in tpl
    row = rules('.calgames-recap-alliances')[0]
    assert re.search(r'--tile-text: \d+ch', row) and 'grid-template-columns' not in row
    assert not re.search(r'@media[^{]*\{\s*\.calgames-recap-alliances', CSS), 'no viewport breakpoint sets the columns'


# ------------------------------------------------------------------ FV-CG-09: language help on every page
@pytest.mark.parametrize('path', PAGES)
def test_every_calgames_page_ends_with_the_language_help_line(client, path):
    body = client.get(path).get_data(as_text=True)
    assert body.count('language-help-line') == 1, path
    assert f'page={path.replace("/", "%2F")}' in body or f'page={path}' in body, path


# ------------------------------------------------------------------ FV-CG-10: only real controls look like controls
def test_a_document_without_a_link_is_a_plain_line_and_one_with_a_link_is_a_tile(client, app):
    from app import content
    set_list(app, 'calgames_packet', [{**r, 'url': ''} for r in content.default_list('calgames_packet')])
    main = main_html(client.get('/calgames').get_data(as_text=True))
    docs = re.search(r'<ul class="calgames-docs".*?</ul>', main, re.S).group(0)
    assert docs.count('<li class="calgames-doc">') == 4 and 'is-posted' not in docs
    assert 'calgames-doc-action' not in docs and '<a ' not in docs     # no empty action slot, nothing that links
    plain = rules('.calgames-doc')[0]
    for prop in ('border', 'background', 'box-shadow', 'padding', 'transition'):
        assert not re.search(rf'(?<![-\w]){prop}', plain), prop
    posted = rules('.calgames-doc.is-posted')[0]
    assert 'border: 1px solid var(--hairline)' in posted and 'background: var(--white)' in posted
    rows = [{**r, 'url': ''} for r in content.default_list('calgames_packet')]
    rows[0]['url'] = 'https://calgames.org/rules.pdf'
    set_list(app, 'calgames_packet', rows)
    main = main_html(client.get('/calgames').get_data(as_text=True))
    docs = re.search(r'<ul class="calgames-docs".*?</ul>', main, re.S).group(0)
    assert docs.count('class="calgames-doc is-posted"') == 1 and docs.count('<li class="calgames-doc">') == 3
    link = re.search(r'<span class="calgames-doc-action"><a [^>]*href="https://calgames.org/rules.pdf"[^>]*>.*?</a>', docs, re.S)
    assert link and EXTERNAL_ICON in link.group(0)


# ------------------------------------------------------------------ FV-CG-11 and FV-CG-21: the archive filter bar
def test_filter_reset_keeps_its_place_and_the_empty_state_is_the_shared_centred_one(client):
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    meta = re.search(r'<div class="calgames-filter-meta">(.*?)</div>', main, re.S).group(1)
    assert 'data-filter-count="#cg-years"' in meta and 'aria-live="polite"' in meta
    assert re.search(r'<button type="button" class="linklike calgames-filter-reset" data-filter-reset="#cg-years" hidden>', meta)
    hidden = ' '.join(rules('.calgames-filter-reset[hidden]'))
    assert 'visibility: hidden' in hidden and 'display: inline-block !important' in hidden
    reset = rules('.calgames-filter-reset')[0]
    assert 'font-size: var(--fs-sm)' in reset and 'font-weight: 700' not in reset and 'min-height: 44px' in reset
    assert 'flex-direction: row-reverse' in rules('.calgames-filter-meta')[0]
    # the empty state is rendered once, in the template: main.js must not add its own one-off beside it
    table = re.search(r'<table class="table calgames-table"[^>]*>', main).group(0)
    assert 'data-empty-text' not in table and 'data-reset-text' not in table
    empty = re.search(r'<div class="empty calgames-empty" data-filter-empty>(.*?)</div>', main, re.S).group(1)
    # the line names what to try next ("No year matches that search." until the quality pass of 2026-11-29)
    assert '<p class="empty-title">Try another search: a year, venue, game, team, or award.</p>' in empty
    assert re.search(r'<button type="button" class="btn btn--outline-purple btn--sm" data-filter-reset="#cg-years" hidden>'
                     r'Show every year</button>', empty)
    assert main.index('calgames-table-wrap') < main.index('calgames-empty') < main.index('calgames-archive-more')
    box = rules('.calgames-empty')[0]
    assert 'display: none' in box and 'align-items: center' in box and 'text-align: center' in box
    gone = '.js .calgames-table-wrap:not(:has(tbody > tr:not(.is-filtered-out)))'
    assert 'display: none' in rules(gone)[0]                           # the table and its sort buttons step aside
    assert 'display: flex' in rules(gone + ' + .calgames-empty')[0]
    assert 'visibility: hidden' in rules('.js .calgames-archive-list:has(.calgames-table tbody):not(:has(.calgames-table '
                                         'tbody > tr:not(.is-filtered-out))) .calgames-filter-reset')[0]


def test_stacked_sort_buttons_are_labelled_and_the_one_in_use_is_filled(client):
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    assert '<tr data-sort-label="Sort by">' in main
    stacked = block('@media (max-width: 1023.98px)', '.calgames-table .th-sort')
    assert re.search(r'thead tr\[data-sort-label\]::before \{[^}]*content: attr\(data-sort-label\)', stacked)
    assert re.search(r'\.calgames-table thead th:is\(\[aria-sort="ascending"\], \[aria-sort="descending"\]\) \.th-sort \{'
                     r'[^}]*background: var\(--purple\);[^}]*color: var\(--white\)', stacked)
    from app import content
    assert content.DEFAULTS['calgames_archive_sort_label'] == 'Sort by'


def test_small_phone_filter_hint_and_chips_fit_one_line():
    small = block('@media (max-width: 389.98px)', '.calgames-filter')
    assert re.search(r'input::placeholder \{[^}]*font-size: var\(--fs-sm\)', small)
    assert re.search(r'input:placeholder-shown::-webkit-search-cancel-button \{[^}]*display: none', small)
    tiny = block('@media (max-width: 359.98px)', '.calgames-filter')
    assert re.search(r'\.calgames-filter \.chip-filter \{[^}]*padding-inline: var\(--space-2\)', tiny)


def test_show_every_year_also_puts_the_venue_list_back(client):
    """Found while checking FV-CG-11: "Show every year" cleared the search word and the decade chips but left the
    venue list naming a venue, so the bar showed a filter that was off (19 of 19 shown beside "Lynbrook High School")."""
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    group = re.search(r'<div class="field calgames-filter-venue" data-filter-group="#cg-years" data-filter-attr="venue">'
                      r'(.*?)</div>', main, re.S).group(1)
    assert '<select id="cg-venue" data-filter-select>' in group       # the list sits inside its filter group
    assert re.search(r'<option value="">Every venue</option>', group)  # and its first choice is the "every" value
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    reset = re.search(r'function reset\(sel\) \{(.*?)\n    \}', js, re.S).group(1)
    assert "$$('select[data-filter-select]', group).forEach(function (list) { list.value = ''; });" in reset
    assert reset.index('data-filter-select') < reset.index('apply(sel)')


def test_panel_alliances_and_semifinal_groups_share_two_tracks():
    """At 1024px three 16rem tracks fitted the panel: the finalist alliance started at 382px and the second semifinal
    group under it at 529px. Both grids now hold two tracks at most, so the two rows line up at every width."""
    # the track minimum is the row's own text column now (--tile-min, in ch: it follows the panel's type), where it was
    # 16rem; the two-track ceiling (a track is at least 40% of the panel) is unchanged
    track = 'grid-template-columns: repeat(auto-fit, minmax(min(100%, max(var(--tile-min), 40%)), 1fr))'
    assert track in rules('.calgames-alliances')[0]
    assert track in rules('.calgames-semi-groups')[0]
    assert '--tile-min: var(--tile-text)' in rules('.calgames-alliances')[0]
    assert re.search(r'--tile-text: \d+ch', rules('.calgames-alliances')[1])
    assert re.search(r'--tile-text: \d+ch', rules('.calgames-semi-groups')[1])


def test_canceled_year_keeps_its_planned_dates_together(client):
    """Measured at 768 and 900px: the 2024 note ended on "to 13, 2024." (138px) and on "2024." alone (56px of a 770px
    line). Tile rule R3 replaces the first fix (the whole sentence as one inline-block, balanced), because a sentence
    that moves down as a block is an early wrap: the line before it ends while its first words still fit. The sentence
    is plain running text now, and only the date range is kept together, so the note still never ends on "2024."."""
    dates = rules('.calgames-cancel-dates')[0]
    assert 'inline-block' not in dates and 'text-wrap' not in dates
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    assert re.search(r'<span class="calgames-cancel-dates"><time datetime="2024-10-11">Planned for '
                     r'<span class="nowrap">October 11 to 13, 2024</span></time>\.</span>', main)
    assert '&lt;span' not in main


# ------------------------------------------------------------------ FV-CG-12: one layout for every team row
def test_team_name_and_role_share_one_text_run(client):
    main = main_html(client.get('/calgames/2026').get_data(as_text=True))
    row = re.search(r'<li><span class="calgames-team-num">4990</span>.*?</li>', main, re.S).group(0)
    assert re.search(r'<span class="calgames-team-main"><span class="calgames-team-name">Basement Bots</span> '
                     r'<span class="calgames-team-role">Second pick</span></span>', row)
    run = rules('.calgames-teams > li > .calgames-team-main')[0]
    assert 'min-width: 0' in run and 'text-wrap: wrap' in run          # greedy: the whole name first, then the role
    role = rules('.calgames-team-role')[0]
    assert 'white-space: nowrap' in role and 'flex: none' not in role and 'margin' not in role
    # a team with no name and no role has no empty run
    tpl = (PAGES_DIR / '_calgames_parts.html').read_text(encoding='utf-8')
    assert '{% if t.name or t.role %} <span class="calgames-team-main">' in tpl


# ------------------------------------------------------------------ FV-CG-13: the linked year is a 44px target
def test_stacked_year_link_is_a_44px_touch_target(client):
    stacked = block('@media (max-width: 1023.98px)', '.calgames-table-year a')
    link = re.search(r'\.calgames-table-year a \{([^}]*)\}', stacked).group(1)
    assert 'min-block-size: 44px' in link and 'min-inline-size: 44px' in link and 'display: inline-flex' in link
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    assert len(re.findall(r'<span class="calgames-table-year"><a href="/calgames/20\d\d">', main)) == 2
    # a touch screen wide enough for the table (a tablet held sideways, 1024px and up): the year link measured 35 by
    # 19px and the sort buttons 28px tall; both are 44px there, and the head cells stretch so the purple bar stays whole
    touch = block('@media (min-width: 1024px) and (pointer: coarse)', '.calgames-table-year a')
    link = re.search(r'\.calgames-table-year a \{([^}]*)\}', touch).group(1)
    assert 'min-block-size: 44px' in link and 'min-inline-size: 44px' in link
    assert 'margin-block: calc(-1 * var(--space-3))' in link          # the row keeps its height
    assert re.search(r'\.calgames-table thead \.th-sort \{[^}]*min-height: 44px', touch)
    assert re.search(r'\.calgames-table thead tr \{[^}]*align-items: stretch', touch)


# ------------------------------------------------------------------ FV-CG-14: one mark for links that leave the site
@pytest.mark.parametrize('path', PAGES)
def test_every_link_that_leaves_the_site_carries_the_external_icon_and_no_arrow(client, app, path):
    from app import content
    rows = content.default_list('calgames_packet')
    rows[0]['url'] = 'https://calgames.org/rules.pdf'
    set_list(app, 'calgames_packet', rows)
    main = main_html(client.get(path).get_data(as_text=True))
    links = re.findall(r'<a\b([^>]*)href="(https?://[^"]+)"([^>]*)>(.*?)</a>', main, re.S)
    if path != '/calgames/archive':
        assert links, path
    for before, href, after, inner in links:
        attrs = before + after
        assert 'btn--arrow' not in attrs and 'link-arrow' not in attrs, (path, href)
        assert EXTERNAL_ICON in inner, (path, href)
        assert '<span class="visually-hidden"> (external site)</span>' in inner, (path, href)
        assert 'rel="noopener"' in attrs, (path, href)
    # and a link inside the site never carries the external icon
    for attrs, inner in re.findall(r'<a\b([^>]*href="[/#][^"]*"[^>]*)>(.*?)</a>', main, re.S):
        assert EXTERNAL_ICON not in inner, (path, attrs)


def test_results_button_and_archive_link_cards_use_the_external_mark(client):
    main = main_html(client.get('/calgames/2025').get_data(as_text=True))
    actions = re.search(r'<div class="btn-row calgames-results-actions">(.*?)</div>', main, re.S).group(1)
    assert actions.count(EXTERNAL_ICON) == 2 and 'btn--arrow' not in actions       # The Blue Alliance and FRC Events
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    cards = re.findall(r'<article class="card card--compact calgames-link-card">.*?</article>', main, re.S)
    assert len(cards) == 2
    for card in cards:
        assert EXTERNAL_ICON in card and 'link-arrow' not in card


def test_the_link_helpers_pick_the_mark_from_the_address(app):
    from flask import render_template_string
    src = ('{% import "pages/_calgames_parts.html" as cg with context %}'
           '[{{ cg.arrow(u) }}][{{ cg.arrow(u, "link-arrow") }}][{{ cg.ext_mark(u) }}]')
    with app.test_request_context('/calgames'):
        inside = render_template_string(src, u='/calgames/2026')
        anchor = render_template_string(src, u='#watch')
        outside = render_template_string(src, u='https://www.thebluealliance.com/event/2026cacg')
        shouting = render_template_string(src, u='HTTPS://EXAMPLE.ORG/')
        empty = render_template_string(src, u='')
    assert inside == anchor == empty == '[btn--arrow][link-arrow][]'
    for out in (outside, shouting):
        assert out.startswith('[][][') and EXTERNAL_ICON in out and '(external site)' in out


# ------------------------------------------------------------------ FV-CG-16: copy
def test_copy_fixes_and_their_superseded_values(client):
    from app import content
    d, sup = content.DEFAULTS, content.SUPERSEDED
    assert d['calgames_registration_facts_note'] == 'As of CalGames 2026; 2027 to be confirmed.'
    assert 'As at CalGames 2026; 2027 to be confirmed.' in sup['calgames_registration_facts_note']
    assert d['calgames_announcement'] == 'CalGames 2026 was held October 16 to 18, 2026, at Woodside High School.'
    assert 'CalGames 2026 was held October 16 to 18, 2026 at Woodside High School.' in sup['calgames_announcement']
    assert d['calgames_recap_stat_edition_note'] == 'Including this one'
    assert 'This one counted' in sup['calgames_recap_stat_edition_note']
    assert len(sup['calgames_about']) >= 4          # the key was typed twice; both lists count now
    main = _html.unescape(main_html(client.get('/calgames/2025').get_data(as_text=True)))
    assert 'Eight-alliance double elimination, then best of three finals' in main and 'Eight alliance ' not in main
    assert 'Including this one' in main
    body = _html.unescape(client.get('/calgames').get_data(as_text=True))
    assert 'As of CalGames 2026' in body and 'As at' not in body and '2026, at Woodside High School.' in body


# ------------------------------------------------------------------ FV-CG-18, 19, 20: overview cards and strip
def test_expect_cards_stay_two_by_two_until_four_fit_and_notes_use_the_card():
    # two by two until four cards hold the longest title AND the longest note on one line: measured, the notes need
    # 254 to 336px plus 34px of card edge, the cards are 313 to 342px wide from 1400 to 1919px (one to three notes
    # broke in two there, the rest did not) and 399px from 1920px.
    # The fluid tile package replaces the viewport rule this test pinned (--cap: 2 from 1280 to 1919px) with the same
    # promise stated once, for the container: a card's minimum is the longest note (31ch) plus the note's 16px insets,
    # so four cards sit side by side only where four such cards fit, at any viewport, zoom, or type size.
    assert '--cap' not in CSS and '--cols' not in CSS
    row = rules('.calgames-expect-grid')[0]
    assert '--tile-text: 31ch' in row and '--tile-chrome: calc(2 * var(--space-4) + 2px)' in row
    assert not re.search(r'@media[^{]*\{\s*\.calgames-expect-grid', CSS), 'no viewport breakpoint sets the columns'
    # default type sizes: 2 x 2 in a 1320px container at 1440px, four across in the 1680px container at 1920px
    def columns(container, font, gap):
        tile = 31 * 0.566 * font + 34
        return max(k for k in (1, 2, 4) if k * tile + (k - 1) * gap <= container)       # four tiles: never 3 + 1
    assert columns(1320, 18.43, 23.04) == 2 and columns(1680, 19.78, 28) == 4 and columns(707, 16.55, 14) == 2
    # the compact list layout of a narrow container and the single column go together (one container query)
    narrow = block('@container cg-expect (max-width: 73ch)', '.calgames-expect-grid')
    assert re.search(r'\.calgames-expect-grid \{ --tile-max-cols: 1; \}', narrow)
    assert re.search(r'\.calgames-expect-card \{[^}]*grid-template-columns: auto minmax\(0, 1fr\)', narrow)
    assert 'container: cg-expect / inline-size' in rules('.calgames-expect > .container')[0]
    note = rules('.calgames-expect-card > p:last-child')[0]
    assert 'margin-inline: calc(var(--space-4) - var(--pad-card))' in note


def test_panel_buttons_follow_their_content():
    row = ' '.join(rules('.calgames-panel > .btn-row'))
    assert 'margin-block-start: auto' not in row and 'padding-block-start: var(--space-5)' in row
    # the document lines share the spare height of the shorter panel, so no empty block opens above or below its button
    docs = rules('.calgames-panel > ul.calgames-docs')[0]
    assert 'flex: 1 1 auto' in docs and 'align-content: space-between' in docs


def test_notice_takes_the_room_the_first_fact_leaves():
    # The same two rules, read from the band's container instead of the viewport (fluid tile package: a layout never
    # follows a viewport breakpoint): side by side from 94ch (it was 900px, where the first fact's sentence broke in
    # two in its half), and from 150ch (the 1680px container of a 1920px screen) the strip shrinks to its two facts
    # and sits in the middle (no 300 to 640px of empty card at the end of the notice).
    assert 'container: cg-notes / inline-size' in rules('.calgames-notes > .container')[0]
    side = block('@container cg-notes (min-width: 94ch)', '.calgames-notes-strip')
    assert re.search(r'\.calgames-notes-strip \{ grid-template-columns: fit-content\(50%\) minmax\(0, 1fr\); \}', side)
    assert re.search(r'\.calgames-note \+ \.calgames-note \{[^}]*border-inline-start: 1px solid var\(--hairline\)', side)
    assert re.search(r'@container cg-notes \(min-width: 150ch\) \{ \.calgames-notes-strip \{ inline-size: fit-content; '
                     r'max-inline-size: 100%; margin-inline: auto; \} \}', CSS)
    assert not re.search(r'@media[^{]*\{\s*\.calgames-note', CSS)
    # the base rule (one column, the notice under the first fact with a rule between) stands before the query
    assert CSS.index('.calgames-note + .calgames-note { border-block-start: 1px solid') < CSS.index('@container cg-notes (min-width: 94ch)')


# ------------------------------------------------------------------ FV-CG-22: awards
def test_recap_awards_centre_a_short_last_row():
    # The fluid tile package replaces the page's own column engine (--cg-cols set by five viewport breakpoints) with
    # the shared one: the awards are a centered tile row, so a short last row still sits in the middle with every card
    # the same width, and five awards still share one row on a large monitor (ceiling 5). A lone last award at two
    # columns keeps the column width and sits in the middle (lead's decision, repair round 2: never stretched).
    parts = (PAGES_DIR / '_calgames_parts.html').read_text(encoding='utf-8')
    assert '<dl class="calgames-awards grid{% if cls %} {{ cls }}{% endif %}">' in parts
    year = (PAGES_DIR / 'calgames-year.html').read_text(encoding='utf-8')
    assert "cg.awards(row.awards, 'grid--center calgames-awards--grid')" in year
    assert '--cg-cols' not in CSS
    base = rules('dl.calgames-awards')[0]
    assert re.search(r'--tile-text: \d+ch', base) and 'grid-template-columns' not in base and 'display' not in base
    grid = ' '.join(rules('dl.calgames-awards--grid'))
    assert '--tile-max-cols: 5' in grid
    assert not re.search(r'@media[^{]*\{\s*dl\.calgames-awards', CSS), 'no viewport breakpoint sets the columns'
    shared = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
    assert re.search(r'\.tiles--center, \.grid--center, \.person-grid \{ justify-content: center; \}', shared)


# ------------------------------------------------------------------ FV-CG-23: season tiles in balanced rows
def test_season_tiles_spread_over_balanced_rows(client):
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    # data-stagger: the tiles arrive row by row as the strip scrolls into view (tests/test_calgames_quality_pass.py)
    assert '<ol class="calgames-seasons" role="list" style="--n: 19" data-stagger>' in main
    sup = block('@supports (width: calc(round(up, 1.5, 1) * 1px)) and (width: calc(mod(7, 3) * 1px))', 'ol.calgames-seasons')
    assert '--rows: round(up, var(--n, 19) / var(--fit), 1)' in sup and '--per: round(up, var(--n, 19) / var(--rows), 1)' in sup
    assert 'justify-content: center' in sup
    # The fluid tile package replaces the seven viewport breakpoints this test pinned (720px: 4 ... 2400px: 12) with
    # container queries on the strip's own box, in rem like the tile minimum: the count per row follows the room the
    # strip has. The numbers are the same ones (the breakpoints had been worked out from these container widths).
    assert 'container: cg-seasons / inline-size' in rules('.calgames-seasons-nav')[0]
    assert not re.search(r'@media \(min-width: \d+px\) \{ ol\.calgames-seasons \{ --fit', CSS)
    fits = dict((float(w), int(n)) for w, n in re.findall(r'@container cg-seasons \(min-width: ([\d.]+)rem\) \{ ol\.calgames-seasons \{ --fit: (\d+); \} \}', sup))
    assert sorted(fits.values()) == [4, 5, 6, 7, 8, 10, 12]
    # every --fit really fits, and is taken as soon as it does: N tiles of 9.75rem and their 0.5rem gaps
    for rem, fit in fits.items():
        assert rem == fit * 9.75 + (fit - 1) * 0.5, (rem, fit)

    def per_row(n, fit):
        rows = -(-n // fit)
        return -(-n // rows)
    # 19 seasons: 7 + 7 + 5 at 1280 and 1440 (never 8 + 8 + 3), 10 + 9 on large monitors (never 12 + 7)
    assert per_row(19, 7) == 7 and per_row(19, 8) == 7 and per_row(19, 10) == 10 and per_row(19, 12) == 10
    # the containers of the usual screens still get the counts they had: 1178px at 1280, 1320px at 1440, 1680px at
    # 1920, 2080px at 2560 (16px to the rem)
    def fit_in(px):
        return max([n for rem, n in fits.items() if px / 16 >= rem] or [3])
    assert [fit_in(px) for px in (552, 662.4, 828, 1178, 1320, 1680, 2080)] == [3, 4, 5, 7, 8, 10, 12]
    # no season is left alone on the last row (19 seasons three across were 3 x 6 + 1): when the count leaves exactly
    # one over, the last (per row + 1) tiles sit one fewer per row, as on every tile row of the site
    assert '--left: mod(var(--n, 19), var(--per))' in sup
    assert '--lone: calc(1 - min(1, max(var(--left) - 1, 1 - var(--left))))' in sup
    assert re.search(r'\.calgames-season \{ --row: var\(--per\); flex: 0 0 calc\(\(100% - \(var\(--row\) - 1\) \* var\(--space-2\)\) / var\(--row\) - 0\.1px\)', sup)
    assert re.search(r'\.calgames-season:nth-last-child\(-n \+ 4\) \{ --row: calc\(var\(--per\) - var\(--lone\)\); \}', sup)
    for k in range(5, 14):          # the k-th tile from the end steps down only when a row holds at least k - 1 tiles
        assert f'.calgames-season:nth-last-child({k}) {{ --row: calc(var(--per) - var(--lone) * min(1, max(0, var(--per) - {k - 2}))); }}' in sup, k

    def last_rows(n, fit):          # the rule above, replayed: the lengths of the rows it produces
        per = per_row(n, fit)
        if n % per != 1 or n <= per:
            return [per] * (n // per) + ([n % per] if n % per else [])
        return [per] * ((n - per - 1) // per) + [per - 1, 2]
    assert last_rows(19, 3) == [3, 3, 3, 3, 3, 2, 2] and last_rows(19, 8) == [7, 7, 5] and last_rows(21, 5) == [5, 5, 5, 4, 2]
    for n in range(2, 41):
        for fit in (3, 4, 5, 6, 7, 8, 10, 12):
            rows = last_rows(n, fit)
            assert sum(rows) == n and (len(rows) == 1 or rows[-1] >= 2), (n, fit, rows)


# ------------------------------------------------------------------ FV-CG-24 and FV-CG-25: panel facts, line breaks
def test_panel_facts_are_one_grid():
    facts = rules('dl.calgames-more-facts')[0]
    assert 'grid-template-columns: max-content minmax(0, 1fr)' in facts
    assert 'display: contents' in rules('.calgames-more-facts > div')[0]


@pytest.mark.parametrize('year', [2026, 2025])
def test_results_site_name_never_breaks_across_lines(client, year):
    body = client.get(f'/calgames/{year}').get_data(as_text=True)
    assert 'Every match and ranking, on <span class="nowrap">The Blue Alliance</span>.' in body
    assert '&lt;span' not in body
    # the note of an archive link card is tile text: greedy lines, no balance (tile rule R3 replaces the old pin)
    assert 'text-wrap' not in rules('.calgames-link-card p')[0]
