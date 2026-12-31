"""CalGames pages: the quality pass of 2026-11-29, pinned.

Owner: "All text should be positive, information relevant and current, not too much text by itself on a page (include
graphics and images), make sure the animations are smooth and make the site feel alive".

  1. Positive: a status says what comes next (no "Not open yet", no "Not announced yet", no "Canceled" figure, no
     "No year matches"); the facts themselves are unchanged and the archive still names each canceled year plainly.
  2. Pictures: each of the two team panels opens with a square of brand artwork (an image block staff can replace),
     the season's game emblem heads the recap results, and every team number in a recap list is a plate.
  3. Motion: every band arrives as it scrolls into view (the hooks of main.js: data-stagger, data-reveal-on-scroll),
     the "most wins" bars grow when they are seen, nothing is ever held back in the sideways season strip of a phone,
     everything new moves by transform and opacity only, and reduced motion switches it off.
"""
from __future__ import annotations

import html as _html
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RAW_CSS = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8')
CSS = re.sub(r'/\*.*?\*/', '', RAW_CSS, flags=re.S)
PAGES_DIR = ROOT / 'app' / 'templates' / 'pages'
PAGES = ['/calgames', '/calgames/2026', '/calgames/2025', '/calgames/archive']


def main_html(body: str) -> str:
    m = re.search(r'<main\b.*?</main>', body, re.S)
    assert m, 'no <main>'
    return m.group(0)


def plain(fragment: str) -> str:
    fragment = re.sub(r'<span class="visually-hidden">.*?</span>', ' ', fragment, flags=re.S)
    return ' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def section(main: str, sid: str) -> str:
    m = re.search(rf'<(section|article)\b[^>]*\bid="{sid}".*?</\1>', main, re.S)
    assert m, sid
    return m.group(0)


def rules(selector: str) -> list[str]:
    """The declarations of every rule whose selector list contains `selector` exactly (media blocks included)."""
    found = []
    for m in re.finditer(r'([^{};]+)\{([^{}]*)\}', CSS):
        sel = re.sub(r'^.*?@(?:media|supports|container)[^{]*$', '', m.group(1).strip())
        if selector in [s.strip() for s in sel.split(',')]:
            found.append(m.group(2))
    assert found, f'no rule for {selector}'
    return found


def media_block(query: str, needle: str) -> str:
    for start in [m.start() for m in re.finditer(re.escape('@media ' + query + ' {'), CSS)]:
        depth, i = 0, CSS.index('{', start)
        for j in range(i, len(CSS)):
            depth += {'{': 1, '}': -1}.get(CSS[j], 0)
            if depth == 0:
                break
        if needle in CSS[i + 1:j]:
            return CSS[i + 1:j]
    raise AssertionError(f'{query} holding {needle}')


def set_block(app, key: str, value) -> None:
    from app import content_store, db
    if not isinstance(value, str):
        value = json.dumps(value)
    with app.app_context():
        assert db.get('SELECT key FROM content_blocks WHERE key = ?', [key]), key
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [value, db.now_iso(), key])
        content_store.invalidate()


# ------------------------------------------------------------------ 1. positive: a status says what comes next
def test_status_wording_leads_with_what_comes_next(client):
    from app import content
    d, sup = content.DEFAULTS, content.SUPERSEDED
    assert d['calgames_registration_chip_closed'] == 'Opening to be announced'
    assert 'Not open yet' in sup['calgames_registration_chip_closed']          # an untouched database follows
    assert d['calgames_status_none'] == 'Dates to be announced' and 'Not announced yet' in sup['calgames_status_none']
    assert d['calgames_2025_summary'] == 'CalGames was back on the field after a year away.'
    assert 'CalGames returned after the 2024 event was canceled.' in sup['calgames_2025_summary']
    assert d['calgames_archive_empty'].startswith('Try another search')
    assert 'No year matches that search.' in sup['calgames_archive_empty']
    main = main_html(client.get('/calgames').get_data(as_text=True))
    reg = section(main, 'registration')
    # the chip is the gold "soon" chip with its dot (the look of the status chip in the page head), never the "closed" one
    assert '<span class="chip chip--soon chip--dot">Opening to be announced</span>' in reg
    assert 'chip--closed' not in main
    # no promise either: the chip never says "soon", and nothing names a date the Committee has not set
    assert 'Coming soon' not in main and 'Opens soon' not in main
    recap = plain(main_html(client.get('/calgames/2025').get_data(as_text=True)))
    assert 'CalGames was back on the field after a year away.' in recap and 'was canceled' not in recap


def test_the_owner_wording_of_the_2027_formats_is_kept(client):
    """Mentor and Human Player Matches stay "To be confirmed" (the owner's own words of 2026-11-11): the lead says who
    decides, and no default promises an exhibition match."""
    from app import content
    assert content.DEFAULTS['calgames_expect_chip_tbc'] == 'To be confirmed'
    lead = content.DEFAULTS['calgames_expect_lead']
    assert '2027 CalGames Planning Committee decides' in lead and 'will' not in lead.split()
    assert 'depend on scheduling' in content.SUPERSEDED['calgames_expect_lead'][0]


def test_archive_figures_say_what_was_played(app, client):
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    stats = main[main.index('calgames-archive-stats">'):main.index('<nav class="calgames-seasons-nav"')]
    tiles = [plain(t) for t in re.findall(r'<div class="stat">(.*?)</div>', stats, re.S)]
    assert tiles == ['2008 CalGames on Record', '17 Events since 2008 Every year but 2020 and 2024', '6 Host venues',
                     '41 Most teams In 2023']
    assert 'Canceled' not in plain(stats)
    # the record itself stays plain: both canceled years are still named, with their reasons, further down the page
    assert main.count('class="calgames-row is-cancelled"') == 2 and 'Canceled due to COVID-19' in main
    assert main.count('<span class="calgames-season-status">Canceled</span>') == 2
    # three canceled years read as a list with the serial comma, the events held and the largest field follow the rows
    from app import content
    rows = content.default_list('calgames_archive_years')
    for r in rows:
        if r['year'] == '2023':
            r['status'] = 'canceled'
    set_block(app, 'calgames_archive_years', rows)
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    assert 'Every year but 2020, 2023, and 2024' in plain(main) and 'data-count-to="16"' in main
    assert 'data-count-to="39"' in main and 'In 2025' in plain(main)          # the largest field of the years held
    # no canceled year: no note at all
    set_block(app, 'calgames_archive_years', [r for r in content.default_list('calgames_archive_years') if r['status'] == 'held'])
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    assert 'Every year but' not in main and 'data-count-to="17"' in main


def test_no_calgames_page_leads_with_a_closed_or_missing_label(client):
    for path in PAGES:
        text = plain(main_html(client.get(path).get_data(as_text=True)))
        for phrase in ('Not open yet', 'Not announced yet', 'No year matches', 'not available', 'Closed'):
            assert phrase not in text, (path, phrase)


# ------------------------------------------------------------------ 2. pictures: panels, emblem, plates
def test_each_team_panel_opens_with_a_square_of_brand_artwork(app, client):
    from app import content
    for key in ('calgames_registration_image', 'calgames_rules_image'):
        assert content.BY_KEY[key]['type'] == 'image' and content.BY_KEY[key + '_alt']['type'] == 'text', key
    main = main_html(client.get('/calgames').get_data(as_text=True))
    for sid, art in (('registration', 'card-6.svg'), ('rules', 'card-4.svg')):
        panel = section(main, sid)
        head = re.search(r'<div class="calgames-panel-head">.*?<div class="calgames-panel-art">(.*?)</div>\s*</div>', panel, re.S)
        assert head, sid
        assert art in head.group(1) and 'media-frame--1x1' in head.group(1) and 'alt="" aria-hidden="true"' in head.group(1)
    # the heading, the chip, and the status line sit in one column beside the picture
    reg = section(main, 'registration')
    col = re.search(r'<div class="calgames-panel-heading">(.*?)</div>\s*<div class="calgames-panel-art">', reg, re.S).group(1)
    assert '<h2 id="cg-reg-title">' in col and 'chip--soon' in col and 'class="calgames-reg-status"' in col
    art = rules('.calgames-panel-art')[0]
    assert 'cqi' in art and re.search(r'flex: 0 0 clamp\(60px, [\d.]+vw, 128px\)', art), 'a fallback for browsers without container units'
    assert 'flex-wrap' not in rules('.calgames-panel-head')[0]
    # staff replace the artwork with a picture and its description
    set_block(app, 'calgames_rules_image', '/media/rules.jpg')
    set_block(app, 'calgames_rules_image_alt', 'A printed rule sheet')
    panel = section(main_html(client.get('/calgames').get_data(as_text=True)), 'rules')
    assert 'src="/media/rules.jpg"' in panel and 'alt="A printed rule sheet"' in panel and 'card-4.svg' not in panel


@pytest.mark.parametrize('year, game', [(2026, 'Rebuilt'), (2025, 'Reefscape')])
def test_the_game_emblem_heads_the_recap_results(client, year, game):
    main = main_html(client.get(f'/calgames/{year}').get_data(as_text=True))
    results = section(main, 'results')
    head = re.search(r'<header class="section-head section-head--center calgames-results-head">(.*?)</header>', results, re.S).group(1)
    assert head.index('calgames-game--emblem') < head.index('<h2>')
    assert f'game-{year}.svg' in head and plain(head).startswith(game)
    # the badge is decorative (its name is printed under it) and still comes through the one macro
    img = re.search(r'<img\b[^>]*>', head).group(0)
    assert 'alt=""' in img and 'aria-hidden="true"' in img
    year_tpl = (PAGES_DIR / 'calgames-year.html').read_text(encoding='utf-8')
    assert "cg.game(row, 'calgames-game--emblem')" in year_tpl and 'game_badge(' not in year_tpl
    emblem = rules('.calgames-game--emblem')[0]
    assert '--cg-badge: clamp(56px' in emblem and 'flex-direction: column' in emblem


def test_recap_team_numbers_are_plates_and_award_winners_show_their_number(client):
    plate = rules('.calgames-teams--lg .calgames-team-num')[0]
    assert 'background: var(--lavender)' in plate and 'border-radius' in plate and 'text-align: center' in plate
    assert 'background: var(--gold-tint)' in rules('.calgames-recap-alliance.card--accent-gold .calgames-team-num')[0]
    assert 'background: var(--green-tint)' in rules('.calgames-recap-alliance--semis .calgames-team-num')[0]
    main = main_html(client.get('/calgames/2026').get_data(as_text=True))
    assert '<dd><span class="calgames-award-num">4904</span> Bot-Provoking</dd>' in main
    # a winner that is not one numbered team keeps its words as they are
    assert '<dd>Woodside High School and Team 100 The Wildhats</dd>' in main
    num = rules('.calgames-award-num')[0]
    assert 'font-weight: 800' in num and 'color: var(--purple)' in num and 'padding' not in num   # no wider than its digits
    # the archive panel uses the same macro, so its awards read the same way
    archive = main_html(client.get('/calgames/archive').get_data(as_text=True))
    assert '<span class="calgames-award-num">4904</span> Bot-Provoking' in archive


# ------------------------------------------------------------------ 3. motion
def test_every_band_arrives_through_the_reveal_hooks_of_main_js():
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert "'[data-reveal-on-scroll]', '[data-stagger] > *'" in js, 'the hooks these templates rely on'
    overview = (PAGES_DIR / 'calgames.html').read_text(encoding='utf-8')
    assert re.search(r'calgames-watch" id="watch">\s*<div class="container" data-stagger>', overview)
    assert '<div class="calgames-notes-strip" data-reveal-on-scroll>' in overview
    year = (PAGES_DIR / 'calgames-year.html').read_text(encoding='utf-8')
    for hook in ('<h2 class="calgames-recap-awards-title" data-reveal-on-scroll>',
                 '<article class="card card--dark calgames-results" data-reveal-on-scroll>',
                 '<div class="btn-row calgames-more-row" data-reveal-on-scroll>'):
        assert hook in year, hook
    archive = (PAGES_DIR / 'calgames-archive.html').read_text(encoding='utf-8')
    assert 'style="--n: {{ timeline|length }}" data-stagger>' in archive
    assert '<article class="card card--accent-gold calgames-leaders" data-reveal-on-scroll>' in archive
    # the table is never held back: a list this long could stay under the reveal threshold on a phone
    assert not re.search(r'<(?:table|tbody|tr|div class="table-wrap)[^>]*data-(?:reveal-on-scroll|stagger)', archive)
    for name in ('calgames.html', 'calgames-year.html', 'calgames-archive.html'):
        tpl = (PAGES_DIR / name).read_text(encoding='utf-8')
        assert not re.search(r'class="[^"]*\breveal\b', tpl), f'{name}: use the data hooks, not the reveal class'


@pytest.mark.parametrize('path', PAGES)
def test_every_calgames_head_picture_drifts_like_the_home_and_about_heads(client, path):
    """The shared idle float (styles.css, .media--float: a few pixels, slowly, transform only) is on the one picture of
    each CalGames page head; the status card of the overview stays still. Reduced motion switches it off site-wide."""
    head = main_html(client.get(path).get_data(as_text=True)).split('</section>')[0]
    assert 'page-head calgames-head' in head and head.count('media--float') == 1, path
    if path == '/calgames':
        assert '<div class="calgames-head-art media--float">' in head and 'class="card card--glass calgames-status"' in head
    shared = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
    assert '.media--float { animation: none !important; }' in shared


def test_the_sideways_season_strip_never_holds_a_tile_back():
    phone = media_block('(max-width: 599.98px)', 'ol.calgames-seasons')
    shown = re.search(r'\.js ol\.calgames-seasons > \[data-reveal-state="pending"\] \{([^}]*)\}', phone)
    assert shown and 'opacity: 1' in shown.group(1) and 'transform: none' in shown.group(1)


def test_most_wins_bars_grow_when_the_card_is_seen():
    assert 'calgames-grow' not in CSS and '@keyframes' not in CSS
    bar = rules('.calgames-leader-bar > span')[0]
    assert 'transition: transform' in bar and 'transform-origin: 0 50%' in bar and 'animation' not in bar
    held = rules('.js .calgames-leaders[data-reveal-state="pending"] .calgames-leader-bar > span')
    assert 'transform: scaleX(0)' in held[0]
    # without the script nothing holds the bars at zero: every rule that shrinks them needs the .js class
    for sel, body in re.findall(r'([^{};]+)\{([^{}]*scaleX\(0\)[^{}]*)\}', CSS):
        assert sel.strip().startswith('.js '), sel
    calm = media_block('(prefers-reduced-motion: reduce)', '.calgames-leader-bar')
    assert re.search(r'\.calgames-leader-bar > span \{ transition: none; \}|\.calgames-leader-bar > span[^{]*\{ transition: none; \}', calm)
    assert re.search(r'\[data-reveal-state="pending"\] \.calgames-leader-bar > span \{ transform: none; \}', calm)


def test_calgames_motion_is_transform_and_opacity_and_reduced_motion_switches_it_off():
    allowed = {'transform', 'opacity', 'box-shadow', 'border-color', 'background-color', 'color'}
    for value in re.findall(r'(?<![-\w])transition:\s*([^;}]+)', CSS):
        if value.strip() == 'none':
            continue
        props = {part.strip().split()[0] for part in re.sub(r'\([^()]*\)', '', value).split(',')}
        assert props <= allowed, f'a transition on a layout property: {value}'
    lift = rules('.calgames-watch-item:hover')[0]
    assert 'transform: translateY(-2px)' in lift
    assert 'transition: transform' in ' '.join(rules('.calgames-watch-item'))
    calm = media_block('(prefers-reduced-motion: reduce)', '.calgames-watch-item')
    for sel in ('.calgames-watch-item:hover', '.calgames-watch-item:hover > .icon-tile', '.calgames-note:hover > .icon-tile'):
        assert sel in calm, sel
