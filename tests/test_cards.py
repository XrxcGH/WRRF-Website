"""Share cards: the committed og-*.png files and the `python -m app card` renderer."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OG = ROOT / 'public' / 'assets' / 'img' / 'og'
HAS_FONTTOOLS = importlib.util.find_spec('fontTools') is not None and importlib.util.find_spec('brotli') is not None
needs_fonts = pytest.mark.skipif(not HAS_FONTTOOLS, reason='fontTools and brotli (requirements-dev.txt) not installed')
PALETTE = {(0x2A, 0x0B, 0x3B), (0x55, 0x1A, 0x73), (0xFF, 0xB8, 0x1C), (0x0B, 0x6E, 0x52), (0xEF, 0xE8, 0xF4),
           (0xFF, 0xFF, 0xFF)}


@pytest.mark.parametrize('name', ['og-wrrf.png', 'og-calgames.png', 'og-conference.png'])
def test_committed_cards_exist_at_1200_by_630(name):
    path = OG / name
    assert path.is_file(), f'{name}: run python -m app card (see app/cards.py)'
    with Image.open(path) as im:
        assert im.format == 'PNG' and im.size == (1200, 630)
        rgb = im.convert('RGB')
        assert rgb.getpixel((20, 300)) == (0x2A, 0x0B, 0x3B)       # Night background
        assert rgb.getpixel((1195, 4)) == (0xFF, 0xB8, 0x1C)       # Gold plate corner
    assert path.stat().st_size < 300_000


def test_logo_painter_draws_the_shipped_svg_faithfully():
    from app.cards import render_svg
    im = render_svg(ROOT / 'public' / 'assets' / 'img' / 'WRRF-Logo-Horizontal-Color.svg', 556)
    assert im.size[0] == 556 and im.size[1] in (279, 280)
    colors = {px[:3] for _n, px in im.getcolors(maxcolors=1 << 22) if px[3] == 255}
    assert (0x55, 0x1A, 0x73) in colors and (0xFF, 0xB8, 0x1C) in colors
    # the gold node has a purple center: the ring is drawn, not a solid disc
    s = 556 / 278.098
    cx, cy = round((18.10 + 19.882) * s), round((43.10 + 19.882) * s)
    assert im.getpixel((cx, cy))[:3] == (0x55, 0x1A, 0x73)
    assert im.getpixel((cx + round(5.2 * s), cy))[:3] == (0xFF, 0xB8, 0x1C)


def test_path_parser_handles_relative_and_curves():
    from app.cards import parse_path
    polys = parse_path('M0 0 10 0 10 10Z m20 0 h10 v10 q-5 5 -10 0 z M0 0 C1 1 2 2 3 3 L0 3')
    assert len(polys) == 3
    assert polys[0][:3] == [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
    assert polys[1][:3] == [(20.0, 0.0), (30.0, 0.0), (30.0, 10.0)]   # m after Z is relative to the subpath start
    assert polys[2][-1] == (0.0, 3.0)


@needs_fonts
def test_render_card_size_and_palette():
    from app.cards import render_card
    im = render_card('calgames', 'A competition weekend each fall', 'Off-season robotics competition')
    assert im.size == (1200, 630) and im.mode == 'RGB'
    assert (0xFF, 0xFF, 0xFF) in {im.getpixel((x, y)) for x in range(64, 700, 3) for y in range(300, 460, 3)}


@needs_fonts
@pytest.mark.parametrize('section, headline, kicker, message', [
    ('nope', 'Hello', '', 'Unknown section'),
    ('wrrf', '', '', 'headline is required'),
    ('wrrf', 'One — two', '', 'dashes'),
    ('wrrf', ' '.join(['Robotics'] * 20), '', 'too long'),
])
def test_render_card_refuses_bad_input(section, headline, kicker, message):
    from app.cards import CardError, render_card
    with pytest.raises(CardError, match=message):
        render_card(section, headline, kicker)


@needs_fonts
def test_cli_writes_a_card(tmp_path, capsys):
    from app.cli import main
    out = tmp_path / 'card.png'
    assert main(['card', 'conference', '--headline', 'Sessions and workshops for teams', '--out', str(out)]) == 0
    with Image.open(out) as im:
        assert im.size == (1200, 630)
    assert main(['card', 'moon', '--headline', 'x']) == 2


def test_missing_fonttools_gives_a_clear_error(monkeypatch):
    import builtins

    from app import cards
    cards._font_bytes.cache_clear()
    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name.startswith('fontTools'):
            raise ImportError('No module named fontTools')
        return real_import(name, *a, **k)
    monkeypatch.setattr(builtins, '__import__', fake_import)
    with pytest.raises(cards.CardError, match='requirements-dev.txt'):
        cards.font('Barlow-Bold.woff2', 20)
    cards._font_bytes.cache_clear()


def test_site_never_imports_the_card_renderer():
    for path in (ROOT / 'app').rglob('*.py'):
        if path.name in ('cards.py', 'cli.py'):
            continue
        text = path.read_text(encoding='utf-8')
        assert 'import cards' not in text and 'from .cards' not in text and 'fontTools' not in text, path
