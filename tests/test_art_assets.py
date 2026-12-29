"""Brand artwork, icons and the media()/art() macros (art agent).

Checks: every artwork file the macros can reference exists, is well-formed SVG with a viewBox, uses palette colours
only, carries no script, no external reference and no text, and stays under 60 KB; every icon name in the shared
contract exists and is a clean 24px stroke icon; the macros render an uploaded image when the block has one and brand
artwork (never a placeholder, never a broken image) when it does not; the stylesheet has the classes the art API
documents; the style guide shows every icon and every illustration.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from flask import render_template_string

ROOT = Path(__file__).resolve().parent.parent
ART_DIR = ROOT / 'public' / 'assets' / 'img' / 'art'
UI = ROOT / 'app' / 'templates' / 'partials' / 'ui.html'
CSS = ROOT / 'public' / 'assets' / 'css' / 'styles.css'

PALETTE = {'#2a0b3b', '#551a73', '#ffb81c', '#0b6e52', '#1e1726', '#625b6b', '#efe8f4', '#fff2cf', '#e1f1ea', '#f4f2f6',
           '#ffffff'}
HEROES = ['hero-home', 'hero-about', 'hero-calgames', 'hero-conference', 'hero-resources', 'hero-volunteer',
          'hero-calendar', 'hero-merch', 'hero-contact',
          # page variants (review XS-03, VC-07): every page and sub-page has its own illustration
          'hero-board', 'hero-interns', 'hero-documents', 'hero-archive', 'hero-history', 'hero-season', 'hero-search']
CARDS = ['card-%d' % i for i in range(1, 13)]
MOTIFS = ['motif-network', 'motif-field', 'motif-grid', 'motif-facets']
DIVIDERS = ['divider-facets-top', 'divider-facets-bottom']
CONTRACT_ART = HEROES + CARDS + MOTIFS + DIVIDERS
CONTRACT_ICONS = ('trophy bolt gear robot wrench code bulb school graduation map ticket shirt bag megaphone mic presentation '
                  'clipboard book video camera shield award target rocket handshake team question check-circle hammer puzzle '
                  'sparkle flag-checkered route layers stage field parking food accessibility wifi bus newspaper gift '
                  'hand-heart lightning-calendar').split()
EXISTING_ICONS = ('arrow-right arrow-up-right calendar check chevron-down chevron-right clock close copy document download '
                  'edit external eye eye-off filter flag folder globe grip heart home image info link list lock logout mail '
                  'map-pin menu minus phone play plus save search settings sort star trash undo upload user users '
                  'warning').split()
SVG_NS = '{http://www.w3.org/2000/svg}'
ALLOWED_TAGS = {'svg', 'defs', 'g', 'path', 'polygon', 'polyline', 'line', 'circle', 'ellipse', 'rect', 'clipPath', 'mask',
                'linearGradient', 'radialGradient', 'stop'}

IMPORT = '{% from "partials/ui.html" import media, art, icon, icon_tile, divider with context %}'


def ui_module(app):
    with app.test_request_context('/'):
        return app.jinja_env.get_template('partials/ui.html').module


def render(app, source, **ctx):
    with app.test_request_context('/'):
        return render_template_string(IMPORT + source, **ctx)


def art_files():
    return sorted(ART_DIR.glob('*.svg'))


GAME_DIR = ART_DIR / 'game'
GAME_YEARS = list(range(2008, 2027))
# Artwork that shows a field, a game or game pieces: it must depict a real FRC season faithfully and cite the game
# manual it was drawn from (owner's GAME ART RULE). The rest of the art is abstract (nodes, facets, documents).
# card-2 is the REBUILT field detail (Fable visual pass FV-CG-01). hero-archive shows several seasons, so its own
# checks (and the abstract hero-home's) are in tests/test_art_game_rule.py.
GAME_ART = ['hero-calgames', 'motif-field', 'motif-field-dark', 'card-2']
SOURCE_COMMENT = re.compile(r'^<svg [^>]*><!-- Source: ([^<>]*?) -->')


def game_files():
    return sorted(GAME_DIR.glob('*.svg'))


def strip_source(text):
    """The one allowed comment: '<!-- Source: ... -->' straight after the <svg> tag (it may carry the manual URL)."""
    return SOURCE_COMMENT.sub(lambda m: m.group(0).split('<!--')[0], text, count=1)


# ----------------------------------------------------------------------------- files
def test_every_contract_art_file_exists():
    missing = [n for n in CONTRACT_ART if not (ART_DIR / (n + '.svg')).is_file()]
    assert not missing, f'missing artwork: {missing}'


def test_every_art_file_the_macro_knows_exists_and_matches_its_size(app):
    art = ui_module(app).ART
    assert set(CONTRACT_ART) <= set(art), sorted(set(CONTRACT_ART) - set(art))
    for name, (w, h) in art.items():
        path = ART_DIR / (name + '.svg')
        assert path.is_file(), f'the macro references {name}.svg, which does not exist'
        root = ET.parse(path).getroot()
        vb = [float(v) for v in root.get('viewBox').split()]
        assert vb == [0, 0, w, h], f'{name}: viewBox {vb} does not match the macro size {(w, h)}'
    # nothing in the folder is unknown to the macro (a stray file would never be used)
    assert {p.stem for p in art_files()} == set(art)


def test_dark_motif_twins_exist_for_band_art():
    for name in MOTIFS:
        assert (ART_DIR / (name + '-dark.svg')).is_file(), f'{name}-dark.svg is needed by band--art on dark bands'


def test_every_frc_season_has_a_game_badge_and_the_partial_names_it(app):
    assert [p.stem for p in game_files()] == ['game-%d' % y for y in GAME_YEARS], 'one badge per season 2008 to 2026'
    for path in game_files():
        root = ET.parse(path).getroot()
        assert root.get('viewBox') == '0 0 48 48' and root.get('width') == '48' and root.get('height') == '48', path.name
    with app.test_request_context('/'):
        games = app.jinja_env.get_template('partials/game.html').module.GAMES
    assert sorted(games) == GAME_YEARS, 'GAMES covers every season 2008 to 2026'
    assert all(isinstance(v, str) and v.strip() for v in games.values())


@pytest.mark.parametrize('path', [ART_DIR / (n + '.svg') for n in GAME_ART] + game_files(), ids=lambda p: p.stem)
def test_game_art_cites_its_source(path):
    """Field and game art is drawn from FIRST's official game manual for one named season, cited in the file."""
    text = path.read_text(encoding='utf-8')
    m = SOURCE_COMMENT.match(text)
    assert m, f'{path.name} has no <!-- Source: ... --> comment straight after the <svg> tag'
    src = m.group(1)
    assert 'https://firstfrc.blob.core.windows.net/frc' in src, f'{path.name}: cite the official manual URL'
    assert re.search(r'Section|\(\d+\.\d', src), f'{path.name}: cite the manual section'
    assert 'not FIRST artwork' in src, f'{path.name}: original drawing, not a copy of FIRST artwork'
    year = re.search(r'game-(\d{4})', path.stem)
    if year:
        assert src.startswith('FRC %s ' % year.group(1)), f'{path.name}: the comment names its season'
    else:
        assert '2026' in src and 'REBUILT' in src, f'{path.name}: CalGames 2026 plays the 2026 FRC game, REBUILT'
    assert text.count('<!--') == 1


@pytest.mark.parametrize('path', art_files() + game_files(), ids=lambda p: p.parent.name + '/' + p.stem)
def test_art_file_is_clean_svg(path):
    raw = path.read_bytes()
    assert len(raw) < 60 * 1024, f'{path.name} is {len(raw)} bytes (limit 60 KB)'
    text = strip_source(raw.decode('utf-8'))
    root = ET.fromstring(text)                                  # well-formed XML
    assert root.tag == SVG_NS + 'svg'
    assert root.get('viewBox'), 'every artwork has a viewBox so it scales to any size'
    assert root.get('width') and root.get('height')
    # palette colours only: every hex literal is a brand colour, and no other colour syntax is used
    for value in re.findall(r'#[0-9A-Fa-f]{3,8}\b', text):
        assert value.lower() in PALETTE, f'{path.name}: off-palette colour {value}'
    assert not re.search(r'\b(?:rgb|rgba|hsl|hsla|oklch|lab|color-mix)\(', text), f'{path.name}: colour function'
    for attr in ('fill', 'stroke', 'stop-color'):
        for value in re.findall(rf'\b{attr}="([^"]+)"', text):
            assert value == 'none' or value.startswith('#') or value.startswith('url(#'), f'{path.name}: {attr}="{value}"'
    # no script, no event handlers, no styles, no text, no embedded or external resources, no editor leftovers
    lowered = text.lower()
    for banned in ('<script', '<style', '<foreignobject', '<image', '<text', '<use', '<a ', 'javascript:', 'data:',
                   '<!--', '<?xml', '<!doctype', '<metadata', 'inkscape', 'sodipodi', 'adobe', 'sketch'):
        assert banned not in lowered, f'{path.name}: contains {banned!r}'
    assert not re.search(r'\son[a-z]+\s*=', text), f'{path.name}: event handler attribute'
    assert 'style=' not in text
    for url in re.findall(r'url\(([^)]*)\)', text):
        assert url.startswith('#'), f'{path.name}: external reference {url}'
    assert not re.search(r'\b(?:xlink:)?href=', text), f'{path.name}: href'
    assert re.findall(r'https?://[^"\s]+', text) == ['http://www.w3.org/2000/svg'], f'{path.name}: external URL'
    for el in root.iter():
        assert el.tag.replace(SVG_NS, '') in ALLOWED_TAGS, f'{path.name}: unexpected element {el.tag}'
    # ids referenced by url(#id) are defined in the same file
    ids = {el.get('id') for el in root.iter() if el.get('id')}
    for ref in re.findall(r'url\(#([^)]+)\)', text):
        assert ref in ids, f'{path.name}: url(#{ref}) has no target'


def test_hero_and_card_art_shapes():
    for name in HEROES:
        root = ET.parse(ART_DIR / (name + '.svg')).getroot()
        assert root.get('viewBox') == '0 0 1200 800', f'{name} is a 3:2 illustration'
        # transparent background: no full-canvas opaque rectangle
        for rect in root.iter(SVG_NS + 'rect'):
            full = rect.get('width') == '1200' and rect.get('height') == '800'
            assert not (full and (rect.get('fill') or '').startswith('#') and rect.get('fill').lower() != '#ffffff'), name
        assert '#FFB81C' in (ART_DIR / (name + '.svg')).read_text(encoding='utf-8'), f'{name} carries the gold node'
    for name in CARDS:
        assert ET.parse(ART_DIR / (name + '.svg')).getroot().get('viewBox') == '0 0 400 400', f'{name} is square'
    for name in DIVIDERS:
        root = ET.parse(ART_DIR / (name + '.svg')).getroot()
        assert root.get('preserveAspectRatio') == 'none', f'{name} stretches to the band width'
    texts = {name: (ART_DIR / (name + '.svg')).read_text(encoding='utf-8') for name in HEROES + CARDS}
    assert len(set(texts.values())) == len(texts), 'every illustration is distinct'


# ----------------------------------------------------------------------------- icons
def test_every_contract_icon_exists_and_existing_names_stay(app):
    icons = ui_module(app).ICONS
    missing = [n for n in CONTRACT_ICONS + EXISTING_ICONS if n not in icons]
    assert not missing, f'missing icons: {missing}'


def test_icons_are_clean_stroke_paths(app):
    icons = ui_module(app).ICONS
    for name, body in icons.items():
        ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg">' + body + '</svg>')       # well-formed
        assert not re.search(r'#[0-9A-Fa-f]{3,8}\b|rgb\(|style=|<script|\son\w+=', body), f'{name}: colour, style or script'
        for value in re.findall(r'\b(?:fill|stroke)="([^"]+)"', body):
            assert value in ('none', 'currentColor'), f'{name}: {value}'
        # stays on the 24px grid (with the 1px half-stroke margin)
        for number in re.findall(r'(?<![\w.])-?\d+(?:\.\d+)?', re.sub(r'[a-zA-Z]', ' ', ' '.join(re.findall(r'\bd="([^"]+)"', body)))):
            assert -24 <= float(number) <= 24, f'{name}: coordinate {number} is off the 24px grid'
    assert len(set(icons.values())) == len(icons), 'no two icon names share a drawing'


def test_icon_macro_renders_decorative_svg(app):
    html = render(app, "{{ icon('trophy') }}|{{ icon('no-such-icon') }}|{{ icon_tile('gear', 'gold', 'lg') }}")
    known, unknown, tile = html.split('|')
    assert 'aria-hidden="true"' in known and 'stroke="currentColor"' in known and 'viewBox="0 0 24 24"' in known
    assert '<circle cx="12" cy="12" r="4"/>' in unknown, 'an unknown icon name draws a dot, never an error'
    assert 'class="icon-tile icon-tile--gold icon-tile--lg"' in tile and 'aria-hidden="true"' in tile and '<svg' in tile


# ----------------------------------------------------------------------------- macros
def test_media_renders_brand_art_when_the_block_is_empty(app):
    html = render(app, "{{ media('x_hero_image', 'hero-calgames') }}", blocks={'x_hero_image': '', 'x_hero_image_alt': ''})
    assert '/assets/img/art/hero-calgames.svg' in html
    assert 'class="media media--art media--art-hero"' in html
    assert 'alt=""' in html and 'aria-hidden="true"' in html, 'artwork is decorative'
    assert 'width="1200"' in html and 'height="800"' in html and 'loading="lazy"' in html and 'decoding="async"' in html
    assert 'placeholder' not in html.lower()


def test_media_renders_the_uploaded_image_with_its_alt_text(app):
    blocks = {'x_hero_image': '/media/abc123.jpg', 'x_hero_image_alt': 'Robots on the field <b>'}
    html = render(app, "{{ media('x_hero_image', 'hero-calgames', cls='media--bare', eager=true, sizes='50vw') }}", blocks=blocks)
    assert 'src="/media/abc123.jpg"' in html and 'hero-calgames.svg' not in html
    assert 'alt="Robots on the field &lt;b&gt;"' in html, 'alt text comes from <key>_alt and is escaped'
    assert 'media--art' not in html and 'aria-hidden' not in html
    assert 'loading="eager"' in html and 'sizes="50vw"' in html


@pytest.mark.parametrize('bad', ['javascript:alert(1)', 'https://example.com/x.png', '//evil.test/x.png', '../secret.png',
                                 '/media/../../etc/passwd', 'data:image/png;base64,AAAA', '<img src=x>'])
def test_media_falls_back_to_art_for_an_unsafe_path(app, bad):
    html = render(app, "{{ media('x_image', 'card-3') }}", blocks={'x_image': bad, 'x_image_alt': 'x'})
    assert '/assets/img/art/card-3.svg' in html and 'media--art-card' in html
    assert bad not in html


def test_media_never_breaks(app):
    # unknown key, unknown fallback, no key at all, and an import without context all render artwork
    html = render(app, "{{ media('no_such_block_image', 'no-such-art') }}|{{ media('', 'card-99') }}|{{ art('nope') }}", blocks={})
    a, b, c = html.split('|')
    assert 'hero-home.svg' in a and 'card-1.svg' in b and 'hero-home.svg' in c
    with app.test_request_context('/'):
        plain = render_template_string('{% from "partials/ui.html" import media %}{{ media("x_image", "hero-about") }}')
    assert 'hero-about.svg' in plain
    for chunk in (a, b, c, plain):
        src = re.search(r'src="/assets/([^"?]+)', chunk).group(1)
        assert (ROOT / 'public' / 'assets' / src).is_file()


def test_media_row_source_frame_and_caption(app):
    html = render(app, "{{ media('', 'card-2', src=row.image, alt=row.image_alt, frame='4x3 plate') }}",
                  row={'image': '/media/team.webp', 'image_alt': 'A drive team'})
    assert html.startswith('<div class="media-frame media-frame--4x3 media-frame--plate">')
    assert 'src="/media/team.webp"' in html and 'alt="A drive team"' in html
    html = render(app, "{{ media('x_image', 'hero-about', frame='16x9', caption=cap) }}", blocks={'x_image': ''}, cap='Pit <row>')
    assert html.startswith('<figure class="media-frame media-frame--16x9 media-frame--captioned">')
    assert '<figcaption class="media-caption">Pit &lt;row&gt;</figcaption></figure>' in html
    # no caption and no frame: the bare image, no wrapper
    assert render(app, "{{ media('x_image', 'hero-about') }}", blocks={}).startswith('<img ')
    assert render(app, "{{ art('hero-about', caption='Text') }}").startswith('<figure class="media-frame media-frame--captioned">')


def test_art_and_divider_macros(app):
    html = render(app, "{{ art('hero-contact', 'art-bg art-bg--end') }}|{{ divider('bottom', 'fog') }}|{{ divider('top', 'night', 'divider--tall') }}")
    bg, bottom, top = html.split('|')
    assert 'class="media media--art media--art-hero art-bg art-bg--end"' in bg and 'alt=""' in bg
    assert bottom == '<div class="divider divider--bottom divider--to-fog" aria-hidden="true"></div>'
    assert top == '<div class="divider divider--top divider--to-night divider--tall" aria-hidden="true"></div>'


# ----------------------------------------------------------------------------- stylesheet and style guide
def test_stylesheet_has_the_documented_art_classes():
    css = CSS.read_text(encoding='utf-8')
    for selector in ('.media {', '.media--art-hero', '.media--bare', '.media-frame--3x2', '.media-frame--16x9', '.media-frame--4x3',
                     '.media-frame--1x1', '.media-frame--plate', '.media-frame--corner', '.media-caption', '.media-duo',
                     '.icon-tile', '.icon-tile--gold', '.icon-row', '.icon-card', '.art-bg', '.art-bg--cover', '.has-art-bg',
                     '.band--art', '.band--art-network', '.band--art-field', '.band--art-grid', '.band--art-facets',
                     '.band--art-sides', '.divider', '.divider--top', '.divider--bottom', '.divider--to-fog', '.media--float'):
        assert selector in css, f'styles.css is missing {selector}'
    for name in MOTIFS:
        assert f"url('../img/art/{name}.svg')" in css and f"url('../img/art/{name}-dark.svg')" in css
    for name in DIVIDERS:
        assert f"url('../img/art/{name}.svg')" in css
    section = css[css.index('/* 16. Media, brand artwork'):]
    assert '@media (prefers-reduced-motion: reduce)' in section, 'art motion has a reduced-motion path'
    assert 'letter-spacing' not in section
    assert not re.findall(r'#[0-9A-Fa-f]{3,8}\b', section), 'the art section uses tokens, never colour literals'


def test_styleguide_shows_every_icon_and_illustration(client):
    res = client.get('/styleguide')
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    for name in HEROES + CARDS:
        assert f'/assets/img/art/{name}.svg' in html, f'the style guide does not show {name}'
    for name in CONTRACT_ICONS + EXISTING_ICONS:
        assert f'<span>{name}</span>' in html, f'the style guide does not list the icon {name}'
    for cls in ('band--art-network', 'band--art-field', 'band--art-grid', 'band--art-facets', 'divider--bottom', 'art-bg',
                'media-frame--plate', 'media-duo', 'icon-row', 'icon-card', 'media-caption'):
        assert cls in html, f'the style guide has no example of {cls}'
    # decorative artwork never needs alt text; nothing in the art sections is a broken or placeholder image
    for img in re.findall(r'<img[^>]+media--art[^>]*>', html):
        assert 'alt=""' in img and 'aria-hidden="true"' in img
    assert not re.search(r'\son[a-z]+\s*=\s*["\']', html)
