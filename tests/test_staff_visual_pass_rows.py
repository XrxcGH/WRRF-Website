"""Regression guards for the staff findings of the Fable 5.2 visual pass (FVSC-01 to FVSC-29, about-28): Messages,
Staff Accounts, Sponsors and Partners, Mailing Lists, Print Codes, Activity Log, and the staff hints on public pages.

Rendered checks use the test client; layout decisions that only a browser can show (overflow, wrapping) are pinned as
the CSS and template rules behind each fix, the same way tests/test_round4_spacing.py does.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from cms_support import admin_client, make_editor, post

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / 'public' / 'assets' / 'css' / 'pages'
TEMPLATES = ROOT / 'app' / 'templates'


def _css(path: Path) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _rule(path: Path, selector: str) -> str:
    found = [body for sel, body in ((' '.join(m.group(1).split()), m.group(2))
                                    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', _css(path))) if sel == selector]
    assert found, f'no rule for {selector} in {path.name}'
    return ' '.join(found)


def _text(resp) -> str:
    return resp.get_data(as_text=True)


def _message(app, **kw) -> int:
    from app import db
    row = {'name': 'Pat Sender', 'email': 'pat@example.test', 'team': '', 'topic': 'Sponsorship', 'subject': 'Hello',
           'message': 'A message.', 'is_read': 0, 'is_archived': 0}
    row.update(kw)
    with app.app_context():
        cur = db.run('INSERT INTO contact_messages (name, email, team, topic, subject, message, ip, user_agent, is_read, '
                     'is_archived, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                     [row['name'], row['email'], row['team'], row['topic'], row['subject'], row['message'], '127.0.0.1',
                      'test', row['is_read'], row['is_archived'], db.now_iso()])
        return cur.lastrowid


# FVSC-01: the unread badge must not widen the page ---------------------------------------------------------------
def test_unread_badge_word_is_contained_by_its_nav_link(app):
    """The badge holds an absolutely positioned, visually hidden word. Its containing block has to be the link inside
    the scrolling strip, or the word sits outside the strip's clip and the page scrolls sideways on phones."""
    _message(app)
    html = _text(admin_client(app).get('/staff'))
    assert re.search(r'<span class="admin-badge">1<span class="visually-hidden"> unread</span></span>', html)
    assert 'position: relative' in _rule(PAGES / 'staff.css', '.admin-nav a')


# FVSC-02: one long token cannot widen the message cards ------------------------------------------------------------
def test_message_cards_cannot_grow_past_their_column():
    staff = PAGES / 'staff.css'
    assert 'grid-template-columns: minmax(0, 1fr)' in _rule(staff, '.admin-messages')
    assert 'min-width: 0' in _rule(staff, '.admin-message')
    wrap = _rule(staff, '.admin-message :is(.admin-panel-title, .facts dd, .facts a)')
    assert 'overflow-wrap: anywhere' in wrap and 'min-width: 0' in wrap


def test_long_sender_address_renders_inside_the_facts_list(app):
    long = 'montgomery.long.address@subdomain.example-university-robotics.test'
    _message(app, email=long)
    html = _text(admin_client(app).get('/staff/messages'))
    assert f'>{long}</a></dd>' in html


# FVSC-03, FVSC-13: one action bar, one quiet destructive style ------------------------------------------------------
def test_message_action_bar_is_one_group_with_delete_at_the_end():
    staff = PAGES / 'staff.css'
    bar = _rule(staff, '.admin-panel-foot.admin-row-actions')
    assert 'justify-content: flex-start' in bar and 'gap: var(--space-3)' in bar
    assert 'flex: none' in _rule(staff, '.admin-panel-foot.admin-row-actions > form')
    assert 'margin-inline-start: 0' in _rule(staff, '.admin-panel-foot.admin-row-actions > form > .btn')
    assert 'margin-inline-start: auto' in _rule(staff, '.admin-panel-foot.admin-row-actions > form:has(.btn--danger)')


def test_row_delete_buttons_are_outline_and_carry_the_trash_icon(app):
    quiet = _rule(PAGES / 'staff.css', '.admin-row-actions .btn--danger')
    assert '--btn-bg: transparent' in quiet and '--btn-fg: var(--ember-text)' in quiet and '--btn-bd: var(--ember)' in quiet
    _message(app)
    make_editor(app)
    c = admin_client(app)
    post(c, '/staff/sponsors', {'name': 'Example Supply', 'kind': 'sponsor', 'section': 'general', 'active': 'on'},
         page='/staff/sponsors')
    for path in ('/staff/messages', '/staff/users', '/staff/sponsors'):
        html = _text(c.get(path))
        buttons = re.findall(r'<button type="submit" class="btn btn--danger btn--sm">(.*?)</button>', html, flags=re.S)
        assert buttons, path
        assert all(b.lstrip().startswith('<svg class="icon"') for b in buttons), f'{path}: a row delete button has no icon'


# FVSC-04, FVSC-15: one action cluster per row, the edit form is a sibling -----------------------------------------
def test_edit_opens_a_sibling_form_and_never_moves_the_buttons(app):
    eid = make_editor(app)
    html = _text(admin_client(app).get('/staff/users'))
    row = html.split(f'id="user-{eid}"', 1)[1].split('</li>', 1)[0]
    actions = row.split('<div class="admin-row-actions">', 1)[1].split('</div>', 1)[0]
    assert actions.lstrip().startswith(f'<a class="btn btn--outline-purple btn--sm" href="#edit-user-{eid}" data-reveal="#edit-user-{eid}">')
    assert 'Reset password' in actions and 'btn--danger' in actions, 'Edit, Reset password, and Delete share one cluster'
    assert re.search(rf'</div>\s*<form id="edit-user-{eid}" class="form admin-inline-form"[^>]* hidden>', row)
    assert '<details' not in row
    staff = PAGES / 'staff.css'
    form = _rule(staff, '.admin-inline-form')
    assert 'order: 3' in form and 'flex: 1 1 100%' in form
    assert 'display: block !important' in _rule(staff, 'html:not(.js) .admin-inline-form[hidden]:target'), \
        'without JavaScript the Edit link still opens its form'


def test_own_row_has_no_empty_action_cluster(app):
    html = _text(admin_client(app).get('/staff/users'))
    assert not re.search(r'<div class="admin-row-actions">\s*</div>', html)
    assert 'gap: var(--space-3) 6px' in _rule(PAGES / 'staff.css', '.admin-sponsor-main p:has(> .chip), .admin-user-main p:has(> .chip)')
    corner = _rule(PAGES / 'staff.css', '.admin-panel--flush :is(.admin-user-list, .admin-sponsor-list) > :last-child')
    assert 'border-radius: 0 0 calc(var(--radius-lg) - 1px) calc(var(--radius-lg) - 1px)' in corner, \
        'a tinted last row follows the rounded corners of the panel'


# FVSC-05: a failed save shows what was typed -----------------------------------------------------------------------
def test_failed_account_edit_shows_the_typed_values(app):
    eid = make_editor(app)
    c = admin_client(app)
    r = post(c, f'/staff/users/{eid}', {'name': '', 'email': 'bad', 'role': 'editor', 'active': 'on'}, page='/staff/users')
    html = _text(r)
    assert r.status_code == 400
    form = html.split(f'<form id="edit-user-{eid}"', 1)[1].split('</form>', 1)[0]
    assert ' hidden>' not in form.split('>', 1)[0] + '>', 'the row that failed stays open'
    assert re.search(rf'id="f-{eid}-name" name="name" type="text" value=""', form)
    assert re.search(rf'id="f-{eid}-email" name="email" type="email" value="bad"', form)
    assert 'value="Eddie Editor"' not in form
    # the New Account form is not filled with the row's values
    assert re.search(r'id="f-new-name" name="name" type="text" value=""', html)


def test_failed_sponsor_edit_shows_the_typed_values(app):
    c = admin_client(app)
    post(c, '/staff/sponsors', {'name': 'Example Supply', 'kind': 'sponsor', 'section': 'general', 'active': 'on',
                                'url': 'https://example.test/'}, page='/staff/sponsors')
    from app import db
    with app.app_context():
        sid = db.scalar("SELECT id FROM sponsors WHERE name = 'Example Supply'")
    r = post(c, f'/staff/sponsors/{sid}', {'name': '', 'kind': 'sponsor', 'section': 'general', 'url': 'notaurl',
                                           'tier': 'Gold'}, page='/staff/sponsors')
    html = _text(r)
    assert r.status_code == 400
    form = html.split(f'<form id="edit-sponsor-{sid}"', 1)[1].split('</form>', 1)[0]
    assert re.search(rf'id="f-{sid}-name" name="name" type="text" value=""', form)
    assert re.search(rf'id="f-{sid}-url" name="url" type="text" value="notaurl"', form)
    assert re.search(rf'id="f-{sid}-tier" name="tier" type="text" value="Gold"', form)
    assert not re.search(rf'id="f-{sid}-active"[^>]* checked', form), 'the unticked box stays unticked'


# FVSC-14, FVSC-25: one way to show errors ---------------------------------------------------------------------------
def test_server_error_summary_is_focused_on_load_and_errors_sit_above_hints(app):
    c = admin_client(app)
    r = post(c, '/staff/users', {'name': 'Jo Tester', 'email': 'bad', 'role': 'editor'}, page='/staff/users')
    html = _text(r)
    assert r.status_code == 400
    panel = html.split('id="new-user"', 1)[1]
    assert '<div class="error-summary" role="alert" tabindex="-1" autofocus>' in panel
    assert 'Email: enter a full email address, like name@example.org.' in panel, 'the summary names the field'
    field = panel.split('id="f-new-email"', 1)[1].split('</div>', 1)[0]
    assert '<p class="field-error" id="e-new-email">Enter a full email address, like name@example.org.</p>' in field, \
        'under the field the label is not repeated'
    assert field.index('class="field-error"') < field.index('class="field-hint"')
    assert 'toast' not in html.split('<main', 1)[1].split('id="new-user"', 1)[0] or 'Enter a full email' not in \
        html.split('<main', 1)[1].split('id="new-user"', 1)[0]
    # the browser-side summary uses the same words and the same inset
    form_tag = re.search(r'<form class="form" method="post" action="/staff/users"[^>]*>', html).group(0)
    assert 'data-error-title="Please fix {count} fields (nothing was saved):"' in form_tag
    assert 'data-error-title-one="Please fix this field (nothing was saved):"' in form_tag
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert "form.getAttribute('data-error-title-one')" in js and 'fill(title, { count: bad.length })' in js
    assert 'margin: var(--pad-card) var(--pad-card) 0' in _rule(PAGES / 'staff.css', '.admin-panel > form > .error-summary')


def test_hidden_row_does_not_fade_its_edit_form():
    assert 'opacity: 1' in _rule(PAGES / 'staff.css',
                                 '.admin-user.is-hidden .admin-inline-form strong, .admin-sponsor.is-hidden .admin-inline-form strong')


# FVSC-06, FVSC-22, FVSC-27: Mailing Lists ---------------------------------------------------------------------------
def test_mailing_lists_page_has_its_own_grid_and_names_places(app):
    from app import cms_store
    with app.app_context():
        rows = [{'label': 'WRRF Community Group', 'join_url': 'https://groups.google.com/g/example', 'show_on': 'footer, home, volunteer'}]
        cms_store.save_list('maillists', rows, None)
    html = _text(admin_client(app).get('/staff/lists'))
    main = html.split('<div class="lists-admin">', 1)[1]
    order = [main.index('>Lists</h2>'), main.index('>Mode in Use</h2>'), main.index('>Recent Sign-Ups and Checks</h2>')]
    assert order == sorted(order), 'Lists first, then Mode in Use, then the log'
    assert 'class="admin-grid"' not in html
    assert '<td data-label="Shows On">Home, Volunteer, Footer</td>' in html
    assert 'Website Content, Global' in html and 'Website content' not in html.split('<main', 1)[1]
    col = PAGES / 'collateral.css'
    assert 'grid-template-columns: minmax(0, 1fr)' in _rule(col, '.lists-admin')
    assert 'flex: 1 1 24rem' in _rule(col, '.lists-admin .admin-panel-foot > form > .caption')


# RC1-03: the log is never stretched beside the tall Mode in Use panel ------------------------------------------------
def test_mailing_lists_panels_stack_and_hug_their_content(app):
    """Round 1 put Mode in Use and the log in one row at one height, so an empty log was a tall blank box (604 by
    1163 px at 1440). The three panels now stack at the full width, each as tall as its content, and Mode in Use
    spends its own width: the checklist sits beside the "Missing for Automated Mode" box once a column holds the
    longest line. (The expectation for .lists-admin-wide went with the two-panel row it belonged to.)"""
    col = PAGES / 'collateral.css'
    css = _css(col)
    grid = _rule(col, '.lists-admin')
    assert 'grid-template-columns: minmax(0, 1fr)' in grid and 'align-items: start' in grid
    # no other rule, at any width, gives the page grid a second column or stretches a panel
    cols = [' '.join(body.split()) for sel, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css)
            if ' '.join(sel.split()) == '.lists-admin' and 'grid-template-columns' in body]
    assert len(cols) == 1, 'the page grid stays one column at every width'
    assert '.lists-admin-wide' not in css and 'lists-admin-wide' not in (TEMPLATES / 'admin' / 'maillists.html').read_text(encoding='utf-8')
    # Mode in Use lays out by its own width (a container), not by the screen
    assert 'container: lists-mode / inline-size' in _rule(col, '.lists-admin-mode')
    wide = re.search(r'@container lists-mode \(min-width: 64rem\)\s*\{((?:[^{}]*\{[^{}]*\})+)\s*\}', css)
    assert wide, 'the two-column step starts where a column holds the longest check on one line'
    inner = wide.group(1)
    assert re.search(r'\.lists-admin-mode > \.admin-panel-body:has\(> \.callout\)\s*\{[^}]*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)', inner)
    assert re.search(r'\.lists-admin-mode > \.admin-panel-body > \.callout\s*\{[^}]*grid-column: 2;[^}]*grid-row: 1 / -1', inner)
    assert not re.search(r'@container lists-mode \(min-width: (?:[1-5]?\d|6[0-3])rem\)', css), \
        'under 64rem two columns break GOOGLE_GROUPS_SERVICE_ACCOUNT_FILE inside the box'

    html = _text(admin_client(app).get('/staff/lists'))
    main = html.split('<div class="lists-admin">', 1)[1].split('</main>', 1)[0]
    assert main.count('<section class="admin-panel') == 3
    for cls in ('lists-admin-lists', 'lists-admin-mode', 'lists-admin-log'):
        assert main.count(cls) == 1
    mode = main.split('lists-admin-mode', 1)[1].split('lists-admin-log', 1)[0]
    # the box is a direct child of the panel body, after the checklist: the container rule places it by that
    assert re.search(r'</ul>\s*<div class="callout callout--ember"><h3 class="callout-title">Missing for Automated Mode</h3>', mode)
    assert 'No automated sign-ups yet.' in main


def test_connection_check_flashes_one_sentence(app):
    c = admin_client(app)
    r = post(c, '/staff/lists/check', page='/staff/lists', follow=True)
    html = _text(r)
    assert 'Not set up yet. See what is missing under Mode in Use.' in html
    assert 'Not set up yet: ' not in html
    assert 'Missing for Automated Mode' in html, 'the detail stays in the box on the page'


# FVSC-07, FVSC-29: the shell ---------------------------------------------------------------------------------------
def test_staff_band_fills_the_screen_and_new_account_fields_share_a_row(app):
    staff = PAGES / 'staff.css'
    assert 'flex-direction: column' in _rule(staff, 'main:has(> .admin-band)')
    assert 'flex: 1 0 auto' in _rule(staff, 'main:has(> .admin-band) > .admin-band')
    assert 'grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr) minmax(0, 1fr)' in _rule(staff, '.admin-field-grid--3')
    html = _text(admin_client(app).get('/staff/users'))
    assert '<div class="admin-field-grid admin-field-grid--3">' in html.split('id="new-user"', 1)[1]


# FVSC-08, FVSC-26: Print Codes ---------------------------------------------------------------------------------------
def test_print_codes_tiles_have_actions_and_full_addresses(app):
    c = admin_client(app)
    html = _text(c.get('/staff/print-codes', query_string={'path': '/volunteer#signup'}))
    one = html.split('print-codes--one', 1)[1].split('</ul>', 1)[0]
    assert '<p class="print-code-url">localhost/<wbr>volunteer#signup</p>' in one, 'the caption keeps the anchor'
    assert 'href="/staff/print-codes/file?path=/volunteer%23signup"' in one and 'download="wrrf-code-volunteer-signup.png"' in one
    assert 'data-copy="http://localhost/volunteer#signup"' in one and 'aria-label="Copy the link for /volunteer#signup"' in one
    assert 'right-click' not in html
    bad = _text(c.get('/staff/print-codes', query_string={'path': 'https://evil.example/'}))
    form = bad.split('<form class="print-code-form"', 1)[1].split('</form>', 1)[0]
    assert 'id="pc-err"' in form and form.index('id="pc-err"') < form.index('<button'), 'the error sits under the field'
    col = PAGES / 'collateral.css'
    assert 'repeat(auto-fit, minmax(min(100%, 13rem), 1fr))' in _rule(col, '.print-codes')
    assert 'container-type: inline-size' in _rule(col, '.admin-panel-body:has(> .print-codes)')
    tile = _rule(col, '.print-code')
    assert 'grid-template-rows: auto auto 1fr auto' in tile and 'align-content: start' in tile
    assert 'overflow-wrap: break-word' in _rule(col, '.print-code-url')


def test_print_code_download_is_a_png_for_staff_only(app):
    assert app.test_client().get('/staff/print-codes/file', query_string={'path': '/volunteer'}).status_code in (302, 303)
    c = admin_client(app)
    r = c.get('/staff/print-codes/file', query_string={'path': '/volunteer#signup'})
    assert r.status_code == 200 and r.mimetype == 'image/png' and r.data[:8] == b'\x89PNG\r\n\x1a\n'
    assert r.headers['Content-Disposition'] == 'attachment; filename="wrrf-code-volunteer-signup.png"'
    for bad in ('https://evil.example/x', '//evil.example', 'volunteer', ''):
        assert c.get('/staff/print-codes/file', query_string={'path': bad}).status_code == 404, bad


def test_display_link_keeps_the_anchor_only_when_asked(app):
    from app.routes.collateral import display_link
    assert display_link('https://wrrf.org/volunteer#signup') == 'wrrf.org/volunteer'
    assert display_link('https://wrrf.org/volunteer#signup', anchor=True) == 'wrrf.org/volunteer#signup'
    assert display_link('https://www.wrrf.org/contact/sponsor/?a=1', anchor=True) == 'wrrf.org/contact/sponsor?a=1'


# FVSC-09, FVSC-10, FVSC-23: Activity Log --------------------------------------------------------------------------
def test_activity_log_stamp_breaks_only_between_date_and_time(app):
    from app import db
    with app.app_context():
        db.audit(None, 'migration_content_defaults', '1 untouched blocks brought to current defaults')
        db.audit(None, 'maillist_connection_checked', '1 group(s)')
    html = _text(admin_client(app).get('/staff/activity'))
    assert re.search(r'<time class="admin-stamp" datetime="[^"]+"><span>[A-Z][a-z]+ \d{1,2}, \d{4},</span> <span>[^<]+PT</span></time>', html)
    assert '<tbody data-empty-text="No entries on this page match.">' in html
    assert 'admin-table--log' in html and 'class="admin-col-when"' in html
    assert '1 untouched block brought to current defaults' in html and '1 untouched blocks' not in html
    assert '>1 group<' in html and 'group(s)' not in html
    assert 'Checked the Google connection' in html and 'Maillist connection' not in html
    staff = PAGES / 'staff.css'
    assert 'white-space: nowrap' in _rule(staff, '.admin-stamp > span')
    assert 'table-layout: fixed' in _rule(staff, '.admin-table--log')
    key = _rule(staff, '.admin-table .admin-key')
    assert 'font-size: var(--fs-sm)' in key and 'font-weight: 400' in key


def test_log_and_inbox_use_the_shared_centered_pagination(app):
    from app import db
    with app.app_context():
        for i in range(60):
            db.audit(None, 'login', f'entry {i}')
    for i in range(21):
        _message(app, subject=f'Question {i}', is_read=1)
    c = admin_client(app)
    for path, label in (('/staff/activity', 'Log pages'), ('/staff/messages', 'Message pages')):
        html = _text(c.get(path))
        nav = html.split(f'<nav class="pagination" aria-label="{label}">', 1)[1].split('</nav>', 1)[0]
        assert '<ul>' in nav and '<span aria-current="page">' in nav and 'rel="next"' in nav
        assert 'class="caption"' not in nav, 'the page label is not drawn as a bordered box beside the links'


# FVSC-19, FVSC-20: Messages -----------------------------------------------------------------------------------------
def test_message_without_a_subject_does_not_repeat_its_topic(app):
    _message(app, subject='', topic='Sponsorship')
    html = _text(admin_client(app).get('/staff/messages'))
    assert '<h2 class="admin-panel-title h4 is-untitled">No subject</h2>' in html
    assert html.count('>Sponsorship</span>') == 1 and '>Sponsorship</h2>' not in html
    # the tinted box runs to the card's edge (staff leftovers, FVSC-19) and, since the fluid tiles package (tile rule
    # R3), its text fills the box: the 80ch end padding that broke lines with a third of the box empty is gone
    assert 'calc(100% - 80ch' not in (PAGES / 'staff.css').read_text(encoding='utf-8')


@pytest.mark.parametrize('view', ['inbox', 'unread'])
def test_page_past_the_end_goes_to_the_last_page(app, view):
    for i in range(3):
        _message(app, subject=f'Question {i}')
    c = admin_client(app)
    query = {'page': 9} if view == 'inbox' else {'view': view, 'page': 9}
    r = c.get('/staff/messages', query_string=query)
    assert r.status_code == 302
    assert r.headers['Location'].endswith('/staff/messages' if view == 'inbox' else '/staff/messages?view=unread')
    html = _text(c.get('/staff/messages', query_string=query, follow_redirects=True))
    assert 'Question 0' in html and 'You are all caught up' not in html and 'The inbox is empty' not in html


# FVSC-16, FVSC-17, FVSC-18: Sponsors -------------------------------------------------------------------------------
def test_sponsors_page_lists_first_with_sprite_arrows_and_label_chip(app):
    c = admin_client(app)
    post(c, '/staff/sponsors', {'name': 'Hidden Sponsor Co', 'kind': 'sponsor', 'section': 'calgames', 'tier': 'Gold'},
         page='/staff/sponsors')
    html = _text(c.get('/staff/sponsors'))
    main = html.split('<main', 1)[1].split('</main>', 1)[0]
    assert main.index('id="sponsors-sponsor"') < main.index('id="sponsors-partner"') < main.index('id="add-sponsor"')
    assert '&uarr;' not in main and '↑' not in main and 'admin-arrow' not in main, 'no text arrows'
    move = main.split('class="inline-form admin-move"', 1)[1].split('</form>', 1)[0]
    assert move.count('<svg class="icon') == 2 and 'icon--flip' in move
    assert '<span class="chip chip--info">Gold</span>' in main
    assert '<span class="admin-logo is-placeholder"><span>Hidden Sponsor Co</span></span>' in main
    assert 'The public pages leave the partner row out until there is one.' in main
    staff = PAGES / 'staff.css'
    assert '-webkit-line-clamp: 3' in _rule(staff, '.admin-logo.is-placeholder > span')
    assert 'opacity: 0.5' in _rule(staff, '.admin-move .btn:disabled')


# FVSC-21, FVSC-22: copy -----------------------------------------------------------------------------------------------
def test_staff_copy_names_no_wrrf_address_and_cites_pages_in_title_case(app):
    c = admin_client(app)
    msgs = _text(c.get('/staff/messages'))
    assert 'Reply from your own email;' in msgs and 'your own WRRF email' not in msgs
    users = _text(c.get('/staff/users'))
    assert 'The address they sign in with.' in users and 'Their WRRF address' not in users
    from app import cms_store
    with pytest.raises(cms_store.ValidationError) as exc:
        cms_store.clean_email('bad', 'Email', 'email', required=True)
    assert 'name@example.org' in exc.value.message and 'wrrf.org' not in exc.value.message
    with pytest.raises(cms_store.ValidationError) as exc:
        cms_store.clean_link('nota url', 'Website', 'url')
    assert 'https://, mailto:, tel:, or /' in exc.value.message
    codes = _text(c.get('/staff/print-codes'))
    assert 'in Website Content, Global.' in codes
    from app import content
    for key in ('calgames_host_preview', 'merch_store_missing', 'resources_preview_note', 'staff_preview_note',
                'sponsor_preview_note'):
        assert 'Website Content' in content.DEFAULTS[key], key
        assert any('Website content' in old for old in content.SUPERSEDED[key]), f'{key}: the old default is retired'
    assert content.BY_KEY['faq_show']['label'] == 'Publish the Quick Answers bands'
    faq = (TEMPLATES / 'partials' / 'faq.html').read_text(encoding='utf-8')
    assert '"Publish the Quick Answers bands"' in faq and 'questions bands' not in faq


# about-28: the staff hint on an empty roster is a link -------------------------------------------------------------
@pytest.mark.parametrize('path,kind,word', [('/board', 'board', 'add a director'), ('/interns', 'intern', 'add an intern')])
def test_empty_roster_hint_links_to_the_prefilled_form(app, path, kind, word):
    from app import db
    with app.app_context():
        db.run('UPDATE people SET active = 0 WHERE kind = ?', [kind])
        from app import cms_store
        cms_store.invalidate()
    html = _text(admin_client(app).get(path))
    assert f'<a href="/staff/people/new?kind={kind}">{word}</a>' in html
    assert 'staff-hint' not in _text(app.test_client().get(path)), 'visitors never see the staff hint'


# Verification round: defects found while reading the new screenshots ---------------------------------------------
def test_log_columns_are_sized_in_the_text_size_not_rem():
    """--fs-sm grows with the screen. Widths in rem let "Site update refreshed default text" wrap from 1920px up
    beside 1,300px of spare Detail, and a 16% Who column (104px at 1024px) broke "Administrat / or"."""
    staff = PAGES / 'staff.css'
    table = _rule(staff, '.admin-table--log')
    for name, units in (('--log-date', '9.25'), ('--log-stamp', '15.5'), ('--log-who', '9.75'), ('--log-what', '16')):
        assert f'{name}: calc(var(--fs-sm) * {units} + 20px)' in table, name
    cols = [(sel, body) for sel, body in ((' '.join(m.group(1).split()), m.group(2))
                                          for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', _css(staff)))
            if '.admin-table--log' in sel and '.admin-col-' in sel]
    assert len(cols) >= 8
    for sel, body in cols:
        assert 'rem' not in body, f'{sel}: a log column width in rem does not follow the text size'
    who = _rule(staff, '.admin-table--log .admin-col-who')
    assert '%' not in who and 'calc(var(--fs-sm) * 6.75 + 20px)' in who
    assert 'width: 26%' in _rule(staff, '.admin-table--log .admin-col-what'), 'the longest action label takes two lines at most'
    # a two-line cell fills its first line: tile rule R3 (tests/test_staff_tiles.py) replaced the balanced cells
    assert not re.search(r'\.admin-table--log td\s*\{[^}]*text-wrap', _css(staff))


def test_row_action_clusters_share_the_end_edge_when_they_wrap():
    css = _css(PAGES / 'staff.css')
    assert re.search(r'@media \(min-width: 600px\) \{ \.admin-user > \.admin-row-actions, \.admin-sponsor > '
                     r'\.admin-row-actions \{ margin-inline-start: auto; \} \}', css), \
        'a cluster that wraps under the text (four buttons) ends at the same edge as the ones beside the text'


def test_last_field_keeps_its_margin_when_a_caption_follows_the_grid(app):
    """New Account: the caption under the grid sat against the Role hint once the last field lost its margin."""
    staff = PAGES / 'staff.css'
    sel = '.admin-panel-body > .admin-field-grid:last-child > .field:last-child, .admin-inline-form > .admin-field-grid > .field:last-child'
    assert 'margin-block-end: 0' in _rule(staff, sel)
    assert '.admin-panel-body > .admin-field-grid > .field:last-child' not in _css(staff)
    panel = _text(admin_client(app).get('/staff/users')).split('id="new-user"', 1)[1]
    assert re.search(r'</div>\s*<p class="caption">The site makes a temporary password', panel), 'a caption follows the grid'
    # Sponsors: the form body ends evenly at every width
    css = _css(staff)
    assert '.admin-field-grid > .field--full + .field--check:last-child { min-height: 0; }' in css
    assert ':has(> .dropzone):has(+ .field--check:last-child) { margin-block-end: 0; }' in css


def test_new_account_browser_check_says_the_servers_sentences(app):
    c = admin_client(app)
    html = _text(c.get('/staff/users')).split('id="new-user"', 1)[1]
    name = re.search(r'<input id="f-new-name"[^>]*>', html).group(0)
    email = re.search(r'<input id="f-new-email"[^>]*>', html).group(0)
    r = post(c, '/staff/users', {'name': '', 'email': '', 'role': 'editor'}, page='/staff/users')
    server = _text(r).split('id="new-user"', 1)[1]
    for tag, sentence in ((name, 'Enter the person&#39;s name.'), (email, 'Email is required.')):
        assert f'data-error-required="{sentence}" data-error-plain' in tag
        assert f'>{sentence}</a></li>' in server, f'the server lists the same sentence: {sentence}'
    assert 'data-error-format="Enter a full email address, like name@example.org."' in email


def test_every_logged_action_has_words_for_the_activity_log(app):
    """The owner's database showed "Migration person bio marks" and "Cli user created" in the What column: actions
    without words fell back to their key. Site-update steps read "Site update" (the detail says what changed)."""
    from app import db
    from app.routes.admin import audit_action
    found = set()
    for path in (ROOT / 'app').rglob('*.py'):
        found.update(re.findall(r"audit\([^'\n]*?'([a-z]+_[a-z_]+|backup|retention|login|logout)'", path.read_text(encoding='utf-8')))
    found.add('backup_failed')
    assert len(found) > 40, sorted(found)
    for action in sorted(found):
        label = audit_action(action)
        assert label != action.replace('_', ' ').capitalize(), f'{action}: the log would show the raw key'
        assert not re.match(r'(Cli|Migration|Seed|Maillist) ', label), f'{action}: {label}'
    assert audit_action('migration_person_bio_marks') == 'Site update'
    assert audit_action('migration_content_defaults') == 'Site update refreshed default text'
    with app.app_context():
        db.audit(None, 'migration_person_bio_marks', 'Registered mark on the first FIRST in a bio: person 1')
        db.audit(None, 'cli_user_created', 'new.person@example.test (editor)')
    html = _text(admin_client(app).get('/staff/activity'))
    assert '<td data-label="What">Site update</td>' in html
    assert '<td data-label="What">Account created from the server</td>' in html
    assert 'Migration person' not in html and 'Cli user' not in html
