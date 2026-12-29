"""Site shell order (owner direction): Home, About, CalGames, Conference, Resources, Volunteer, Calendar, Merch,
Contact, the same in the header and the phone drawer, which are one staff-editable navigation list. The store is
called Merch; /store moves to /merch.

The footer is compact (owner direction): it repeats nothing from that menu. It holds the small logo with the
tagline, a short row of the links the menu lacks, the social icons with the join button and one legal line.
More footer checks: tests/test_footer_compact.py.

Templates: app/templates/partials/{header,nav,footer}.html. Content: app/content/layout.py. CSS: css/pages/shell.css.
"""
from __future__ import annotations

import html as html_lib
import re

import pytest

NINE = ['Home', 'About', 'CalGames', 'Conference', 'Resources', 'Volunteer', 'Calendar', 'Merch', 'Contact']
NINE_URLS = ['/', '/about', '/calgames', '/conference', '/resources', '/volunteer', '/calendar', '/merch', '/contact']


def page(client, path='/') -> str:
    resp = client.get(path)
    assert resp.status_code == 200, (path, resp.status_code)
    return resp.get_data(as_text=True)


def text_of(fragment: str) -> str:
    fragment = re.sub(r'<svg\b.*?</svg>', '', fragment, flags=re.S)
    fragment = re.sub(r'<span class="visually-hidden">.*?</span>', '', fragment, flags=re.S)
    return ' '.join(html_lib.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def nav_of(html: str) -> str:
    m = re.search(r'<nav class="site-nav" id="site-nav".*?</nav>', html, flags=re.S)
    assert m, 'no primary navigation'
    return m.group(0)


def top_level(nav: str) -> list[tuple[str, str]]:
    """(label, url or '') of each top-level item, in document order."""
    out = []
    for m in re.finditer(r'<(a|button) class="nav-link[^"]*"([^>]*)>(.*?)</\1>', nav, flags=re.S):
        href = re.search(r'href="([^"]*)"', m.group(2))
        out.append((text_of(m.group(3)), href.group(1) if href else ''))
    return out


def footer_of(html: str) -> str:
    m = re.search(r'<footer class="site-footer">.*?</footer>', html, flags=re.S)
    assert m, 'no footer'
    return m.group(0)


def footer_parts(footer: str) -> tuple[str, str]:
    """(everything above the legal line, the legal line)."""
    above, legal = footer.split('<div class="footer-legal">', 1)
    return above, legal


def links_in(fragment: str) -> list[str]:
    return re.findall(r'<a\b[^>]*\bhref="([^"]+)"', fragment)


# ----------------------------------------------------------------------------- content defaults
def test_navigation_list_has_the_nine_items_in_the_owner_order():
    from app import content
    rows = content.LISTS['layout_nav']
    top = [r for r in rows if r['sub'] != 'on']
    assert [r['label'] for r in top] == NINE
    assert [r['url'] for r in top] == NINE_URLS
    assert [r['section'] for r in top] == ['home', 'about', 'calgames', 'conference', 'resources', 'volunteer', 'calendar',
                                           'store', 'contact']
    labels = [r['label'].lower() for r in rows]
    # whole words: "Workshop Series 2026" legitimately contains the letters "shop"
    assert not any(re.search(r'(store|shop)', label) for label in labels), 'the store is called Merch'
    assert not any(r['url'].startswith('/store') for r in rows)
    # sub-pages sit under their parent, never at the top level
    parent = None
    under = {}
    for r in rows:
        if r['sub'] == 'on':
            under.setdefault(parent, []).append(r['url'])
        else:
            parent = r['label']
    assert '/board' in under['About'] and '/interns' in under['About']
    assert under['About'][3] == '/safety','owner: Safety and Reporting is the fourth item in the About menu'
    assert {'/calgames/2026', '/calgames/2025', '/calgames/archive'} <= set(under['CalGames'])
    assert {'/conference/2025', '/conference/archive'} <= set(under['Conference'])
    assert '/documents' in under['Resources']
    assert 'Volunteer' not in under and 'Calendar' not in under and 'Merch' not in under
    assert not any('/privacy' in r['url'] or '/staff' in r['url'] for r in rows), 'privacy and staff sign-in live in the footer'


def test_every_navigation_link_answers(client):
    from app import content
    for row in content.LISTS['layout_nav']:
        if row['url'] == '/documents':   # hidden until a public document exists (has_public_documents)
            continue
        resp = client.get(row['url'].split('#')[0])
        assert resp.status_code == 200, (row['url'], resp.status_code)


# ----------------------------------------------------------------------------- header and drawer
@pytest.mark.parametrize('path', ['/', '/merch', '/privacy'])
def test_header_shows_the_nine_items_in_order(client, path):
    html = page(client, path)
    nav = nav_of(html)
    items = top_level(nav)
    assert [label for label, _ in items] == NINE, items
    # Fable visual pass HS-05: a menu with one visible row is a plain link to that row. On a fresh site the Document
    # Library is hidden (no public document yet), so Resources has one row left and links straight to /resources; its
    # menu comes back with the library (tests/test_fable_visual_global.py::test_one_row_menu_is_a_plain_link).
    assert items[0][1] == '/' and [u for _, u in items if u] == ['/', '/resources', '/volunteer', '/calendar', '/merch'], items
    # the header holds the logo, the navigation and search, in that order; staff sign-in lives only in the
    # footer link row (IA), never as a header or drawer button
    header = re.search(r'<header class="site-header".*?</header>', html, flags=re.S).group(0)
    assert header.index('site-logo') < header.index('id="site-nav"') < header.index('header-search')
    assert 'header-staff' not in header and '/staff' not in header


def test_drawer_is_the_same_navigation_so_its_order_cannot_differ(client):
    html = page(client)
    assert html.count('id="site-nav"') == 1, 'one navigation element serves the bar and the drawer'
    assert re.search(r'<button class="header-btn nav-toggle"[^>]*aria-controls="site-nav"', html)
    nav = nav_of(html)
    # groups open as accordions in the drawer: every item with two or more visible rows owns a menu, in order
    # (Resources joins them once the Document Library shows: HS-05, a one-row menu is a plain link)
    menus = re.findall(r'<button class="nav-link nav-trigger"[^>]*aria-controls="(nav-menu-\d+)"[^>]*>\s*<span>([^<]+)', nav)
    assert [label.strip() for _, label in menus] == ['About', 'CalGames', 'Conference', 'Contact']
    for menu_id, _ in menus:
        assert f'<div class="nav-menu" id="{menu_id}"' in nav
    extra = nav.split('<div class="nav-extra">', 1)[1]
    assert 'href="/search"' in extra and '/staff' not in extra, 'search closes the drawer; staff sign-in is footer-only'
    assert '<noscript><style>' in html, 'without JavaScript the menu is shown in the page'


def test_home_item_is_an_icon_with_its_word_kept_for_assistive_technology(client):
    nav = nav_of(page(client))
    home = re.search(r'<li class="nav-item nav-item--home"[^>]*>(.*?)</li>', nav, flags=re.S).group(1)
    assert '<a class="nav-link" href="/" aria-current="page">' in home, 'Home is current on the home page'
    assert '<svg class="icon nav-home-icon"' in home and '<span class="nav-home-text">Home</span>' in home
    other = nav_of(page(client, '/calendar'))
    assert '<a class="nav-link" href="/">' in other


def test_dropdowns_are_grouped(client):
    nav = nav_of(page(client))
    calgames = nav.split('<span>CalGames', 1)[1].split('</div>', 1)[0]
    links = re.findall(r'<li( class="nav-menu-divider")?><a class="nav-menu-link" href="([^"]+)"', calgames)
    # IA order: Overview, 2026, 2025, Archive, then Rules and Team registration as their own group
    assert [u for _, u in links] == ['/calgames', '/calgames/2026', '/calgames/2025', '/calgames/archive', '/calgames#rules',
                                     '/calgames#registration']
    assert [bool(d) for d, _ in links] == [False, False, False, False, True, False], 'rules and registration form their own group'
    assert nav.count('nav-menu-divider') == 2
    contact = nav.split('<span>Contact', 1)[1].split('</div>', 1)[0]
    assert re.findall(r'<a class="nav-menu-link" href="([^"]+)"', contact) == ['/contact', '/contact/sponsor', '/contact#press']
    # notes under menu links: every item has one or none has one (no lone note)
    assert 'nav-menu-note' not in nav


def test_merch_is_labelled_merch_and_marks_its_section(client):
    html = page(client, '/merch')
    nav = nav_of(html)
    assert re.search(r'<a class="nav-link" href="/merch" aria-current="page"><span>Merch</span></a>', nav)
    for chunk in (nav, footer_of(html)):
        assert not re.search(r'>\s*(Store|Shop)\s*<', chunk), 'no item is called Store or Shop'
        assert 'href="/store"' not in chunk


def test_store_redirects_permanently_to_merch(client):
    resp = client.get('/store')
    assert resp.status_code == 301
    assert resp.headers['Location'].endswith('/merch')
    resp = client.get('/store?utm=1')
    assert resp.status_code == 301 and '/merch' in resp.headers['Location']
    assert client.get('/merch').status_code == 200


# ----------------------------------------------------------------------------- footer
def test_footer_repeats_nothing_from_the_menu(app, client):
    """Owner direction: every page is already in the header, so the footer has no navigation columns."""
    from app import cms_store
    with app.app_context():   # WRRF addresses are proposals: links show only once 'emails_live' is on (cms)
        cms_store.save_block('emails_live', 'on', None)
    from app import content
    footer = footer_of(page(client))
    for gone in ('footer-nav', 'footer-col', 'footer-heading', 'footer-group', 'footer-bottom'):
        assert gone not in footer, f'{gone} belongs to the old column footer'
    above, _ = footer_parts(footer)
    hrefs = links_in(above)
    assert hrefs[0] == '/', 'the logo is the Home link'
    menu = {r['url'] for r in content.LISTS['layout_nav']} - {'/'}
    assert not menu & set(hrefs), sorted(menu & set(hrefs))
    assert '<h2' not in footer and '<h3' not in footer, 'the footer adds no headings to the page outline'


def test_footer_holds_the_compact_contents_in_order(app, client):
    from app import cms_store
    with app.app_context():   # WRRF addresses are proposals: links show only once 'emails_live' is on (cms)
        cms_store.save_block('emails_live', 'on', None)
        # the join button is the first mailing list shown on the footer (RC1-05): the test saves that row itself,
        # so it holds whichever row the list ships with
        cms_store.save_list('maillists', [{'label': 'WRRF Community Group', 'description': '', 'group_address': '',
                                           'join_url': 'https://groups.google.com/g/example-list', 'audience': '',
                                           'show_on': 'footer', 'button': ''}], None)
    from app import content
    footer = footer_of(page(client))
    above, legal = footer_parts(footer)
    order = [above.index('<div class="footer-brand">'), above.index('<nav class="footer-links"'),
             above.index('<nav class="footer-connect"')]
    assert order == sorted(order)
    brand = above.split('<div class="footer-brand">', 1)[1].split('<nav class="footer-links"', 1)[0]
    assert re.search(r'<a class="site-logo-link footer-home" href="/" aria-label="[^"]+"', brand)
    assert 'WRRF-Logo-Horizontal-Reverse.svg' in brand
    assert content.DEFAULTS['footer_tagline'] in brand
    row = above.split('<nav class="footer-links"', 1)[1].split('</nav>', 1)[0]
    hrefs = links_in(row)
    assert hrefs[0] == 'mailto:' + content.DEFAULTS['contact_email']
    assert f'data-copy="{content.DEFAULTS["contact_email"]}"' in row, 'the address has a copy button'
    assert hrefs.index('/privacy') < hrefs.index('/staff/login')
    assert set(hrefs) <= {hrefs[0], '/privacy', '/accessibility', '/staff/login'}, hrefs
    connect = above.split('<nav class="footer-connect"', 1)[1]
    assert 'groups.google.com' in connect and content.DEFAULTS['layout_footer_join'] in connect
    # the full address stays on the Contact page
    assert 'San Jose, CA 95132' not in footer and 'Berryessa' not in footer
    # one legal line: copyright, nonprofit status with the Tax ID, then the trademark notice
    order = [legal.index('&copy;'), legal.index(content.DEFAULTS['tax_id']),
             legal.index('are trademarks of For Inspiration and Recognition')]
    assert order == sorted(order)
    assert '<em>FIRST</em>&reg;' in legal.replace('\u00ae', '&reg;'), 'the trademark notice keeps the registered mark'
    assert 'not sponsored or endorsed by <em>FIRST</em>' in legal
    assert not links_in(legal), 'the legal line is text only'


def test_footer_height_budget_guard(client):
    """A static stand-in for the height budget (about 200px from 1024px wide): with the default content the footer
    holds at most 8 links outside the legal line, so the link row and the icons stay on one or two short rows."""
    for path in ('/', '/calgames', '/conference', '/contact'):
        above, _ = footer_parts(footer_of(page(client, path)))
        hrefs = links_in(above)
        assert len(hrefs) <= 8, (path, hrefs)
        assert above.count('<ul') == 2, 'one link row and one icon row, no lists of pages'
        assert '<br' not in above and '<address' not in above


def test_navigation_changes_do_not_reach_the_footer(app):
    """The header and drawer follow the navigation list; the footer does not grow with it."""
    from app import cms_store, content
    before = footer_of(page(app.test_client()))
    rows = content.default_list('layout_nav')
    top = [r for r in rows if r['sub'] != 'on']
    reordered = [r for r in top if r['label'] in ('Home', 'Contact', 'Merch', 'About')]
    reordered.sort(key=lambda r: ['Home', 'Contact', 'Merch', 'About'].index(r['label']))
    reordered.insert(2, {'label': 'Sponsor WRRF', 'url': '/contact#sponsor', 'sub': 'on', 'section': '', 'note': '', 'divider': 'off'})
    with app.app_context():
        cms_store.save_list('layout_nav', reordered, None)
    html = page(app.test_client())
    assert [label for label, _ in top_level(nav_of(html))] == ['Home', 'Contact', 'Merch', 'About']
    footer = footer_of(html)
    assert 'Sponsor WRRF' not in footer
    assert links_in(footer) == links_in(before)


def test_published_custom_pages_join_the_footer(app):
    from app import db
    with app.app_context():
        db.run("INSERT INTO pages (slug, title, summary, body, published, show_in_footer, sort, created_at) VALUES "
               "('team-grants', 'Team Grants', '', '<p>Text</p>', 1, 1, 1, 'now'), "
               "('draft-page', 'Hidden draft', '', '<p>Text</p>', 0, 1, 2, 'now'), "
               "('not-in-footer', 'Quiet page', '', '<p>Text</p>', 1, 0, 3, 'now')")
        from app import cms_store
        cms_store.invalidate()
    footer = footer_of(page(app.test_client()))
    row = footer.split('<nav class="footer-links"', 1)[1].split('</nav>', 1)[0]
    hrefs = links_in(row)
    assert hrefs[-1] == '/p/team-grants', 'custom pages close the link row'
    assert '<span>Team Grants</span>' in row
    assert 'Hidden draft' not in footer and 'Quiet page' not in footer


def test_bare_chrome_sign_in_has_no_footer(client):
    # owner: the staff sign-in page needs no legal footer (chrome='bare'; see tests/test_page_login.py)
    html = page(client, '/staff/login')
    assert '<footer' not in html and 'are trademarks of For Inspiration and Recognition' not in html
    assert 'id="site-nav"' not in html


def test_layout_loads_the_shell_stylesheet_after_the_design_system(client):
    html = page(client)
    a = html.index('/assets/css/styles.css')
    b = html.index('/assets/css/pages/shell.css')
    assert a < b < html.index('</head>')
