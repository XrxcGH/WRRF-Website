"""Audit fixes in the public styles and script: read as text, like the other front-end tests."""
import re
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / 'public' / 'assets'
CSS = (ASSETS / 'css' / 'styles.css').read_text(encoding='utf-8')
JS = (ASSETS / 'js' / 'main.js').read_text(encoding='utf-8')


def _page(name):
    return (ASSETS / 'css' / 'pages' / name).read_text(encoding='utf-8')


def test_layout_fixes_are_in_the_stylesheets():
    assert 'html:has(> body.has-savebar) { scroll-padding-bottom: 100px; }' in CSS
    assert re.search(r'@media \(forced-colors: active\) \{\s*\.switch-track \{[^}]*border: 1px solid ButtonText', CSS)
    assert 'html:not(.js) button[data-copy] { display: none; }' in CSS
    assert '.stats--band > .stat { -webkit-print-color-adjust: exact; print-color-adjust: exact; }' in CSS
    assert '.custom-page-prose table { display: block; overflow-x: auto; padding-bottom: var(--space-2); }' in _page('cms.css')
    assert '.vol-step:not(:first-child)::before' not in _page('volunteer.css')
    assert '.table tbody tr:where(:last-child) th { border-bottom: 0; }' in CSS   # weaker than the stacked card rules
    # Firefox: a lone card in shared rows let its foot cover its tags; WebKit: a margin moved into the next column
    assert '.conference-day:last-child:nth-child(odd) { display: flex; grid-row: auto; }' in _page('conference.css')
    assert 'break-inside: avoid; margin: 0; padding: var(--space-3) 0;' in _page('staff.css')


def test_green_and_red_buttons_keep_a_faint_hover_glow():
    for name, alpha in (('green', '0.2'), ('danger', '0.1')):
        rule = re.search(r'^\.btn--%s, [^{]*\{([^}]*)\}' % name, CSS, re.M).group(1)
        assert f'--btn-glow: rgb(var(--white-rgb) / {alpha})' in rule


def test_script_fixes():
    assert "e.key !== '/'" not in JS                                    # no single-key search shortcut
    assert 'createObjectURL' not in JS and 'readAsDataURL' in JS        # img-src allows data:, not blob:
    assert 'tg.click(); tg.focus();' in JS
    assert "node.contains(doc.activeElement)) return;" in JS            # a focused toast stays
    assert 'input.setCustomValidity(msg)' in JS
    assert JS.index("feature('font-steps'") == JS.index("feature('")    # Firefox: layout steps in ch, before anything measures
    assert 'html.is-restepping * { container-type: normal !important; }' in CSS
    assert "doc.fonts.ready.then(safe('autogrow', growAll))" in JS         # boxes fit their text once the web font is there


def test_bio_toggle_names_both_states(client):
    html = client.get('/board').get_data(as_text=True)
    if 'class="about-bio"' in html:
        assert 'class="about-bio-hide">Hide bio<' in html
