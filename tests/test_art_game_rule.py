"""Owner's GAME ART RULE, pinned on the artwork itself (Fable visual pass: FV-CG-01, HS-01, FV-CG-17, conf-25).

Any graphic that looks like a field, a game, or game pieces shows a REAL FRC season, drawn to the game manual and
cited in the file. Everything else is abstract and must not look like a field. These checks read the SVG geometry, so
an invented field cannot come back under an old file name:

  hero-home     abstract node network over an open grid floor: no boundary, no center line, no center circle, no zones
  card-2        the 2026 REBUILT field detail, with the HUB where the manual puts it (not a goal at the center)
  hero-archive  every stop on the ribbon is one real season, the same drawing as that season's badge
  hero-history  session cards show a slide, never a play button (the sessions were not recorded)
  game-2008     the TRACKBALL has no dots (they read as eyes); game-2016: the Portcullis is a rectangular frame
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / 'public' / 'assets' / 'img' / 'art'
GAME = ART / 'game'
NS = '{http://www.w3.org/2000/svg}'
GOLD, GREEN, WHITE = '#ffb81c', '#0b6e52', '#ffffff'
SOURCE = re.compile(r'^<svg [^>]*><!-- Source: ([^<>]*?) -->')

# Field and game art (cites its manual). Every other file in the folder is abstract.
GAME_ART = {'hero-calgames', 'motif-field', 'motif-field-dark', 'card-2', 'hero-archive'}

# REBUILT, 2026 Game Manual: FIELD width (5.2), ALLIANCE ZONE depth (5.3), HUB side and opening (5.4), in inches.
FIELD_W, ZONE, HUB, HUB_OPENING = 317.7, 158.6, 47.0, 41.7


def read(name):
    return (ART / (name + '.svg')).read_text(encoding='utf-8')


def parse(name):
    return ET.fromstring(read(name))


def points(el):
    nums = [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?', el.get('points') or '')]
    return list(zip(nums[0::2], nums[1::2]))


def area(pts):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2


def fill(el):
    return (el.get('fill') or '').lower()


def opacity(el):
    return float(el.get('fill-opacity') or 1)


def polygons(root):
    return [(points(el), el) for el in root.iter(NS + 'polygon')]


# ----------------------------------------------------------------------------- every file is one or the other
def test_only_field_and_game_art_cites_a_manual_and_all_of_it_does():
    for path in sorted(ART.glob('*.svg')):
        text = path.read_text(encoding='utf-8')
        m = SOURCE.match(text)
        if path.stem in GAME_ART:
            assert m, f'{path.name} shows a field or a game: it needs a Source comment that cites the game manual'
            assert 'https://firstfrc.blob.core.windows.net/frc' in m.group(1), f'{path.name}: cite the official manual'
            assert 'not FIRST artwork' in m.group(1)
        else:
            assert '<!--' not in text, f'{path.name} is abstract art: it names no game (add it to GAME_ART if it shows one)'


# ----------------------------------------------------------------------------- hero-home: abstract, not a field
def test_home_hero_is_an_abstract_network_not_an_invented_field():
    root = parse('hero-home')
    polys = polygons(root)
    assert polys, 'the hero has facets'
    for pts, el in polys:
        a = area(pts)
        outlined = el.get('stroke') and fill(el) in ('', 'none')
        assert not (outlined and a > 40_000), 'an outlined shape this large is a field boundary'
        assert not (fill(el) in (GOLD, GREEN) and a > 12_000), 'a colored area this large reads as an end zone'
        assert not (fill(el) == GOLD and opacity(el) < 0.5 and a > 3_000), \
            'gold at a low opacity over purple turns rose and reads as a red alliance zone: use white, lavender, or green'
        assert not (el.get('stroke') and len(pts) > 12), 'a stroked ring drawn on the floor is a center circle'
    # the only straight lines are the dashed stems under the nodes: no solid center line across the floor
    lines = list(root.iter(NS + 'line'))
    assert lines and all(el.get('stroke-dasharray') for el in lines), 'a solid line across the floor is a center line'
    # the grid floor fades out on every side through a mask, so it has no edge
    masks = {el.get('id') for el in root.iter(NS + 'mask')}
    masked = [el for el in root.iter(NS + 'g') if (el.get('mask') or '').startswith('url(#')]
    assert len(masked) >= 2 and all(el.get('mask')[5:-1] in masks for el in masked), 'the floor is a masked, borderless grid'
    # it is still the WRRF network: several gold nodes joined by links
    assert sum(1 for el in root.iter(NS + 'circle') if fill(el) == GOLD and opacity(el) == 1) >= 4


# ----------------------------------------------------------------------------- card-2: the REBUILT field, to scale
def test_card_2_is_the_rebuilt_field_with_the_hub_where_the_manual_puts_it():
    src = SOURCE.match(read('card-2')).group(1)
    assert '2026' in src and 'REBUILT' in src and 'TRENCH, BUMP, HUB, BUMP, TRENCH' in src and 'CENTER LINE' in src
    root = parse('card-2')
    # the carpet is the white rectangle; its height is the FIELD width (317.7 in.), which gives the drawing scale
    carpets = [el for el in root.iter(NS + 'rect') if fill(el) == WHITE and float(el.get('width')) > 150]
    assert len(carpets) == 1
    carpet = carpets[0]
    x0, y0, h = float(carpet.get('x')), float(carpet.get('y')), float(carpet.get('height'))
    k = h / FIELD_W
    hexes = [pts for pts, el in polygons(root) if len(pts) == 6 and fill(el) == GOLD]
    assert len(hexes) == 1, 'one HUB opening (the field has one HUB per alliance; this detail shows one alliance)'
    hx = sum(p[0] for p in hexes[0]) / 6
    hy = sum(p[1] for p in hexes[0]) / 6
    across = max(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a in hexes[0] for b in hexes[0])
    # the HUB stands at the edge of the ALLIANCE ZONE (158.6 in. from the wall), midway across: never at field center
    assert (hx - x0) / k == pytest.approx(ZONE + HUB / 2, rel=0.02), 'the HUB sits at the ALLIANCE ZONE edge'
    assert (hy - y0) / k == pytest.approx(FIELD_W / 2, rel=0.02), 'the HUB sits midway between the guardrails'
    assert across / k == pytest.approx(HUB_OPENING, rel=0.03), 'the hexagonal opening is 41.7 in. across'
    zones = [el for el in root.iter(NS + 'rect') if fill(el) == GREEN and el.get('fill-opacity') is None]
    assert any(float(el.get('width')) / k == pytest.approx(ZONE, rel=0.02) for el in zones), 'the ALLIANCE ZONE is 158.6 in. deep'


# ----------------------------------------------------------------------------- hero-archive: real seasons only
def test_archive_ribbon_shows_real_seasons_with_their_badge_drawings():
    text = read('hero-archive')
    src = SOURCE.match(text).group(1)
    years = [int(y) for y in re.findall(r'FRC (\d{4}) ', src)]
    assert len(years) >= 5 and years == sorted(set(years)), 'the comment lists each season on the ribbon once'
    for year in years:
        badge = (GAME / f'game-{year}.svg').read_text(encoding='utf-8')
        drawing = badge.split('<polygon points="40.5,0 48,0 48,7.5" fill="#FFB81C"/>', 1)[1].replace('</svg>', '').strip()
        assert drawing and drawing in text, f'the {year} stop is not the {year} badge drawing'
    assert 'never two seasons in one tile' in src


# ----------------------------------------------------------------------------- hero-history: slides, not videos
def test_conference_archive_hero_has_no_play_button():
    """The sessions were not recorded or streamed, so a card never shows a play triangle. Every gold triangle in the
    drawing is a Field Plate corner: a right triangle with two equal legs along the axes. A play button is not."""
    triangles = [pts for pts, el in polygons(parse('hero-history')) if len(pts) == 3 and fill(el) == GOLD and opacity(el) == 1]      # solid gold: not the faint background facets
    assert triangles, 'the cards keep their gold plate corners'
    for pts in triangles:
        xs, ys = sorted({round(p[0], 1) for p in pts}), sorted({round(p[1], 1) for p in pts})
        assert len(xs) == 2 and len(ys) == 2, f'{pts} is not a plate corner (a play button?)'
        assert xs[1] - xs[0] == pytest.approx(ys[1] - ys[0], abs=0.2), f'{pts} is not a plate corner'


# ----------------------------------------------------------------------------- badges: 2008 and 2016
def test_trackball_has_no_dots_and_the_portcullis_is_a_rectangular_frame():
    b2008 = ET.fromstring((GAME / 'game-2008.svg').read_text(encoding='utf-8'))
    assert len(list(b2008.iter(NS + 'circle'))) == 1, 'the 2008 TRACKBALL is one ball: dots on it read as eyes'
    b2016 = ET.fromstring((GAME / 'game-2016.svg').read_text(encoding='utf-8'))
    for el in b2016.iter(NS + 'path'):
        assert not re.search(r'[Aa]', el.get('d')), 'the 2016 Portcullis is a rectangular frame, not an arch'
    frame = [el for el in b2016.iter(NS + 'path') if fill(el) in ('', 'none') and float(el.get('stroke-width')) >= 2.4]
    assert frame and re.fullmatch(r'M[\d. ]+V[\d.]+H[\d.]+V[\d.]+', frame[0].get('d')), 'two uprights and a flat header'
