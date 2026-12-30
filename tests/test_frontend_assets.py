"""Front-end checks (frontend-core): assets exist, the stylesheet stays inside the brand rules, templates are
CSP-safe, the layout's editable strings are all defined, colour pairings meet WCAG AA, and the site frame renders."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'public' / 'assets'
TEMPLATES = ROOT / 'app' / 'templates'
CSS_FILE = ASSETS / 'css' / 'styles.css'
JS_FILE = ASSETS / 'js' / 'main.js'
LAYOUT_TEMPLATES = [TEMPLATES / 'layout.html', *sorted((TEMPLATES / 'partials').glob('*.html')),
                    TEMPLATES / 'pages' / 'styleguide.html']

PALETTE = {
    'night': '#2A0B3B', 'purple': '#551A73', 'gold': '#FFB81C', 'green': '#0B6E52', 'ink': '#1E1726', 'slate': '#625B6B',
    'lavender': '#EFE8F4', 'gold-tint': '#FFF2CF', 'green-tint': '#E1F1EA', 'fog': '#F4F2F6', 'ember': '#B8452A',
    'white': '#FFFFFF',
}
PALETTE_HEX = {v.lower() for v in PALETTE.values()}


def read(path: Path) -> str:
    return path.read_text(encoding='utf-8')


def all_templates() -> list[Path]:
    return sorted(TEMPLATES.rglob('*.html'))


# ----------------------------------------------------------------------------- assets
def test_core_files_exist():
    for path in (CSS_FILE, JS_FILE, TEMPLATES / 'layout.html', TEMPLATES / 'partials' / 'ui.html',
                 TEMPLATES / 'pages' / 'styleguide.html', ROOT / 'app' / 'content' / 'layout.py'):
        assert path.is_file(), f'missing {path}'
    assert len(list((ASSETS / 'css').glob('*.css'))) == 1, 'the site has exactly one stylesheet'
    assert len(list((ASSETS / 'js').glob('*.js'))) == 1, 'the site has exactly one script'


def test_every_asset_a_template_references_exists():
    missing = []
    for tpl in all_templates():
        text = read(tpl)
        refs = set(re.findall(r"""asset\(\s*['"]([^'"]+)['"]\s*\)""", text))
        refs |= {m for m in re.findall(r"""['"(]/assets/([^'"?)\s{]+)""", text)}
        for ref in refs:
            ref = ref.removeprefix('assets/').lstrip('/')
            if '{{' in ref or '{%' in ref or ref.endswith('/'):
                continue
            if not (ASSETS / ref).is_file():
                missing.append(f'{tpl.relative_to(ROOT)}: {ref}')
    assert not missing, 'templates reference assets that do not exist:\n' + '\n'.join(missing)


def test_every_asset_the_stylesheet_references_exists():
    css = read(CSS_FILE)
    missing = []
    for ref in re.findall(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)""", css):
        if ref.startswith('data:'):
            continue
        target = (CSS_FILE.parent / ref.split('?')[0].split('#')[0]).resolve()
        if not target.is_file():
            missing.append(ref)
    assert not missing, f'styles.css references missing files: {missing}'


def test_only_shipped_barlow_faces_are_declared():
    css = read(CSS_FILE)
    faces = re.findall(r'@font-face\s*\{([^}]*)\}', css)
    assert faces, 'no @font-face rules found'
    seen = set()
    for face in faces:
        assert re.search(r"font-family:\s*'Barlow'", face), face
        weight = re.search(r'font-weight:\s*(\d+)', face).group(1)
        style = re.search(r'font-style:\s*(\w+)', face).group(1)
        seen.add((weight, style))
    assert seen == {('400', 'normal'), ('400', 'italic'), ('500', 'normal'), ('600', 'normal'), ('700', 'normal'),
                    ('700', 'italic'), ('800', 'normal')}
    # every weight used anywhere is one of the shipped ones (no faux bold)
    used = set(re.findall(r'font-weight:\s*([^;}\s]+)', css))
    assert used <= {'400', '500', '600', '700', '800', 'inherit', 'normal'}, used
    families = {f.strip() for f in re.findall(r'font-family:\s*([^;}]+)', css)}
    assert families <= {"'Barlow'", 'var(--font)', 'inherit'}, families
    assert re.search(r"--font:\s*'Barlow'", css)


# ----------------------------------------------------------------------------- stylesheet rules
def test_css_is_well_formed():
    css = re.sub(r'/\*.*?\*/', '', read(CSS_FILE), flags=re.S)
    assert css.count('{') == css.count('}'), 'unbalanced braces in styles.css'
    assert css.count('(') == css.count(')'), 'unbalanced parentheses in styles.css'


def test_css_has_no_letter_spacing():
    rules = re.sub(r'/\*.*?\*/', '', read(CSS_FILE), flags=re.S)
    assert 'letter-spacing' not in rules, 'the standards forbid letter-spacing on labels and headers'


def test_css_colours_come_from_the_palette():
    css = read(CSS_FILE)
    problems = []
    for line in css.splitlines():
        hexes = re.findall(r'(?:#|%23)([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b', line)
        for h in hexes:
            value = '#' + h.lower()
            if value in PALETTE_HEX:
                continue
            # a derived shade may carry a static fallback, but only as a token next to its color-mix()
            if re.match(r'\s*--[\w-]+:', line) and 'color-mix(' in line:
                continue
            problems.append(f'off-palette colour {value}: {line.strip()[:90]}')
    # no numeric rgb()/hsl() literals: alpha colours are written rgb(var(--x-rgb) / a)
    for m in re.finditer(r'\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(\s*([^)]*)\)', css):
        if not m.group(1).strip().startswith('var(--'):
            problems.append(f'colour function with literal channels: {m.group(0)[:60]}')
    for m in re.finditer(r':\s*(red|blue|crimson|navy|orange|yellow|pink|magenta|cyan|teal|black|gray|grey)\s*[;}]', css):
        problems.append(f'named colour: {m.group(0)}')
    assert not problems, '\n'.join(problems[:30])
    # the channel tokens match the palette
    for name in ('night', 'purple', 'gold', 'green', 'white', 'ember'):
        m = re.search(rf'--{name}-rgb:\s*(\d+) (\d+) (\d+);', css)
        assert m, f'--{name}-rgb is not declared'
        assert '#{:02X}{:02X}{:02X}'.format(*map(int, m.groups())) == PALETTE[name]


def test_palette_tokens_match_the_brand_standards():
    css = read(CSS_FILE)
    for name, value in PALETTE.items():
        m = re.search(rf'\n\s*--{name}:\s*(#[0-9A-Fa-f]{{6}});', css)
        assert m and m.group(1).upper() == value, f'--{name} should be {value}'


def test_motion_respects_reduced_motion():
    css = read(CSS_FILE)
    assert '@media (prefers-reduced-motion: reduce)' in css
    assert re.search(r'@media \(prefers-reduced-motion: no-preference\)\s*\{\s*html\s*\{\s*scroll-behavior: smooth', css)
    # hide-then-reveal styles are scoped to the script being on, so nothing is hidden without JavaScript
    for m in re.finditer(r'([^{}]*)\{[^{}]*opacity:\s*0;[^{}]*\}', css):
        selector = m.group(1).strip().splitlines()[-1]
        if 'data-reveal-state' in selector:
            assert selector.lstrip().startswith('.js '), selector


# ----------------------------------------------------------------------------- templates and script
def test_templates_have_no_inline_handlers_or_scripts():
    bad = []
    for tpl in all_templates():
        text = read(tpl)
        if re.search(r'''\son[a-z]+\s*=\s*["']''', text):
            bad.append(f'{tpl.relative_to(ROOT)}: inline event handler')
        for m in re.finditer(r'<script\b([^>]*)>', text):
            if 'src=' not in m.group(1) and 'application/ld+json' not in m.group(1):
                bad.append(f'{tpl.relative_to(ROOT)}: inline script')
        if re.search(r'javascript:', text, re.I):
            bad.append(f'{tpl.relative_to(ROOT)}: javascript: URL')
    assert not bad, '\n'.join(bad)


def test_layout_templates_have_no_inline_colours_or_fonts():
    bad = []
    for tpl in LAYOUT_TEMPLATES:
        text = read(tpl)
        for m in re.finditer(r'style\s*=\s*"([^"]*)"', text):
            if re.search(r'color|background|font|letter-spacing', m.group(1)):
                bad.append(f'{tpl.name}: {m.group(0)[:70]}')
        for h in re.findall(r'#[0-9A-Fa-f]{6}\b', text):
            if h.lower() not in PALETTE_HEX:
                bad.append(f'{tpl.name}: off-palette colour {h}')
    assert not bad, '\n'.join(bad)


def test_script_is_strict_and_csp_safe():
    js = read(JS_FILE)
    assert "'use strict';" in js[:1500]
    assert "root.classList.add('js')" in js[:1500], 'the script marks <html class="js"> as its first act'
    for forbidden in ('eval(', 'new Function', 'document.write', '.innerHTML', '.outerHTML', 'insertAdjacentHTML', 'setTimeout("',
                      "setTimeout('"):
        assert forbidden not in js, f'{forbidden} is not allowed in main.js'
    assert not re.search(r'#[0-9A-Fa-f]{6}\b', js), 'colour literals belong in the stylesheet tokens'
    assert 'prefers-reduced-motion' in js
    # every feature is registered through the guarded registry
    assert js.count("feature('") >= 25
    assert 'try { f[1](); } catch (err)' in js


def test_layout_strings_are_all_defined_content_blocks():
    from app import content
    assert not content.PROBLEMS, content.PROBLEMS
    defined = set(content.BY_KEY)
    used_blocks, used_lists = set(), set()
    for tpl in LAYOUT_TEMPLATES:
        text = read(tpl)
        used_blocks |= set(re.findall(r'blocks\.(layout_\w+)', text))
        used_lists |= set(re.findall(r'''lists\.(layout_\w+)|\.get\('(layout_\w+)'\)''', text) and
                          [a or b for a, b in re.findall(r'''lists\.(layout_\w+)|\.get\('(layout_\w+)'\)''', text)])
    assert used_blocks, 'the layout should read its strings from content blocks'
    missing = sorted((used_blocks | used_lists) - defined)
    assert not missing, f'layout templates use undefined blocks: {missing}'
    for key in used_lists:
        assert content.BY_KEY[key]['type'] == 'list', key
        assert content.LISTS[key], f'{key} has no default rows'
    # the error pages (errors/403.html: staff area and staff sign-in buttons) also read layout strings
    for tpl in sorted((TEMPLATES / 'errors').glob('*.html')):
        used_blocks |= set(re.findall(r'blocks\.(layout_\w+)', read(tpl)))
    unused = sorted(k for k in defined if k.startswith('layout_') and k not in used_blocks | used_lists)
    assert not unused, f'layout blocks that no template reads: {unused}'
    for key in defined:
        if key.startswith('layout_'):
            value = json.dumps(content.BY_KEY[key]['value'])
            assert not re.search('[–—]|&mdash;|&ndash;', value), f'{key}: no em or en dashes in copy'


def _route_status_expected(app, path):
    """200 for every route, except the Document Library: it answers 404 while nothing public is in it
    (has_public_documents in app/features.py) and 200 once something is."""
    from app import features
    if features.is_documents_link(path):
        with app.app_context():
            return 200 if features.has_public_documents() else 404
    return 200


def test_nav_defaults_point_at_real_routes(app, client):
    from app import content
    # the footer columns are generated from layout_nav (tests/test_shell_order.py), so there is no footer list
    for key in ('layout_nav', 'layout_nav_calgames', 'layout_nav_conference'):
        for row in content.LISTS[key]:
            url = row['url']
            assert url.startswith('/'), (key, url)
            path = url.split('#')[0]
            expected = _route_status_expected(app, path)
            resp = client.get(path)
            assert resp.status_code == expected, f'{key}: {url} answered {resp.status_code}, expected {expected}'


def test_document_library_route_follows_the_public_document_rule(app, client):
    """Empty library: 404. One public document: the page answers."""
    from app import cms_store, db
    with app.app_context():
        db.run('DELETE FROM documents')
        cms_store.invalidate()
    assert client.get('/documents').status_code == 404
    with app.app_context():
        category = db.scalar('SELECT id FROM doc_categories ORDER BY id LIMIT 1')
        db.run('INSERT INTO documents (category_id, title, stored_name, original_name, mime, size, visibility, uploaded_at) '
               "VALUES (?, 'Nav Check', 'navcheck.bin', 'nav-check.pdf', 'application/pdf', 10, 'public', '2026-06-01T09:00:00')",
               [category])
        cms_store.invalidate()
    assert client.get('/documents').status_code == 200


# ----------------------------------------------------------------------------- contrast (WCAG 2.2 AA)
def _tokens() -> dict[str, tuple[float, float, float]]:
    css = read(CSS_FILE)
    out = {}
    for name, value in re.findall(r'--([\w-]+):\s*(#[0-9A-Fa-f]{6});', css):
        out.setdefault(name, tuple(int(value[i:i + 2], 16) for i in (1, 3, 5)))
    return out


def _lum(rgb) -> float:
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _over(fg, alpha, bg):
    return tuple(alpha * f + (1 - alpha) * b for f, b in zip(fg, bg))


def _ratio(fg, bg) -> float:
    a, b = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


# (text, background, minimum ratio, where it is used). 'white@0.86' is white at 86 percent over the background.
PAIRS = [
    ('ink', 'white', 4.5, 'body text'), ('ink', 'fog', 4.5, 'body on fog'), ('ink', 'lavender', 4.5, 'body on lavender'),
    ('ink', 'gold-tint', 4.5, 'callout'), ('ink', 'green-tint', 4.5, 'callout green'), ('ink', 'ember-tint', 4.5, 'error summary'),
    ('ink', 'gold', 4.5, 'gold button'), ('ink', 'gold-hover', 4.5, 'gold button hover'),
    ('slate', 'white', 4.5, 'captions'), ('slate', 'fog', 4.5, 'captions on fog'), ('slate', 'lavender', 4.5, 'captions on lavender'),
    ('slate', 'gold-tint', 4.5, 'captions in callout'), ('slate', 'green-tint', 4.5, 'captions in green callout'),
    ('slate', 'ember-tint', 4.5, 'captions in alert'),
    ('purple', 'white', 4.5, 'headings'), ('purple', 'fog', 4.5, 'headings on fog'), ('purple', 'lavender', 4.5, 'chip info'),
    ('purple', 'gold-tint', 4.5, 'callout title'), ('purple', 'green-tint', 4.5, 'headings on green tint'),
    ('green', 'white', 4.5, 'links, h2'), ('green', 'fog', 4.5, 'links on fog'), ('green', 'lavender', 4.5, 'links on lavender'),
    ('green', 'gold-tint', 4.5, 'links in callout'), ('green', 'green-tint', 4.5, 'chip open'), ('green', 'ember-tint', 4.5, 'links in alert'),
    ('ember-text', 'white', 4.5, 'field errors'), ('ember-text', 'fog', 4.5, 'errors on fog'), ('ember-text', 'lavender', 4.5, 'errors on lavender'),
    ('ember-text', 'ember-tint', 4.5, 'alert title'), ('ember-text', 'gold-tint', 4.5, 'errors in callout'),
    ('white', 'night', 4.5, 'header, hero'), ('white', 'purple', 4.5, 'purple band, buttons'), ('white', 'purple-deep', 4.5, 'page head'),
    ('white', 'purple-hover', 4.5, 'button hover'), ('white', 'green', 4.5, 'green button, staff bar'),
    ('white', 'green-hover', 4.5, 'green button hover'), ('white', 'ember', 4.5, 'danger button'),
    ('white', 'ember-hover', 4.5, 'danger button hover'), ('white', 'ink', 4.5, 'tooltip'), ('white', 'slate', 4.5, 'swatch'),
    ('gold', 'night', 4.5, 'accents on night'), ('gold', 'purple', 4.5, 'accents on purple'), ('gold', 'purple-deep', 4.5, 'page head eyebrow'),
    ('white@0.86', 'night', 4.5, 'muted text on night'), ('white@0.86', 'purple', 4.5, 'muted text on purple'),
    ('white@0.86', 'green', 4.5, 'muted text on green'), ('white@0.8', 'night', 4.5, 'footer notes'),
    ('white@0.88', 'purple', 4.5, 'event tile year'), ('gold-tint', 'green', 4.5, 'link hover on green band'),
    # non-text: field boundaries and focus rings need 3:1
    ('line-strong', 'white', 3.0, 'field border'), ('purple', 'white', 3.0, 'focus ring on light'),
    ('gold', 'green', 3.0, 'focus ring on green'), ('gold', 'night', 3.0, 'focus ring on dark'),
]


@pytest.mark.parametrize('fg,bg,minimum,where', PAIRS, ids=[f'{p[0]} on {p[1]}' for p in PAIRS])
def test_colour_pairings_meet_wcag_aa(fg, bg, minimum, where):
    tokens = _tokens()
    back = tokens[bg]
    if '@' in fg:
        name, alpha = fg.split('@')
        front = _over(tokens[name], float(alpha), back)
    else:
        front = tokens[fg]
    ratio = _ratio(front, back)
    assert ratio >= minimum, f'{fg} on {bg} is {ratio:.2f}:1, needs {minimum}:1 ({where})'


def test_gold_is_never_a_text_colour_on_light_surfaces():
    tokens = _tokens()
    assert _ratio(tokens['gold'], tokens['white']) < 3, 'sanity: gold on white is decoration only'
    css = read(CSS_FILE)
    light_roles = re.search(r'\.band--white, \.band--fog,[^{]*\{([^}]*)\}', css).group(1)
    assert 'var(--gold)' not in light_roles, 'light surfaces must not use gold for any text role'
    root = re.search(r':root\s*\{(.*?)\n\}', css, flags=re.S).group(1)
    for role in ('--fg', '--fg-muted', '--heading', '--subheading', '--eyebrow', '--accent-text', '--link', '--link-hover'):
        value = re.search(rf'\n\s*{role}:\s*([^;]+);', root).group(1)
        assert 'gold' not in value, f'{role} is gold on the default (light) surface'


# ----------------------------------------------------------------------------- the frame renders
def test_layout_renders_the_site_frame(client):
    html = client.get('/').get_data(as_text=True)
    assert '<html lang="en">' in html
    assert 'class="skip-link" href="#main"' in html
    assert '<main id="main"' in html
    assert html.count('<h1') == 1
    assert 'href="/privacy"' in html.split('<footer', 1)[1], 'the privacy policy is linked from every footer'
    footer = html.split('<footer', 1)[1]
    assert 'are trademarks of For Inspiration and Recognition of Science and Technology' in footer
    assert '<em>FIRST</em>&reg;' in footer or '<em>FIRST</em>®' in footer
    assert 'WRRF-Logo-Horizontal-Reverse.svg' in html
    assert '<noscript><style>' in html, 'the menu must be reachable without JavaScript'
    assert not re.search(r'''\son[a-z]+\s*=\s*["']''', html), 'no inline handlers in rendered pages'
    assert re.search(r'<script src="/assets/js/main\.js[^"]*" defer></script>', html)
    assert len(re.findall(r'<script\b', html)) == 1, 'exactly one script, loaded with defer'
    ui = re.search(r"data-ui='([^']*)'", html)
    assert ui, 'interface strings are passed to the script as JSON'
    data = json.loads(ui.group(1).replace('&#34;', '"').replace('&quot;', '"').replace('&amp;', '&'))
    assert data['close'] and data['confirmCancel'] and '{n}' in data['charsLeft']
    assert 'data-subbrand' not in html, 'the home page has no sub-brand bar'


def test_current_page_is_marked_on_the_server(client):
    html = client.get('/calendar').get_data(as_text=True)
    assert re.search(r'<a class="nav-link" href="/calendar" aria-current="page">', html)
    assert html.count('aria-current="page"') >= 1
    home = client.get('/').get_data(as_text=True)
    assert not re.search(r'<a class="nav-link" href="/calendar" aria-current="page">', home)
    board = client.get('/board').get_data(as_text=True)
    assert re.search(r'class="nav-item has-menu is-current"[^>]*>\s*<button[^>]*>\s*<span>About', board)
    assert re.search(r'<a class="nav-menu-link" href="/board" aria-current="page">', board)


@pytest.mark.parametrize('path,plate,width', [('/calgames', 'CalGames-Logo-Color.svg', 174),
                                              ('/calgames/archive', 'CalGames-Logo-Color.svg', 174),
                                              ('/conference', 'Conference-Logo-Color.svg', 196)])
def test_sub_brand_bar_marks_the_section_with_its_plate(client, path, plate, width):
    html = client.get(path).get_data(as_text=True)
    bar = re.search(r'<div class="subbrand[^>]*data-subbrand>(.*?)</nav>', html, flags=re.S)
    assert bar, f'{path} should show the sub-brand bar'
    img = re.search(r'<img src="/assets/img/([^"?]+)[^"]*" alt="([^"]+)" width="(\d+)" height="(\d+)">', bar.group(1))
    assert img and img.group(1) == plate and img.group(2)
    assert int(img.group(3)) == width and int(img.group(3)) >= 160, 'event plates are never below 160px wide'
    assert 'data-scrollspy' in bar.group(0)
    assert html.count('aria-current="page"') >= 2, 'the header menu and the section bar both mark the page'
    # one site: the sub-brand pages load the same stylesheet and carry the same WRRF header and footer
    assert 'WRRF-Logo-Horizontal-Reverse.svg' in html and '/assets/css/styles.css' in html


def test_styleguide_shows_every_component(client):
    resp = client.get('/styleguide')
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert '<meta name="robots" content="noindex">' in html
    for needle in ('class="grid', 'class="split', 'with-aside', 'page-head', 'hero--art', 'data-hero-art', 'btn--gold', 'btn--outline',
                   'chip--open', 'card--plate', 'data-count-to', 'callout--gold', 'class="facts', 'class="timeline"', 'class="schedule"',
                   'class="steps"', 'event-item', 'person-card', 'doc-row', 'class="accordion"', 'data-tabs', 'data-tooltip',
                   'data-copy', 'class="modal"', 'data-confirm', 'data-validate', 'data-dropzone', 'data-password-rules',
                   'data-sort-table', 'data-stack', 'data-live-filter', 'data-filter-group', 'class="pagination"', 'data-lightbox',
                   'class="empty', 'data-countdown', 'admin-shell', 'admin-panel', 'data-list-editor', 'admin-savebar',
                   'data-unsaved-guard'):
        assert needle in html, f'/styleguide should demonstrate {needle}'
    ids = re.findall(r'\sid="([^"]+)"', html)
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    assert not dupes, f'duplicate ids: {dupes}'


def test_partials_render_safely_with_awkward_data(app):
    from flask import render_template_string
    with app.test_request_context('/calendar'):
        html = render_template_string(
            '{% with ev=ev, past=false %}{% include "partials/event-item.html" %}{% endwith %}'
            '{% include "partials/person-grid.html" %}{% include "partials/pagination.html" %}',
            ev={'title': '<script>alert(1)</script>', 'starts_on': '2027-10-15', 'ends_on': '2027-11-02',
                'url': 'javascript:alert(1)', 'location': 'A & B', 'description': '', 'status': 'upcoming'},
            people=[{'name': 'Sam <b>Patel</b>', 'role': 'Intern', 'bio': '', 'email': 'sam@example.org', 'kind': 'intern',
                     'photo': 'javascript:alert(1)', 'is_lead': 0}],
            page=2, pages=12, page_base='/documents?cat=1')
    assert '<script>alert(1)</script>' not in html and '&lt;script&gt;' in html
    assert 'javascript:' not in html
    assert 'sam@example.org' not in html, 'intern cards never show an email address'
    assert 'Oct' in html and '15 to Nov 2' in html, 'date ranges are written with "to", never a dash'
    assert 'href="/documents?cat=1&amp;page=3"' in html or 'href="/documents?cat=1&page=3"' in html
    assert 'rel="next"' in html and 'aria-current="page"' in html


def test_staff_checklist_and_flush_panel_notes_keep_their_spacing():
    """Staff > Mailing Lists: long setting names wrap inside the row, the callout keeps 20px under the list,
    and a note at the foot of a flush panel keeps the panel's inset."""
    root = Path(__file__).resolve().parent.parent / "public" / "assets" / "css" / "pages"
    collateral = (root / "collateral.css").read_text(encoding="utf-8")
    staff = (root / "staff.css").read_text(encoding="utf-8")
    assert re.search(r"\.lists-checks li > span[^{]*\{[^}]*min-width:\s*0[^}]*overflow-wrap:\s*anywhere", collateral)
    assert re.search(r"\.lists-checks li > \.icon\s*\{[^}]*flex:\s*none", collateral)
    assert re.search(r"\.lists-checks \+ \.callout\s*\{[^}]*margin-block-start:\s*var\(--space-5\)", collateral)
    assert re.search(r"\.admin-panel--flush > \.admin-panel-body > \.admin-note\s*\{[^}]*var\(--pad-card\)", staff)
