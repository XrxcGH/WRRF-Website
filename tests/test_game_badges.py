"""Per-season game badges (public/assets/img/art/game/game-YYYY.svg) and the game_badge() macro (partials/game.html).

Owner's GAME ART RULE: any graphic that looks like a field, a game or game pieces depicts a REAL FRC season faithfully,
never an invented one, in the brand palette (never alliance red or blue), as original drawings (no FIRST or game
logos). Checks: one badge per season 2008 to 2026 with a consistent grid and tile, legible strokes at 24px, the
season's official game name in GAMES (matching FIRST's season history and the archive data), the macro's markup and
alt text, and the badges on the CalGames archive and year pages.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from flask import render_template_string

from app.data import history

ROOT = Path(__file__).resolve().parent.parent
GAME_DIR = ROOT / 'public' / 'assets' / 'img' / 'art' / 'game'
YEARS = list(range(2008, 2027))
NIGHT, GOLD = '#2A0B3B', '#FFB81C'

# The official game names as FIRST lists them (firstinspires.org, Archived Games; 2026 from the 2026 Game Manual).
# The site shows them in title case through data.history.game_name; GAMES must give the same text.
OFFICIAL = {
    2008: 'FIRST OVERDRIVE', 2009: 'LUNACY', 2010: 'BREAKAWAY', 2011: 'LOGO MOTION', 2012: 'REBOUND RUMBLE',
    2013: 'ULTIMATE ASCENT', 2014: 'AERIAL ASSIST', 2015: 'RECYCLE RUSH', 2016: 'FIRST STRONGHOLD',
    2017: 'FIRST STEAMWORKS', 2018: 'FIRST POWER UP', 2019: 'DESTINATION: DEEP SPACE', 2020: 'INFINITE RECHARGE',
    2021: 'INFINITE RECHARGE', 2022: 'RAPID REACT', 2023: 'CHARGED UP', 2024: 'CRESCENDO', 2025: 'REEFSCAPE',
    2026: 'REBUILT',
}
# What each badge must show (the signature real pieces, named in its source comment).
PIECES = {
    2008: 'TRACKBALL', 2009: 'MOON ROCKS', 2010: 'BALL', 2011: 'triangle, circle and square', 2012: 'basketball',
    2013: 'DISC', 2014: 'TRUSS', 2015: 'TOTES', 2016: 'BOULDER', 2017: 'GEAR', 2018: 'POWER CUBE',
    2019: 'HATCH PANEL', 2020: 'POWER CELLS', 2021: 'CONTROL PANEL', 2022: 'CARGO', 2023: 'CONE and CUBE',
    2024: 'NOTES', 2025: 'CORAL and ALGAE', 2026: 'FUEL',
}
IMPORT = '{% from "partials/game.html" import game_badge, GAMES %}'


def games(app):
    with app.test_request_context('/'):
        return app.jinja_env.get_template('partials/game.html').module.GAMES


def render(app, source, **ctx):
    with app.test_request_context('/'):
        return render_template_string(IMPORT + source, **ctx)


# ----------------------------------------------------------------------------- names
def test_games_names_every_season_with_its_official_name(app):
    g = games(app)
    assert sorted(g) == YEARS
    for year in YEARS:
        assert g[year] == history.game_name(OFFICIAL[year]), f'{year}: {g[year]!r} is not the official name'
    assert g[2026] == 'Rebuilt' and g[2025] == 'Reefscape' and g[2020] == g[2021] == 'Infinite Recharge'


def test_games_agrees_with_the_archive_data(app):
    """Single source of truth in practice: every CalGames year that records a game played that season's game."""
    g = games(app)
    rows = [r for r in history.calgames_dataset() if r.get('game')]
    assert rows, 'the archive dataset names games'
    for r in rows:
        year = int(str(r['year'])[:4])
        assert history.game_name(r['game']) == g[year], f'CalGames {year}: archive says {r["game"]!r}, GAMES says {g[year]!r}'


# ----------------------------------------------------------------------------- drawings
@pytest.mark.parametrize('year', YEARS)
def test_badge_is_a_consistent_legible_tile(year):
    path = GAME_DIR / f'game-{year}.svg'
    text = path.read_text(encoding='utf-8')
    root = ET.fromstring(text)
    assert root.get('viewBox') == '0 0 48 48'
    # the same Field Plate tile on every badge: night purple, chamfered corner with the gold triangle
    assert f'<path d="M8 0H37L48 11V40Q48 48 40 48H8Q0 48 0 40V8Q0 0 8 0Z" fill="{NIGHT}"/>' in text
    assert f'<polygon points="40.5,0 48,0 48,7.5" fill="{GOLD}"/>' in text
    # strokes stay legible at 24px (half size): nothing thinner than 1 unit
    for w in re.findall(r'stroke-width="([\d.]+)"', text):
        assert float(w) >= 1, f'game-{year}: stroke {w} disappears at 24px'
    # everything stays inside the tile
    for value in re.findall(r'\b(?:cx|cy|x|y|x1|x2|y1|y2)="(-?[\d.]+)"', text):
        assert -1 <= float(value) <= 49, f'game-{year}: coordinate {value} outside the 48 grid'
    # its source comment names the season, its real pieces and the manual
    src = re.search(r'<!-- Source: (.*?) -->', text).group(1)
    assert src.startswith(f'FRC {year} ') and PIECES[year] in src
    assert f'firstfrc.blob.core.windows.net/frc{year}' in src or f'/frcarchive/{year}' in src or f'frc{year}manuals' in src \
        or (year in (2008, 2010) and f'{year}-game-manual' in src)
    # no lettering at all (no logos, no names drawn): names come from GAMES as text
    assert '<text' not in text and 'logo' not in text.lower().replace('logo motion', '')


def test_badges_are_all_different():
    texts = [re.sub(r'<!--.*?-->', '', (GAME_DIR / f'game-{y}.svg').read_text(encoding='utf-8')) for y in YEARS]
    assert len(set(texts)) == len(texts), 'every season has its own drawing (2020 and 2021 show different pieces)'


def test_field_art_shows_rebuilt_not_an_invented_game():
    art = ROOT / 'public' / 'assets' / 'img' / 'art'
    hero = (art / 'hero-calgames.svg').read_text(encoding='utf-8')
    assert 'REBUILT' in hero and '651.2 x 317.7' in hero, 'the hero is the 2026 field, drawn to its manual size'
    for part in ('HUB (5.4)', 'BUMPS (5.5)', 'TRENCHES (5.6)', 'DEPOT (5.7)', 'TOWER (5.8)', 'OUTPOST (5.9.2)', 'FUEL (5.10.1)'):
        assert part in hero
    for name in ('motif-field', 'motif-field-dark'):
        text = (art / f'{name}.svg').read_text(encoding='utf-8')
        assert 'REBUILT' in text and 'TRENCH, BUMP, HUB, BUMP, TRENCH' in text


# ----------------------------------------------------------------------------- macro
def test_macro_renders_an_img_with_alt_text(app):
    html = render(app, "{{ game_badge(2025) }}")
    assert html.startswith('<img class="game-badge" src="/assets/img/art/game/game-2025.svg')
    assert 'alt="Game: Reefscape (2025)"' in html
    assert 'width="48" height="48"' in html and 'loading="lazy"' in html and 'decoding="async"' in html
    src = re.search(r'src="/assets/([^"?]+)', html).group(1)
    assert (ROOT / 'public' / 'assets' / src).is_file()


def test_macro_size_class_and_decorative(app):
    html = render(app, "{{ game_badge('2026', 24, 'x-badge') }}|{{ game_badge(2019, decorative=true) }}")
    a, b = html.split('|')
    assert 'class="game-badge x-badge"' in a and 'width="24" height="24"' in a and 'alt="Game: Rebuilt (2026)"' in a
    assert 'alt=""' in b and 'aria-hidden="true"' in b and 'game-2019.svg' in b
    assert 'aria-hidden' not in a, 'an informative badge is announced'


def test_macro_alt_text_for_every_season(app):
    g = games(app)
    for year in YEARS:
        html = render(app, "{{ game_badge(y) }}", y=year)
        assert f'alt="Game: {g[year]} ({year})"' in html
        assert f'game-{year}.svg' in html


def test_macro_unknown_year_or_game_renders_nothing(app):
    assert render(app, "{{ game_badge(2007) }}{{ game_badge(2031) }}{{ game_badge('') }}{{ game_badge(none) }}").strip() == ''
    assert render(app, "{{ game_badge(2012, game='Not A Game') }}").strip() == ''


def test_macro_follows_the_recorded_game_for_a_replay(app):
    # the row's own game wins when it differs from that season's game (a replay of an earlier season)
    html = render(app, "{{ game_badge(2011, game='Breakaway') }}|{{ game_badge(2025, game='REEFSCAPE') }}")
    a, b = html.split('|')
    assert 'game-2010.svg' in a and 'alt="Game: Breakaway (2010)"' in a
    assert 'game-2025.svg' in b


# ----------------------------------------------------------------------------- pages
def test_archive_shows_a_badge_for_every_year_that_names_a_game(client):
    body = client.get('/calgames/archive').get_data(as_text=True)
    played = sorted({int(str(r['year'])[:4]) for r in history.calgames_dataset() if r.get('game')})
    for year in played:
        assert f'/assets/img/art/game/game-{year}.svg' in body, f'no badge for {year}'
    for img in re.findall(r'<img class="game-badge[^>]*>', body):
        assert 'alt=""' in img and 'aria-hidden="true"' in img, 'the name is printed beside the badge, so it is decorative'
        assert 'calgames-game-badge' in img


@pytest.mark.parametrize('year', [2026, 2025])
def test_year_pages_show_their_game_badge(client, year):
    body = client.get(f'/calgames/{year}').get_data(as_text=True)
    assert f'/assets/img/art/game/game-{year}.svg' in body


def test_calgames_css_sizes_the_badge():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8')
    assert '.calgames-game-badge' in css and '.calgames-season-game .calgames-game-badge' in css
