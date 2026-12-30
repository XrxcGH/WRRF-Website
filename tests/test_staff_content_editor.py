"""Staff > Website Content, the dashboard and the sign-in pages: regressions from the Fable 5.2 visual pass (staff-a).

Covers the real bugs first (a save that failed on every form with more than 200 fields, a save that failed on the
Global group because an error message was checked as an email address, and a save with no changes that marked
blocks as edited), then the editor's sections, wording, and layout hooks.
"""
from __future__ import annotations

import html as _html
import io
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from cms_support import admin_client, token

ROOT = Path(__file__).resolve().parent.parent
STAFF_CSS = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'staff.css').read_text(encoding='utf-8')
AUTH_CSS = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'auth.css').read_text(encoding='utf-8')
STYLES_CSS = (ROOT / 'public' / 'assets' / 'css' / 'styles.css').read_text(encoding='utf-8')
MAIN_JS = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
TEMPLATES = ROOT / 'app' / 'templates'


# ------------------------------------------------------------------------------------------------ helpers
class _Form(HTMLParser):
    """The fields of #content-form exactly as a browser submits them (successful controls, in order)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.inside = False
        self.fields: list[tuple[str, str]] = []
        self._ta = None
        self._sel = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'form' and a.get('id') == 'content-form':
            self.inside = True
        if not self.inside:
            return
        if tag == 'input':
            kind = (a.get('type') or 'text').lower()
            if 'name' not in a or 'disabled' in a or kind in ('submit', 'button', 'file', 'image', 'reset'):
                return
            if kind in ('checkbox', 'radio') and 'checked' not in a:
                return
            self.fields.append((a['name'], a.get('value') or ''))
        elif tag == 'textarea' and 'name' in a:
            self._ta = [a['name'], '']
        elif tag == 'select' and 'name' in a:
            self._sel = [a['name'], None]
        elif tag == 'option' and self._sel is not None:
            if 'selected' in a or self._sel[1] is None:
                self._sel[1] = a.get('value', '')

    def handle_endtag(self, tag):
        if tag == 'form':
            self.inside = False
        elif tag == 'textarea' and self._ta is not None:
            value = self._ta[1]
            if value.startswith('\n'):
                value = value[1:]                 # a browser drops the first newline of a textarea
            self.fields.append((self._ta[0], value.replace('\r\n', '\n').replace('\n', '\r\n')))
            self._ta = None
        elif tag == 'select' and self._sel is not None:
            self.fields.append((self._sel[0], self._sel[1] or ''))
            self._sel = None

    def handle_data(self, data):
        if self._ta is not None:
            self._ta[1] += data


def _browser_fields(page_html: str) -> list[tuple[str, str]]:
    form = _Form()
    form.feed(page_html)
    return form.fields


def _multipart(fields: list[tuple[str, str]]) -> tuple[bytes, str]:
    boundary = 'wrrf-test-boundary-7f3a'
    out = io.BytesIO()
    for name, value in fields:
        out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'.encode('utf-8'))
        out.write(value.encode('utf-8') + b'\r\n')
    out.write(f'--{boundary}--\r\n'.encode('utf-8'))
    return out.getvalue(), f'multipart/form-data; boundary={boundary}'


def _post_multipart(client, fields, follow=True):
    body, ctype = _multipart(fields)
    return client.post('/staff/content', data=body, content_type=ctype, follow_redirects=follow)


def _flashes(page_html: str) -> list[str]:
    found = re.findall(r'<div class="flash flash-[a-z]+"[^>]*>\s*<span>(.*?)</span>', page_html, re.S)
    return [_html.unescape(re.sub(r'\s+', ' ', f)).strip() for f in found]


def _pages(client) -> list[str]:
    """Every editor address: each group, and each sub-page tab of a group."""
    first = client.get('/staff/content').get_data(as_text=True)
    urls = []
    for slug in dict.fromkeys(re.findall(r'href="/staff/content\?group=([a-z0-9-]+)"', first)):
        url = f'/staff/content?group={slug}'
        urls.append(url)
        page = client.get(url).get_data(as_text=True)
        for sub in dict.fromkeys(re.findall(r'href="/staff/content\?group=' + slug + r'&(?:amp;)?sub=([a-z0-9-]+)"', page)):
            urls.append(f'{url}&sub={sub}')
    return urls


def _sections(app, group):
    from app import cms_store
    from app.routes import admin_content as ac
    with app.test_request_context('/staff/content'):
        rows = cms_store.block_rows(page=group)
        tabs = ac.subpages_summary(group, rows)
        if tabs:
            first = tabs[0]['name']
            rows = [r for r in rows if ac.subpage_of(group, r['key'][:-4] if cms_store.is_alt_partner(r['key']) else r['key']) == first]
        return ac.build_sections(ac._items(rows))


# ------------------------------------------------------------------- staff-a-01: forms with more than 200 fields
def test_a_content_form_with_more_than_200_fields_saves_with_csrf_on(app):
    """The CSRF check reads the form before the view runs, so the form limits must already be raised by then.
    Before the fix every group with more than 200 fields answered "That file is too large" and saved nothing."""
    assert not app.config.get('CSRF_DISABLED')
    admin = admin_client(app)
    fields = [('_csrf', token(admin, '/staff/content')), ('_group', 'global'), ('_action', 'save'),
              ('b.layout_search_hint', 'Type a word to search.')]
    fields += [(f'x.filler.{n}', 'v') for n in range(700)]        # far past the app-wide 200-part limit
    assert len(fields) > app.config['MAX_FORM_PARTS'] * 3
    r = _post_multipart(admin, fields, follow=False)
    assert r.status_code == 302, r.status_code
    page = admin.get(r.headers['Location']).get_data(as_text=True)
    notes = _flashes(page)
    assert any(n.startswith('Saved') for n in notes), notes
    assert not any('too large' in n for n in notes), notes
    from app import content_store
    with app.app_context():
        assert content_store.get_blocks()['layout_search_hint'] == 'Type a word to search.'


def test_the_largest_real_group_form_posts_back_whole(app):
    admin = admin_client(app)
    page = admin.get('/staff/content?group=global').get_data(as_text=True)
    fields = _browser_fields(page)
    assert len(fields) > 200, 'the Global form is the case the limit broke'
    r = _post_multipart(admin, fields)
    assert _flashes(r.get_data(as_text=True)) == ['No changes to save.']


def test_the_raised_limits_apply_only_to_a_signed_in_content_save(app):
    from app.routes.admin_content import FORM_PARTS_MAX
    assert FORM_PARTS_MAX >= 5000
    anonymous = app.test_client()
    body, ctype = _multipart([('_csrf', 'x')] + [(f'x.{n}', 'v') for n in range(700)])
    r = anonymous.post('/staff/content', data=body, content_type=ctype)
    assert r.status_code in (302, 403, 413)          # refused: never parsed under the raised limits and saved
    admin = admin_client(app)
    body, ctype = _multipart([('_csrf', token(admin, '/staff/events'))] + [(f'x.{n}', 'v') for n in range(700)])
    r = admin.post('/staff/events', data=body, content_type=ctype)
    assert r.status_code == 302                      # every other staff form keeps the app-wide limit ...
    page = admin.get(r.headers['Location']).get_data(as_text=True)
    notes = _flashes(page)                           # ... and says what went wrong: a form, not a file
    assert any('more fields or text than the site accepts' in n for n in notes), notes
    assert not any('That file is too large' in n for n in notes), notes


def test_a_too_large_form_and_a_too_large_file_get_different_messages(app):
    from app.routes.admin import FORM_TOO_LARGE, too_large_message
    limit = app.config['MAX_CONTENT_LENGTH']
    with app.test_request_context('/staff/content', method='POST', environ_overrides={'CONTENT_LENGTH': '4000'}):
        assert too_large_message() == FORM_TOO_LARGE
        assert 'file' not in FORM_TOO_LARGE.split('No file was too large.')[0]
    with app.test_request_context('/staff/content', method='POST', environ_overrides={'CONTENT_LENGTH': str(limit + 10)}):
        assert too_large_message().startswith('That file is too large.')


# ------------------------------------------------------------- staff-a-03: a save with no changes changes nothing
def test_saving_every_group_unchanged_changes_nothing(app):
    """Post each editor page back exactly as the browser would with nothing touched. Nothing may be reported as
    saved, no block may become staff-edited, and no group may fail validation on its own defaults."""
    from app import db
    admin = admin_client(app)
    urls = _pages(admin)
    assert len(urls) >= 20
    wrong = []
    for url in urls:
        fields = _browser_fields(admin.get(url).get_data(as_text=True))
        assert any(n == '_csrf' for n, _ in fields), url
        r = _post_multipart(admin, fields)
        notes = _flashes(r.get_data(as_text=True))
        if r.status_code != 200 or notes != ['No changes to save.']:
            wrong.append((url, r.status_code, len(fields), notes[:3]))
    assert not wrong, wrong
    with app.app_context():
        assert db.scalar('SELECT COUNT(*) FROM content_blocks WHERE updated_by IS NOT NULL') == 0
        assert db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'content_updated'") == 0


def test_a_list_row_with_a_missing_optional_field_equals_the_same_row_with_an_empty_one(app):
    from app import cms_store, content
    schema = content.SCHEMAS['home_stats']
    assert {'as_of', 'source'} <= {f['name'] for f in schema}
    default = content.LISTS['home_stats']
    assert 'as_of' not in default[0], 'the default rows leave the optional fields out: that is the case under test'
    submitted = [{f['name']: row.get(f['name'], '') for f in schema} for row in default]
    stored = json.dumps(default)
    assert cms_store._same_list(stored, submitted, schema)
    changed = [dict(r) for r in submitted]
    changed[0]['as_of'] = 'March 2026'
    assert not cms_store._same_list(stored, changed, schema)
    assert not cms_store._same_list(stored, submitted[:-1], schema)
    toggles = [{'name': 'label', 'type': 'text'}, {'name': 'on', 'type': 'toggle'}]
    assert cms_store._same_list(json.dumps([{'label': 'A'}]), [{'label': 'A', 'on': 'off'}], toggles)
    assert not cms_store._same_list(json.dumps([{'label': 'A'}]), [{'label': 'A', 'on': 'on'}], toggles)


def test_every_default_survives_its_own_validation_unchanged(app):
    """A default that validation rejects or rewrites makes an untouched save fail or look like an edit."""
    from app import cms_store, content
    with app.app_context():
        for b in content.CONTENT_BLOCKS:
            if b['type'] == 'list':
                clean = cms_store.validate_list(b['key'], [dict(r) for r in b['value']])
                assert cms_store._same_list(json.dumps(b['value']), clean, b['schema']), b['key']
            else:
                clean = cms_store.validate_block(b['key'], b['value'])
                assert clean == b['value'] or (b['type'] == 'html' and cms_store.html_equivalent(clean, b['value'])), b['key']


def test_a_message_about_email_is_not_checked_as_an_email_address(app):
    from app import cms_store, content
    with app.app_context():
        assert not cms_store.is_email_key('maillists_form_error_email')
        text = content.DEFAULTS['maillists_form_error_email']
        assert cms_store.validate_block('maillists_form_error_email', text) == text
        assert cms_store.is_email_key('contact_email') and cms_store.is_email_key('contact_media_email')
        with pytest.raises(cms_store.ValidationError):
            cms_store.validate_block('contact_email', 'not an address')
        assert cms_store.validate_block('contact_media_email', '') == ''
        # the same rule for links: the name alone does not make a message a link
        for key, b in content.BY_KEY.items():
            if b['type'] == 'text' and key.endswith(('_url', '_href')) and b['value'] and ' ' in b['value']:
                assert not cms_store.is_link_key(key), key
                assert cms_store.validate_block(key, b['value']) == b['value']
        assert cms_store.is_link_key('link_href') and cms_store.is_link_key('button_url')      # list fields
    admin = admin_client(app)
    page = admin.get('/staff/content?group=global').get_data(as_text=True)
    assert re.search(r'name="b\.contact_email" type="email"', page)
    assert re.search(r'name="b\.maillists_form_error_email" type="text"', page)


def test_plain_text_keeps_a_no_break_space():
    from app.cms_store import clean_text
    assert clean_text('Students and AB 506') == 'Students and AB 506'
    assert clean_text('  two   spaces \t and\na line  ') == 'two spaces and a line'


# ---------------------------------------------------------------- staff-a-05 and a-16: blocks sit in their section
def test_home_sections_read_in_page_order(app):
    secs = _sections(app, 'Home')
    names = [s['name'] for s in secs]
    assert names[:4] == ['Hero', 'Next events', 'About', 'CalGames']
    hero = [b['key'] for b in secs[0]['blocks']]
    assert hero[:4] == ['home_hero_eyebrow', 'home_hero_title', 'home_hero_title_accent', 'home_hero_text'], hero
    assert 'home_next_show' not in hero                       # the switch of the next strip is not filed under Hero
    by_name = {s['name']: [b['key'] for b in s['blocks']] for s in secs}
    assert by_name['Next events'][0] == 'home_next_show'
    assert by_name['About'][0] == 'home_about_show' and by_name['CalGames'][0] == 'home_calgames_show'


def test_a_switch_opens_the_section_it_switches_in_every_group(app):
    from app import cms_store, content
    from app.routes import admin_content as ac
    with app.test_request_context('/staff/content'):
        for group in content.pages():
            items = ac._items(cms_store.block_rows(page=group))
            for sec in ac.build_sections(items):
                assert sec['name'] != 'General', (group, [b['key'] for b in sec['blocks']])
                blocks = sec['blocks']
                for i, b in enumerate(blocks):
                    label = b['label']
                    if b['type'] == 'toggle' and ': ' not in label and b['key'] not in ac.SECTION_OVERRIDES \
                            and label.lower().startswith(('show ', 'publish ')) and len(blocks) > 1:
                        # the defect: a switch filed as the last block of the section BEFORE the one it switches
                        assert i < len(blocks) - 1, (group, sec['name'], b['key'], 'a switch sits above what it switches')


def test_global_keeps_every_address_in_one_section(app):
    from app.routes.admin_content import EMAIL_SECTION
    secs = _sections(app, 'Global')
    names = [s['name'] for s in secs]
    assert names.count(EMAIL_SECTION) == 1
    emails = next(s for s in secs if s['name'] == EMAIL_SECTION)
    keys = [b['key'] for b in emails['blocks']]
    assert sum(k.endswith('_email') for k in keys) >= 9
    assert keys.index('contact_email') < keys.index('contact_sponsor_email')
    for old in ('Primary contact email', 'Sponsorship email', 'CalGames questions email', 'Media and press email'):
        assert old not in names, old                                              # no one-address sections
    assert len(secs) <= 30, len(secs)
    org = next(s for s in secs if s['name'] == 'Organization details')
    assert {b['key'] for b in org['blocks']} == {'contact_address', 'tax_id'}


def test_the_section_bar_offers_every_section_in_one_menu(app):
    admin = admin_client(app)
    page = admin.get('/staff/content?group=global').get_data(as_text=True)
    menu = re.search(r'<details class="admin-jump-all" data-close-on-pick>(.*?)</details>', page, re.S)
    assert menu, 'a long section bar needs the All sections menu'
    links = re.findall(r'<li><a href="#(sec-[a-z0-9-]+)">', menu.group(1))
    bar = re.findall(r'<li><a href="#(sec-[a-z0-9-]+)">', page.split('class="admin-jump-all"')[0].split('data-scrollspy')[1])
    assert links == bar and len(links) > 6
    assert "details[data-close-on-pick]" in MAIN_JS and "feature('details-menu'" in MAIN_JS
    short = admin.get('/staff/content?group=staff-sign-in').get_data(as_text=True)
    assert 'admin-jump-all' not in short


# -------------------------------------------------------------- staff-a-04: copy standards notes stay with the block
def test_style_notes_show_under_the_block_and_stay_there(app):
    admin = admin_client(app)
    r = admin.post('/staff/content', data={'_csrf': token(admin, '/staff/content'), '_group': 'global', '_action': 'save',
                                          'b.layout_search_hint': 'Pages, events, people and documents appear as you type.'})
    assert r.status_code == 302
    page = admin.get(r.headers['Location']).get_data(as_text=True)
    block = page.split('id="block-layout_search_hint"')[1].split('class="admin-block-foot"')[0]
    assert '<details class="admin-style-notes" open>' in block
    assert 'Style check: add a comma before' in _html.unescape(block)
    notes = _flashes(page)
    assert not any('Style check' in n for n in notes), 'the notes are not timed toasts any more'
    assert any(n.startswith('Saved') for n in notes) and any(n.startswith('Copy standards: 1 saved block') for n in notes)
    later = admin.get('/staff/content?group=global').get_data(as_text=True)
    block = later.split('id="block-layout_search_hint"')[1].split('class="admin-block-foot"')[0]
    assert '<details class="admin-style-notes">' in block and 'Style check: add a comma before' in _html.unescape(block)
    assert not _flashes(later)
    assert '.admin-style-notes' in STAFF_CSS


# ------------------------------------------------------------------------------- staff-a-08 and a-09: list fields
def test_long_values_get_a_box_that_wraps(app):
    admin = admin_client(app)
    page = admin.get('/staff/content?group=about').get_data(as_text=True)
    assert re.search(r'<textarea id="f-b-about_mission" name="b\.about_mission" rows="1" class="admin-oneline" data-autogrow', page)
    assert re.search(r'<input id="f-b-about_title" name="b\.about_title" type="text"', page)
    assert re.search(r'textarea\.admin-oneline\s*\{[^}]*min-height: 48px', STAFF_CSS)
    from app.routes.admin_content import _list_fields
    fields = _list_fields([{'name': 'text', 'label': 'Text', 'type': 'text'}, {'name': 'url', 'label': 'Link', 'type': 'url'},
                           {'name': 'code', 'label': 'Code', 'type': 'text'}],
                          [{'text': 'x' * 90, 'url': 'https://example.org/' + 'y' * 40, 'code': 'abc'}])
    by = {f['name']: f for f in fields}
    assert by['text']['grow'] and by['text']['full']
    assert by['url']['full'] and not by['url']['grow']
    assert not by['code']['full'] and not by['code']['grow']


def test_a_long_list_label_becomes_a_short_label_and_a_hint(app):
    from app import content
    from app.routes.admin_content import _list_fields
    fields = {f['name']: f for f in _list_fields(content.SCHEMAS['home_stats'], [])}
    assert fields['as_of']['short'] == 'As of'
    assert fields['as_of']['hint'].startswith('Optional date') and fields['as_of']['hint'].endswith('.')
    assert fields['number']['short'] == 'Number'
    assert 'short' not in fields['label']
    assert content.SCHEMAS['home_stats'][3]['label'].startswith('As of ('), 'the stored schema is left alone'
    admin = admin_client(app)
    page = admin.get('/staff/content').get_data(as_text=True)
    assert re.search(r'<label for="f-l-home_stats-0-as_of">As of</label>', page)
    assert 'grid-template-rows: subgrid' in STAFF_CSS


# ----------------------------------------------------------------------------------------- staff-a-25, a-26, a-27
def test_editor_wording_and_controls(app):
    admin = admin_client(app)
    page = admin.get('/staff/content').get_data(as_text=True)
    assert 'On: shown on the site' in page and 'Off: hidden on the site' in page
    assert ': show this on the site' not in page
    assert re.search(r'\.switch input:checked ~ \.switch-state--off', STAFF_CSS)
    rows = re.findall(r'<li class="admin-list-row" data-list-row id="home_stats-row-(\d+)">(.*?)</li>', page, re.S)
    assert len(rows) >= 2
    first, last = rows[0][1], rows[-1][1]
    assert re.search(r'data-list-up[^>]*\sdisabled>', first) and not re.search(r'data-list-down[^>]*\sdisabled>', first)
    assert re.search(r'data-list-down[^>]*\sdisabled>', last) and not re.search(r'data-list-up[^>]*\sdisabled>', last)
    assert 'admin-arrow' not in first + last and '&uarr;' not in first + last and '<svg' in first
    assert 'data-count-text="Items: {n}"' in page and 'data-removed-text="Item removed."' in page
    assert 'up.disabled = i === 0' in MAIN_JS and 'down.disabled = i === all.length - 1' in MAIN_JS


def test_group_names_are_title_case_and_site_wide_groups_open_the_site(app):
    admin = admin_client(app)
    page = admin.get('/staff/content?group=social-media').get_data(as_text=True)
    assert '>Social Media <span class="admin-badge">' in page and '>Search and Errors <span class="admin-badge">' in page
    assert 'Social media <span' not in page and 'Search and errors <span' not in page
    assert 'View the site<span' in page and 'View Social' not in page
    home = admin.get('/staff/content').get_data(as_text=True)
    assert 'View Home on the site<span' in home
    dash = admin.get('/staff').get_data(as_text=True)
    assert '>Social Media <span class="admin-badge">' in dash and '>Search and Errors <span class="admin-badge">' in dash


def test_an_anchor_only_link_previews_on_its_public_page(app):
    from app import content
    assert content.DEFAULTS['home_hero_primary_url'].startswith('#'), 'the case under test: a link that is only an anchor'
    admin = admin_client(app)
    page = admin.get('/staff/content').get_data(as_text=True)
    block = page.split('id="block-home_hero_primary_url"')[1].split('class="admin-block-foot"')[0]
    anchor = content.DEFAULTS['home_hero_primary_url']
    assert f'Opens: <a href="/{anchor}"' in block


# ------------------------------------------------------------------------------------------- static layout hooks
def test_staff_css_keeps_the_layout_fixes():
    # a-02: a block never grows past its column, and a long link preview breaks
    assert re.search(r'\.admin-block\s*\{[^}]*grid-template-columns: minmax\(0, 1fr\)', STAFF_CSS)
    assert re.search(r'\.admin-block \.caption a[^{]*\{[^}]*overflow-wrap: anywhere', STAFF_CSS)
    # a-07: sidebar labels stay on one line and the list tightens on laptop heights
    assert re.search(r'\.admin-sidebar \.admin-nav a\s*\{[^}]*white-space: nowrap', STAFF_CSS)
    assert re.search(r'@media \(min-width: 1024px\) and \(max-height: 880px\)', STAFF_CSS)
    # a-10: two columns as soon as the form itself holds them. Tile rule R2 (tests/test_staff_tiles.py) replaced the
    # 1920px screen step and the 80rem cap it lifted: the form is a container and the step is counted in ch
    assert '.admin-content-form { container: content-form / inline-size; }' in STAFF_CSS
    wide = STAFF_CSS.split('@container content-form (min-width: 112ch)')[1]
    assert '.admin-blocks { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr))' in wide
    assert '.admin-block--half' in wide
    assert 'max-width: 80rem' not in STAFF_CSS and not re.search(r'@media[^{]*\{\s*\.admin-blocks', STAFF_CSS)
    # a-11: the strip above the stuck section bar is masked
    assert re.search(r'\.admin-jump::before\s*\{[^}]*background: var\(--fog\)', STAFF_CSS)
    # a-17: touch targets
    coarse = ' '.join(re.findall(r'@media \(pointer: coarse\)\s*\{(.*?)\n\}', STAFF_CSS, re.S))
    for selector in ('.admin-jump a', 'label.switch', '.admin-block .caption a', '.admin-hidden-actions a', '.admin-list-handle'):
        assert selector in coarse, selector
    assert re.search(r'@media \(pointer: coarse\)\s*\{\s*\.staffbar a, \.staffbar \.linklike\s*\{\s*min-height: 44px', STYLES_CSS)
    # a-23: the chrome shares the shell's container on staff pages
    assert 'body:has(.admin-band) :is(.header-inner, .staffbar-inner, .footer-inner)' in STAFF_CSS
    # a-24: the result count keeps a full step above it
    assert re.search(r'\.admin-main > \.admin-note\s*\{\s*margin-block: var\(--space-5\) var\(--space-4\)', STAFF_CSS)


def test_sign_in_css_keeps_the_fixes():
    assert re.search(r'\.auth-card \.error-summary\s*\{[^}]*padding: var\(--space-3\) var\(--space-4\)', AUTH_CSS)
    assert re.search(r'@media \(max-height: 760px\)\s*\{\s*\.auth-card:has\(\.error-summary\) \.auth-card-title', AUTH_CSS)
    assert re.search(r'@media \(max-width: 599\.98px\) and \(max-height: 800px\)\s*\{\s*\.auth-intro \.auth-points\s*\{\s*display: none', AUTH_CSS)
    assert re.search(r'@media \(min-width: 640px\) and \(max-width: 899\.98px\) and \(max-height: 520px\)', AUTH_CSS)
    assert re.search(r'@media \(min-width: 1920px\)\s*\{\s*\.auth-layout\s*\{[^}]*justify-content: center', AUTH_CSS)


def test_the_scroll_spy_marks_nothing_on_a_page_that_cannot_scroll():
    assert "(win.pageYOffset || 0) > 4 && win.innerHeight + win.pageYOffset >= root.scrollHeight - 4" in MAIN_JS


# ------------------------------------------------------------------------------- staff-a-12, a-21, a-28: small copy
def test_the_password_rules_read_the_same_on_both_pages():
    account = (TEMPLATES / 'auth' / 'account.html').read_text(encoding='utf-8')
    choose = (TEMPLATES / 'auth' / 'choose-password.html').read_text(encoding='utf-8')
    rule = '<li>Not your name, your email, or a common password</li>'
    assert rule in account and rule in choose
    assert 'your email or a common password' not in account + choose
    assert 'admin-panel-foot admin-panel-foot--start' in account


def test_dashboard_small_type(app):
    admin = admin_client(app)
    dash = admin.get('/staff').get_data(as_text=True)
    assert 'class="caption cluster admin-hidden-actions"' in dash
    assert re.search(r'</svg><span>Preview<span class="visually-hidden">', dash), 'no stray space between the icon and the word'
    assert '<code>verify-backup</code>' in dash
    from app.routes.admin import staff_commands
    out = str(staff_commands('Run python -m app backup on the server. <b>'))
    assert out == 'Run <code>python -m app backup</code> on the server. &lt;b&gt;'
    assert str(staff_commands('Run python -m app verify-backup on it.')) == 'Run <code>python -m app verify-backup</code> on it.'
    page = admin.get('/staff/content?group=about').get_data(as_text=True)
    assert re.search(r'Not published yet: \d+&nbsp;switch', page)


def test_search_results_are_not_hidden_by_the_page_filter(app):
    """A search matches the text of a block as well as its label. The page's live filter only knows labels, so on a
    results page it hid every block that matched on its text ("Nothing on this page matches")."""
    admin = admin_client(app)
    results = admin.get('/staff/content?q=robotics+forum').get_data(as_text=True)
    assert 'blocks match <strong>robotics forum</strong>' in results
    field = re.search(r'<input id="content-q"[^>]*>', results).group(0)
    assert 'data-live-filter' not in field and 'value="robotics forum"' in field
    assert 'These are the matches from every page.' in results
    page = admin.get('/staff/content').get_data(as_text=True)
    assert 'data-live-filter="#blocks"' in re.search(r'<input id="content-q"[^>]*>', page).group(0)


# ------------------------------------------------------------------------------------ second pass (resumed run)
def test_a_switch_that_shows_nothing_reads_plain_on_and_off(app):
    """"Off: hidden on the site" is true of a Show or Publish switch only. "WRRF email addresses are live" and
    "Registration: open now" hide nothing when they are off, so they read On and Off."""
    from app.routes.admin_content import _SHOWS
    for label, shows in (('Show the numbers band', True), ('At a glance: show this band', True),
                         ('Publish the Donate page', True), ('Printable flyer: show the roles', True),
                         ('Registration: open now', False), ('Safety address is live', False),
                         ('Email addresses: WRRF email addresses are live', False)):
        assert bool(_SHOWS.search(label)) is shows, label
    admin = admin_client(app)
    page = admin.get('/staff/content?group=global').get_data(as_text=True)
    block = page.split('id="block-emails_live"')[1].split('class="admin-block-foot"')[0]
    assert '<span class="switch-state switch-state--on">On</span>' in block
    assert '<span class="switch-state switch-state--off">Off</span>' in block
    assert 'hidden on the site' not in block
    block = page.split('id="block-faq_show"')[1].split('class="admin-block-foot"')[0]
    assert 'On: shown on the site' in block and 'Off: hidden on the site' in block


def test_a_list_hint_says_staff_only_once(app):
    """The label's note and the field's own hint are joined into one hint; a lead both carry ("Staff only:") is
    said once, and a hint that already holds the note is not doubled."""
    from app import content
    from app.routes.admin_content import _list_fields
    source = {f['name']: f for f in _list_fields(content.SCHEMAS['home_stats'], [])}['source']
    assert source['short'] == 'Source'
    assert source['hint'] == 'Where this number comes from. Staff only: never shown on the website.'
    for b in content.CONTENT_BLOCKS:
        if b['type'] != 'list':
            continue
        for f in _list_fields(b['schema'], b['value'] or []):
            hint = f.get('hint') or ''
            assert hint.lower().count('staff only:') <= 1, (b['key'], f['name'], hint)
            sentences = [s.strip().lower() for s in re.split(r'(?<=[.?!])\s+', hint) if s.strip()]
            assert len(sentences) == len(set(sentences)), (b['key'], f['name'], hint)
            if f.get('short'):
                quoted = re.search(r'\(([^()]+)\)$', str(f['label'])).group(1).lower()
                assert hint.lower().count(quoted.rstrip('.')) <= 1, (b['key'], f['name'], hint)


def test_a_long_image_description_wraps(app):
    from app import content
    long_alts = [k for k, b in content.BY_KEY.items() if k.endswith('_alt') and k[:-4] in content.BY_KEY
                 and content.BY_KEY[k[:-4]]['type'] == 'image' and len(b['value'] or '') > 60]
    assert long_alts, 'the case under test: an image block whose default description is a sentence'
    key = long_alts[0]
    admin = admin_client(app)
    from app import cms_store
    page = admin.get('/staff/content?group=' + cms_store.slugify(content.BY_KEY[key]['page'])).get_data(as_text=True)
    if f'id="f-b-{key}"' not in page:        # the block sits on a sub-page tab of its group
        for url in _pages(admin):
            page = admin.get(url).get_data(as_text=True)
            if f'id="f-b-{key}"' in page:
                break
    assert re.search(r'<textarea id="f-b-' + key + r'" name="b\.' + key + r'" rows="1" class="admin-oneline" data-autogrow', page)
    assert not re.search(r'<input id="f-b-' + key + '"', page)


def test_wide_editor_rows_share_their_lines_and_the_save_bar_rides_in():
    wide = STAFF_CSS.split('@container content-form (min-width: 112ch)')[1]      # was @media (min-width: 1920px): tile rule R2
    # the two blocks of a row line up box to box even when only one has a hint above or an "Opens:" line under it
    assert re.search(r'\.admin-blocks > \.admin-block--half:not\(\[hidden\]\) \{ display: grid; grid-row: span 7; grid-template-rows: subgrid', wide)
    for part, row in (('.admin-block-head', '1'), ('.field-hint', '2'), ('.admin-opens', '4'), ('.admin-block-foot', '7')):
        assert re.search(r'\.admin-block--half > ' + re.escape(part) + r' \{ grid-row: ' + row + r'[;\s]', wide), part
    assert '.admin-blocks .admin-image-fields { grid-template-columns: repeat(2, minmax(0, 1fr))' in wide
    # the save bar comes in with the first block: the scroll position flips a switch and the bar slides all the way,
    # so it never rests half shown; no slide when motion is not welcome; shown wherever the feature is missing
    assert '@property --savebar-in { syntax: "<number>"; inherits: false; initial-value: 1; }' in STAFF_CSS
    block = STAFF_CSS.split('@supports (animation-timeline: view()) and (timeline-scope: --a)')[1].split('@keyframes savebar-enter')[0]
    assert 'animation: savebar-enter steps(1, end) both; animation-timeline: --content-blocks; animation-range: entry 0px entry 48px' in block
    assert 'translate: 0 calc((1 - var(--savebar-in)) * (100% + var(--space-5)))' in block
    assert '@media (prefers-reduced-motion: reduce) { .admin-content-form > .admin-savebar { transition: none; } }' in block
    assert '@keyframes savebar-enter { from { --savebar-in: 0; } to { --savebar-in: 1; } }' in STAFF_CSS


def test_sign_in_on_a_short_or_narrow_screen_keeps_the_card_whole():
    assert re.search(r'@media \(min-width: 900px\) and \(max-height: 520px\)\s*\{\s*\.auth-intro \.auth-points, \.auth-card \.auth-help \{ display: none; \}', AUTH_CSS)
    assert re.search(r'@media \(max-width: 599\.98px\)\s*\{\s*\.auth-layout:has\(\.auth-card \.error-summary\) \.auth-intro \.auth-points \{ display: none; \}', AUTH_CSS)


def test_a_list_field_with_a_long_hint_takes_the_row(app):
    """A three-sentence hint under a 300px column ran seven lines deep; the field takes the row instead."""
    from app import content
    from app.routes.admin_content import LONG_HINT, _list_fields
    topics = {f['name']: f for f in _list_fields(content.SCHEMAS['faq_items'], [])}['topics']
    assert len(topics['hint']) > LONG_HINT and topics['full']
    question = {f['name']: f for f in _list_fields(content.SCHEMAS['home_stats'], [])}['number']
    assert not question['full']


def test_small_staff_spacing_and_touch_rules():
    # a wrapped block footer and a wrapped My Account footer keep a full step between words and buttons
    assert re.search(r'\.admin-block-foot \{ row-gap: var\(--space-5\); \}', STAFF_CSS)
    assert re.search(r'\.admin-panel-foot--start \{ justify-content: flex-start; gap: var\(--space-5\) var\(--space-4\); \}', STAFF_CSS)
    # a four-digit count fits the narrowest dashboard tiles: the tile row's minimum is counted in the count's own size
    # (tile rule R2; the row used to be four across from 600px and needed a smaller number between 1024 and 1279px)
    tiles = re.search(r'(?m)^\.admin-tiles \{([^}]*)\}', STAFF_CSS).group(1)
    assert 'calc(2.4 * var(--fs-stat) + var(--tile-chrome))' in tiles and 'white-space: nowrap' in STAFF_CSS.split('.admin-tile-number {', 1)[1].split('}', 1)[0]
    assert not re.search(r'@media[^{]*\{\s*\.admin-tiles', STAFF_CSS), 'no screen step sizes the count tiles'
    # touch: a link in running text is a 44px target through padding, never a box that takes a line to itself
    coarse = ' '.join(re.findall(r'@media \(pointer: coarse\)\s*\{(.*?)\n\}', STAFF_CSS, re.S))
    assert '.admin-block .caption a, .admin-hidden-banner li a { padding-block: 14px; }' in coarse
    assert '.admin-hidden-banner li a, .admin-hidden-actions a { display: inline-flex' not in coarse
    assert '.admin-note a::after { content: ""; position: absolute; inset: -14px 0; }' in coarse


def test_a_failed_content_save_opens_on_the_list_of_problems(app):
    admin = admin_client(app)
    r = admin.post('/staff/content', data={'_csrf': token(admin, '/staff/content'), '_group': 'global', '_action': 'save',
                                          'b.contact_email': 'not an address'})
    assert r.status_code == 400
    page = r.get_data(as_text=True)
    assert re.search(r'<div class="error-summary" role="alert" tabindex="-1" autofocus>', page)
    assert 'href="#f-b-contact_email"' in page


def test_dates_in_the_editor_and_on_the_dashboard_do_not_break_inside_the_date(app):
    """"November / 12, 2026" broke between the month and the day: the stamp macro keeps each half whole."""
    for name in ('content.html', 'dashboard.html'):
        source = (TEMPLATES / 'admin' / name).read_text(encoding='utf-8')
        assert '{{ when(' not in source and '{{ stamp(' in source, name
    admin = admin_client(app)
    dash = admin.get('/staff').get_data(as_text=True)
    assert re.search(r'<time class="admin-stamp" datetime="[^"]+"><span>[A-Z][a-z]+ \d{1,2}, \d{4},</span> <span>', dash)
    assert re.search(r'\.admin-stamp > span \{ display: inline-block; white-space: nowrap; \}', STAFF_CSS)


def test_a_wrapping_list_field_alone_on_its_line_takes_the_line(app):
    """"Do I need robotics experience?" wrapped to two lines in a 300px box beside an empty row, because the fields
    before and after it are full width. A lone short field (a select, a code) keeps its column."""
    from app.routes.admin_content import _list_fields
    schema = [{'name': 'question', 'label': 'Question', 'type': 'text'}, {'name': 'answer', 'label': 'Answer', 'type': 'html'},
              {'name': 'show', 'label': 'Show', 'type': 'toggle'}, {'name': 'note', 'label': 'Note', 'type': 'textarea'},
              {'name': 'a', 'label': 'A', 'type': 'text'}, {'name': 'b', 'label': 'B', 'type': 'text'}]
    rows = [{'question': 'Do I need robotics experience?', 'answer': '<p>No.</p>', 'show': 'on', 'note': '',
             'a': 'A value of twenty-five chars', 'b': 'Another value of some length'}]
    by = {f['name']: f for f in _list_fields(schema, rows)}
    assert by['question']['grow'] and by['question']['full']
    assert not by['show']['full']
    assert by['a']['grow'] and not by['a']['full'] and not by['b']['full']     # two share a line: both keep a column


# ----------------------------------------------------------------- RC1-02: a list hint is read with its field
class _Described(HTMLParser):
    """Every id on a page, and what each list field of the editor points at with aria-describedby."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.points: dict[str, list[str]] = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('id'):
            self.ids.append(a['id'])
        if tag in ('input', 'textarea', 'select') and (a.get('id') or '').startswith('f-l-'):
            self.points[a['id']] = (a.get('aria-describedby') or '').split()


def _described(page_html: str) -> _Described:
    found = _Described()
    found.feed(page_html)
    return found


def test_a_list_field_points_at_its_hint_on_every_editor_page(app):
    """The editor prints a long list label as a short one ("As of", "Source") and moves the label's note ("optional
    date", "staff only") to the hint under the box. The box names that hint with aria-describedby, so the note is
    still read with the field by a screen reader. Holds for stored rows and for the template row of "Add item"."""
    admin = admin_client(app)
    hints = 0
    for url in _pages(admin):
        found = _described(admin.get(url).get_data(as_text=True))
        assert len(found.ids) == len(set(found.ids)), (url, [i for i in set(found.ids) if found.ids.count(i) > 1][:5])
        for box, refs in found.points.items():
            assert all(ref in found.ids for ref in refs), (url, box, refs)
        for hint in (i for i in found.ids if i.startswith('h-f-l-')):
            assert found.points.get(hint[2:]) == [hint], (url, hint, found.points.get(hint[2:]))
            hints += 1
    assert hints > 40, hints
    page = admin.get('/staff/content?group=volunteer').get_data(as_text=True)
    found = _described(page)
    assert found.points['f-l-volunteer_stats-0-as_of'] == ['h-f-l-volunteer_stats-0-as_of']
    assert found.points['f-l-volunteer_stats-__INDEX__-source'] == ['h-f-l-volunteer_stats-__INDEX__-source']
    assert found.points['f-l-volunteer_stats-0-number'] == [], 'a field with no hint points at nothing'
    assert "'aria-describedby'" in MAIN_JS.split("indexOf('__INDEX__')")[0][-400:], 'a new row gets its own hint id'


def test_a_list_field_with_an_error_points_at_the_error_and_then_the_hint(app):
    admin = admin_client(app)
    page = admin.get('/staff/content?group=global').get_data(as_text=True)
    fields = _browser_fields(page)
    at = [i for i, (name, _v) in enumerate(fields) if name == 'l.maillists.join_url']
    assert at, 'the mailing lists block is in the Global group'
    fields[at[0]] = ('l.maillists.join_url', 'javascript:alert(1)')
    r = _post_multipart(admin, fields + [('_action', 'save')], follow=False)
    assert r.status_code == 400
    found = _described(r.get_data(as_text=True))
    box = 'f-l-maillists-0-join_url'
    assert found.points[box] == ['e-' + box, 'h-' + box]
    assert 'e-' + box in found.ids and 'h-' + box in found.ids
    assert re.search(r'id="' + box + r'"[^>]*aria-invalid="true"', r.get_data(as_text=True))


# ------------------------------------------------------------------------------- list rows fill a wide screen
def test_a_list_row_makes_no_more_columns_than_its_short_fields(app):
    """Fable 5.2 visual pass, round 2 (seen at 1920 and 2560 on Volunteer > Numbers band): a full-width field spans
    every column of the row, so the automatic columns could not close the empty ones. Three boxes sat in five
    233px columns beside 490px of empty row, and "Volunteers at each CalGames" wrapped with room to spare."""
    from app.routes.admin_content import MAX_LIST_COLS, _list_cols, _list_fields
    short, full = {'full': False}, {'full': True}
    assert _list_cols([]) == 0 and _list_cols([full, full]) == 0
    assert _list_cols([short, short, short, full]) == 3
    assert _list_cols([short, full, short, short, full, short]) == 2       # the longest run, not the total
    assert _list_cols([short] * MAX_LIST_COLS) == MAX_LIST_COLS
    assert _list_cols([short] * (MAX_LIST_COLS + 1)) == 0                  # no rule: the automatic columns stay
    from app import content
    stats = next(b for b in content.CONTENT_BLOCKS if b['key'] == 'volunteer_stats')
    fields = _list_fields(stats['schema'], stats['value'])
    assert [f['name'] for f in fields if not f['full']] == ['number', 'label', 'as_of'] and _list_cols(fields) == 3
    page = admin_client(app).get('/staff/content?group=volunteer').get_data(as_text=True)
    stats_block = page.split('id="block-volunteer_stats"', 1)[1].split('id="block-', 1)[0]
    grids = re.findall(r'<div class="admin-list-fields admin-field-grid"([^>]*)>', stats_block)
    assert len(grids) == len(stats['value']) + 1 and set(grids) == {' data-cols="3"'}, grids   # every row and the blank row
    # a row of full-width fields only prints no number, so it keeps the automatic columns
    topics = page.split('id="block-volunteer_form_topics"', 1)[1].split('id="block-', 1)[0]
    assert '<div class="admin-list-fields admin-field-grid">' in topics and 'data-cols' not in topics


def test_the_list_grid_has_a_rule_for_every_column_count():
    from app.routes.admin_content import MAX_LIST_COLS
    css = re.sub(r'/\*.*?\*/', '', STAFF_CSS, flags=re.S)
    rule = re.search(r'\.admin-list-fields\[data-cols\]\s*\{([^}]*)\}', css)
    assert rule, 'the capped list grid rule is missing'
    track = re.sub(r'\s+', ' ', rule.group(1))
    # the floor of a column: the usual 220px or an even share of the row (less the gaps), whichever is larger
    assert ('repeat(auto-fit, minmax(max(min(100%, 220px), (100% - (var(--list-cols) - 1) * var(--space-3)) / '
            'var(--list-cols) - 1px), 1fr))') in track
    pairs = re.findall(r'\.admin-list-fields\[data-cols="(\d+)"\]\s*\{\s*--list-cols:\s*(\d+)', css)
    counts = sorted(int(attr) for attr, value in pairs if attr == value)
    assert counts == list(range(1, MAX_LIST_COLS + 1)), counts
    # the base rule it builds on (same floor, same gap) is still the one in the shared stylesheet
    assert ('.admin-list-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); '
            'gap: 0 var(--space-3);') in STYLES_CSS
