"""Guards for the low-severity public polish items of the second recheck (RC2-01, RC2-09, RC2-10, RC2-12).

Each fix was measured in a browser at eight widths (320 to 2560); what a test client cannot measure is pinned here as
checks on the stylesheets, the browser script, and the rendered markup, so the decisions do not drift back.
"""
from __future__ import annotations

import re
from pathlib import Path

from page_support import main_html, set_list

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
PAGES = CSS_DIR / 'pages'
JS = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
TOUCH = '@media (pointer: coarse), (max-width: 767.98px)'


def _css(path: Path) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8').replace('\r\n', '\n'), flags=re.S)


def _rule(css: str, selector: str) -> str:
    m = re.search(r'(?:^|\}|\n)\s*' + re.escape(selector) + r' \{([^}]*)\}', css)
    assert m, f'no rule for {selector}'
    return m.group(1)


def _block(css: str, opener: str) -> str:
    """The body of an at-rule written over several lines (opener, indented rules, closing brace at column zero)."""
    rest = css.split(opener + ' {\n', 1)
    assert len(rest) == 2, f'no block {opener}'
    return rest[1][:rest[1].index('\n}')]


# RC2-01: season strip, keyboard focus --------------------------------------------------------------------------------
def test_a_focused_season_tile_is_brought_whole_into_the_strip():
    """Tabbing to 2024 at 390 left the tile at x 296 to 428 of 390: the browser brought it just inside the edge and
    scroll snapping pulled the strip back. The script now moves a cut tile to the start line (a snap position)."""
    feature = JS.split("feature('strip-focus'", 1)
    assert len(feature) == 2, 'the strip-focus feature is gone'
    body = feature[1].split("\n  feature('", 1)[0]
    assert "$$('.calgames-seasons')" in body and "'focusin'" in body
    # it waits for the browser's own scroll and the snap to settle before it measures
    assert body.count('requestAnimationFrame') == 2
    # only keyboard focus moves the strip (a tap follows the link), and a tile that is already whole stays put
    assert "matches(':focus-visible')" in body
    assert 'ir.left >= sr.left + start - 1 && ir.right <= sr.right - end + 1' in body
    # the target is the tile on the scroll-padding line, clamped to the end of the strip, so snapping agrees with it
    assert 'scrollPaddingLeft' in body and 'paddingRight' in body
    assert 'clamp(strip.scrollLeft + ir.left - sr.left - start, 0, strip.scrollWidth - strip.clientWidth)' in body
    # reduced motion: the strip jumps instead of gliding
    assert "!calm() && strip.scrollTo" in body and 'strip.scrollLeft = left' in body


def test_season_strip_end_padding_is_wider_than_its_fade():
    """The script treats the strip's end padding as the zone a focused tile must stay clear of; that only holds while
    the padding (gutter plus 24px) is wider than the 36px fade."""
    css = _css(PAGES / 'calgames.css')
    strip = re.search(r'@media \(max-width: 599\.98px\) \{\s*ol\.calgames-seasons \{([^}]*)\}', css).group(1)
    assert 'padding: var(--space-2) calc(var(--gutter) + var(--space-5)) var(--space-3) var(--gutter)' in strip
    assert 'calc(100% - 36px), transparent' in strip
    assert 'scroll-snap-type: x proximity' in strip and 'scroll-padding-inline: var(--gutter)' in strip
    assert '.calgames-season { margin: 0; scroll-snap-align: start; }' in css


# RC2-09: Document Library, the title as a touch target ---------------------------------------------------------------
def test_library_title_link_takes_the_whole_row_on_touch_screens():
    """The title link was one 24px line on phones. It now covers its row (80px or more) the way .card-link covers a
    card, and the download button stays its own target above it."""
    css = _css(PAGES / 'resources.css')
    touch = _block(css, TOUCH)
    rows = ':is(.documents-list, .resources-featured-list)'          # the library, and "New in the Library" on Resources
    assert rows + ' .doc-row { position: relative; isolation: isolate; }' in touch
    assert rows + ' .doc-title::after { content: ""; position: absolute; inset: 0; z-index: 1; }' in touch
    assert '.documents-list .documents-get, .resources-featured-list .doc-action { position: relative; z-index: 2; }' in touch
    # only inside that query: with a mouse the description and the dates stay selectable text
    assert css.count('.doc-title::after') == 1
    # the row is never shorter than the 44px target: 12px of padding above and below a 56px file badge
    styles = _css(CSS_DIR / 'styles.css')
    assert 'height: 56px' in _rule(styles, '.doc-badge')
    assert 'padding-block: var(--space-3)' in _rule(css, '.documents-list .doc-row')


def test_library_row_holds_the_title_link_and_the_download_button_as_two_links(app):
    from app import cms_store, db
    with app.app_context():
        folder = db.scalar('SELECT id FROM doc_categories WHERE slug = ?', ['calgames'])
        db.run('INSERT INTO documents (category_id, title, description, stored_name, original_name, mime, size, '
               'visibility, uploaded_at, status, adopted_on) VALUES (?, ?, ?, ?, ?, ?, 96000, ?, ?, ?, ?)',
               [folder, 'Team Packet 2026', 'What to bring and when.', 'team-packet-2026.bin', 'Packet.pdf',
                'application/pdf', 'public', '2026-06-01T09:00:00', 'reference', None])
        cms_store.invalidate()
    body = main_html(app.test_client().get('/documents').get_data(as_text=True))
    row = re.search(r'<li class="doc-row"[^>]*>(.*?)</li>', body, re.S).group(1)
    links = re.findall(r'<a class="([^"]+)"', row)
    assert links == ['doc-title', 'btn btn--outline-purple btn--sm btn--icon documents-get'], links
    # the stretched title must not swallow the download button: it comes later in the row and sits above (z-index 2)
    assert row.index('class="doc-title"') < row.index('documents-get')


# RC2-10: Calendar, the event pills --------------------------------------------------------------------------------------
def test_calendar_pills_reach_44px_on_touch_and_stack_12px_apart():
    """styles.css gives .cal-pill 44px on touch screens, but calendar.css loads later and its 36px won: the pills
    measured 324 x 36 at 390. The page sheet now restates the touch height after its own base rule."""
    css = _css(PAGES / 'calendar.css')
    base = css.index('.cal-pill {')
    assert 'min-height: 36px' in _rule(css, '.cal-pill')
    touch = TOUCH + ' { .cal-pill { min-height: 44px; } }'
    assert touch in css and css.index(touch) > base, 'the touch height must come after the 36px base rule'
    # stacked pills (and the wrapped "dates still to come" pills) keep 12px between them
    assert 'gap: var(--space-3)' in _rule(css, '.cal-month-events')
    assert 'gap: var(--space-3)' in _rule(css, '.cal-undated-list')
    # the shared rule still names the pill, so a page without calendar.css keeps the target too
    shared = _block(_css(CSS_DIR / 'styles.css'), TOUCH)
    assert '.cal-pill' in shared and 'min-height: 44px' in shared


def test_calendar_subscribe_band_keeps_its_pattern_clear_of_the_centred_copy(client):
    """Found on the 2560 screenshot: the grid motif ran under the centred line (a plus mark through "they", a node
    against "New"). Every other centred band clears its middle with band--art-sides; this one now does too."""
    body = main_html(client.get('/calendar').get_data(as_text=True))
    band = re.search(r'<section class="([^"]*)" id="subscribe">', body).group(1).split()
    assert {'band--art', 'band--art-grid', 'band--art-sides', 'band--art-soft', 'cal-subscribe'} <= set(band)
    sides = _rule(_css(CSS_DIR / 'styles.css'), '.band--art-sides::before')
    assert 'transparent 34%, transparent 66%' in sides


# RC2-12: Contact, the topic chips ---------------------------------------------------------------------------------------
def test_topic_chip_that_half_a_row_cannot_hold_takes_a_whole_row():
    """At 390 "Media or photo removal" and "Accessibility or accommodation" broke in two inside half-width chips.
    From 340px of form width the chips are a flex row: each asks for half, none goes under its one-line width."""
    css = _css(PAGES / 'contact.css')
    wider = _block(css, '@container contact-form (min-width: 340px) and (max-width: 519.98px)')
    assert '.contact-topic-grid { display: flex; }' in wider
    chip = re.search(r'\.contact-topic-chip \{([^}]*)\}', wider).group(1)
    # half a row each (less a hair, so two halves and the gap never round past the row), free to grow into a lone row
    assert 'flex: 1 1 calc(50% - var(--space-2) / 2 - 0.1px)' in chip
    # never narrower than the words on one line, never wider than the row (a very long label still wraps)
    assert 'min-width: fit-content' in chip
    assert 'nowrap' not in wider
    # the phone rule it builds on: 8px gaps, the note under the chips on its own row, labels allowed to wrap
    phone = _block(css, '@container contact-form (max-width: 519.98px)')
    assert 'gap: var(--space-2)' in phone and 'white-space: normal' in phone
    assert 'flex-basis: 100%' in _rule(css, '.contact-topic-note') and 'order: 2' in _rule(css, '.contact-topic-note')
    assert 'flex-wrap: wrap' in _rule(css, '.contact-topic-grid')


def test_narrowest_phones_keep_the_two_column_grid_and_its_marked_rows(app, client):
    """Under 340px of form width (a 320px phone) half a row holds only four of the eleven labels, so measuring there
    would turn the form into eleven bars. That tier keeps the grid and the rows the template marks."""
    css = _css(PAGES / 'contact.css')
    narrow = _block(css, '@container contact-form (max-width: 339.98px)')
    assert '.contact-topic-chip--wide { grid-column: 1 / -1; }' in narrow
    body = main_html(client.get('/contact').get_data(as_text=True))
    wide = re.findall(r'<label class="contact-topic-chip contact-topic-chip--wide" for="topic-([^"]+)">', body)
    assert {'photos', 'accessibility'} <= set(wide)
    # a staff label of any length keeps its chip and its written place
    set_list(app, 'contact_form_topics', [
        {'label': 'One', 'key': 'one'},
        {'label': 'A very long topic label that staff typed for the contact form', 'key': 'long'},
        {'label': 'Two', 'key': 'two'}])
    body = main_html(client.get('/contact').get_data(as_text=True))
    assert re.findall(r'for="topic-([^"]+)"', body) == ['one', 'long', 'two']
