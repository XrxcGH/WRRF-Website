"""Staff area spacing and layout rules that a static check can hold (final visual pass, staff owner).

Every sideways scroller in the staff styles gives its contents room for rings and outlines, the staff note stays one
paragraph, the events table keeps natural column widths, and staff timestamps never break between the time and its
suffix."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
STAFF_CSS = CSS_DIR / 'pages' / 'staff.css'
MAIN_CSS = CSS_DIR / 'styles.css'
MACROS = ROOT / 'app' / 'templates' / 'admin' / '_macros.html'


def rules(path: Path):
    """(selector, declarations) for every innermost rule block, at-rule wrappers flattened."""
    text = re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)
    return [(sel.strip().split('{')[-1].strip() if '{' in sel else sel.strip(), body)
            for sel, body in re.findall(r'([^{}]+)\{([^{}]*)\}', text)]


def staff_rules():
    out = [r for r in rules(STAFF_CSS)]
    out += [(sel, body) for sel, body in rules(MAIN_CSS) if 'admin' in sel]
    return out


def test_every_staff_scroller_pads_its_contents():
    """A container that scrolls or clips sideways needs padding or scroll-padding, so the first item's ring, outline,
    shadow and hover lift are not cut at the edge (the same class of defect as the CalGames year timeline)."""
    bad = []
    for sel, body in staff_rules():
        if not re.search(r'overflow(-x)?\s*:\s*(auto|scroll|hidden)', body):
            continue
        if sel.startswith('.admin-main summary') or 'details' in sel:
            continue
        if sel == '.admin-logo.is-placeholder':      # a text tile: the padding lives on .admin-logo
            continue
        # one run of text cut with an ellipsis (a clamped name, a one-line nav label) is not a scroller: it holds no
        # ring, outline or lifted item to cut, and padding under a line clamp would show part of the hidden line
        if re.search(r'text-overflow\s*:\s*ellipsis|(?<![\w])line-clamp\s*:', body) and '>' in sel and sel.split('>')[-1].strip().startswith('span'):
            continue
        if not re.search(r'(?<![\w-])(padding|scroll-padding)(-inline|-left|-block)?\s*:', body):
            bad.append(sel)
    assert not bad, 'staff scrollers without padding or scroll-padding: ' + '; '.join(bad)


def test_staff_nav_strip_snaps_inside_its_gutter():
    css = MAIN_CSS.read_text(encoding='utf-8')
    strip = re.search(r'\.admin-sidebar \.admin-nav \{[^}]*overflow-x: auto[^}]*\}', css)
    assert strip, 'the phone nav strip rule moved'
    assert 'scroll-padding-inline' in strip.group(0), 'snapping must respect the gutter or the first link is cut'
    jump = [body for sel, body in rules(STAFF_CSS) if sel == '.admin-jump ol']
    assert jump and 'scroll-padding-inline' in jump[0] and 'overflow-x: auto' in jump[0]


def test_admin_note_is_one_paragraph():
    """A flex row would turn every text run and <em> in the sentence into its own column."""
    for sel, body in rules(MAIN_CSS):
        if sel == '.admin-note':
            assert 'display: flex' not in body and 'display:flex' not in body


def test_events_table_keeps_natural_widths():
    css = MAIN_CSS.read_text(encoding='utf-8')
    assert 'table-layout: fixed' not in css.split('.admin-table--events')[1].split('}')[0], \
        'a fixed layout with percentage columns clips the Delete button'
    assert not re.search(r'\.admin-table--events th:nth-child\(\d\)\s*\{\s*width', css)


def test_dashboard_feed_columns_follow_the_panel_not_the_screen():
    css = STAFF_CSS.read_text(encoding='utf-8')
    assert '@container (min-width' in css and 'container-type: inline-size' in css
    assert not re.search(r'@media[^{]*\{\s*\.admin-feed--columns', css), 'feed columns must not use viewport queries'


def test_savebar_button_never_wraps():
    css = MAIN_CSS.read_text(encoding='utf-8')
    line = next(ln for ln in css.splitlines() if ln.strip().startswith('.admin-savebar .btn {'))
    assert 'white-space: nowrap' in line


def test_dropzone_label_matches_every_other_field_label():
    assert 'class="label-text field-label"' in MACROS.read_text(encoding='utf-8')


def test_staff_time_does_not_break_between_time_and_suffix():
    from app.routes.admin import staff_time
    text = staff_time('2026-11-12T12:56:00Z')
    assert text == 'November 12, 2026, 4:56 a.m. PT', repr(text)


def test_staff_time_writes_the_hour_without_minutes():
    """The copy standards write on-the-hour times without ":00" (this also keeps the rendered-page copy test steady)."""
    from app.routes.admin import staff_time
    nb = chr(160)
    assert staff_time('2026-11-12T15:00:00Z') == f'November 12, 2026, 7{nb}a.m.{nb}PT'
    assert staff_time('2026-11-12T15:05:00Z') == f'November 12, 2026, 7:05{nb}a.m.{nb}PT'
