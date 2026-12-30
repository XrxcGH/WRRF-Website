"""Staff sign-in redesign: one screen with no footer (owner feedback on /staff/login).

The sign-in page and the "choose your password" page use chrome='bare' (logo header only: no staff bar, footer,
legal row or search), carry the faceted node art layer across the whole viewport, keep every form field, label and
accessibility hook, and show the sign-in pause on the page itself (429 with Retry-After) instead of a separate
error page. Layout rules live in public/assets/css/pages/auth.css.
"""
from __future__ import annotations

import re
from pathlib import Path

from app import db
from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, do_login, get_csrf

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / 'public' / 'assets' / 'css' / 'pages' / 'auth.css'
TEMPLATES = [ROOT / 'app' / 'templates' / 'auth' / 'login.html', ROOT / 'app' / 'templates' / 'auth' / 'choose-password.html']


def html_of(response) -> str:
    return response.get_data(as_text=True)


def body_tag(html: str) -> str:
    return re.search(r'<body[^>]*>', html).group(0)


def assert_bare(html: str) -> None:
    assert '<footer' not in html and 'site-footer' not in html, 'the sign-in pages have no footer'
    assert 'trademark-note' not in html and 'For Inspiration and Recognition' not in html, 'no legal or FIRST notice'
    assert 'footer-legal' not in html and 'href="/privacy"' not in html
    assert 'class="staffbar"' not in html and 'search-overlay' not in html and 'id="site-nav"' not in html
    body = body_tag(html)
    assert 'chrome-bare' in body and 'page-auth' in body and 'chrome-minimal' not in body
    assert '/assets/css/pages/auth.css' in html
    assert '<div class="auth-art" aria-hidden="true"></div>' in html, 'the full-viewport art layer'
    assert 'class="site-header"' in html and 'WRRF-Logo-Horizontal-Reverse.svg' in html, 'the logo header stays'
    assert re.search(r'<a class="skip-link" href="#main">', html) and '<main id="main"' in html


def test_sign_in_page_is_bare_with_art_and_no_footer(client):
    r = client.get('/staff/login')
    assert r.status_code == 200
    html = html_of(r)
    assert_bare(html)
    assert '<meta name="robots" content="noindex">' in html


def test_sign_in_form_fields_labels_and_text_intact(client):
    from app import content
    html = html_of(client.get('/staff/login'))
    d = content.DEFAULTS
    for key in ('staff_login_eyebrow', 'staff_login_form_title', 'staff_login_button', 'staff_login_back'):
        assert d[key] in html, key
    assert re.search(r'<h1 id="auth-title" class="auth-title">\s*' + re.escape(d['staff_login_title']), html)
    assert 'aria-labelledby="auth-title"' in html
    # three feature lines, each with an icon tile
    points = html.split('<ul class="auth-points">', 1)[1].split('</ul>', 1)[0]
    assert points.count('<li>') == 3 and points.count('class="icon-tile') == 3
    # email and password with labels, autocomplete, and the show-password hook; posts with CSRF and next
    assert re.search(r'<label for="login-email">\s*' + re.escape(d['staff_login_email_label']), html)
    assert re.search(r'<label for="login-password">\s*' + re.escape(d['staff_login_password_label']), html)
    assert re.search(r'<input id="login-email" name="email" type="email"[^>]* required autocomplete="username"', html)
    assert re.search(r'<input id="login-password" name="password" type="password"[^>]* required autocomplete="current-password"[^>]* data-password-toggle', html)
    form = re.search(r'<form class="form auth-form" method="post" action="/staff/login" data-validate novalidate>', html)
    assert form and 'name="_csrf"' in html and 'name="next"' in html
    assert 'type="submit" class="btn btn--purple btn--block btn--arrow"' in html
    assert 'class="caption auth-help"' in html and 'href="/"' in html
    # focus order follows the reading order: headline block, then email, password, button, help links
    assert html.index('auth-intro') < html.index('login-email') < html.index('login-password') < html.index('type="submit"') < html.index('auth-back')


def test_no_inline_handlers_or_scripts():
    for path in TEMPLATES:
        src = path.read_text(encoding='utf-8')
        assert not re.search(r'\son[a-z]+\s*=', src), path.name
        assert '<script' not in src and 'style="' not in src, path.name


def test_wrong_password_is_announced_on_the_page(client):
    token = get_csrf(client, '/staff/login')
    r = client.post('/staff/login', data={'_csrf': token, 'email': ADMIN_EMAIL, 'password': 'wrong-password'})
    assert r.status_code == 401
    html = html_of(r)
    assert_bare(html)
    assert 'class="error-summary auth-alert" role="alert" id="login-error"' in html
    assert html.count('aria-invalid="true" aria-describedby="login-error"') == 2
    assert f'value="{ADMIN_EMAIL}"' in html


def test_sign_in_pause_shows_on_the_sign_in_page(client):
    token = get_csrf(client, '/staff/login')
    codes = []
    for i in range(21):
        r = client.post('/staff/login', data={'_csrf': token, 'email': f'x{i}@example.org', 'password': 'nope'})
        codes.append(r.status_code)
    assert codes[-1] == 429
    assert r.headers.get('Retry-After', '').isdigit() and 'no-store' in r.headers.get('Cache-Control', '')
    html = html_of(r)
    assert_bare(html)
    assert 'role="alert"' in html and 'Too many sign-in attempts' in html
    assert 'error-head' not in html, 'not the generic error page'


def test_signed_in_staff_skip_the_sign_in_page(client):
    do_login(client)
    r = client.get('/staff/login')
    assert r.status_code == 302 and r.headers['Location'].endswith('/staff')


def test_temporary_password_gets_the_one_screen_choose_password_page(app):
    with app.app_context():
        db.run('UPDATE users SET must_change_password = 1 WHERE email = ?', [ADMIN_EMAIL])
    c = app.test_client()
    assert do_login(c).headers['Location'].endswith('/staff/account')
    r = c.get('/staff/account')
    assert r.status_code == 200
    html = html_of(r)
    assert_bare(html)
    assert 'page-auth--password' in body_tag(html)
    assert 'admin-sidebar' not in html, 'the closed staff area is not offered'
    for field in ('pw-current', 'pw-new', 'pw-confirm'):
        assert re.search(rf'<label for="{field}">', html) and f'id="{field}"' in html
    assert 'data-password-rules="#pw-rules"' in html and 'id="pw-rules"' in html and 'data-match="#pw-new"' in html
    assert 'action="/staff/logout"' in html, 'a way out without the staff bar'
    # a rejected change stays on the same page, with the problems announced
    token = get_csrf(c, '/staff/account')
    r = c.post('/staff/account/password', data={'_csrf': token, 'current_password': 'not-it',
                                                'new_password': 'x', 'confirm_password': 'x'})
    assert r.status_code == 400
    html = html_of(r)
    assert_bare(html)
    assert 'role="alert"' in html and 'was not changed' in html
    # once changed, the normal account page (staff shell) returns
    token = get_csrf(c, '/staff/account')
    c.post('/staff/account/password', data={'_csrf': token, 'current_password': ADMIN_PASSWORD,
                                            'new_password': 'Brand-new-phrase-7', 'confirm_password': 'Brand-new-phrase-7'})
    html = html_of(c.get('/staff/account'))
    assert 'admin-sidebar' in html and 'page-auth' not in body_tag(html)


def test_other_pages_keep_their_chrome(client):
    html = html_of(client.get('/'))
    assert '<footer class="site-footer">' in html and 'chrome-bare' not in body_tag(html)
    assert 'auth.css' not in html


def test_stylesheet_one_screen_rules():
    css = CSS.read_text(encoding='utf-8')
    assert "url('../../img/decor-facets.svg')" in css and (ROOT / 'public' / 'assets' / 'img' / 'decor-facets.svg').exists()
    assert '.auth-art { position: fixed; inset: 0;' in css, 'the art covers the whole viewport, behind the header too'
    assert '.page-auth .site-header {' in css and 'background: transparent' in css
    plain = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    clipping = [sel.strip() for sel, decls in re.findall(r'([^{}]+)\{([^{}]*)\}', plain) if re.search(r'overflow\s*:', decls)]
    assert clipping == ['.auth-art', '.auth-card:has(.error-summary) .auth-card-title'], \
        f'only the art layer (and the visually hidden title) may clip; short screens scroll instead: {clipping}'
    assert '.auth-stage { flex: 1 0 auto;' in css
    # messages sit in the label row and the summary replaces the card title, so the card barely grows
    assert '.auth-form .field > :is(.field-error, .match-note) { grid-row: 1; grid-column: 2;' in css
    assert '.auth-card:has(.error-summary) .auth-card-title' in css
    assert 'letter-spacing' not in css
    assert '—' not in css and '–' not in css
