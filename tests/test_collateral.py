"""Printable sheets (/volunteer/flyer, /sponsor/one-pager) behind `flyer_open`, the server-side QR codes, and the
staff-only Print Codes helper (app/routes/collateral.py)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import do_login

ROOT = Path(__file__).resolve().parent.parent
SHEETS = ('/volunteer/flyer', '/sponsor/one-pager')


def _on(app, value='on'):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('flyer_open', value, None)


def _main(html):
    return re.search(r'<main\b.*?</main>', html, flags=re.S).group(0)


# ------------------------------------------------------------------------------------------- hidden until ready
@pytest.mark.parametrize('path', SHEETS)
def test_sheets_are_404_for_visitors_while_off(client, path):
    from app import content
    assert content.BY_KEY['flyer_open']['value'] == 'off'
    assert client.get(path).status_code == 404


@pytest.mark.parametrize('path', SHEETS)
def test_staff_preview_is_noindex_with_the_notice(app, path):
    c = app.test_client()
    do_login(c)
    r = c.get(path)
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and 'Preview, not published' in body
    assert 'noindex' in r.headers.get('X-Robots-Tag', '')
    assert body.count('<h1') == 1


def test_nothing_links_to_the_sheets_while_off(client):
    for page in ('/', '/volunteer', '/contact', '/contact/sponsor', '/sitemap.xml'):
        body = client.get(page).get_data(as_text=True)
        assert '/volunteer/flyer' not in body and '/sponsor/one-pager' not in body, page


def test_volunteer_page_links_to_the_flyer_once_published(app):
    _on(app)
    c = app.test_client()
    body = c.get('/volunteer').get_data(as_text=True)
    assert 'href="/volunteer/flyer"' in body and 'Printable flyer' in body
    for path in SHEETS:
        r = c.get(path)
        assert r.status_code == 200 and 'Preview, not published' not in r.get_data(as_text=True)
        assert 'noindex' not in r.headers.get('X-Robots-Tag', '')


# ------------------------------------------------------------------------------------------- the QR codes
def test_qr_code_points_at_site_url_plus_the_path(app):
    import segno
    from app.routes.collateral import QR_DARK, QR_LIGHT, qr_svg, site_link
    with app.test_request_context('/'):
        assert site_link('/volunteer#signup') == 'http://localhost/volunteer#signup'
        svg = str(qr_svg('/volunteer#signup', 'Scan to sign up'))
    expected = segno.make('http://localhost/volunteer#signup', error='m', micro=False).svg_inline(
        dark=QR_DARK, light=QR_LIGHT, border=4, omitsize=True, svgclass='qr-code', lineclass='qr-code-line',
        title='Scan to sign up')
    assert svg.replace(' role="img" aria-label="Scan to sign up" shape-rendering="crispEdges"', '') == expected
    assert svg.startswith('<svg role="img" aria-label="Scan to sign up"')


@pytest.mark.parametrize('bad', ['https://evil.example/x', '//evil.example', 'javascript:alert(1)', 'volunteer',
                                 '/\\evil', '/a b', '', '/' + 'x' * 300])
def test_qr_refuses_anything_that_is_not_a_site_path(app, bad):
    from app.routes.collateral import qr_svg, site_link
    with app.test_request_context('/'):
        assert site_link(bad) is None
        assert str(qr_svg(bad)) == ''


def test_qr_uses_wrrf_org_in_production_settings(make_app):
    app = make_app(SITE_URL='https://wrrf.org')
    from app.routes.collateral import display_link, site_link
    with app.test_request_context('/'):
        url = site_link('/volunteer#signup')
        assert url == 'https://wrrf.org/volunteer#signup' and display_link(url) == 'wrrf.org/volunteer'


def test_there_is_no_public_qr_endpoint(app):
    rules = [r.rule for r in app.url_map.iter_rules()]
    assert not [r for r in rules if 'qr' in r.lower() and not r.startswith('/staff')]
    assert '/staff/print-codes' in rules


def test_flyer_carries_a_code_and_the_printed_address(app):
    _on(app)
    body = app.test_client().get('/volunteer/flyer').get_data(as_text=True)
    assert body.count('class="qr-code"') == 1 and 'localhost/volunteer' in body
    assert 'Scan to sign up' in body


# ------------------------------------------------------------------------------------------- single source
def test_flyer_reads_the_volunteer_blocks(app):
    from app import cms_store
    _on(app)
    with app.app_context():
        cms_store.save_block('volunteer_hero_title', 'Robots need people', None)
    main = _main(app.test_client().get('/volunteer/flyer').get_data(as_text=True))
    assert '<h1 class="sheet-title">Robots need people</h1>' in main
    from app import content
    assert content.LISTS['volunteer_roles_calgames'][0]['title'] in main
    assert content.LISTS['volunteer_steps'][0]['title'] in main
    with app.app_context():
        cms_store.save_block('flyer_headline', 'Join the crew', None)
    main = _main(app.test_client().get('/volunteer/flyer').get_data(as_text=True))
    assert '<h1 class="sheet-title">Join the crew</h1>' in main


def test_half_page_layout_has_two_copies_and_one_heading(app):
    _on(app)
    body = app.test_client().get('/volunteer/flyer?layout=half').get_data(as_text=True)
    assert body.count('class="sheet sheet--half"') == 2 and body.count('<h1') == 1
    assert 'class="sheet-cut"' in body and body.count('class="qr-code"') == 2
    assert 'aria-hidden="true"' in body.split('class="sheet-cut"')[1][:400]


def test_toggles_hide_flyer_sections(app):
    from app import cms_store
    _on(app)
    with app.app_context():
        for key in ('flyer_show_stats', 'flyer_show_roles', 'flyer_show_steps'):
            cms_store.save_block(key, 'off', None)
    main = _main(app.test_client().get('/volunteer/flyer').get_data(as_text=True))
    assert 'sheet-stats' not in main and 'sheet-roles' not in main and 'sheet-steps' not in main


def test_sponsor_sheet_has_no_levels_costs_or_revenue(app):
    _on(app)
    main = _main(app.test_client().get('/sponsor/one-pager').get_data(as_text=True))
    from app import content
    assert content.DEFAULTS['sponsor_title'] in main and content.DEFAULTS['tax_id'] in main
    assert content.DEFAULTS['sponsor_levels_title'] not in main
    for row in content.LISTS['sponsor_levels']:   # the IRS receipt note's $250 threshold is not a level
        if row['amount'] not in content.DEFAULTS['sponsor_receipt_note']:
            assert row['amount'] not in main, row
    for row in content.LISTS['sponsor_funds']:
        assert row['number'] not in main
    assert 'localhost/contact/sponsor' in main


def test_sheets_name_no_people_and_use_no_photos(app):
    _on(app)
    for path in SHEETS:
        main = _main(app.test_client().get(path).get_data(as_text=True))
        srcs = re.findall(r'<img[^>]+src="([^"]+)"', main)
        assert srcs and all('/assets/img/WRRF-Logo' in s for s in srcs), srcs
        assert '/media/' not in main


# ------------------------------------------------------------------------------------------- staff helper
def test_print_codes_page_is_staff_only(client):
    assert client.get('/staff/print-codes').status_code in (302, 303)


def test_print_codes_lists_codes_and_refuses_other_sites(app):
    c = app.test_client()
    do_login(c)
    body = c.get('/staff/print-codes').get_data(as_text=True)
    from app import content
    assert body.count('class="qr-code"') == len(content.LISTS['collateral_codes'])
    assert 'is not the public one' in body, 'a development copy warns that its codes do not open wrrf.org'
    ok = c.get('/staff/print-codes', query_string={'path': '/calgames'}).get_data(as_text=True)
    assert 'localhost/calgames' in ok
    bad = c.get('/staff/print-codes', query_string={'path': 'https://evil.example/'}).get_data(as_text=True)
    assert 'Only a path on this site works' in bad and 'evil.example</p>' not in bad


# ------------------------------------------------------------------------------------------- house rules
def test_segno_is_a_pinned_runtime_dependency():
    text = (ROOT / 'requirements.txt').read_text(encoding='utf-8')
    assert re.search(r'^segno==\d+\.\d+\.\d+\s+#', text, flags=re.M)


def test_print_stylesheet_hides_the_site_frame_and_stays_on_brand():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'collateral.css').read_text(encoding='utf-8')
    body = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    assert '@media print' in body and 'body.print-sheet .site-header' in body and '.sheet-tools' in body
    assert 'letter-spacing' not in body and 'font-family' not in body
    assert not re.search(r'#[0-9A-Fa-f]{3,8}\b', body) and not re.search(r'rgba?\(\s*\d', body)
    assert body.count('{') == body.count('}')
    for weight in re.findall(r'font-weight\s*:\s*(\d+)', body):
        assert int(weight) in (400, 500, 600, 700, 800)
