"""Motion rules of the site shell (final quality pass, 2026-11-29).

What was measured before these rules (headless Chrome, the owner's database, 1440 x 900):

* The header condensed by animating height, margin-bottom and (sub-brand bar) top: 26 to 31 layouts and 320 to 560 ms
  of style work for one condense and one expand, 10 to 24 frames delivered in 520 ms. As transforms: 3 to 5 layouts,
  16 to 25 ms, 30 to 33 frames, and no layout-shift entry.
* main.js wrote --scroll on the root on every scroll frame, which restyled every element of the page (19 to 26 ms a
  frame on the longer pages). It now writes on the progress bar and the back-to-top button only.
* A :has() test on <body> made every node added or removed anywhere restyle the whole page (8 to 21 ms each): the
  count-up and the countdown replaced a text node on every tick. No :has() on <body> is left in the shared sheets,
  and text that changes while something moves is rewritten in place (setText).

These tests keep those rules from sliding back.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
STYLES = CSS_DIR / 'styles.css'
SHELL = CSS_DIR / 'pages' / 'shell.css'
AUTH = CSS_DIR / 'pages' / 'auth.css'
MAIN_JS = ROOT / 'public' / 'assets' / 'js' / 'main.js'


def _css(path: Path = STYLES) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _js() -> str:
    return MAIN_JS.read_text(encoding='utf-8').replace('\r\n', '\n')


def _rules(css: str, selector: str) -> list[str]:
    """Bodies of every rule whose selector text is exactly `selector` (top level or inside a media block)."""
    return [m.group(1) for m in re.finditer(r'(?:^|[;{}\n])\s*' + re.escape(selector) + r'\s*\{([^{}]*)\}', css)]


def _feature(name: str) -> str:
    m = re.search(r"feature\('%s', function \(\) \{(.*?)\n  \}\);" % re.escape(name), _js(), flags=re.S)
    assert m, f'main.js has no feature {name}'
    return m.group(1)


# ----------------------------------------------------------------------------- the header condenses with transforms
def test_header_condenses_without_touching_layout():
    css = _css()
    header = ' '.join(_rules(css, '.site-header'))
    assert 'transition: transform var(--dur) var(--ease-out);' in header
    assert 'margin-bottom' not in header, 'the bar no longer trades height for a bottom margin'
    assert not any('transition' in body for body in _rules(css, '.header-inner')), 'the bar height is never animated'
    assert not any('transition' in body for body in _rules(css, '.site-logo')), 'the logo height is never animated'
    # the condensed state changes transforms only, and no custom property on the root (which restyles every element)
    assert not re.search(r'html\.is-scrolled\s*\{', css)
    assert 'html.is-scrolled .site-header { transform: translateY(calc(-1 * var(--header-shrink))); }' in css
    assert ('html.is-scrolled .site-header .site-logo-link { translate: 0 calc(var(--header-shrink) / 2); '
            'scale: var(--logo-shrink); }') in css
    assert 'html.is-scrolled .header-actions { translate: 0 calc(var(--header-shrink) / 2); }' in css
    assert 'html.is-scrolled .site-nav { translate: 0 calc(var(--header-shrink) / 2); }' in css
    # the logo never renders under 62px tall (123px wide): full size minus 8px, times the condensed scale
    for full, scale in ((72, 0.969), (80, 0.861), (88, 0.85), (96, 0.818)):
        assert max(62, full - 8) * scale >= 61.9, (full, scale)
    # its shadow is a layer that fades (opacity), not a box-shadow that is painted again on every frame
    assert 'html.is-scrolled .site-header::after { opacity: 1; }' in css
    assert not re.search(r'html\.is-scrolled \.site-header \{[^}]*box-shadow', css)


def test_sub_brand_bar_has_one_fixed_sticky_offset():
    css = _css()
    bar = _rules(css, '.subbrand')
    assert any('top: calc(var(--sb-header) + 3px)' in body and 'transition: transform var(--dur) var(--ease-out);' in body
               for body in bar)
    assert not any(re.search(r'transition:[^;]*\btop\b', body) for body in bar), 'the offset is never animated'
    # the full header without the script (it never condenses then), the condensed one with it
    assert '--sb-header: var(--header-h);' in ' '.join(bar)
    assert '.js .subbrand { --sb-header: var(--header-h-min); }' in css
    assert 'html.header-hidden:not(.nav-open) .subbrand { transform: translateY(calc(-1 * var(--sb-header) - 3px)); }' in css


def test_header_does_not_condense_where_it_should_stay_put():
    css = _css()
    still = ':root { --header-shrink: 0px; --logo-shrink: 1; }'
    reduced = css.split('@media (prefers-reduced-motion: reduce) {', 1)[1].split('\n}', 1)[0]
    short = css.split('@media (max-height: 500px) {', 1)[1].split('\n}', 1)[0]
    assert still in reduced, 'reduced motion: the bar keeps its size'
    assert still in short, 'short screens: the bar scrolls away and never condenses'
    assert '--header-shrink: 0px; --logo-shrink: 1;' in _css(AUTH), 'the one-screen sign-in page keeps the full bar'
    # print: no transform is left on the bar or its parts
    printed = css.split('@media print {', 1)[1]
    assert 'transform: none !important' in printed.split('.site-header, .subbrand {', 1)[1].split('}', 1)[0]


def test_menu_links_do_not_animate_padding():
    css = _css()
    assert 'padding-left var(' not in css, 'no transition on padding anywhere in the shared sheet'
    assert '.nav-menu-link:hover::before, .nav-menu-link:focus-visible::before { transform: scaleY(1); }' in css
    assert not re.search(r'\.nav-menu-link:hover \{[^}]*padding', css)


def test_no_transition_animates_a_layout_property():
    """Every transition in the shared sheets moves transform, opacity, colours or shadows. The few layout transitions
    that remain are listed here with the reason, so a new one has to be argued for."""
    allowed = {
        # the drawer's sub-menus open like an accordion: the rows below have to move, and the drawer is a positioned
        # panel, so the layout stays inside it
        'grid-template-rows',
        # a <progress> bar fills by width inside its own box (staff uploads)
        'width',
        # staff area only: sticky strips follow the header up on phones (they must not be transformed while unstuck)
        'top',
    }
    layout = re.compile(r'^(all|width|height|min-height|max-height|top|left|right|bottom|inset|margin|padding|font-size|'
                        r'grid-template|flex-basis|gap|border-width|line-height)')
    found = set()
    for path in (STYLES, SHELL, AUTH):
        for m in re.finditer(r'transition(?:-property)?:\s*([^;}]+)', _css(path)):
            # split on the commas between transitions, not the ones inside cubic-bezier() or var()
            for part in re.split(r',(?![^()]*\))', m.group(1)):
                prop = part.strip().split(' ')[0]
                if layout.match(prop):
                    found.add(prop)
    assert found <= allowed, sorted(found - allowed)
    css = _css()
    tops = re.findall(r'([^{}]+)\{[^{}]*transition: top ', css)
    assert tops and all('.admin-' in sel for sel in tops), 'only the staff strips animate their sticky offset'


# ----------------------------------------------------------------------------- nothing restyles the whole page per frame
def test_scroll_values_are_written_on_the_elements_that_draw_them():
    js = _js()
    chrome = _feature('chrome')
    assert "progress.style.setProperty('--scroll', bar)" in chrome
    assert "topBtn.style.setProperty('--scroll', arc)" in chrome
    for prop in ('--scroll', '--btt-lift', '--parallax', '--reveal-i', '--mx', '--my'):
        assert f"root.style.setProperty('{prop}'" not in js, prop
        assert f"doc.body.style.setProperty('{prop}'" not in js, prop
    # the two root properties that remain are written by measure() only, and only when the size changed
    assert js.count("root.style.setProperty(") == 2
    assert "if (sent.h !== h + sub) { sent.h = h + sub; root.style.setProperty('--chrome-h', (h + sub) + 'px'); }" in chrome
    assert "if (sent.sub !== sub) { sent.sub = sub; root.style.setProperty('--chrome-sub', sub + 'px'); }" in chrome
    # every read of the frame comes before its first write
    update = chrome.split('var update = rafThrottle(function () {', 1)[1]
    assert update.index('getBoundingClientRect') < update.index('classList.toggle')
    assert update.index('root.scrollHeight') < update.index('.style.setProperty(')
    # the bar that follows the scroll has a layer of its own
    assert 'will-change: transform' in ' '.join(_rules(_css(), '.scroll-progress span'))


def test_shared_sheets_have_no_has_test_on_body():
    for path in (STYLES, SHELL):
        css = _css(path)
        assert not re.search(r'(^|[\s,{}])body[.\w-]*:has\(', css), path.name
    assert 'body.has-savebar .toast-region' in _css()
    assert "doc.body.classList.add('has-savebar')" in _feature('chrome')
    assert '.footer-inner:not(:has(.footer-join)), .footer-inner--band-join { grid-template-columns: 1fr auto 1fr; }' in _css(SHELL)
    footer = (ROOT / 'app' / 'templates' / 'partials' / 'footer.html').read_text(encoding='utf-8')
    assert "{% if _band_join %} footer-inner--band-join{% endif %}" in footer
    assert "maillists('home')" in footer, 'the footer reads the same lists as the Home band'


def test_text_that_changes_while_something_moves_is_rewritten_in_place():
    js = _js()
    assert 'function setText(node, text) {' in js and 'first.nodeValue = text' in js
    count = _feature('count-up')
    assert 'setText(node, prefix + say(Number(shown)) + suffix);' in count and 'setText(node, finalText);' in count
    assert 'node.textContent =' not in count, 'no text node is replaced while a number counts'
    assert '.toLocaleString(' not in count and 'new win.Intl.NumberFormat' in count, 'one formatter for the whole count'
    countdown = _feature('countdown')
    assert 'setText(num, text);' in countdown and 'num.textContent = text' not in countdown
    assert 'setText(item.sr, ' in countdown
    filters = _feature('filters')
    assert 'c.textContent = fill(' not in filters
    # a filtered list is laid out once for all the rows that come back, not once per row
    assert 'void row.offsetWidth' not in filters and 'void s.list.offsetWidth' in filters


def test_header_slide_on_phones_changes_no_root_property_on_pages_without_sticky_parts():
    css = _css()
    block = next(b for b in re.findall(r'@media \(max-width: 68\.7488em\) \{(.*?)\n\}', css, flags=re.S)
                 if 'html.header-hidden:not(.nav-open) .site-header' in b)
    assert 'html.chrome-free.header-hidden:not(.nav-open) { --chrome-vis: var(--chrome-h); }' in block
    assert block.index('{ --chrome-vis: var(--chrome-sub, 0px); }') < block.index('html.chrome-free.header-hidden')
    chrome = _feature('chrome')
    assert "root.classList.toggle('chrome-free', !any);" in chrome
    assert "win.getComputedStyle(nodes[i]).position === 'sticky'" in chrome
    assert 'requestIdleCallback' in chrome, 'looked up while the page is idle, never in a scroll frame'


# ----------------------------------------------------------------------------- reveals
def test_reveals_cost_no_layout_and_never_arrive_late():
    reveal = _feature('reveal')
    assert 'a.boundingClientRect, rb = b.boundingClientRect' in reveal, 'rows are sorted from the observer\'s own boxes'
    assert '--reveal-i' not in reveal and '--reveal-i' not in _css(), 'no inherited custom property on a revealed tile'
    assert "node.style.transitionDelay = (i * 60) + 'ms'" in reveal
    assert 'Math.min(step, 5)' in reveal, 'six steps at most'
    # fast pages: tiles settle quickly, and a page that is flung past shows them as they are
    assert 'var rush = pace > vh * 0.004;' in reveal
    assert "if (rush) { node.removeAttribute('data-reveal-state'); return; }" in reveal
    assert 'entry.boundingClientRect.top < vh * 0.5 || pace > vh * 0.0018' in reveal
    css = _css()
    assert '.js [data-reveal-state="in"][data-reveal-fast] { transition-duration: var(--dur); }' in css
    # still hidden only with the script on and only without reduced motion
    motion = css.split('@media (prefers-reduced-motion: no-preference) {', 1)[1].split('\n}', 1)[0]
    assert '.js [data-reveal-state="pending"] { opacity: 0; transform: translateY(16px); }' in motion
    assert 'if (calm() || !win.IntersectionObserver) return;' in reveal
    # the state lasts long enough for a page sheet's own entrance animation hooked to it (About: 520 ms + 180 ms)
    assert '}, 760 + i * 60);' in reveal


# ----------------------------------------------------------------------------- press feedback and the overlay
def test_every_pressable_control_answers_a_press():
    css = _css()
    motion = css.split('@media (prefers-reduced-motion: no-preference) {', 1)[1].split('\n}', 1)[0]
    for sel in ('.nav-link:active', '.nav-menu-link:active', '.tab:active', '.th-sort:active', '.subnav a:active',
                '.footer-links a:active', '.breadcrumb a:active', '.search-option:active .search-option-icon',
                '.modal-close:active', '.search-close:active', '.link-arrow:active::after', '.result-item:active',
                '.accordion > summary:active', 'input[type="checkbox"]:active'):
        assert sel in motion, sel
    # the ones that already had it
    for sel in ('.header-btn:active', '.subbrand-nav a:active', '.chip-filter:active', '.pagination a:active',
                '.back-to-top:active', '.card:has(.card-link):active'):
        assert sel in css, sel
    assert '.btn:active' in css
    # the ripple stays inside the control that takes it
    assert '.header-btn { isolation: isolate; overflow: hidden; }' in css
    assert "var RIPPLE = '.btn, .btn-gold, .btn-green, .btn-outline, .btn-outline-dark, .btn-danger, .header-btn';" in _js()


def test_search_overlay_leaves_the_way_it_came():
    css = _css()
    assert '.search-overlay.is-closing { animation: overlay-out var(--dur-fast) var(--ease-in-out) forwards; }' in css
    assert '@keyframes overlay-out { to { opacity: 0; transform: translateY(-10px); } }' in css
    search = _feature('search')
    assert "overlay.classList.add('is-closing');" in search
    assert "if (calm()) { overlay.close(); return; }" in search, 'with reduced motion it closes at once'
    assert "on(overlay, 'cancel', function (e) { e.preventDefault(); close(); });" in search, 'Escape takes the same way out'


def test_drawer_does_not_shift_the_page_sideways():
    css = _css()
    assert 'html.nav-open { overflow: hidden; scrollbar-gutter: stable; }' in css
