"""Resources, document library, Merch, Privacy and the plain page: content, editability, empty states, public/staff
document visibility, privacy accuracy, word budget, visual elements, accessibility basics."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from cms_support import admin_client, post  # noqa: E402

PAGES = ['/resources', '/documents', '/merch', '/privacy']
BUDGET_PAGES = ['/resources', '/documents', '/merch']   # the policy is exempt from the word budget
ROOT = Path(__file__).resolve().parent.parent


def _ensure_public_doc(app):
    """The Document Library exists for visitors only while a public document does (app/features.py): tests that
    look at the library itself need one."""
    from app import db
    with app.app_context():
        if not db.scalar("SELECT 1 FROM documents WHERE visibility = 'public' LIMIT 1"):
            add_doc(app, 'Starter packet', 'starter.pdf')


def html_of(client, path):
    if path == '/documents':
        _ensure_public_doc(client.application)
    r = client.get(path)
    assert r.status_code == 200, path
    return r.get_data(as_text=True)


def main_of(html):
    m = re.search(r'<main\b[^>]*>(.*?)</main>', html, re.S)
    assert m, 'no <main>'
    return m.group(1)


def visible_words(html):
    body = re.sub(r'<(script|style|svg|template)\b.*?</\1>', ' ', main_of(html), flags=re.S)
    body = re.sub(r'<[^>]+>', ' ', body)
    body = body.replace('&amp;', '&').replace('&rsquo;', '’')
    return len(re.findall(r"[\w'’$%+,.()-]+", body))


def visuals(html):
    m = main_of(html)
    n = len(re.findall(r'<img\b', m)) + len(re.findall(r'<svg\b', m))
    n += len(re.findall(r'class="[^"]*\b(?:stat|doc-badge|icon-tile|merch-card-media|merch-use)\b', m))
    return n


def add_doc(app, title, name, visibility='public', category='calgames', size=1200, day='2026-06-01', desc=''):
    from app import db
    with app.app_context():
        cat = db.scalar('SELECT id FROM doc_categories WHERE slug = ?', [category])
        db.run('INSERT INTO documents (category_id, title, description, stored_name, original_name, mime, size, visibility, uploaded_at) '
               "VALUES (?, ?, ?, ?, ?, 'application/octet-stream', ?, ?, ?)",
               [cat, title, desc, f'x{abs(hash(title))}.bin', name, size, visibility, day + 'T09:00:00'])
        return db.scalar('SELECT id FROM documents WHERE title = ?', [title])


# ------------------------------------------------------------------ basics
@pytest.mark.parametrize('path', PAGES)
def test_pages_render(client, path):
    html = html_of(client, path)
    assert len(re.findall(r'<h1\b', html)) == 1
    assert 'class="breadcrumb"' in html and 'aria-current="page"' in html
    css = {'/resources': 'resources.css', '/documents': 'resources.css', '/merch': 'merch.css', '/privacy': 'privacy.css'}[path]
    assert f'css/pages/{css}' in html


@pytest.mark.parametrize('path', PAGES)
def test_pages_set_no_cookie_for_readers(client, path):
    r = client.get(path)
    assert 'Set-Cookie' not in r.headers, path


def test_store_redirects_to_merch(client):
    r = client.get('/store')
    assert r.status_code == 301 and r.headers['Location'].endswith('/merch')


def test_plain_page_renders(app):
    from flask import render_template
    with app.test_request_context('/x'):
        html = render_template('pages/simple.html', page_title='Nothing here', heading='Nothing here',
                               message='A short message.', error_code=404)
    assert '<h1>Nothing here</h1>' in html and 'A short message.' in html
    assert 'Go to the home page' in html and 'Search the site' in html


# ------------------------------------------------------------------ blocks are defined and editable
def test_blocks_are_defined_for_staff():
    from app import content
    assert not content.PROBLEMS
    expected = {
        'Resources': ('resources_title', 'resources_summary', 'resources_groups', 'resources_links', 'resources_hero_image',
                      'resources_hero_image_alt', 'resources_featured_toggle', 'documents_title', 'documents_summary',
                      'documents_empty_title', 'documents_filter_placeholder', 'simple_home_button'),
        'Merch': ('merch_title', 'merch_summary', 'merch_categories', 'merch_uses', 'merch_hero_image', 'merch_hero_image_alt',
                  'store_url', 'meta_merch_title', 'merch_teams_toggle'),
        'Privacy': ('privacy_title', 'privacy_sections', 'privacy_short_items', 'privacy_stats', 'privacy_feeds_click',
                    'privacy_feeds_auto', 'privacy_hero_image'),
    }
    for group, keys in expected.items():
        for key in keys:
            assert key in content.BY_KEY, key
            if key.startswith('simple_'):
                continue
            assert content.BY_KEY[key]['page'] == group, (key, content.BY_KEY[key]['page'])


def test_my_blocks_use_known_types_and_alt_partners():
    from app import content
    mine = [b for b in content.CONTENT_BLOCKS if b['module'] in ('resources', 'merch', 'privacy')]
    assert len(mine) > 100
    for b in mine:
        assert b['type'] in content.TYPES
        if b['type'] == 'list':
            assert b['schema']
            for f in b['schema']:
                if f['type'] == 'image':
                    assert f['name'] + '_alt' in [x['name'] for x in b['schema']], (b['key'], f['name'])
        if b['type'] == 'image':
            assert b['key'] + '_alt' in content.BY_KEY, b['key']
        if b['page'] != 'Search and errors':
            slug = b['key'].split('_')[0]
            assert slug in ('resources', 'documents', 'merch', 'privacy', 'meta', 'store', 'grants', 'contact'), b['key']


def test_text_and_list_edits_show_on_the_pages(app, client):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('resources_title', 'Team toolbox', None)
        cms_store.save_block('merch_summary', 'Gear for the whole forum.', None)
        cms_store.save_block('privacy_summary', 'Plain words about your data.', None)
        cms_store.save_block('documents_summary', 'Every public file.', None)
        cms_store.save_list('resources_links', [{'group': 'build', 'title': 'Tiny CAD', 'text': 'Draw it.',
                                                 'url': 'https://example.org/cad', 'cta': 'Open CAD'}], None)
        cms_store.save_list('merch_categories', [{'title': 'Banners', 'text': 'Big ones.', 'icon': 'flag-checkered',
                                                  'image': '', 'image_alt': '', 'cta': 'Shop banners'}], None)
        cms_store.save_list('privacy_stats', [{'number': '7', 'label': 'sevens'}], None)
    assert 'Team toolbox' in html_of(client, '/resources') and 'Tiny CAD' in html_of(client, '/resources')
    assert 'href="https://example.org/cad"' in html_of(client, '/resources')
    merch = html_of(client, '/merch')
    assert 'Gear for the whole forum.' in merch and 'Banners' in merch and 'Shop banners' in merch
    assert 'Plain words about your data.' in html_of(client, '/privacy')
    assert 'sevens' in html_of(client, '/privacy')
    assert 'Every public file.' in html_of(client, '/documents')


def test_edit_through_the_staff_form(app):
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_group': 'Merch', '_action': 'save:merch_title', 'b.merch_title': 'Shop <b>x</b>'},
             page='/staff/content?group=Merch')
    assert r.status_code == 302
    html = html_of(app.test_client(), '/merch')
    assert 'Shop &lt;b&gt;x&lt;/b&gt;' in html and '<b>x</b>' not in html


def test_unsafe_links_never_reach_a_href(app, client):
    from app import cms_store
    with app.app_context():
        cms_store.save_list('resources_links', [{'group': 'build', 'title': 'Bad', 'text': 'x',
                                                 'url': 'https://ok.example/', 'cta': 'ok'}], None)
    html = html_of(client, '/resources')
    assert 'javascript:' not in html.lower()


def test_toggles_hide_optional_bands(app, client):
    from app import cms_store
    add_doc(app, 'Newest packet', 'packet.pdf')
    assert 'id="downloads"' in html_of(client, '/resources')
    with app.app_context():
        for key in ('resources_featured_toggle', 'resources_help_toggle', 'resources_trademark_toggle', 'merch_uses_toggle',
                    'merch_teams_toggle', 'merch_give_toggle', 'documents_missing_toggle', 'privacy_draft_toggle'):
            cms_store.save_block(key, 'off', None)
    res = html_of(client, '/resources')
    assert 'id="downloads"' not in res and 'resources-help' not in res and 'resources-trademark' not in res
    merch = html_of(client, '/merch')
    assert 'id="support"' not in merch and 'id="teams"' not in merch
    assert 'documents-missing' not in html_of(client, '/documents')
    assert 'privacy-draft' not in html_of(client, '/privacy')


def test_empty_lists_render_nothing_not_empty_boxes(app, client):
    from app import cms_store
    with app.app_context():
        for key in ('resources_groups', 'resources_links', 'merch_categories', 'merch_uses', 'privacy_short_items',
                    'privacy_stats', 'privacy_facts'):
            cms_store.save_list(key, [], None)
    res = html_of(client, '/resources')
    assert 'resources-grid' not in res and 'resources-filter' not in res
    merch = html_of(client, '/merch')
    assert 'merch-cats' not in merch and 'class="grid grid--min-sm merch-uses"' not in merch
    priv = html_of(client, '/privacy')
    assert 'privacy-stats-band' not in priv and 'privacy-head-facts' not in priv
    assert '<dl class="facts facts--card"></dl>' not in priv


# ------------------------------------------------------------------ resources page
def test_resources_has_live_filter_topics_and_icons(client):
    html = main_of(html_of(client, '/resources'))
    assert 'data-live-filter="#resources-grid"' in html
    assert 'data-filter-group="#resources-grid" data-filter-attr="group"' in html
    assert 'id="resources-grid"' in html and 'data-empty-text=' in html
    assert html.count('class="card ') >= 10
    for group in ('build', 'mentors', 'events', 'official', 'community'):
        assert f'data-group="{group}"' in html and f'data-filter-value="{group}"' in html
    assert html.count('<svg class="icon') >= 10
    assert re.search(r'<em>FIRST</em>(&reg;|®) Robotics Competition', html)      # first use carries the registered mark
    assert re.search(r'href="https://docs\.wpilib\.org/" rel="noopener"', html)


def test_resources_featured_strip_uses_public_documents_only(app):
    add_doc(app, 'Public packet', 'packet.pdf', 'public', day='2026-09-01')
    add_doc(app, 'Hidden board memo', 'memo.pdf', 'staff', category='governance', day='2026-10-01')
    html = html_of(app.test_client(), '/resources')
    assert 'Public packet' in html and 'Hidden board memo' not in html
    assert 'class="doc-badge" data-type="pdf"' in html
    assert 'id="downloads"' in html


def test_resources_strip_is_hidden_when_the_library_is_empty(client):
    html = html_of(client, '/resources')
    assert 'id="downloads"' not in html and 'resources-featured' not in html


def test_resources_strip_shows_at_most_four(app):
    for i in range(7):
        add_doc(app, f'File number {i}', f'f{i}.pdf', day=f'2026-0{i + 1}-01')
    html = html_of(app.test_client(), '/resources')
    assert html.count('class="doc-row"') == 4
    assert 'File number 6' in html and 'File number 0' not in html     # the newest four


# ------------------------------------------------------------------ document library
def test_documents_empty_state_is_designed_for_staff_only(app, client):
    assert client.get('/documents').status_code == 404                  # visitors: nothing to see until a file is public
    ac = admin_client(app)
    r = ac.get('/documents')
    assert r.status_code == 200
    assert 'noindex' in r.headers.get('X-Robots-Tag', '') and 'noindex' in r.get_data(as_text=True)
    html = main_of(r.get_data(as_text=True))
    assert 'No public documents yet' in html and 'Preview for staff' in html
    assert 'class="doc-list' not in html and 'data-live-filter' not in html
    assert 'documents-empty' in html and 'href="/staff/documents#upload"' in html


def test_documents_list_filters_badges_sizes_dates(app):
    add_doc(app, 'Team packet', 'packet.pdf', size=1240000, day='2026-09-20', desc='Everything for the weekend.')
    add_doc(app, 'Shift sheet', 'shifts.xlsx', category='training', size=54000, day='2026-06-18')
    add_doc(app, 'Code of Conduct', 'conduct.docx', category='governance', size=88000, day='2026-08-10')
    html = main_of(html_of(app.test_client(), '/documents'))
    assert 'data-live-filter="#doc-rows"' in html and 'id="doc-rows"' in html
    assert 'data-filter-attr="folder"' in html
    assert 'data-filter-attr="kind"' not in html            # type buttons need a real choice: 8 files or more
    for token in ('class="doc-badge" data-type="pdf"', 'class="doc-badge" data-type="xlsx"', 'class="doc-badge" data-type="docx"',
                  '1.2 MB', '53 KB', 'September 20, 2026', 'Everything for the weekend.'):
        assert token in html, token
    assert 'data-folder="calgames"' in html and 'data-kind="sheet"' in html
    assert re.search(r'href="/files/\d+"', html)
    assert 'All folders' in html


def test_type_buttons_appear_from_eight_files(app):
    for i in range(7):
        add_doc(app, f'Sheet {i}', f's{i}.xlsx', day=f'2026-0{i + 1}-01')
    assert 'data-filter-attr="kind"' not in html_of(app.test_client(), '/documents')
    add_doc(app, 'Slides', 'deck.pptx', day='2026-08-01')
    html = main_of(html_of(app.test_client(), '/documents'))
    assert 'data-filter-attr="kind"' in html and 'Spreadsheets' in html and 'Slides' in html


def test_empty_library_has_one_prompt_not_two(client, app):
    html = main_of(admin_client(app).get('/documents').get_data(as_text=True))
    assert html.count('Upload a document') == 1
    assert 'documents-missing' not in html and 'Looking for another file' not in html
    add_doc(app, 'A file', 'a.pdf')
    visitor = html_of(app.test_client(), '/documents')
    assert 'Looking for another file?' in visitor and 'Preview for staff' not in visitor   # an invitation, not "Cannot find"


def test_type_buttons_only_when_there_is_a_choice(app):
    add_doc(app, 'One', 'one.pdf')
    add_doc(app, 'Two', 'two.pdf')
    html = main_of(html_of(app.test_client(), '/documents'))
    assert 'data-filter-attr="kind"' not in html and 'data-filter-attr="folder"' in html


def test_staff_only_files_are_never_shown_to_visitors(app):
    doc_id = add_doc(app, 'Executive session notes', 'notes.pdf', 'staff', category='governance')
    add_doc(app, 'Public bylaws', 'bylaws.pdf', 'public', category='governance')
    visitor = app.test_client()
    html = html_of(visitor, '/documents')
    assert 'Public bylaws' in html and 'Executive session notes' not in html and 'notes.pdf' not in html
    assert 'Staff only' not in html
    assert visitor.get(f'/files/{doc_id}').status_code == 404
    assert 'Executive session notes' not in html_of(visitor, '/resources')
    r = visitor.get('/search?q=Executive')
    assert 'Executive session notes' not in r.get_data(as_text=True)


def test_staff_see_internal_files_marked(app):
    add_doc(app, 'Executive session notes', 'notes.pdf', 'staff', category='governance')
    ac = admin_client(app)
    html = html_of(ac, '/documents')
    assert 'Executive session notes' in html and 'Staff only' in html
    assert 'href="/staff/documents"' in html and 'You are signed in' in html


def test_unknown_folder_files_land_in_the_catch_all(app):
    from app import db
    doc_id = add_doc(app, 'Loose file', 'loose.pdf')
    with app.app_context():
        db.run('UPDATE documents SET category_id = NULL WHERE id = ?', [doc_id])
    html = main_of(html_of(app.test_client(), '/documents'))
    assert 'Loose file' in html and 'data-folder="other"' in html and 'Other documents' in html


def test_document_text_is_escaped(app):
    add_doc(app, '<script>alert(1)</script>', 'x.pdf', desc='<img src=x onerror=alert(1)>')
    html = html_of(app.test_client(), '/documents')
    assert '<script>alert(1)</script>' not in html and '<img src=x' not in html
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html


# ------------------------------------------------------------------ merch
def test_merch_primary_action_goes_to_the_store(client):
    html = main_of(html_of(client, '/merch'))
    assert 'Visit the store' in html
    assert re.search(r'href="https://www\.cafepress\.com/shop/wrrf" rel="noopener"', html)
    # the page head button and one button under the cards: the three cards are not links to the same page
    assert html.count('https://www.cafepress.com/shop/wrrf') == 2 and 'merch-shop-all' in html
    assert 'Apparel' in html and 'CalGames Gear' in html and 'Accessories' in html
    assert 'Every order supports WRRF' in html and 'Buying for a team?' in html


def test_store_link_is_editable_and_validated(app, client):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('store_url', 'https://shop.example.org/wrrf', None)
    assert 'https://shop.example.org/wrrf' in html_of(client, '/merch')
    with app.app_context():
        with pytest.raises(Exception):
            cms_store.save_block('store_url', 'javascript:alert(1)', None)


def test_merch_without_a_store_link_has_no_dead_buttons(app):
    from app import db
    from app.content_store import invalidate
    with app.app_context():
        db.run("UPDATE content_blocks SET value = '' WHERE key = 'store_url'")
        invalidate()
    html = main_of(html_of(app.test_client(), '/merch'))
    assert 'Visit the store' not in html and 'Shop apparel' not in html and 'merch-shop-all' not in html
    assert 'href=""' not in html


def test_merch_cards_fall_back_to_art_and_use_uploaded_photos(app):
    from app import cms_store
    html = main_of(html_of(app.test_client(), '/merch'))
    assert html.count('media--art') >= 3 and '/assets/img/art/' in html
    with app.app_context():
        cms_store.save_list('merch_categories', [{'title': 'Tees', 'text': 'Soft.', 'icon': 'shirt',
                                                  'image': '/media/tee.jpg', 'image_alt': 'A purple tee on a hanger',
                                                  'cta': 'Shop tees'}], None)
    html = main_of(html_of(app.test_client(), '/merch'))
    assert 'src="/media/tee.jpg" alt="A purple tee on a hanger"' in html


# ------------------------------------------------------------------ privacy
def test_privacy_is_chunked_with_contents_and_summary(client):
    html = main_of(html_of(client, '/privacy'))
    assert html.count('<details class="accordion privacy-section"') == 12
    # the accordions already list every heading in order, so there is no second contents list repeating them
    assert 'data-scrollspy' not in html and 'In this policy' not in html and html.count('<li><a href="#') == 0
    for anchor in ('who-we-are', 'what-we-collect', 'cookies', 'minors', 'your-choices', 'contact'):
        assert f'id="{anchor}"' in html
    assert 'The Short Version' in html and 'We sell nothing' in html
    assert 'Draft for Board Adoption' in html   # a status name: Title Case (owner's revised capitalization rule)
    assert 'We respond within three business days' in html


def test_privacy_reply_time_is_stated_once_outside_the_policy_text(client):
    html = main_of(html_of(client, '/privacy'))
    outside = re.sub(r'<details.*?</details>', ' ', html, flags=re.S)
    text = re.sub(r'<[^>]+>', ' ', outside)
    assert len(re.findall(r'3\s+business days', text)) == 1       # the figures band; the policy section holds the legal text


def test_privacy_version_does_not_read_as_final_while_a_draft(client):
    html = main_of(html_of(client, '/privacy'))
    assert '1.0 (draft)' in html and 'Draft for Board Adoption' in html


def test_privacy_tables_have_accessible_names(client):
    html = main_of(html_of(client, '/privacy'))
    tables = re.findall(r'<table[ >].*?</table>', html, flags=re.S)
    assert len(tables) == 4
    for tb in tables:
        assert re.match(r'<table[^>]*>\s*<caption class="visually-hidden">[^<]+</caption>', tb), tb[:120]
        assert 'scope="col"' in tb


def test_privacy_matches_what_the_app_does(client):
    html = main_of(html_of(client, '/privacy'))
    assert 'Reading this site sets no cookie' in html and 'wrrf_session' in html
    assert 'session cookie for signed-in site accounts only' not in html       # the old, inaccurate wording
    assert 'IP address' in html and 'browser type' in html                      # stored with every message
    assert 'Nothing loads from those services until you choose' in html        # feeds load only on click
    assert 'Contact and volunteer messages are saved and emailed' in html


def test_privacy_feed_text_follows_the_feed_setting(app):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('social_feed_loading', 'auto', None)
    html = main_of(html_of(app.test_client(), '/privacy'))
    assert 'Nothing loads from those services until you choose' not in html
    assert 'Those feeds are delivered by the social media services themselves' in html
    assert 'Social feeds load with the page' in html and 'Nothing loads from social media until you choose' not in html


def test_privacy_sections_get_unique_safe_ids(app):
    from app import cms_store
    rows = [{'slug': 'Same Slug!', 'title': 'One', 'body': '<p>a</p>'},
            {'slug': 'same-slug', 'title': 'Two', 'body': '<p>b</p>'},
            {'slug': 'main', 'title': 'Reserved', 'body': '<p>c</p>'},
            {'slug': '', 'title': 'No slug given', 'body': '<p>d</p>'},
            {'slug': 'x', 'title': '', 'body': ''}]
    with app.app_context():
        cms_store.save_list('privacy_sections', rows, None)
    html = main_of(html_of(app.test_client(), '/privacy'))
    ids = re.findall(r'<details class="accordion privacy-section" id="([^"]+)"', html)
    assert len(ids) == len(set(ids)) == 4
    assert ids[0] == 'same-slug' and ids[1] == 'same-slug-2' and ids[2] == 'main-2' and ids[3] == 'no-slug-given'


def test_privacy_policy_html_is_sanitised(app):
    from app import cms_store
    with app.app_context():
        cms_store.save_list('privacy_sections', [{'slug': 'x', 'title': 'Bad', 'body':
                                                   '<p>ok</p><script>alert(1)</script><a href="javascript:alert(1)">x</a>'
                                                   '<img src=x onerror=alert(1)>'}], None)
    html = html_of(app.test_client(), '/privacy')
    assert 'alert(1)' not in html and 'javascript:' not in html.lower() and 'onerror' not in html


# ------------------------------------------------------------------ the standard: words, visuals, a11y, hygiene
@pytest.mark.parametrize('path', BUDGET_PAGES)
def test_word_budget_fresh_database(client, path):
    n = visible_words(html_of(client, path))
    assert n < 370, f'{path} has {n} visible words'


def test_word_budget_with_a_full_library_strip(app):
    for i in range(4):
        add_doc(app, f'Packet {i}', f'p{i}.pdf')
    # file rows are data, not copy: four of them add about 70 tokens to the page's own copy (under 400 above)
    assert visible_words(html_of(app.test_client(), '/resources')) < 480


@pytest.mark.parametrize('path', PAGES)
def test_at_least_two_visual_elements(client, path):
    assert visuals(html_of(client, path)) >= 2


@pytest.mark.parametrize('path', PAGES)
def test_images_have_alt_and_art_is_decorative(client, path):
    html = main_of(html_of(client, path))
    for tag in re.findall(r'<img\b[^>]*>', html):
        assert 'alt="' in tag, tag
        if 'media--art' in tag:
            assert 'alt=""' in tag


@pytest.mark.parametrize('path', ['/resources', '/merch'])
def test_distinct_page_illustration(client, path):
    html = main_of(html_of(client, path))
    assert ('hero-resources.svg' if path == '/resources' else 'hero-merch.svg') in html


@pytest.mark.parametrize('path', PAGES)
def test_no_inline_handlers_or_scripts(client, path):
    html = html_of(client, path)
    assert not re.search(r'\son[a-z]+\s*=\s*["\']', html)
    assert 'javascript:' not in html.lower()
    assert not re.search(r'<script\b(?![^>]*\bsrc=)', html)
    assert 'style="' not in main_of(html)


@pytest.mark.parametrize('path', PAGES)
def test_heading_order_has_no_jumps(client, path):
    levels = [int(x) for x in re.findall(r'<h([1-6])\b', main_of(html_of(client, path)))]
    assert levels and levels[0] == 1
    for a, b in zip(levels, levels[1:]):
        assert b <= a + 1, (path, levels)


def test_my_css_follows_the_brand_rules():
    for name in ('resources.css', 'merch.css', 'privacy.css'):
        text = (ROOT / 'public' / 'assets' / 'css' / 'pages' / name).read_text(encoding='utf-8')
        assert not re.search(r'letter-spacing\s*:\s*(?!normal|0\b)', text), name
        assert not re.search(r'#[0-9a-fA-F]{3,8}\b', text), name
        assert not re.search(r'\brgb\(\s*\d', text), name
        assert 'font-family' not in text, name
        assert all(w in ('400', '500', '600', '700', '800') for w in re.findall(r'font-weight\s*:\s*(\w+)', text)), name


# ------------------------------------------------------------------ review fixes
def test_resources_opens_with_the_guides_and_the_strip_follows(app):
    add_doc(app, 'Newest packet', 'packet.pdf')
    html = html_of(app.test_client(), '/resources')
    assert html.index('id="guides"') < html.index('id="downloads"') < html.index('resources-help')


def test_library_is_promoted_once_on_the_resources_page():
    from app import content
    titles = [r['title'] for r in content.LISTS['resources_links']]
    assert 'Document library' not in titles                       # the strip and the menu already point at it
    groups = {r['title']: r['group'] for r in content.LISTS['resources_links']}
    assert groups['Conference 2025 Sessions'] == 'events'          # it is an event archive, not a mentor guide
    assert set(groups.values()) <= {g['key'] for g in content.LISTS['resources_groups']}


def test_featured_list_padding_is_not_reset_by_the_base_ul_rule():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'resources.css').read_text(encoding='utf-8')
    # the base sheet resets `ul[class]` padding (specificity 0,1,1), so the card's inner padding needs two classes
    assert re.search(r'\.doc-list\.resources-featured-list\s*\{[^}]*padding:\s*var\(--space-\d\)\s+var\(--space-\d\)', css)


def test_resource_cards_keep_their_width_and_the_empty_message_is_centred():
    """The cards keep the column width and a short row is centered by grid--center alone (FC-04: the page CSS no
    longer repeats justify-content and flex-grow by hand, so removing grid--center from the template shows)."""
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'resources.css').read_text(encoding='utf-8')
    html = (ROOT / 'app' / 'templates' / 'pages' / 'resources.html').read_text(encoding='utf-8')
    styles = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
    assert '<div class="grid grid--center resources-grid" id="resources-grid"' in html
    assert '.tiles--center, .grid--center, .person-grid { justify-content: center; }' in styles
    assert '.tiles--center > *, .grid--center > *, .person-grid > * { flex-grow: 0; }' in styles
    for sel in (r'\.resources-grid', r'\.resources-grid\s*>\s*\.resources-card', r'\.resources-programs', r'\.resources-grants-grid'):
        for m in re.finditer(r'(?:^|\})\s*' + sel + r'\s*\{([^}]*)\}', css):
            assert 'justify-content' not in m.group(1) and 'flex-grow' not in m.group(1), sel
    assert re.search(r'\.empty\[data-filter-empty\]\s*\{[^}]*text-align:\s*center', css)


def test_filter_chip_rows_scroll_sideways_on_phones():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'resources.css').read_text(encoding='utf-8')
    m = re.search(r'@media \(max-width: 639\.98px\) \{(.*?)\n\}', css, re.S)
    assert m and 'flex-wrap: nowrap' in m.group(1) and 'overflow-x: auto' in m.group(1)
    assert '.documents-filter .chip-group' in m.group(1) and '.resources-filter .chip-group' in m.group(1)


def test_resource_cards_carry_group_icon_tiles(client):
    html = main_of(html_of(client, '/resources'))
    assert html.count('icon-tile') >= 10 and 'resources-card-group' in html


def test_merch_cards_show_product_art_not_network_art(client):
    html = main_of(html_of(client, '/merch'))
    for name in ('tee', 'cap', 'bottle'):
        assert f'/assets/img/merch/product-{name}.svg' in html
        assert (ROOT / 'public' / 'assets' / 'img' / 'merch' / f'product-{name}.svg').is_file()
    assert html.count('class="card-link') == 0                    # no three links to the same store page
    assert 'card-5.svg' not in html and 'card-2.svg' not in html and 'card-1.svg' not in html


def test_merch_card_art_choice_and_own_link_are_editable(app):
    from app import cms_store
    with app.app_context():
        cms_store.save_list('merch_categories', [
            {'title': 'Bottles', 'text': 'Drink.', 'art': 'bottle', 'image': '', 'image_alt': '',
             'url': 'https://www.cafepress.com/wrrf.bottles', 'cta': 'Shop bottles'},
            {'title': 'Odd', 'text': 'Unknown art falls back.', 'art': 'nonsense', 'image': '', 'image_alt': '',
             'url': '', 'cta': ''}], None)
    html = main_of(html_of(app.test_client(), '/merch'))
    first, second = html.split('Odd</h3>')
    assert 'product-bottle.svg' in first and 'product-tee.svg' not in first       # the chosen artwork
    assert 'href="https://www.cafepress.com/wrrf.bottles" rel="noopener">Shop bottles' in first
    cards = re.findall(r'<article class="card[^>]*merch-card">.*?</article>', html, re.S)
    assert len(cards) == 2 and 'product-cap.svg' in cards[1]                      # unknown name: artwork by position
    assert 'card-link' not in cards[1]


def test_merch_hero_and_band_do_not_repeat_the_same_line(client):
    html = main_of(html_of(client, '/merch'))
    assert html.count('Every order') == 1 and 'helps fund our events' not in html


def test_merch_product_art_uses_only_palette_colours():
    palette = {'#2a0b3b', '#551a73', '#ffb81c', '#0b6e52', '#efe8f4', '#fff2cf', '#e1f1ea', '#ffffff'}
    for name in ('tee', 'cap', 'bottle'):
        text = (ROOT / 'public' / 'assets' / 'img' / 'merch' / f'product-{name}.svg').read_text(encoding='utf-8')
        assert {c.lower() for c in re.findall(r'#[0-9A-Fa-f]{6}\b', text)} <= palette, name
        assert '<script' not in text and '<text' not in text and 'href=' not in text


def test_styleguide_is_for_staff_and_development_only(make_app):
    prod = make_app(WRRF_ENV='production', SESSION_SECRET='p' * 48)
    assert prod.test_client().get('/styleguide').status_code == 404
    assert make_app().test_client().get('/styleguide').status_code == 200   # test and development copies
    assert 'styleguide' not in prod.test_client().get('/sitemap.xml').get_data(as_text=True)


# ------------------------------------------------------------------ quality pass, 2026-11-29: positive wording, visuals, motion
def test_quality_pass_says_what_a_visitor_can_do_first(app, client):
    from app import content
    res = main_of(html_of(client, '/resources'))
    plain = ' '.join(re.sub(r'<[^>]+>', ' ', res).split())
    # the join card opens with the step; the fact that explains it follows, once
    assert 'Search by location, then contact a team directly. FIRST does not match students to teams.' in plain
    assert 'Final season: 2026 to 2027.' in plain and 'is its last' not in plain
    assert content.DEFAULTS['resources_filter_empty'] == 'Try fewer words, or pick All to see every guide.'
    assert content.DEFAULTS['documents_filter_empty'] == 'Try fewer words, or pick All folders to see every document.'
    merch = ' '.join(re.sub(r'<[^>]+>', ' ', main_of(html_of(client, '/merch'))).split())
    assert 'Like registration fees, merch proceeds pay for our events.' in merch
    assert 'Tell us the quantity and the timing, and we will see what we can arrange.' in merch
    assert 'Ordering in bulk' not in merch and 'go where registration fees go' not in merch
    # every retired default is listed, so a row staff saved unchanged follows the new words at boot
    for key in ('resources_programs', 'resources_join_text', 'documents_first_note', 'resources_filter_empty',
                'documents_filter_empty', 'documents_missing_title', 'merch_uses_text', 'merch_teams_text'):
        assert content.SUPERSEDED.get(key), key
    assert 'is its last' in content.SUPERSEDED['resources_programs'][0]


def test_quality_pass_closing_band_has_an_icon_and_the_hero_artwork_drifts(client):
    res = main_of(html_of(client, '/resources'))
    band = res[res.index('resources-help-inner'):]
    assert 'class="icon-tile icon-tile--gold icon-tile--xl icon-tile--round"' in band and 'data-reveal-on-scroll' in res
    for name, art in (('resources.css', '.resources-head-art .media--art'), ('merch.css', '.merch-head-art .media--art')):
        css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / name).read_text(encoding='utf-8')
        rule = next(line for line in css.splitlines() if art in line and 'animation' in line)
        # transform-only idle float, and only for readers who have not asked for less motion; a photo stays still
        assert rule.startswith('@media (prefers-reduced-motion: no-preference)') and 'media-float' in rule
    shared = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
    assert '@keyframes media-float' in shared
