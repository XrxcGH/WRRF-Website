"""Final-pass fixes in the global layer: the back-to-top button's resting corner and two focus rings.

Checked in a browser at 320 to 1440 (scrolled to the end of every page, and by Tab focus); these tests pin the code
that carries each fix so a later edit cannot quietly undo it.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
CSS = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
CALGAMES = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8')


def test_last_band_keeps_the_back_to_top_corner_clear():
    """At the end of the page the button rests just above the footer; the last band's bottom padding is at least the
    button, its resting gap and space-4, so it never covers the band's last link, toggle or button."""
    assert re.search(r'--btt-clear: calc\(var\(--btt-size\) \+ var\(--space-2\) \+ var\(--space-4\)\)', CSS)
    assert re.search(r'main > \.band:last-child:not\(:has\(\.admin-savebar\)\) \{ padding-block-end: '
                     r'max\(var\(--section-y\), var\(--btt-clear\)\); \}', CSS)


def test_staff_save_bar_is_the_buttons_floor():
    """On staff forms the sticky save bar, not a fixed guess at its height, sets where the button rests, and the bar
    keeps the corner above itself clear at the end of the form."""
    assert "$('.admin-savebar')" in JS
    assert re.search(r'floor = Math\.min\(floor, sb\.top\)', JS)
    assert 'body:has(.admin-savebar) .back-to-top { bottom:' not in CSS, 'the fixed 76px save-bar offset is gone'
    assert re.search(r'\.admin-savebar \{ margin-block-start: max\(var\(--space-5\), var\(--btt-clear\)\); \}', CSS)


def test_toasts_stack_above_the_resting_button():
    # the lift is written on the button and on the toast region themselves: on the root it restyled every element of
    # the page on each frame in which the footer scrolled into view
    assert "topBtn.style.setProperty('--btt-lift', lift + 'px')" in JS
    assert "toastRegion.style.setProperty('--btt-lift', lift + 'px')" in JS
    assert "toastRegion.style.setProperty('--btt-lift', bttLift + 'px')" in JS, 'a region built later starts at the current lift'
    assert "root.style.setProperty('--btt-lift'" not in JS and "root.style.setProperty('--scroll'" not in JS
    assert re.search(r'\.has-back-to-top \.toast-region \{ bottom: calc\([^}]*var\(--btt-lift, 0px\)[^}]*var\(--btt-size\)', CSS)


def test_current_subbrand_pill_has_a_visible_focus_ring():
    """The current item is a purple pill; a purple ring drawn inside it was invisible (1:1). Gold is 7.3:1."""
    assert re.search(r'\.subbrand-nav a\[aria-current\]:focus-visible \{ outline-color: var\(--gold\); \}', CSS)


def test_sort_buttons_take_the_ring_of_their_surface():
    """Gold only on the purple head row; stacked layouts that turn the sort buttons into pills on the light band put
    the purple ring back (gold on fog or white is about 1.6:1)."""
    assert '.th-sort:focus-visible { outline-color: var(--gold); }' not in CSS
    assert '.table thead th, table.data-table thead th { --ring: var(--gold); }' in CSS
    assert re.search(r'table\[data-stack\]:has\(\.th-sort\) thead th \{[^}]*background: none;[^}]*--ring: var\(--purple\);', CSS)
    assert re.search(r'\.calgames-table:has\(\.th-sort\) > thead th \{[^}]*background: none;[^}]*--ring: var\(--purple\);', CALGAMES)
