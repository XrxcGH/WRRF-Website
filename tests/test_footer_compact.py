"""The compact footer (owner direction): one slim band that repeats nothing from the header menu.

Contents: the small reverse logo with the editable tagline; a short row of only the links the menu lacks (contact
email with a copy button or a link to the contact form, Privacy Policy, Accessibility once that page exists, Staff
Sign-In, custom pages marked "show in footer"); social icons and the join button; one legal line with the copyright,
nonprofit status and Tax ID, and the trademark notice, whose wording is fixed.

Size budget, measured in a browser (see the build notes): at most about 200px tall from 1024px wide and about 340px
on phones. The static guards here keep the markup and stylesheet inside what was measured.

Template: app/templates/partials/footer.html. Content: app/content/layout.py (footer blocks) and the Global group.
Styles: public/assets/css/pages/shell.css, section 2. Route helper: app/routes/shell.py.
"""
from __future__ import annotations

import html as html_lib
import re
from pathlib import Path

from cms_support import admin_client

ROOT = Path(__file__).resolve().parents[1]
CSS_DIR = ROOT / 'public' / 'assets' / 'css'
SHELL_CSS = CSS_DIR / 'pages' / 'shell.css'
FOOTER_TEMPLATE = ROOT / 'app' / 'templates' / 'partials' / 'footer.html'

# Brand and Document Standards 9.8, and the owner's decision to keep the notice as it is. Never reword.
TRADEMARK = ('<em>FIRST</em>&reg; and <em>FIRST</em>&reg; Robotics Competition are trademarks of For Inspiration and '
             'Recognition of Science and Technology (<em>FIRST</em>&reg;).')
ENDORSEMENT = 'WRRF programs are not sponsored or endorsed by <em>FIRST</em>.'
TRADEMARK_TEXT = ('FIRST® and FIRST® Robotics Competition are trademarks of For Inspiration and Recognition of '
                  'Science and Technology (FIRST®). WRRF programs are not sponsored or endorsed by FIRST.')


def page(client, path='/') -> str:
    resp = client.get(path)
    assert resp.status_code == 200, (path, resp.status_code)
    return resp.get_data(as_text=True)


def footer_of(html: str) -> str:
    found = re.findall(r'<footer class="site-footer">.*?</footer>', html, flags=re.S)
    assert len(found) == 1, 'one site footer per page'
    return found[0]


def parts(footer: str) -> tuple[str, str]:
    above, legal = footer.split('<div class="footer-legal">', 1)
    return above, legal


def link_row(footer: str) -> str:
    return footer.split('<nav class="footer-links"', 1)[1].split('</nav>', 1)[0]


def hrefs(fragment: str) -> list[str]:
    return re.findall(r'<a\b[^>]*\bhref="([^"]+)"', fragment)


def text_of(fragment: str) -> str:
    fragment = re.sub(r'<svg\b.*?</svg>', '', fragment, flags=re.S)
    return ' '.join(html_lib.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def footer_css() -> str:
    css = SHELL_CSS.read_text(encoding='utf-8')
    return css.split('/* 2. Footer', 1)[1]


# ----------------------------------------------------------------------------- link row
def test_link_row_holds_only_what_the_menu_lacks(app, client):
    from app import cms_store
    with app.app_context():   # WRRF addresses are proposals: links show only once 'emails_live' is on (cms)
        cms_store.save_block('emails_live', 'on', None)
    from app import content
    row = link_row(footer_of(page(client)))
    found = hrefs(row)
    email = content.DEFAULTS['contact_email']
    assert found[0] == f'mailto:{email}'
    allowed = [f'mailto:{email}', '/privacy', '/accessibility', '/staff/login']
    assert found == [u for u in allowed if u in found], found
    assert '/privacy' in found and '/staff/login' in found
    labels = text_of(row)
    for key in ('layout_footer_privacy', 'layout_footer_staff'):
        assert content.DEFAULTS[key] in labels
    # the copy button names what it copies
    button = re.search(r'<button class="[^"]*footer-copy[^"]*" type="button" data-copy="([^"]+)" aria-label="([^"]+)"', row)
    assert button and button.group(1) == email and email in button.group(2)


def test_footer_link_labels_are_title_case():
    """Owner copy standards: footer link labels name the destination in title case."""
    from app import content
    assert content.DEFAULTS['layout_footer_privacy'] == 'Privacy Policy'
    assert content.DEFAULTS['layout_footer_accessibility'] == 'Accessibility'
    assert content.DEFAULTS['layout_footer_staff'] == 'Staff Sign-In'
    assert content.DEFAULTS['layout_footer_contact'] == 'Contact Us'
    # the earlier sentence-case defaults move on even where a staff save stored them unchanged
    assert 'Privacy policy' in content.SUPERSEDED['layout_footer_privacy']
    assert 'Staff sign-in' in content.SUPERSEDED['layout_footer_staff']
    assert 'Contact us' in content.SUPERSEDED['layout_footer_contact']


def test_email_can_be_swapped_for_a_link_to_the_contact_form(app):
    from app import cms_store, content
    with app.app_context():
        cms_store.save_block('layout_footer_email_show', 'off', None)
    row = link_row(footer_of(page(app.test_client())))
    assert 'mailto:' not in row and 'data-copy' not in row
    assert hrefs(row)[0] == '/contact' and content.DEFAULTS['layout_footer_contact'] in row


def test_blank_contact_email_falls_back_to_the_contact_form(app):
    """Staff cannot save a blank address, but a database edited by hand must not print an empty mailto link."""
    from app import cms_store, db
    with app.app_context():
        db.run("UPDATE content_blocks SET value = '' WHERE key = 'contact_email'")
        cms_store.invalidate()
    row = link_row(footer_of(page(app.test_client())))
    assert 'mailto:' not in row and 'data-copy' not in row and hrefs(row)[0] == '/contact'


def test_signed_in_staff_get_no_sign_in_link(app):
    footer = footer_of(page(admin_client(app)))
    assert 'href="/staff/login"' not in footer
    assert 'href="/privacy"' in footer


def test_staff_sign_in_is_not_prefetched(client):
    row = link_row(footer_of(page(client)))
    assert re.search(r'<a href="/staff/login" data-prefetch="off">', row)


# ----------------------------------------------------------------------------- accessibility link and its helper
def test_path_exists_reads_the_route_map(app):
    from app.routes.shell import path_exists
    with app.app_context():
        assert path_exists('/') and path_exists('/privacy') and path_exists('/contact')
        assert path_exists('/privacy?from=footer#top'), 'query string and fragment are ignored'
        assert path_exists('/store'), 'a redirecting route still answers'
        assert not path_exists('/no-such-page-anywhere')
        assert not path_exists('/assets/css/styles.css'), 'a static file is not a page'
        assert not path_exists('/staff/logout'), 'a route that only takes a form post is not a link target'
        for bad in ('privacy', '//example.org/privacy', 'https://example.org/', '', None, 7):
            assert not path_exists(bad), bad


def test_accessibility_link_is_printed_only_while_its_page_exists(client, app):
    """The page is built as its own feature, so the footer can never hold a broken link to it."""
    from app.routes.shell import path_exists
    with app.app_context():
        exists = path_exists('/accessibility')
    for path in ('/', '/privacy'):  # /staff/login has no footer (owner decision; tests/test_page_login.py)
        footer = footer_of(page(client, path))
        assert ('href="/accessibility"' in footer) == exists, path
    if exists:
        assert client.get('/accessibility').status_code == 200, 'the footer links to it, so visitors must reach it'


def test_accessibility_link_appears_between_privacy_and_staff_sign_in(make_app):
    from app import content
    from app.routes.shell import path_exists
    app = make_app()
    with app.app_context():
        exists = path_exists('/accessibility')
    if not exists:  # stand in for the page until it is built
        app.add_url_rule('/accessibility', 'accessibility_stand_in', lambda: 'ok')
    client = app.test_client()
    row = link_row(footer_of(page(client)))
    found = hrefs(row)
    assert found.index('/privacy') < found.index('/accessibility') < found.index('/staff/login')
    assert content.DEFAULTS['layout_footer_accessibility'] in text_of(row)
    # the staff sign-in page has no footer at all (owner decision; tests/test_page_login.py)
    assert '<footer' not in page(client, '/staff/login')
    # still inside the link budget with the extra link
    above, _ = parts(footer_of(page(client)))
    assert len(hrefs(above)) <= 8


# ----------------------------------------------------------------------------- brand
def test_brand_is_the_small_reverse_logo_with_the_editable_tagline(app):
    from app import cms_store, content
    footer = footer_of(page(app.test_client()))
    brand = footer.split('<div class="footer-brand">', 1)[1].split('</div>', 1)[0]
    img = re.search(r'<img class="footer-logo" src="([^"]+)" alt="([^"]+)" width="(\d+)" height="(\d+)"', brand)
    assert img and 'WRRF-Logo-Horizontal-Reverse.svg' in img.group(1)
    assert int(img.group(3)) >= 120, 'the Standards set a 120px minimum width for the logo'
    assert img.group(2) == content.DEFAULTS['layout_logo_alt']
    assert f'<p class="footer-tagline">{content.DEFAULTS["footer_tagline"]}</p>' in brand
    with app.app_context():
        cms_store.save_block('footer_tagline', 'Robots for everyone', None)
    assert '<p class="footer-tagline">Robots for everyone</p>' in footer_of(page(app.test_client()))
    with app.app_context():
        cms_store.save_block('footer_tagline', '', None)
    assert 'footer-tagline' not in footer_of(page(app.test_client())), 'a blank tagline leaves no empty element'


def test_tagline_is_a_labelled_proposal_and_is_not_typed_into_the_footer():
    from app import content
    block = content.BY_KEY['footer_tagline']
    assert 'not yet approved by the Board' in block['label']
    assert block['page'] == 'Global'
    template = FOOTER_TEMPLATE.read_text(encoding='utf-8')
    assert content.DEFAULTS['footer_tagline'] not in template
    assert 'Empowering' not in template


# ----------------------------------------------------------------------------- social icons and join button
def test_social_links_are_icons_with_accessible_names(client):
    footer = footer_of(page(client))
    connect = footer.split('<nav class="footer-connect"', 1)[1].split('</nav>', 1)[0]
    assert re.match(r' aria-label="[^"]+">', connect), 'the icon row is a named landmark'
    icons = re.findall(r'<li><a href="([^"]+)" rel="noopener" title="([^"]+)">(.*?)</a></li>', connect, flags=re.S)
    assert icons, 'at least one account or community link in the seed content'
    for url, title, inner in icons:
        assert url.startswith('https://'), url
        assert '<svg' in inner and 'aria-hidden="true"' in inner
        assert f'<span class="visually-hidden">{title}</span>' in inner, 'the name is read aloud in place of the icon'
        assert text_of(re.sub(r'<span class="visually-hidden">.*?</span>', '', inner)) == '', 'icon only'
    names = [title for _, title, _ in icons]
    assert len(names) == len(set(names))


def test_join_button_opens_the_first_footer_mailing_list_and_leaves_with_it(app):
    """Changed with finding RC1-05: the button used to open the first "group" row of "Footer: community links".
    It now opens the first mailing list whose "Show on" includes footer, the list Staff > Mailing Lists names, so
    the footer follows the same one list as Home and Volunteer (more in test_footer_join_lists.py)."""
    from app import cms_store, content
    # the test saves its own row, so it holds whichever row the list ships with (app/content/lists.py)
    group = {'label': 'WRRF Community Group', 'description': '', 'group_address': '', 'audience': '', 'button': '',
             'join_url': 'https://groups.google.com/g/example-list', 'show_on': 'home, volunteer, footer'}
    with app.app_context():
        cms_store.save_list('maillists', [group], None)
    footer = footer_of(page(app.test_client()))
    join = re.search(r'<li class="footer-join"><a class="btn btn--gold btn--sm" href="([^"]+)" rel="noopener">(.*?)</a></li>',
                     footer, flags=re.S)
    assert join and join.group(1) == group['join_url']
    note = f' ({content.DEFAULTS["maillists_external_note"]})'
    assert text_of(join.group(2)) == content.DEFAULTS['layout_footer_join'] + note, 'screen readers hear where it goes'
    assert text_of(join.group(2).replace(f'<span class="visually-hidden">{note}</span>', '')) == content.DEFAULTS['layout_footer_join']
    assert footer.count(group['join_url']) == 1, 'the group is the button, not an icon as well'
    with app.app_context():
        cms_store.save_list('layout_footer_community',
                            [{'label': 'Forum', 'url': 'https://www.chiefdelphi.com/', 'icon': 'forum'}], None)
        cms_store.save_list('maillists', [dict(group, show_on='home, volunteer')], None)
    footer = footer_of(page(app.test_client()))
    assert 'footer-join' not in footer and 'title="Forum"' in footer


def test_the_two_footer_navigations_have_different_names(client):
    footer = footer_of(page(client))
    names = re.findall(r'<nav class="footer-[a-z]+" aria-label="([^"]+)"', footer)
    assert len(names) == 2 and len(set(names)) == 2, names


# ----------------------------------------------------------------------------- legal line
def test_trademark_notice_wording_is_unchanged():
    from app import content
    assert html_lib.unescape(content.DEFAULTS['layout_footer_trademark']) == html_lib.unescape(TRADEMARK)
    assert html_lib.unescape(content.DEFAULTS['layout_footer_endorsement']) == html_lib.unescape(ENDORSEMENT)
    assert content.BY_KEY['layout_footer_trademark']['type'] == 'html'
    assert content.BY_KEY['layout_footer_endorsement']['type'] == 'html'


def test_legal_line_on_every_kind_of_page(client):
    from app import content
    for path in ('/', '/calgames', '/conference', '/privacy'):  # not /staff/login: no footer there (owner)
        _, legal = parts(footer_of(page(client, path)))
        paragraphs = re.findall(r'<p class="([^"]+)">(.*?)</p>', legal, flags=re.S)
        assert [cls for cls, _ in paragraphs] == ['footer-copyright', 'trademark-note'], path
        copyright_line = text_of(paragraphs[0][1])
        notice = ' '.join(html_lib.unescape(re.sub(r'<[^>]+>', '', paragraphs[1][1])).split())
        assert re.match(r'^© 20\d\d ' + re.escape(content.DEFAULTS['layout_footer_copyright']), copyright_line), path
        assert copyright_line.endswith(f'{content.DEFAULTS["layout_footer_nonprofit"]} {content.DEFAULTS["tax_id"]}')
        assert notice == TRADEMARK_TEXT, path
        assert paragraphs[1][1].count('<em>FIRST</em>') == 4, 'FIRST is set in italics every time'
        assert '<a ' not in legal


def test_tax_id_does_not_break_across_lines(client):
    from app import content
    _, legal = parts(footer_of(page(client)))
    assert f'<span class="footer-taxid">{content.DEFAULTS["tax_id"]}</span>' in legal
    assert re.search(r'\.footer-taxid \{ white-space: nowrap; \}', footer_css())


# ----------------------------------------------------------------------------- stylesheet guards
def test_legal_line_uses_the_full_width_of_the_container():
    """Owner question: "Why does the legal notice wrap to two lines when half of the page is empty?" The legal line
    is not capped to a narrow column: it stretches across the container and its text has no maximum width."""
    css = footer_css()
    legal = re.search(r'^\.footer-legal \{([^}]*)\}', css, flags=re.M).group(1)
    assert 'justify-self: stretch' in legal
    assert 'max-width' not in legal
    text = re.search(r'^\.site-footer \.footer-legal p \{([^}]*)\}', css, flags=re.M).group(1)
    assert 'max-width: none' in text
    assert 'text-wrap: balance' in text, 'when a legal paragraph has to wrap, its lines are balanced'
    assert 'display: block' in text, 'the copyright and the notice never run together as one sentence'
    for rule in re.findall(r'[^{}]*(?:footer-legal|trademark-note|footer-copyright)[^{}]*\{([^}]*)\}', css):
        assert not re.search(r'max-width:\s*\d', rule), rule
        # the legal line never stops short of the back-to-top button: the button rides up above the footer
        assert 'padding-inline' not in rule, rule
    # every width: the copyright and the notice are two items that share a line when both fit and stack when not
    assert 'display: flex; flex-wrap: wrap;' in legal and 'justify-content: center' in legal


def test_back_to_top_rides_above_the_footer():
    """The fixed back-to-top button never covers the footer's join button or legal line: main.js measures how much
    of the footer is on screen and styles.css lifts the button by that much."""
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert "$('.site-footer')" in js and "'--btt-lift'" in js
    styles = (CSS_DIR / 'styles.css').read_text(encoding='utf-8')
    assert re.search(r'\.back-to-top \{ translate: 0 calc\(-1 \* max\(0px, var\(--btt-lift, 0px\)', styles)


def test_footer_tagline_and_phone_links_do_not_strand_a_word_or_link():
    css = footer_css()
    tagline = re.search(r'^\.site-footer \.footer-tagline \{([^}]*)\}', css, flags=re.M).group(1)
    assert 'max-width: 20ch' in tagline and 'text-wrap: balance' in tagline, 'two lines: Empowering Robotics / Communities'
    phones = css.split('@media (max-width: 699.98px) {', 1)[1].split('\n}', 1)[0]
    # two columns as wide as their links, which may shrink: a bare max-content column let one long custom page title
    # push the list off a 320px screen (Fable visual pass HS-04), so the tracks are minmax(0, max-content) now
    assert 'grid-template-columns: repeat(2, minmax(0, max-content))' in phones, 'four links sit two and two on phones'


def test_footer_is_one_row_from_laptop_width_and_stacks_on_phones():
    css = footer_css()
    laptop = css.split('@media (min-width: 1200px) {', 1)[1].split('\n}', 1)[0]
    assert '.footer-inner { grid-template-columns: auto minmax(0, 1fr) auto; }' in laptop
    assert '.footer-legal { grid-column: 1 / -1; }' in laptop
    phones = css.split('@media (max-width: 699.98px) {', 1)[1].split('\n}', 1)[0]
    assert '.footer-links a { min-height: 44px; }' in phones, '44px touch targets on phones'
    assert '.footer-social a:not(.btn) { width: 44px; height: 44px; }' in phones
    assert '.footer-join .btn { min-height: 44px; }' in phones
    # the band is slim: small fixed padding, no fluid padding that grows with the screen
    band = re.search(r'^\.site-footer \{([^}]*)\}', css, flags=re.M).group(1)
    assert band.strip() == 'padding-block: 16px 14px;'


def test_footer_styles_follow_the_stylesheet_rules():
    css = footer_css()
    assert 'letter-spacing' not in css
    assert not re.search(r'#[0-9A-Fa-f]{3,8}\b', css), 'colours come from tokens'
    assert not re.search(r'\b(?:margin|padding)-(?:left|right)\b', css), 'logical properties'
    assert 'text-transform' not in css


def test_no_dead_footer_column_styles_are_left():
    template = FOOTER_TEMPLATE.read_text(encoding='utf-8')
    for sheet in sorted(CSS_DIR.rglob('*.css')):
        css = sheet.read_text(encoding='utf-8')
        for gone in ('.footer-col', '.footer-nav', '.footer-heading', '.footer-group', '.footer-bottom', '.footer-grid',
                     '.footer-contact', '.footer-address', '.footer-links--keep'):
            assert gone not in css, f'{sheet.name}: {gone} styles the old column footer'
    # every footer class the stylesheet names is one the template prints
    used = set(re.findall(r'\.(footer-[a-z0-9-]+)', footer_css()))
    printed = set(re.findall(r'\b(footer-[a-z0-9-]+)\b', template))
    assert used <= printed, sorted(used - printed)


# ----------------------------------------------------------------------------- content blocks
def test_every_footer_block_is_used_by_a_template():
    from app import content
    templates = ''.join(p.read_text(encoding='utf-8') for p in (ROOT / 'app' / 'templates').rglob('*.html'))
    keys = [k for k in content.BY_KEY if k.startswith('layout_footer_')]
    assert 'layout_footer_accessibility' in keys
    for key in keys:
        assert key in templates, f'{key} is defined but nothing reads it'
    for gone in ('layout_footer_contact_heading', 'layout_footer_about', 'layout_footer_more'):
        assert gone not in content.BY_KEY


def test_every_footer_string_is_editable(app):
    from app import cms_store
    with app.app_context():
        # the join button shows while a mailing list is set for the footer (RC1-05), so the test sets one
        cms_store.save_list('maillists', [{'label': 'WRRF Community Group', 'description': '', 'group_address': '',
                                           'join_url': 'https://groups.google.com/g/example-list', 'audience': '',
                                           'show_on': 'footer', 'button': ''}], None)
        cms_store.save_block('layout_footer_privacy', 'Your Privacy', None)
        cms_store.save_block('layout_footer_staff', 'Team Sign-In', None)
        cms_store.save_block('layout_footer_join', 'Get the news', None)
        cms_store.save_block('layout_footer_copyright', 'Example Forum. All rights reserved.', None)
        cms_store.save_block('layout_footer_nonprofit', 'Nonprofit. EIN', None)
        cms_store.save_block('tax_id', '00-0000000', None)
    footer = footer_of(page(app.test_client()))
    for expected in ('Your Privacy', 'Team Sign-In', 'Get the news', 'Example Forum. All rights reserved.',
                     'Nonprofit. EIN <span class="footer-taxid">00-0000000</span>'):
        assert expected in footer, expected


# ----------------------------------------------------------------------------- general contact address
def test_general_address_is_the_single_word_proposal():
    """Owner decision: addresses are single words at wrrf.org and none is live yet."""
    from app import content
    assert content.DEFAULTS['contact_email'] == 'info@wrrf.org'
    block = content.BY_KEY['contact_email']
    assert block['page'] == 'Global'
    assert 'proposed address (not live yet)' in block['label'].lower()
    assert 'wrrf.info@wrrf.org' in content.SUPERSEDED['contact_email']


def test_unedited_databases_move_to_the_new_address(make_app):
    from app import content, db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        # a row a staff save stored unchanged, and a row nobody touched
        db.run("UPDATE content_blocks SET value = 'wrrf.info@wrrf.org', updated_by = 1 WHERE key = 'contact_email'")
        run_all(db.get_db())
        assert db.scalar("SELECT value FROM content_blocks WHERE key = 'contact_email'") == content.DEFAULTS['contact_email']
        # an address staff chose on purpose stays
        db.run("UPDATE content_blocks SET value = 'hello@example.org', updated_by = 1 WHERE key = 'contact_email'")
        run_all(db.get_db())
        assert db.scalar("SELECT value FROM content_blocks WHERE key = 'contact_email'") == 'hello@example.org'


def test_old_two_word_address_is_gone_from_the_site():
    allowed = {ROOT / 'app' / 'content' / 'core.py'}  # the SUPERSEDED row that upgrades old databases
    folders = [ROOT / 'app', ROOT / 'public' / 'assets' / 'js', ROOT / 'public' / 'assets' / 'css']
    files = [p for folder in folders for p in folder.rglob('*') if p.suffix in ('.py', '.html', '.js', '.css', '.sql', '.txt')]
    files += [p for p in (ROOT / 'README.md', ROOT / '.env.example', ROOT / 'SECURITY.md') if p.is_file()]
    for p in files:
        if p in allowed or '__pycache__' in p.parts:
            continue
        assert 'wrrf.info@' not in p.read_text(encoding='utf-8', errors='ignore'), p
    core = (ROOT / 'app' / 'content' / 'core.py').read_text(encoding='utf-8')
    assert core.count('wrrf.info@wrrf.org') == 1


def test_footer_shows_the_address_from_the_one_block(app):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('contact_email', 'hello@example.org', None)
        cms_store.save_block('emails_live', 'on', None)   # addresses link only once they are live (cms)
    row = link_row(footer_of(page(app.test_client())))
    assert 'href="mailto:hello@example.org"' in row and 'data-copy="hello@example.org"' in row
    assert 'info@wrrf.org' not in row
