"""Shell leftovers from the last visual recheck (fixer "shell", round 1). Each was measured in headless Chrome at
320, 390, 768, 1024, 1280, 1440, 1920, and 2560px wide before and after; these tests pin the rules that fixed them.

RC1-09  /p/<slug>: the contents rail sat a 340px empty channel away from the text at 1440px, and an 80 character
        title filled five lines of the largest type. The container now hugs the text, one gap, and the rail; a long
        title steps down in size.
RC1-10  The footer on phones: a long staff-made page title sat as three centered lines beside a short link (lopsided),
        its icon shrank, and on desktop pages without a join button it ran under the logo. A long link now has a
        row of its own at every width, and no short link is left alone beside an empty cell.
RC1-13  The search overlay's count line ("Suggestions found: 8. Use the up and down arrow keys to choose one.") was
        visible on touch phones, which have no arrow keys. It stays for screen readers there.
RC1-14  The sub-brand tab strip rested mid-scroll with its first label cut mid-letter at the screen edge. Tabs snap
        by their start to a line one fade inside the edge, and the script parks the current tab the same way.

Second recheck (fixer "shell", round 2), measured the same way:

RC2-02  /p/<slug>: the breadcrumb and title started 104px right of the header logo at 1440px and 365px at 2560px.
        The page head is back in the standard container; only the text and its rail are narrow and centered.
RC2-03  /p/<slug>: text-wrap: pretty was tried from 1100px and left "is available." alone on a last line at four
        widths, so the even break stays. The empty channel is narrower instead: a rail that holds only the
        contents list is as wide as the list (66px from the text at 1440px, was 124px; 72px at 2560px, was 264px).
RC2-04  The closing band of a staff-made page and of the Privacy Policy are one band: an upright green h2.
RC2-05  One footer link of 17 characters added a row to the footer at every width up to 2560px. On laptops and up
        the row drops to its own line only in the layouts in which the template estimates it does not fit.
RC2-08  The staff bar on phones: four links wrapped three and one. They break two and two (five: two and three).
RC2-11  Error pages on a screen taller than the page: an 84px white strip showed between the last band and the
        footer at 2560 by 1440. The last band fills main.
RC2-13  /lists/join with no list (staff preview): the button sat 8px under the sentence on phones. It keeps 24px.
"""
from __future__ import annotations

import re
from pathlib import Path

from cms_support import admin_client

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / 'public' / 'assets' / 'css'
STYLES = CSS / 'styles.css'
SHELL = CSS / 'pages' / 'shell.css'
CMS = CSS / 'pages' / 'cms.css'
MAIN_JS = ROOT / 'public' / 'assets' / 'js' / 'main.js'
LONG_TITLE = 'Season Kickoff Planning Night for Bay Area Teams, Mentors, and New Volunteers 2027'   # 82 characters
# RC2-05: the laptop layouts of the footer, narrowest first, and the class that gives the link row its own line
FOOTER_STACK_LAYOUTS = [('(min-width: 1200px) and (max-width: 1279.98px)', 'footer-row-stack-1200'),
                        ('(min-width: 1280px) and (max-width: 1439.98px)', 'footer-row-stack-1280'),
                        ('(min-width: 1440px) and (max-width: 1599.98px)', 'footer-row-stack-1440'),
                        ('(min-width: 1600px) and (max-width: 1919.98px)', 'footer-row-stack-1600'),
                        ('(min-width: 1920px) and (max-width: 2399.98px)', 'footer-row-stack-1920'),
                        ('(min-width: 2400px)', 'footer-row-stack-2400')]


def _css(path: Path) -> str:
    return re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)


def _media(css: str, query: str) -> str:
    """The bodies of every top-level @media block whose query is exactly `query`, joined."""
    out = []
    for m in re.finditer(r'@media ' + re.escape(query) + r' \{', css):
        depth, i = 1, m.end()
        while depth and i < len(css):
            depth += {'{': 1, '}': -1}.get(css[i], 0)
            i += 1
        out.append(css[m.end():i - 1])
    assert out, f'no @media {query} block'
    return '\n'.join(out)


def _add_page(app, title, slug, footer=True, sort=1, body='<p>One paragraph.</p>'):
    from app import cms_store, db
    with app.app_context():
        uid = db.scalar('SELECT id FROM users ORDER BY id LIMIT 1')
        cms_store.create_page({'title': title, 'slug': slug, 'summary': 'A staff-made page.', 'body': body,
                               'published': 'on', 'show_in_footer': 'on' if footer else '', 'sort': str(sort)}, None, uid)


def _footer_items(html: str) -> list[tuple[str, str]]:
    """(class, words) of every plain link in the footer link row, in order."""
    row = html.split('<nav class="footer-links"', 1)[1].split('</nav>', 1)[0]
    items = re.findall(r'<li(?: class="([^"]*)")?>\s*<a\b[^>]*>(.*?)</a>', row, flags=re.S)
    return [(cls, ' '.join(re.sub(r'<svg\b.*?</svg>|<[^>]+>', ' ', inner, flags=re.S).split())) for cls, inner in items]


# ------------------------------------------------------------------------------------------ RC1-10: footer
def test_default_footer_links_carry_no_layout_class(client):
    items = _footer_items(client.get('/calendar').get_data(as_text=True))
    assert [w for _, w in items] == ['Contact Us', 'Privacy Policy', 'Accessibility', 'Staff Sign-In']
    assert all(cls == '' for cls, _ in items), 'four short links sit two and two: nothing to mark'


def test_long_footer_link_takes_its_own_row_and_no_short_link_is_stranded(app):
    _add_page(app, LONG_TITLE, 'long-title', sort=1)
    visitor = app.test_client()
    items = _footer_items(visitor.get('/calendar').get_data(as_text=True))
    assert items[-1] == ('footer-links-wide', LONG_TITLE)
    assert [cls for cls, _ in items[:-1]] == ['', '', '', ''], 'four short links before it still pair up'
    # signed in, the Staff Sign-In link is gone: Accessibility would sit alone beside an empty cell, so it is centered
    staff = admin_client(app)
    items = _footer_items(staff.get('/calendar').get_data(as_text=True))
    assert items == [('', 'Contact Us'), ('', 'Privacy Policy'), ('footer-links-lone', 'Accessibility'),
                     ('footer-links-wide', LONG_TITLE)]
    # a short page after the long one starts a new row, alone: it is centered too
    _add_page(app, 'Travel Notes', 'travel-notes', sort=2)
    items = _footer_items(visitor.get('/calendar').get_data(as_text=True))
    assert items[-2:] == [('footer-links-wide', LONG_TITLE), ('footer-links-lone', 'Travel Notes')]
    assert [cls for cls, _ in items[:4]] == ['', '', '', '']


def test_an_odd_number_of_short_footer_links_centers_the_last(app):
    _add_page(app, 'Travel Notes', 'travel-notes')
    items = _footer_items(app.test_client().get('/calendar').get_data(as_text=True))
    assert [cls for cls, _ in items] == ['', '', '', '', 'footer-links-lone'] and items[-1][1] == 'Travel Notes'
    # a reworded label of 17 characters or more counts as long, like a page title
    from app import cms_store
    with app.app_context():
        cms_store.save_block('layout_footer_privacy', 'Privacy Policy and Your Data', None)
    items = _footer_items(app.test_client().get('/calendar').get_data(as_text=True))
    assert items[:3] == [('footer-links-lone', 'Contact Us'), ('footer-links-wide', 'Privacy Policy and Your Data'),
                         ('', 'Accessibility')]


def test_footer_wide_and_lone_links_are_laid_out_by_the_stylesheet():
    css = _css(SHELL)
    assert '.footer-links a > .icon { flex: none; }' in css, 'the icon never shrinks beside wrapped words'
    wide = re.search(r'^\.footer-links li\.footer-links-wide > a \{([^}]*)\}', css, flags=re.M).group(1)
    assert 'display: block' in wide and 'text-align: center' in wide and 'text-wrap: balance' in wide
    assert '.footer-links li.footer-links-wide > a > .icon { display: inline-block;' in css, 'the icon leads the first line'
    phones = _media(css, '(max-width: 699.98px)')
    assert ('.footer-links li.footer-email, .footer-links li.footer-links-wide, .footer-links li.footer-links-lone '
            '{ grid-column: 1 / -1; justify-self: center; }') in phones
    assert 'grid-template-columns: repeat(2, minmax(0, max-content))' in phones
    assert 'nth-child(odd)' not in phones, 'the template marks the rows now; no rule guesses from the count'
    # Laptops and up. This used to assert that any long link gives the link row a full line at every width from
    # 1200px. RC2-05 changed that on purpose: a 17 character link is long for half a phone row, not for a 1440px
    # screen, so the row takes its own line only in the layouts the template marks (footer-row-stack-<width>);
    # see test_footer_row_with_a_long_link_stacks_only_where_it_does_not_fit. The selector still outranks the
    # one-row layouts (with and without a join button).
    assert 'li.footer-links-wide) { grid-template-columns' not in css, 'no rule drops the row for every long link'
    for query, cls in FOOTER_STACK_LAYOUTS:
        block = _media(css, query)
        sel = f'.site-footer .footer-inner:has(.footer-links > .{cls})'
        assert sel + ' { grid-template-columns: auto minmax(0, 1fr); }' in block, query
        assert sel + ' > .footer-links { grid-column: 1 / -1; grid-row: 2; }' in block, query
    template = (ROOT / 'app' / 'templates' / 'partials' / 'footer.html').read_text(encoding='utf-8')
    for cls in ('footer-links-wide', 'footer-links-lone'):
        assert cls in template


# -------------------------------------------------------------------------------------- RC1-09: custom pages
def test_custom_page_container_hugs_the_text_and_the_rail():
    css = _css(CMS)
    desktop = _media(css, '(min-width: 1100px)')
    assert '--custom-rail: clamp(300px, 24vw, 380px)' in desktop, 'the rail width of .with-aside'
    assert '--custom-gap: clamp(var(--space-6), 4vw, var(--space-8))' in desktop
    assert ('width: min(100% - 2 * var(--gutter), var(--container), calc(var(--measure) + var(--custom-gap) + '
            'var(--custom-rail)));') in desktop
    assert '.custom-page-container > .custom-page-prose { margin-inline: auto; }' in desktop
    assert '@media (min-width: 1920px) { .custom-page-container { --custom-rail: clamp(380px, 22vw, 480px); } }' in css
    # the rail widths repeat the shared layout's, so the container and the grid inside it agree
    styles = _css(STYLES)
    assert 'minmax(0, calc(var(--measure) + 2ch)) clamp(300px, 24vw, 380px)' in styles
    assert 'minmax(0, calc(var(--measure) + 2ch)) clamp(380px, 22vw, 480px)' in styles
    # replaced by the tile rules (tests/test_fluid_tiles.py, R3): running text wraps greedily, no balance on paragraphs
    assert '.custom-page-prose :is(p, li)' not in css


def test_long_custom_page_title_steps_down(app):
    css = _css(CMS)
    assert '.custom-page-head h1 { text-wrap: balance; }' in css
    assert '.custom-page-head .custom-page-title--long { font-size: clamp(1.875rem, 1.35rem + 2.1vw, 3.75rem); }' in css
    assert '.custom-page-head .custom-page-title--xlong { font-size: var(--fs-h2);' in css
    assert '.custom-page-head .page-head-inner:has(.custom-page-title) { grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr); }' in css
    _add_page(app, LONG_TITLE, 'long-title', footer=False)
    _add_page(app, 'How WRRF Supports New Robotics Teams', 'medium-title', footer=False)      # 36 characters
    _add_page(app, 'Travel Notes', 'travel-notes', footer=False)
    c = app.test_client()
    assert f'<h1 class="custom-page-title custom-page-title--xlong">{LONG_TITLE}</h1>' in c.get('/p/long-title').get_data(as_text=True)
    assert ('<h1 class="custom-page-title custom-page-title--long">How WRRF Supports New Robotics Teams</h1>'
            in c.get('/p/medium-title').get_data(as_text=True))
    assert '<h1>Travel Notes</h1>' in c.get('/p/travel-notes').get_data(as_text=True)


# ------------------------------------------------------------------------------------ RC1-13: search overlay
def test_search_count_line_is_for_screen_readers_on_touch_screens():
    css = _css(STYLES)
    touch = _media(css, '(hover: none) and (pointer: coarse)')
    rule = re.search(r'\.search-status\.is-count \{([^}]*)\}', touch).group(1)
    for part in ('position: absolute', 'width: 1px', 'height: 1px', 'overflow: hidden', 'clip-path: inset(50%)'):
        assert part in rule, part
    assert 'display: none' not in rule and 'visibility' not in rule, 'screen readers still hear the live region'
    # the key hints go too on a touch screen of any width, and that rule comes after the one that shows them
    assert '.search-keys { display: none; }' in touch
    assert css.index('.search-keys { display: flex;') < css.rindex('@media (hover: none) and (pointer: coarse)')
    js = MAIN_JS.read_text(encoding='utf-8')
    assert "status.classList.toggle('is-count', !!isCount);" in js
    assert "setStatus(fill(txt('count') || '{count}', { count: options.length }), false, true);" in js
    assert len(re.findall(r'\bsetStatus\([^;]*, (?:true|false), true\);', js)) == 1, 'only the count line is marked'
    overlay = (ROOT / 'app' / 'templates' / 'partials' / 'search-overlay.html').read_text(encoding='utf-8')
    assert 'data-search-status role="status" aria-live="polite"' in overlay


# ---------------------------------------------------------------------------------- RC1-14: sub-brand strip
def test_subbrand_strip_starts_on_a_whole_label():
    css = _css(STYLES)
    strip = _media(css, '(max-width: 899.98px)')
    ul = re.search(r'\.subbrand-nav ul \{ --strip-fade: var\(--space-5\);([^}]*)\}', strip).group(1)
    assert 'scroll-padding-inline: var(--strip-fade) var(--gutter)' in ul and 'scroll-snap-type: x proximity' in ul
    assert '.subbrand-nav li { scroll-snap-align: start; flex: none; }' in strip
    assert 'scroll-snap-align: center' not in strip, 'centered snapping parked the strip mid-label'
    assert 'var(--ink) var(--fade-start, var(--strip-fade))' in strip, 'the fade is as long as the snap line is deep'
    assert '[data-at-start] { --fade-start: 0px; }' in css, 'no fade over the first tab at rest'
    js = MAIN_JS.read_text(encoding='utf-8')
    fn = js.split('function centreInStrip(link, smooth) {', 1)[1].split('\n  }', 1)[0]
    assert 'cs.scrollPaddingLeft' in fn, 'the script reads the same line the snap uses'
    assert 'Array.prototype.forEach.call(strip.children' in fn and 'best = pos' in fn
    assert 'linkStart < pos + pad - 1 || linkEnd > pos + sr.width - end' in fn, 'the current tab stays whole and clear of the end fade'


# ================================================================================ second recheck (RC2), round 2
def _footer_stack(html: str) -> list[str]:
    """The layout classes on the list of the footer link row (footer-row-stack-<width>), in order."""
    row = html.split('<nav class="footer-links"', 1)[1].split('</nav>', 1)[0]
    m = re.search(r'<ul(?: class="([^"]*)")?>', row)
    return (m.group(1) or '').split()


ALL_STACKS = [cls for _, cls in FOOTER_STACK_LAYOUTS]
SECTIONS = '<h2>First Part</h2><p>One paragraph.</p><h2>Second Part</h2><p>Another paragraph.</p>'


# ------------------------------------------------------------------------------------------ RC2-05: footer
def test_default_footer_row_is_never_estimated(client):
    assert _footer_stack(client.get('/calendar').get_data(as_text=True)) == []


def test_footer_row_with_a_long_link_stacks_only_where_it_does_not_fit(app):
    """One page titled "Sponsor Thank-You" (17 characters) is long for half a phone row, so it keeps the phone class,
    but with no join button the five links fit beside the logo and the icons from 1440px (measured: 666px of links in
    875px of room). Below 1440px the estimate, like the rule that counts five links, gives the row its own line."""
    _add_page(app, 'Sponsor Thank-You', 'sponsor-thank-you')
    html = app.test_client().get('/calendar').get_data(as_text=True)
    assert _footer_items(html)[-1] == ('footer-links-wide', 'Sponsor Thank-You'), 'the phone rule is unchanged'
    assert _footer_stack(html) == ALL_STACKS[:2], 'own line at 1200 and 1280px only; one line from 1440px'
    # an 82 character title needs about 1650px with the logo and the icons: one line only in the widest layout
    _add_page(app, LONG_TITLE, 'long-title', sort=2)
    from app import db
    with app.app_context():
        db.run("UPDATE pages SET show_in_footer = 0 WHERE slug = 'sponsor-thank-you'")
    assert _footer_stack(app.test_client().get('/calendar').get_data(as_text=True)) == ALL_STACKS[:5]


def test_footer_row_estimate_counts_the_join_button(app):
    """With a mailing list the join button takes about 200px of the row, so the same five links need 1600px."""
    from conftest import add_mailing_list
    _add_page(app, 'Sponsor Thank-You', 'sponsor-thank-you')
    add_mailing_list(app)
    html = app.test_client().get('/calendar').get_data(as_text=True)
    assert 'footer-join' in html
    assert _footer_stack(html) == ALL_STACKS[:3], 'measured at 1440px: 666px of links in 673px of room, too tight'


def test_footer_row_estimate_covers_a_reworded_label(app):
    """A reworded default label is estimated like a page title."""
    from app import cms_store
    with app.app_context():
        cms_store.save_block('layout_footer_privacy', 'Privacy Policy and Your Data', None)
    html = app.test_client().get('/calendar').get_data(as_text=True)
    assert ('footer-links-wide', 'Privacy Policy and Your Data') in _footer_items(html)
    assert _footer_stack(html) == [], 'four links with one of 28 characters fit beside the logo from 1200px'


def test_footer_stack_classes_are_named_in_the_template_and_ordered():
    template = (ROOT / 'app' / 'templates' / 'partials' / 'footer.html').read_text(encoding='utf-8')
    at = [template.index(f"'{cls}'") for cls in ALL_STACKS]
    assert at == sorted(at), 'narrowest layout first: a row that fits in one layout fits in every wider one'
    assert '<ul{% if _stack %} class="{{ _stack|join(\' \') }}"{% endif %}>' in template
    assert '{%- if _fit.wide and not minimal -%}' in template, 'only a row with a long link is estimated'


# -------------------------------------------------------------------------------------- RC2-02, 03, 04: custom pages
def test_custom_page_head_sits_in_the_standard_container(app):
    _add_page(app, 'Travel Notes', 'travel-notes', footer=False, body=SECTIONS)
    html = app.test_client().get('/p/travel-notes').get_data(as_text=True)
    head = html.split('<section class="page-head custom-page-head', 1)[1].split('</section>', 1)[0]
    assert '<div class="container page-head-inner">' in head, 'breadcrumb and title start under the header logo'
    assert 'custom-page-container' not in head
    text = html.split('custom-page-body">', 1)[1].split('</section>', 1)[0]
    assert '<div class="container custom-page-container">' in text, 'only the text and its rail are narrow'
    # the Privacy Policy is built the same way: a full head over a narrower body
    privacy = app.test_client().get('/privacy').get_data(as_text=True)
    assert '<div class="container page-head-inner">' in privacy.split('privacy-head', 1)[1].split('</section>', 1)[0]


def test_custom_page_draft_note_lines_up_with_the_head(app):
    from app import cms_store, db
    with app.app_context():
        uid = db.scalar('SELECT id FROM users ORDER BY id LIMIT 1')
        cms_store.create_page({'title': 'Draft Notes', 'slug': 'draft-notes', 'summary': 'A staff-made page.',
                               'body': '<p>One paragraph.</p>', 'sort': '1'}, None, uid)
    html = admin_client(app).get('/p/draft-notes').get_data(as_text=True)
    note = html.split('band--gold-tint band--tight custom-page-draft" role="status">', 1)[1].split('</div>', 1)[0]
    assert '<div class="container">' in note and 'custom-page-container' not in note
    # where the notice wraps, its lines break evenly and "Edit this page" stays whole (it left "page" alone at 390px)
    assert '<a class="custom-page-draft-edit" href="/staff/pages/' in note
    css = _css(CMS)
    assert '.custom-page-draft p { text-wrap: balance; }' in css and '.custom-page-draft-edit { white-space: nowrap; }' in css


def test_custom_page_rail_with_only_a_contents_list_is_as_wide_as_the_list():
    desktop = _media(_css(CMS), '(min-width: 1100px)')
    assert '.custom-page-container:has(.with-aside-side > .toc:only-child) { --custom-rail: 18rem; }' in desktop
    assert ('.custom-page-container .with-aside:has(> .with-aside-side > .toc:only-child) '
            '{ grid-template-columns: minmax(0, calc(var(--measure) + 2ch)) var(--custom-rail); }') in desktop
    # 18rem is the width the shared layout gives the list inside its rail
    assert 'inline-size: min(100%, 18rem)' in _css(STYLES)
    # RC2-03: pretty left a short last line at four widths, so every width keeps the even break
    assert 'text-wrap: pretty' not in _css(CMS)


def test_closing_band_is_one_band_on_custom_pages_and_privacy(app):
    _add_page(app, 'Travel Notes', 'travel-notes', footer=False, body=SECTIONS)
    c = app.test_client()
    custom = c.get('/p/travel-notes').get_data(as_text=True)
    privacy = c.get('/privacy').get_data(as_text=True)
    band = 'band band--lavender band--art band--art-network band--art-sides'
    assert f'<section class="{band} custom-page-cta">' in custom
    assert f'<section class="{band} privacy-cta">' in privacy
    assert '<h2>Questions about this page?</h2>' in custom.split('custom-page-cta">', 1)[1], 'an upright green h2'
    assert re.search(r'<h2>[^<]+</h2>', privacy.split('privacy-cta">', 1)[1].split('</section>', 1)[0])
    cms, priv = _css(CMS), _css(CSS / 'pages' / 'privacy.css')
    assert ('.custom-page-cta-inner, .custom-page-cta-card { display: grid; justify-items: center; gap: var(--space-3); '
            'text-align: center; }') in cms
    assert '.privacy-cta-inner { display: grid; justify-items: center; gap: var(--space-3); text-align: center; }' in priv
    assert '.custom-page-cta-actions { justify-content: center; margin-top: var(--space-3); }' in cms
    assert '.privacy-cta-actions { justify-content: center; margin-top: var(--space-3); }' in priv, 'button 24px under the line'
    assert '.privacy-cta-inner p { max-width: 60ch; text-wrap: balance; }' in priv


def test_closing_action_in_the_aside_keeps_card_type_and_follows_the_text_when_stacked(app):
    _add_page(app, 'Travel Notes', 'travel-notes', footer=False)        # no sections, no other page: the action sits beside the text
    html = app.test_client().get('/p/travel-notes').get_data(as_text=True)
    card = html.split('custom-page-cta-card">', 1)[1].split('</aside>', 1)[0]
    assert '<h2 class="h3">Questions about this page?</h2>' in card, 'a 48px heading does not fit a 300px card'
    assert ('@media (max-width: 1099.98px) { .custom-page-body .with-aside-side:has(> .custom-page-cta-card:only-child) '
            '{ order: 0; } }') in _css(CMS), 'below 1100px the aside stacks first; the closing action stays last'


# ------------------------------------------------------------------------------------------ RC2-08: staff bar
def test_staff_bar_links_break_two_and_two_on_phones(app):
    css = _css(STYLES)
    phones = _media(css, '(max-width: 479.98px)')
    assert '.staffbar-links:has(> :nth-child(4))::before { content: ""; flex: 0 0 100%; }' in phones
    assert '.staffbar-links:has(> :nth-child(4)) > :nth-child(-n+2) { order: -1; }' in phones
    wider = _media(css, '(min-width: 480px) and (max-width: 599.98px)')
    assert '.staffbar-links:has(> :nth-child(5))::before { content: ""; flex: 0 0 100%; }' in wider
    assert '.staffbar-links:has(> :nth-child(5)) > :nth-child(-n+2) { order: -1; }' in wider
    assert re.search(r'^\.staffbar-links \{[^}]*flex-wrap: wrap;[^}]*margin: 0 -8px; \}', css, flags=re.M)
    # the counts the rules rely on: four links on a public page, five on Board and Interns, three on a staff page
    staff = admin_client(app)

    def links(path):
        bar = staff.get(path).get_data(as_text=True).split('<div class="staffbar-links">', 1)[1].split('<header', 1)[0]
        return len(re.findall(r'<a\b', bar)) + bar.count('<form ')

    assert links('/calendar') == 4 and links('/board') == 5 and links('/staff') == 3


# ---------------------------------------------------------------------------------------- RC2-11: error pages
def test_last_band_of_an_error_page_fills_main(client):
    css = _css(CMS)
    assert 'main:has(> .error-head) { display: flex; flex-direction: column; }' in css
    assert 'main:has(> .error-head) > :last-child { flex: 1 0 auto; }' in css
    assert 'main { display: block; flex: 1 0 auto; }' in _css(STYLES), 'main takes the height above the footer'
    html = client.get('/no-such-page').get_data(as_text=True)
    main = html.split('<main', 1)[1].split('</main>', 1)[0]
    assert 'css/pages/cms.css' in html and '<section class="page-head page-head--night error-head">' in main
    assert main.rstrip().endswith('</section>')
    assert main.rfind('<section class="band band--fog error-help">') > main.rfind('error-search-band'), 'the fog band is last'


# ------------------------------------------------------------------------------------ RC2-13: sign-up empty state
def test_join_page_empty_state_keeps_the_button_clear_of_the_sentence():
    css = _css(CSS / 'pages' / 'collateral.css')
    assert '.lists-empty { text-align: center; row-gap: var(--space-5); }' in css, '24px where the button wraps under the text'
    phones = _media(css, '(max-width: 519.98px)')
    assert '.lists-empty { justify-content: center; }' in phones and '.lists-empty .btn { margin-inline: 0; }' in phones
    template = (ROOT / 'app' / 'templates' / 'pages' / 'lists-join.html').read_text(encoding='utf-8')
    assert '<div class="empty lists-empty">' in template


# ------------------------------------------------------------------------ found while reading the pages: the aside
def test_custom_page_aside_lists_keep_their_items_apart():
    """"More From WRRF" stacked its page titles with no gap, so a title that wrapped ran into the next; and beside
    that taller card the contents list spread its lines over the stretched height at tablet widths."""
    css = _css(CMS)
    assert '.custom-page-body .link-list { display: grid; gap: var(--space-3); }' in css
    # the card is a tile: a long title fills its line and wraps at the card's edge (tile rule R3), so no balance rule
    assert '.custom-page-body .link-list .link-arrow' not in css
    stacked = _media(css, '(max-width: 1099.98px)')
    assert ('.custom-page-toc { display: flex; flex-wrap: wrap; align-items: center; align-content: start; '
            'gap: var(--space-1) var(--space-2); }') in stacked
