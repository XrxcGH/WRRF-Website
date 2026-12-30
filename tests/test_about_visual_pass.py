"""About, Board, and Interns: regressions for the Fable 5.2 visual pass (findings about-01 to about-29).

Static checks read public/assets/css/pages/about.css; rendered checks go through the test client. Each test names the
finding it holds. Measured values (widths, gaps) live in the round report; these tests pin the rule that produced them.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')
GAME_ART = ('hero-calgames', 'motif-field', 'card-2', 'hero-archive', 'hero-season')   # field and game pictures


def html_of(client, path):
    r = client.get(path)
    assert r.status_code == 200, path
    return r.get_data(as_text=True)


def main_of(html):
    return re.search(r'<main\b[^>]*>(.*?)</main>', html, re.S).group(1)


def section(html, anchor):
    m = re.search(r'<section\b[^>]*\bid="%s"[^>]*>.*?</section>' % re.escape(anchor), html, re.S)
    assert m, anchor
    return m.group(0)


def media_blocks(min_or_max):
    """The bodies of every @media block whose condition contains `min_or_max` (flat rules only, one level deep)."""
    return ' '.join(m.group(1) for m in re.finditer(r'@media[^{]*%s[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}' % re.escape(min_or_max), CSS))


# ------------------------------------------------------------------ about-01, about-06: no empty strip beside the art
def test_story_and_perks_art_fill_their_column_and_match_the_text_height():
    wide = media_blocks('min-width: 900px')
    assert re.search(r'\.about-story-art, \.about-perks-art \{[^}]*align-self: stretch[^}]*contain: size', wide)
    assert re.search(r'\.about-story-art > \.media-frame, \.about-perks-art > \.media-frame \{[^}]*flex: 1; width: 100%', wide)
    assert 'width: min(100%, 440px)' not in CSS            # about-06: the 440px cap pushed the art to the far edge
    assert '.about-perks-art { justify-items: end; }' not in CSS


def test_story_text_takes_the_narrow_side_on_wide_screens(client):
    html = section(html_of(client, '/about'), 'story')
    assert 'class="split split--even split--center about-story-split"' in html and 'class="about-story-text"' in html
    assert re.search(r'@media \(min-width: 1200px\) \{ \.about-story-split \{ grid-template-columns: minmax\(0, 5fr\) minmax\(0, 7fr\); \} \}', CSS)
    # large monitors: heading, timeline, and picture in three columns. The heading column is sized for a two-line
    # heading (3fr of the row was 388px at 1920 and broke "From a team consortium" after "team": three lines) and the
    # timeline column for its longest entry, capped so a long staff sentence wraps instead of pushing the picture out.
    wide = media_blocks('min-width: 1600px')
    assert '.about-story-split { grid-template-columns: auto minmax(max-content, 1fr) minmax(0, 1.4fr); }' in wide
    assert '.about-story-split > .about-story-text { display: contents; }' in wide
    assert '.about-story-text > .section-head h2 { max-inline-size: 11em; }' in wide
    assert re.search(r'\.about-story-text > \.about-timeline \{[^}]*max-inline-size: 36rem', wide)


# ------------------------------------------------------------------ about-02: the page head picture below 900px
def test_page_head_art_is_beside_the_text_on_tablets_and_edge_to_edge_on_phones():
    assert re.search(r'@media \(min-width: 640px\) and \(max-width: 899\.98px\) \{[^}]*'
                     r'\.about-head \.page-head-inner:has\(> \.page-head-aside\) \{ grid-template-columns: minmax\(0, 1\.2fr\) minmax\(0, 1fr\); \}', CSS)
    phone = media_blocks('max-width: 639.98px')
    # both margins auto: the shared page-head rule sets an auto start margin, which pushed the art to the right edge
    assert re.search(r'\.about-head-aside \.media \{[^}]*max-width: none[^}]*margin-inline: auto', phone)
    assert 'max-width: 340px' not in CSS


# ------------------------------------------------------------------ about-03, about-04: draft policies, one to three columns
def test_draft_policy_list_is_sized_from_its_own_column_and_never_four_across():
    assert '.about-policy-col { container-type: inline-size; }' in CSS
    assert 'auto-fill' not in CSS                              # auto-fill gave one column at 1024 and four at 2560
    assert re.search(r'@container \(min-width: 30rem\) \{ \.about-policy-list--drafts \{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); \} \}', CSS)
    assert re.search(r'@container \(min-width: 56rem\) \{ \.about-policy-list--drafts \{ grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); \} \}', CSS)
    assert not re.search(r'about-policy-list--drafts \{[^}]*repeat\((?:[4-9]|auto)', CSS)


# ------------------------------------------------------------------ about-05: balanced number tiles
def test_number_tiles_use_the_shared_treatment_and_match_each_other(client):
    html = section(html_of(client, '/about'), 'numbers')
    assert 'class="grid grid--min-sm stats stats--band about-stats"' in html
    # no page CSS restyles the shared stat tiles (the one rule left only balances a wrapped label)
    assert '.about-stats .stat {' not in CSS and '.about-stats .stat-number' not in CSS and '.about-stats .stat-note' not in CSS
    from app import content
    notes = [bool((r.get('note') or '').strip()) for r in content.LISTS['about_stats']]
    assert all(notes) or not any(notes), 'a row of equal-height tiles: every tile has a note or none has'
    assert html.count('class="stat-note') in (0, len(notes))


# ------------------------------------------------------------------ about-07, about-08: a stable roster row
def test_an_open_bio_never_moves_its_row_mates():
    assert not re.search(r'\.about-people:has\(\.about-bio\[open\]\) \{ align-items', CSS)   # the switch that made rows ragged
    wide = media_blocks('min-width: 640px')
    assert '.about-people .about-bio { margin-block: auto 0; }' in wide        # toggles share the bottom edge (about-08)
    assert re.search(r'\.about-people \.about-bio\[open\] \.person-bio \{ position: absolute; inset-block-start: 100%', wide)
    assert re.search(r'\.about-people \.about-person:has\(\.about-bio\[open\]\) \{ z-index: 3', wide)
    assert '.about-roster { z-index: 1; }' in CSS                              # a bio on the last row is not covered
    assert '@media (prefers-reduced-motion: reduce) { .about-people .about-bio[open] .person-bio { animation: none; } }' in CSS


def test_phone_bio_uses_the_card_width_under_the_photo():
    # the shared .person-bio is width: 100% (styles.css); with a fixed width the negative start margin only shifts the
    # text left and leaves the space beside it empty (166px of text in a 256px card at 320px)
    phone = media_blocks('max-width: 639.98px')
    assert '.about-person .about-bio .person-bio { margin-inline-start: calc(-72px - var(--space-4)); }' in phone
    assert '.about-person .about-bio .person-bio { width: auto; max-width: none; }' in phone


def test_grid_bios_open_one_at_a_time_and_a_lead_bio_stays_in_the_flow(client):
    html = main_of(html_of(client, '/board'))
    leads = html.split('class="person-grid', 1)[0]
    grid = html.split('class="person-grid', 1)[1]
    assert '<details class="about-bio" open>' in leads and 'name="about-bio"' not in leads
    assert '<details class="about-bio" name="about-bio" data-close-on-pick>' in grid and '<details class="about-bio" open' not in grid
    # the open sheet lies over the card below it, so Escape and a click outside close it (main.js details-menu);
    # a lead's bio is in the flow and must not close on an outside click
    assert 'data-close-on-pick' not in leads
    js = (ROOT / 'public/assets/js/main.js').read_text(encoding='utf-8')
    assert "details[data-close-on-pick]" in js and "e.key !== 'Escape'" in js


def test_phone_card_without_a_bio_centres_on_its_photo():
    # name and role alone are shorter than the 72px photo: top-aligned they left a gap under the role (FVSC-30 on phones)
    assert '.about-person:not(:has(.about-bio)) { align-items: center; }' in media_blocks('max-width: 639.98px')


def test_director_count_does_not_push_its_line_down():
    # the larger figure made the Board card's line taller, so its text sat 7 to 10px lower than the Interns card's
    assert re.search(r'\.about-count \{[^}]*line-height: 0', CSS)


def test_the_bio_toggle_is_the_last_thing_in_a_card(app):
    from app import cms_store, db
    with app.app_context():
        cms_store.save_block('emails_live', 'on', None)
        db.run("UPDATE people SET bio = 'Mentors a team.', email = 'treasurer@wrrf.org' WHERE kind = 'board' AND is_lead = 0")
        from app.content_store import invalidate
        invalidate()
    grid = main_of(html_of(app.test_client(), '/board')).split('class="person-grid', 1)[1]
    card = grid.split('</article>', 1)[0]
    assert 'person-contact' in card and card.index('person-contact') < card.index('<details class="about-bio"')


# ------------------------------------------------------------------ about-09, about-23: on-topic fallback art, no game art
def test_about_pages_show_no_field_or_game_art(app):
    from app import db
    client = app.test_client()
    pages = {p: main_of(html_of(client, p)) for p in ('/about', '/board', '/interns')}
    with app.app_context():
        db.run("DELETE FROM people WHERE kind = 'board'")
        from app.content_store import invalidate
        invalidate()
    pages['/board (empty)'] = main_of(html_of(app.test_client(), '/board'))
    assert 'about-empty-art' in pages['/board (empty)'] and '/art/card-1.svg' in pages['/board (empty)']
    for path, html in pages.items():
        for name in GAME_ART:
            assert '/art/%s.svg' % name not in html, (path, name)
    assert '/art/card-10.svg' in pages['/interns']        # a mentor and a learner, not the gears of the workshops card
    assert '/art/card-9.svg' in section(pages['/about'], 'story')   # the timeline card beside the timeline
    for name in ('card-1', 'card-5', 'card-9', 'card-10'):
        assert (ROOT / 'public/assets/img/art' / (name + '.svg')).is_file()


# ------------------------------------------------------------------ about-15, about-16, about-17: the status tiles
def test_each_status_tile_is_one_card_with_one_whole_tile_link(client):
    block = section(html_of(client, '/about'), 'policies')
    tiles = re.findall(r'<li class="card card--compact card--accent-green about-verify-tile">(.*?)</li>', block, re.S)
    assert len(tiles) == 4
    for t in tiles:
        assert t.count('<a ') == 1 and 'class="card-link about-verify-link"' in t and 'chip--open' in t
    assert '.about-verify-tile .chip { margin-block-start: auto; }' in CSS      # chips share a line when a name wraps
    # was: --cap: 2 between 600 and 1360px (two by two until a tile could hold the longest agency name). The fluid
    # tile engine decides from the container: a tile promises 24ch of text beside its external-link mark, four at most
    rule = re.search(r'^\.about-verify \{([^}]*)\}', CSS, re.M).group(1)
    assert '--tile-text: 24ch' in rule and '--tile-max-cols: 4' in rule and '--tile-chrome: calc(2 * clamp(14px, 1.1vw, 20px) + 18px + var(--space-2))' in rule
    assert '.about-verify.grid--min-sm' not in CSS, 'no viewport breakpoint sets the columns'
    assert not re.search(r'\.about-verify-link\.card-link \{[^}]*text-wrap', CSS), 'the agency name fills its line (tile rule R3)'


def test_the_three_sub_headings_of_the_policies_band_share_one_role(client):
    block = section(html_of(client, '/about'), 'policies')
    h3 = re.findall(r'<h3 class="([^"]*)">', block.split('<details', 1)[0])
    assert len(h3) == 3 and all('card-title' in c.split() for c in h3), h3


# ------------------------------------------------------------------ about-18, about-19: the About strip
def test_strip_uses_the_words_of_the_about_menu_and_the_page_titles():
    from app import content
    strip = {r['url']: r['label'] for r in content.LISTS['about_subnav']}
    nav = content.LISTS['layout_nav']
    start = next(i for i, r in enumerate(nav) if r.get('section') == 'about')
    menu = {}
    for r in nav[start + 1:]:
        if r.get('sub') != 'on':          # the next top-level item ends the About menu
            break
        menu[r['url']] = r['label']
    assert menu, 'the About menu has sub-links'
    for url, label in menu.items():
        assert strip.get(url) == label, (url, label, strip.get(url))
    assert strip['/board'] == content.DEFAULTS['board_title'] == 'Board of Directors'
    assert strip['/safety'] == content.DEFAULTS['safety_title']
    assert strip['/about#policies'] == content.DEFAULTS['about_policies_title']


def test_safety_page_carries_the_strip_and_marks_itself(client):
    html = html_of(client, '/safety')
    assert 'about.css' in html and html.count('class="about-subnav"') == 1
    assert re.search(r'href="/safety" aria-current="page"', html)
    assert html.index('class="about-subbar"') > html.index('</h1>')
    for path in ('/about', '/board', '/interns'):
        assert 'href="/safety"' in main_of(html_of(client, path))


def test_strip_scroller_fades_both_ends_and_centres_the_current_pill(client):
    m = re.search(r'\.about-subnav ul \{([^}]*overflow-x: auto[^}]*)\}', CSS)
    assert m and 'var(--fade-start' in m.group(1) and 'var(--fade-end' in m.group(1)
    assert '<nav class="about-subnav" aria-label="About sections" data-scroll-current>' in html_of(client, '/about')
    js = (ROOT / 'public/assets/js/main.js').read_text(encoding='utf-8')
    assert '.about-subnav ul' in js and '[data-scroll-current] [aria-current]' in js


# ------------------------------------------------------------------ about-20, about-21, about-29: closing bands
def test_stacked_closing_band_is_centred_and_phone_buttons_share_a_width():
    stacked = media_blocks('max-width: 899.98px')
    assert '.about-close-split > div { text-align: center; }' in stacked
    assert '.about-close-split .btn-row { justify-content: center; }' in stacked
    assert '.about-close .btn-row .btn, .about-apply-actions .btn { flex: 1 1 100%; }' in media_blocks('max-width: 479.98px')
    assert '.about-apply-inner .lead { max-inline-size: 48ch;' in CSS and '.about-apply-inner .lead { max-width: none' not in CSS


def test_interns_closing_band_is_not_the_colour_of_the_footer(client):
    html = html_of(client, '/interns')
    tag = re.search(r'<section class="([^"]*)" id="apply">', html).group(1)
    assert 'band--night' not in tag.split() and 'band--purple' in tag.split()


# ------------------------------------------------------------------ about-22: the interns button lands on the form
def test_express_interest_opens_the_form_with_the_volunteer_topic(client):
    html = section(html_of(client, '/interns'), 'apply')
    assert 'href="/contact?topic=volunteer#message"' in html
    form = html_of(client, '/contact?topic=volunteer')
    assert 'id="message"' in form
    picked = re.findall(r'<input[^>]*name="topic"[^>]*value="([^"]+)"[^>]*\bchecked\b', form)
    assert picked == ['Volunteering'], picked


def test_empty_board_button_lands_on_the_form(app):
    from app import db
    with app.app_context():
        db.run("DELETE FROM people WHERE kind = 'board'")
        from app.content_store import invalidate
        invalidate()
    html = section(html_of(app.test_client(), '/board'), 'directors')
    assert 'href="/contact#message"' in html


# ------------------------------------------------------------------ about-24: a give tile says more than its title
def test_each_give_tile_has_a_line_of_its_own(client):
    from app import content
    for row in content.LISTS['about_give']:
        assert row['text'].strip() and row['title'].lower() not in (row['text'].lower(),)
        assert 'grant' not in row['text'].lower() and 'screen' not in row['text'].lower()   # hidden proposal; AB 506
    tiles = re.findall(r'<article class="card card--glass about-give-tile">(.*?)</article>', html_of(client, '/about'), re.S)
    assert tiles and all(re.search(r'<p>[^<]+</p>', t) for t in tiles)


def test_timeline_entry_does_not_repeat_its_year(client):
    from app import content
    for row in content.LISTS['about_story']:
        assert row['year'] not in row['title'], row
    html = section(html_of(client, '/about'), 'story')
    assert '<h3 class="timeline-title">WRRF Workshop Series</h3>' in html


# ------------------------------------------------------------------ about-27: one link style, and only the named words
def test_conduct_rule_links_only_the_named_words(app):
    client = app.test_client()
    block = section(html_of(client, '/about'), 'policies')
    assert '<p>See the <a href="/volunteer">Volunteer page</a>.</p>' in block
    assert '<a href="/volunteer">See the Volunteer page.</a>' not in block
    # without the words (or with words the text does not contain) the whole text is the link, as before
    from app import cms_store
    from app.content_store import invalidate
    with app.app_context():
        cms_store.save_list('about_conduct_rules', [
            {'title': 'One', 'text': 'Read the packet.', 'url': '/calgames', 'link_label': ''},
            {'title': 'Two', 'text': 'Read the packet.', 'url': '/calgames', 'link_label': 'not there'},
            {'title': 'Three', 'text': 'Plain text.', 'url': '', 'link_label': 'Plain'}], None)
        invalidate()
    block = section(html_of(app.test_client(), '/about'), 'policies')
    assert block.count('<a href="/calgames">Read the packet.</a>') == 2
    assert '<p>Plain text.</p>' in block


# ------------------------------------------------------------------ about-16: an external link says so
def test_status_links_stay_in_the_tab_and_say_they_leave_the_site(app):
    block = section(html_of(app.test_client(), '/about'), 'policies')
    links = re.findall(r'<a class="card-link about-verify-link"[^>]*>.*?</a>', block, re.S)
    assert len(links) == 4
    for a in links:
        assert 'target=' not in a and 'rel="noopener"' in a            # the site rule: external links keep the tab
        # the external-link mark carries the words, after the agency name in the source
        assert re.search(r'</span><span class="about-verify-ext" role="img" aria-label="external site"><svg', a)
    assert '.about-verify-ext { order: -1;' in CSS                         # on screen the mark still comes first
    from app import cms_store
    from app.content_store import invalidate
    with app.app_context():
        cms_store.save_block('about_status_external_note', '', None)
        invalidate()
    block = section(html_of(app.test_client(), '/about'), 'policies')
    assert 'aria-label="external site"' not in block and block.count('<span class="about-verify-ext" aria-hidden="true">') == 4


# ------------------------------------------------------------------ about-12, about-13, about-14, about-25, about-27
def test_small_layout_rules():
    assert '.about-facts > div:only-child { grid-template-columns: minmax(0, 1fr); }' in CSS            # about-12
    # about-13 was a smaller card title between 960 and 1140px, where the old viewport grid put three 290px cards
    # across. The fluid tile engine gives a card 30ch of text or drops a column, so a three-word title has its line
    # and the step-down is gone with the breakpoint it served.
    assert '.about-icon-cards { --tile-text: 30ch; }' in CSS and '.about-icon-cards .card-title' not in CSS
    # about-14 pinned text-wrap: balance on the card text; tile rule R3 replaces it (a line never breaks while the
    # next word fits). The text still spans the card and stays centered.
    assert '.about-icon-card > p { align-self: stretch; text-align: center; }' in CSS
    assert '@container (min-width: 640px)' in CSS and '@container (min-width: 480px)' not in CSS         # about-25
    assert '@container (min-width: 880px)' in CSS and '.about-people-card-body > .card-link { grid-column: 2;' in CSS
    assert '.about-policy-name a { color' not in CSS                                                    # about-27: one link colour in the band


# ------------------------------------------------------------------ fluid tiles (tile rules R1 to R3)
def test_about_tile_rows_follow_their_container_and_wrap_greedily(client):
    """Owner: "Fix all tiles to have dynamic widths, flexible number of columns, flexible sentence length without
    early wrapping". Every tile row of About, Board, and Interns is a row of the fluid tile engine with a text column
    in ch; no viewport breakpoint sets a column count, and no tile text is balanced or prettified."""
    html = html_of(client, '/about')
    for row in ('class="grid grid--center grid--max-3 about-icon-cards"', 'class="grid grid--min-sm stats stats--band about-stats"',
                'class="grid grid--max-2 about-people-cards"', 'class="grid grid--center about-give-grid"',
                'class="grid grid--min-sm about-verify"', 'class="accordion-group grid about-commitments"'):
        assert row in html, row
    css = re.sub(r'/\*.*?\*/', '', CSS, flags=re.S)
    assert '.about-people-cards { --tile-text: 30ch; }' in css
    assert '.about-give-grid { --tile-text: 22ch; --tile-max-cols: 3; }' in css
    commitments = re.search(r'^\.about-commitments \{([^}]*)\}', css, re.M).group(1)
    assert '--tile-text: 44ch' in commitments and '--tile-max-cols: 2' in commitments and 'align-items: start' in commitments
    assert 'grid-template-columns' not in commitments and 'display: grid' not in commitments
    # the engine's properties are set once per family, never by a viewport breakpoint, and the old ceilings are gone
    assert '--cap' not in css and '--cols' not in css
    for query, body in re.findall(r'@media([^{]*)\{((?:[^{}]*\{[^{}]*\})*)\s*\}', css):
        assert '--tile-' not in body and 'flex-grow' not in body, query
    # tile text: no balance, no pretty (the rules that remain are display text outside tiles: the mission statement,
    # at its desktop and its phone size, and the two closing-band leads)
    kept = re.findall(r'([^{}]+)\{[^{}]*text-wrap:\s*(?:balance|pretty)', css)
    assert sorted(set(s.strip() for s in kept)) == ['.about-apply-inner .lead', '.about-close .lead', '.about-statement p'], kept


def test_one_card_per_row_puts_the_icon_beside_the_text_by_container():
    """Was a viewport rule (380 to 600px). The row is the container now: while it is narrower than two cards and
    their gap (so the engine shows one card per row), the icon sits beside the text. That covers phones and also the
    Interns perks in the text column beside the picture, where four centered cards made a column 870px tall."""
    css = re.sub(r'/\*.*?\*/', '', CSS, flags=re.S)
    assert '@media (min-width: 380px) and (max-width: 599.98px)' not in css
    assert '.about-icon-cards { container: about-cards / inline-size; }' in css
    assert '.about-perks .about-icon-cards { container-name: about-perks; }' in css
    assert '.about-give-grid { container: about-give / inline-size; }' in css
    assert '.about-perks .about-icon-cards { --tile-text: 38ch; --tile-max-cols: 2; }' in css
    # the tokens are spelled out in the thresholds (a container query cannot read a custom property): they must be
    # the tokens styles.css defines, and each threshold is two of the family's cards (2 x --tile-text) and one gap
    pad, gap = 'clamp(18px, 1.7vw, 30px)', 'clamp(14px, 1.6vw, 28px)'
    site = (ROOT / 'public/assets/css/styles.css').read_text(encoding='utf-8')
    assert f'--pad-card: {pad};' in site and f'--grid-gap: {gap};' in site
    for name, text_ch in (('about-cards', 30), ('about-perks', 38), ('about-give', 22)):
        head = f'@container {name} (min-width: 21.75rem) and (max-width: calc({2 * text_ch}ch + 4 * {pad} + {gap} - 0.02px)) {{'
        assert head in css, head
        body = css.split(head, 1)[1].split('\n}', 1)[0]
        assert '.about-give-tile, .about-icon-card { display: grid; grid-template-columns: auto minmax(0, 1fr);' in body


def test_director_and_intern_cards_share_a_row_by_their_text_column():
    """At the shared 26ch, three intern cards missed one row of a 960px window by 8px (a 883px container against
    3 x 287px + 2 gaps) and sat two plus one card stretched across the whole row. A person card holds a name, a role
    and a "Read bio" toggle (the bio opens as a sheet below it), so the roster asks for 24ch: three across from a
    835px container, and the longest seeded name ("Ceal Craig, Ph.D.", 17 characters) still has its line."""
    css = re.sub(r'/\*.*?\*/', '', CSS, flags=re.S)
    rule = re.search(r'^\.about-people \{([^}]*)\}', css, re.M).group(1)
    assert '--tile-text: 24ch' in rule and '--tile-max-cols' not in rule, 'the default ceiling of four stays'
    html = (ROOT / 'app/templates/pages/_about_parts.html').read_text(encoding='utf-8')
    assert '<div class="person-grid about-people">' in html, 'the roster is a row of the fluid tile engine'


def test_a_centered_icon_card_row_never_has_more_columns_than_its_family_shows(client):
    """FB-01 (final verification): a centered row keeps its tiles at the column width (flex-grow 0), so a ceiling above
    the three "Three ways" cards made the engine pick four columns where four would fit (1920 to 2000 and 2560px): the
    three cards shrank to the four-column width (399px against 463px at 1600) and sat inside 214px empty margins, out
    of line with the numbers band below. The family ceiling is three, as the Conference ways and the FIRST programs
    have; the Interns perks, in the text column beside the picture, keep their own ceiling of two."""
    about = html_of(client, '/about')
    assert about.count('about-icon-cards"') == 1
    assert 'class="grid grid--center grid--max-3 about-icon-cards"' in about
    interns = html_of(client, '/interns')
    assert 'class="grid grid--center grid--max-3 about-icon-cards"' in interns
    styles = (ROOT / 'public/assets/css/styles.css').read_text(encoding='utf-8')
    assert '.tiles--max-3, .grid--max-3 { --tile-max-cols: 3; }' in styles
    # the perks' two-column ceiling outranks the class: (0,2,0) against (0,1,0), and about.css loads after styles.css
    assert '.about-perks .about-icon-cards { --tile-text: 38ch; --tile-max-cols: 2; }' in CSS
    # the ceiling is markup, never a viewport or container breakpoint
    css = re.sub(r'/\*.*?\*/', '', CSS, flags=re.S)
    assert not re.search(r'about-icon-cards[^{]*\{[^}]*--tile-max-cols:\s*[34]', css)


def test_a_lead_card_and_the_empty_note_are_sized_in_font_units():
    # R1: no tile keeps a pixel width. The lead's card was min(100%, 780px) and the empty roster note max 640px
    assert '.about-person--lead { width: min(100%, 76ch); }' in CSS and '780px' not in CSS
    assert re.search(r'\.about-empty \.empty \{[^}]*max-width: 68ch', CSS) and 'max-width: 640px' not in CSS


# ------------------------------------------------------------------ existing databases follow the new defaults
def test_retired_defaults_move_to_the_new_ones_and_staff_wording_stays(make_app):
    from app import content, db
    from app.content import about
    from app.migrations import run_all
    keys = ('about_subnav', 'about_stats', 'about_give', 'interns_cta_actions', 'board_empty_url', 'about_story',
            'about_conduct_rules')
    for key in keys:
        assert key in about.SUPERSEDED, key
    app = make_app()
    with app.app_context():
        for key in keys:
            old = about.SUPERSEDED[key][0]
            db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?',
                   [old if isinstance(old, str) else json.dumps(old), key])
        db.run("UPDATE content_blocks SET value = 'Staff wording', updated_by = 1 WHERE key = 'board_cta_title'")
        run_all(db.get_db())
        get = lambda k: db.scalar('SELECT value FROM content_blocks WHERE key = ?', [k])
        for key in keys:
            assert get(key) == content.stored_default(key), key
        assert 'Board of Directors' in get('about_subnav') and '/safety' in get('about_subnav')
        assert 'Participants each year' in get('about_stats') and '"note": "each year"' not in get('about_stats')
        assert '/contact?topic=volunteer#message' in get('interns_cta_actions')
        assert 'WRRF Workshop Series 2026' not in get('about_story') and '"link_label": "Volunteer page"' in get('about_conduct_rules')
        # the conduct rules as a staff save stored them before the link words existed (every old schema field present)
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?',
               [json.dumps(about.SUPERSEDED['about_conduct_rules'][1]), 'about_conduct_rules'])
        run_all(db.get_db())
        assert get('about_conduct_rules') == content.stored_default('about_conduct_rules')
        assert get('board_cta_title') == 'Staff wording'
        # the rows a staff save stores (every schema field present) are recognized too
        saved = [dict(r, as_of='', source='') for r in about.SUPERSEDED['about_stats'][0]]
        db.run('UPDATE content_blocks SET value = ?, updated_by = 1 WHERE key = ?', [json.dumps(saved), 'about_stats'])
        run_all(db.get_db())
        assert get('about_stats') == content.stored_default('about_stats')
