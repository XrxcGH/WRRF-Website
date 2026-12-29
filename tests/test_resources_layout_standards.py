"""Static spacing standards for the resources, trust, merch and privacy page sheets (final visual pass, 2026-11-12):
scrollers keep padding and scroll-padding so rings and lifts are never clipped, the phone chip row fades at its edge,
and the card art and hero aside caps that left dead bands are gone."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / 'public' / 'assets' / 'css' / 'pages'
SHEETS = ['resources.css', 'trust.css', 'merch.css', 'privacy.css']


def rules(css: str):
    """(selector, body) for every flat rule, including the ones inside @media blocks."""
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    return [(m.group(1).strip(), m.group(2)) for m in re.finditer(r'([^{}@][^{}]*)\{([^{}]*)\}', css)]


def test_every_scrolling_row_declares_padding_and_scroll_padding():
    for name in SHEETS:
        for selector, body in rules((PAGES / name).read_text(encoding='utf-8')):
            if re.search(r'overflow(-x|-y)?\s*:\s*(auto|scroll)', body):
                assert re.search(r'padding(-inline|-block|-left|-right)?\s*:', body), f'{name}: {selector} scrolls without padding'
                assert 'scroll-padding' in body, f'{name}: {selector} scrolls without scroll-padding'


def test_phone_chip_row_has_room_for_focus_rings_and_a_fade():
    body = next(b for s, b in rules((PAGES / 'resources.css').read_text(encoding='utf-8'))
                if '.resources-filter .chip-group' in s and 'overflow-x' in b)
    assert 'padding-block: var(--space-2)' in body            # 8px: the 3px outline plus 2px offset needs 5px
    assert 'scroll-padding-inline' in body and 'mask-image' in body


def test_trust_step_extra_and_status_keep_their_distance_from_the_text_above():
    css = (PAGES / 'trust.css').read_text(encoding='utf-8')
    assert 'margin-block-start: auto !important' not in css
    form = next(b for s, b in rules(css) if s == '.trust-address--form')
    assert 'gap: var(--space-5)' in form                       # caption to button: at least 20px
    assert re.search(r'\.trust-head \.page-head-summary \+ \.trust-status \{ margin-block-start: var\(--space-5\)', css)


def test_trust_hero_card_and_art_are_not_capped_small():
    css = (PAGES / 'trust.css').read_text(encoding='utf-8')
    assert 'max-width: 360px; padding' not in css             # the aside card grows with the hero
    assert '.trust-split > .media-frame' in css and 'clamp(320px, 26vw, 460px)' in css


def test_wrapped_notes_balance_their_lines():
    res = (PAGES / 'resources.css').read_text(encoding='utf-8')
    # Fluid tiles (November 2026): the note is centered display text outside every tile, so it still balances, but
    # through the shared switch (--wrap-display), which turns greedy inside a tile (tile rule R3).
    assert re.search(r'\.resources-costs-note \{[^}]*text-wrap: var\(--wrap-display, balance\)', res)
    assert re.search(r'\.resources-costs-note \{[^}]*max-width: min\(100%, 110ch\)', res)
    priv = (PAGES / 'privacy.css').read_text(encoding='utf-8')
    assert re.search(r'\.privacy-email-note \{[^}]*gap: var\(--space-5\) var\(--space-3\)', priv)


def test_hyphenated_words_stay_together_in_merch_and_donate_text():
    macro = (ROOT / 'app' / 'templates' / 'pages' / '_hold.html').read_text(encoding='utf-8')
    assert 'nowrap' in macro
    for page in ('merch.html', 'donate.html'):
        assert 'import hold' in (ROOT / 'app' / 'templates' / 'pages' / page).read_text(encoding='utf-8')


def test_privacy_section_titles_share_one_capitalization():
    from app import content
    rows = content.LISTS['privacy_sections']
    small = {'a', 'an', 'the', 'and', 'but', 'or', 'nor', 'for', 'of', 'in', 'on', 'at', 'to', 'by', 'as', 'up'}
    for row in rows:
        words = row['title'].split()
        for i, w in enumerate(words):
            assert w[0].isupper() or (i and w in small), f'{row["title"]!r}: {w!r}'
