"""Staff editing experience and the cms-built public pages: content groups in nav order, sub-page tabs and sections,
formatted text edited as paragraphs, named list controls, new-tab links, the dashboard, sign-in, GIF budget, custom
pages and error pages."""
from __future__ import annotations

import re

import pytest

from cms_support import admin_client, file, gif_animated, post, text
from test_cms_store import _with_partials, test_blocks  # noqa: F401  (fixture)


@pytest.fixture
def rapp(make_app, test_blocks):  # noqa: F811
    return _with_partials(make_app())


@pytest.fixture
def ac(rapp):
    return admin_client(rapp)


def _raw(app, key):
    from app import db
    with app.app_context():
        return db.scalar('SELECT value FROM content_blocks WHERE key = ?', [key])


# ------------------------------------------------------------------ group order (H8)
def test_groups_follow_the_public_navigation_order():
    from app.cms_store import ordered_groups
    got = ordered_groups(['Home', 'CalGames', 'Conference', 'About', 'Global', 'Merch', 'Social media', 'Resources',
                          'Volunteer', 'Calendar', 'Contact', 'Privacy', 'Search and errors', 'Staff Sign-In',
                          'Custom Pages', 'Something new'])
    assert got == ['Home', 'About', 'CalGames', 'Conference', 'Resources', 'Volunteer', 'Calendar', 'Merch', 'Contact',
                   'Global', 'Social media', 'Privacy', 'Search and errors', 'Staff Sign-In', 'Custom Pages',
                   'Something new']


def test_content_chips_and_dashboard_chips_use_nav_order(ac):
    for path in ('/staff/content', '/staff'):
        names = re.findall(r'class="chip-filter" href="/staff/content\?group=[^"]+"[^>]*>([^<]+?) <', text(ac.get(path)))
        main = [n for n in names if n in ('Home', 'About', 'CalGames', 'Conference', 'Resources', 'Volunteer',
                                          'Calendar', 'Merch', 'Contact')]
        assert main == ['Home', 'About', 'CalGames', 'Conference', 'Resources', 'Volunteer', 'Calendar', 'Merch',
                        'Contact'], path


# ------------------------------------------------------------- sections and tabs (STAFF-08, CONF-10)
def test_sections_follow_the_page_and_seo_goes_last():
    from app.routes.admin_content import SEO_SECTION, build_sections
    items = [
        {'key': 'x_legacy', 'label': 'About: text', 'sort': 3, 'page': 'X'},
        {'key': 'meta_x_title', 'label': 'Overview: browser tab title', 'sort': 30, 'page': 'X'},
        {'key': 'x_title', 'label': 'Overview: heading', 'sort': 300, 'page': 'X'},
        {'key': 'x_about_title', 'label': 'About: heading', 'sort': 310, 'page': 'X'},
        {'key': 'x_about_img', 'label': 'About: picture', 'sort': 311, 'page': 'X'},
        {'key': 'x_open', 'label': 'About is open', 'sort': 312, 'page': 'X'},   # no prefix: joins the section before
    ]
    secs = build_sections(items)
    assert [s['name'] for s in secs] == ['Overview', 'About', SEO_SECTION]
    assert [b['key'] for b in secs[1]['blocks']] == ['x_about_title', 'x_about_img', 'x_open', 'x_legacy']
    assert secs[-1]['seo'] and not secs[0]['seo']
    assert len({s['id'] for s in secs}) == 3


def test_group_with_several_pages_gets_tabs_and_shows_one_page(ac):
    body = text(ac.get('/staff/content?group=calgames'))
    assert 'Pages in CalGames' in body and 'sub=archive' in body and 'sub=calgames-2026' in body
    assert 'id="block-calgames_title"' in body and 'id="block-calgames_archive_title"' not in body
    archive = text(ac.get('/staff/content?group=calgames&sub=archive'))
    assert 'id="block-calgames_archive_title"' in archive and 'id="block-calgames_title"' not in archive
    assert 'href="/calgames/archive"' in archive and '(opens in a new tab)' in archive
    # sections with a sticky jump list; meta fields in a collapsed "Search and Sharing" panel
    assert 'class="toc admin-jump"' in body and 'class="admin-section-title"' in body
    seo = re.search(r'<details class="admin-panel admin-seo"[^>]*>', body)
    assert seo and ' open' not in seo.group(0)
    assert body.index('id="block-meta_calgames_title"') > body.index('class="admin-panel admin-seo"')


def test_saving_comes_back_to_the_same_tab(ac):
    r = post(ac, '/staff/content', {'_group': 'calgames', '_sub': 'archive', '_action': 'save:calgames_archive_title',
                                    'b.calgames_archive_title': 'Every CalGames'}, page='/staff/content?group=calgames')
    assert r.status_code == 302 and 'group=calgames' in r.headers['Location'] and 'sub=archive' in r.headers['Location']


# --------------------------------------------------------------- formatted text as paragraphs (CONF-10)
def test_html_shown_as_paragraphs_without_entities():
    from app.cms_store import html_for_editing, html_from_editing
    shown, paras = html_for_editing('<p>WRRF&rsquo;s workshops\n   since 2008 &amp; more</p>\n<p>Line one<br>Line two</p>')
    assert paras and shown == 'WRRF’s workshops since 2008 & more\n\nLine one\nLine two'
    assert html_from_editing(shown, True) == '<p>WRRF’s workshops since 2008 & more</p><p>Line one<br>Line two</p>'
    shown, paras = html_for_editing('<ul><li>A &amp; B</li></ul>')       # structure stays visible
    assert not paras and shown == '<ul><li>A & B</li></ul>'
    assert html_for_editing('Inline <em>only</em>')[1] is False         # inline html is never wrapped in <p>
    assert html_from_editing('Typed <ul><li>x</li></ul>', True) == 'Typed <ul><li>x</li></ul>'
    assert html_for_editing('<p>&amp;lt;b&amp;gt;</p>')[0] == '&amp;lt;b&amp;gt;'   # no new entities appear


def test_unchanged_formatted_text_is_not_marked_edited(ac, rapp):
    from app import content
    default = content.BY_KEY['test_cms_html']['value']
    from app.cms_store import html_for_editing
    shown, paras = html_for_editing(default)
    assert paras
    r = post(ac, '/staff/content', {'_group': 'cms-test', '_action': 'save:test_cms_html', 'b.test_cms_html': shown,
                                    'b.test_cms_html.paras': '1'}, page='/staff/content?group=cms-test')
    assert r.status_code == 302
    assert _raw(rapp, 'test_cms_html') in (None, default)        # still following the code default
    r = post(ac, '/staff/content', {'_group': 'cms-test', '_action': 'save:test_cms_html',
                                    'b.test_cms_html': 'First part.\n\nSecond <strong>part</strong>.',
                                    'b.test_cms_html.paras': '1'}, page='/staff/content?group=cms-test')
    assert r.status_code == 302
    assert _raw(rapp, 'test_cms_html') == '<p>First part.</p><p>Second <strong>part</strong>.</p>'
    page = text(ac.get('/staff/content?group=cms-test'))
    assert 'name="b.test_cms_html.paras" value="1"' in page and 'First part.\n\nSecond &lt;strong&gt;part' in page
    assert 'class="is-code"' not in page


# -------------------------------------------------------------------- list controls (A11Y-09)
def test_list_controls_name_their_row_and_position(ac):
    page = text(ac.get('/staff/content?group=cms-test'))
    assert 'aria-label="Move One up, item 1 of 3"' in page and 'aria-label="Move Three down, item 3 of 3"' in page
    assert 'aria-label="Reorder Two, item 2 of 3. Use the Up and Down arrow keys."' in page
    assert 'aria-keyshortcuts="ArrowUp ArrowDown"' in page
    assert 'data-aria-template="Move One up, item {n} of {total}"' in page
    assert 'aria-label="Remove Two"' in page
    assert 'data-list-status' in page and 'data-moved-text="Moved to item {n} of {total}"' in page
    assert 'aria-label="Move item up"' not in page and 'aria-label="Drag to reorder"' not in page


def test_main_js_refreshes_row_labels_and_announces_moves():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert "data-aria-template" in js and "data-list-status" in js and "data-moved-text" in js


# ------------------------------------------------------------------- new-tab links (A11Y-10)
@pytest.mark.parametrize('path', ['/staff/content?group=calgames', '/staff/people', '/staff/events', '/staff/documents'])
def test_new_tab_links_say_so(ac, path):
    page = text(ac.get(path))
    for m in re.finditer(r'<a [^>]*target="_blank"[^>]*>(.*?)</a>', page, re.S):
        assert 'opens in a new tab' in m.group(1), m.group(0)[:160]


def test_people_view_links_have_unique_names(ac):
    page = text(ac.get('/staff/people'))
    names = [re.sub(r'<[^>]+>', '', m) for m in re.findall(r'<a class="link-arrow"[^>]*target="_blank"[^>]*>(.*?)</a>', page, re.S)]
    assert len(names) == len(set(names)) >= 2


# ------------------------------------------------------------------------ dashboard (STAFF-11)
def test_dashboard_layout_and_greeting(ac):
    page = text(ac.get('/staff'))
    assert re.search(r'<h1>\s*Welcome back\s*</h1>', page)
    # the dashboard panels are a tile row on the fluid engine now (class "grid"; tests/test_staff_tiles.py)
    assert 'class="grid admin-dash"' in page and 'admin-dash-pages' in page and 'admin-dash-activity' in page
    assert 'admin-feed--columns' in page and 'css/pages/staff.css' in page


# ---------------------------------------------------------------- edit forms (STAFF-13), sign-in (STAFF-15)
@pytest.mark.parametrize('path', ['/staff/events/new', '/staff/people/new', '/staff/pages/new'])
def test_edit_form_aside_holds_settings(ac, path):
    page = text(ac.get(path))
    aside = page[page.index('class="admin-aside"'):]
    assert 'admin-aside-settings' in aside
    assert any(n in aside for n in ('name="featured"', 'name="active"', 'name="published"'))


def test_sign_in_help_is_spaced_and_band_fills(rapp):
    page = text(rapp.test_client().get('/staff/login'))
    assert 'class="caption auth-help"' in page and 'css/pages/auth.css' in page  # one-screen redesign: tests/test_page_login.py
    from pathlib import Path
    css = (Path(__file__).resolve().parent.parent / 'public' / 'assets' / 'css' / 'pages' / 'auth.css').read_text(encoding='utf-8')
    assert '.auth-stage { flex: 1 0 auto' in css and '.auth-card-foot' in css


# ------------------------------------------------------------------- GIF budget (SEC-06)
def test_animated_gif_total_pixels_are_capped(make_app, monkeypatch):
    from app import media
    app = _with_partials(make_app())
    monkeypatch.setattr(media, 'MAX_ANIMATION_PIXELS', 20 * 20 * 3)
    from io import BytesIO
    from werkzeug.datastructures import FileStorage
    with app.test_request_context('/'):
        media.save_image(FileStorage(BytesIO(gif_animated(3)), filename='ok.gif'))      # 3 x 400 px: within budget
        with pytest.raises(media.MediaError, match='too large'):
            media.save_image(FileStorage(BytesIO(gif_animated(4)), filename='big.gif'))
        monkeypatch.setattr(media, 'MAX_GIF_FRAMES', 2)
        with pytest.raises(media.MediaError, match='frames'):
            media.save_image(FileStorage(BytesIO(gif_animated(3)), filename='many.gif'))


def test_gif_budget_refusal_reaches_the_staff_form(ac, monkeypatch):
    from app import media
    monkeypatch.setattr(media, 'MAX_ANIMATION_PIXELS', 100)
    r = post(ac, '/staff/photos', {'alt': 'A field', 'release_confirmed': 'on'}, {'image_file': file(gif_animated(4), 'a.gif')}, page='/staff/photos')
    assert r.status_code in (302, 400)
    assert 'too large' in text(ac.get('/staff/photos')) or 'too large' in text(r)


# ------------------------------------------------------------------- custom pages (CUS-01, CUS-02)
def _page(ac, title, body, slug):
    post(ac, '/staff/pages', {'title': title, 'slug': slug, 'summary': 'One line.', 'body': body, 'published': 'on'},
         page='/staff/pages/new')


def test_custom_page_has_artwork_sections_and_closing_band(ac, rapp):
    _page(ac, 'Sponsor Kit', '<h2>Why sponsor</h2><p>Because.</p><h2>Levels</h2><table><tr><td>Gold</td></tr></table>',
          'sponsor-kit')
    body = text(rapp.test_client().get('/p/sponsor-kit'))
    assert 'custom-page-art' in body and '/assets/img/art/hero-home.svg' in body        # brand artwork without an image
    assert '<h2 id="sec-why-sponsor">' in body and 'href="#sec-levels"' in body          # sections beside the text
    assert 'custom-page-container' in body and 'container--narrow' not in body.split('custom-page-cta')[0]
    assert 'custom-page-cta' in body and 'href="/contact"' in body and 'Questions about this page?' in body
    assert 'css/pages/cms.css' in body


def test_custom_page_without_aside_content_moves_the_action_beside_the_text(ac, rapp):
    _page(ac, 'Short Note', '<p>Only a paragraph.</p>', 'short-note')
    body = text(rapp.test_client().get('/p/short-note'))
    assert 'custom-page-cta-card' in body and 'class="band band--lavender' not in body
    assert body.count('Questions about this page?') == 1


def test_heading_ids_are_unique_and_safe():
    from app.routes.custom_pages import anchored
    html, toc = anchored('<h2>Levels</h2><h2>Levels</h2><h2><em>"x"</em> &amp; y</h2><script>1</script>')
    assert [t['id'] for t in toc] == ['sec-levels', 'sec-levels-2', 'sec-x-y']
    assert '<script' not in html and 'id="sec-x-y"' in html


# ---------------------------------------------------------------------- error pages (VC-02)
def test_error_page_has_art_panel_and_centred_help(rapp):
    r = rapp.test_client().get('/no-such-page-here')
    body = text(r)
    assert r.status_code == 404
    assert 'class="page-head-aside error-art"' in body and 'class="error-code-number">404<' in body
    assert 'section-head section-head--center' in body and 'icon-card' in body
    assert 'big-number' not in body and 'css/pages/cms.css' in body
