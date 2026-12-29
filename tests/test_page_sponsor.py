"""Sponsor WRRF (/contact/sponsor): research items F1 to F5 and G2.

What this file holds the page to:
* the page exists under Contact, in the menu (Contact > Sponsor WRRF), the sitemap and site search;
* the cost tiles, the proposed levels and the cited outcome line are hidden-until-ready: visitors never see them while
  their toggles are off (the defaults), signed-in staff see each with a preview note, and switching a toggle on shows it;
* the sponsor commitments live in one place and the EIN is the Global Tax ID block, never retyped;
* the Contact page's sponsorship band is one line and a button to this page;
* brand and copy rules: no dashes, Oxford commas in the defaults, no inline handlers, word budget, visuals, headings.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from cms_support import admin_client  # noqa: E402
from page_support import (check_images, main_html, no_inline_handlers, save_block, visible_text,  # noqa: E402
                          visual_count, word_count)

ROOT = Path(__file__).resolve().parent.parent
URL = '/contact/sponsor'


def _get(client, path=URL):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


# ------------------------------------------------------------------ the page and where it is linked from
def test_page_renders_with_its_own_title_and_crumbs(client):
    html = _get(client)
    body = main_html(html)
    assert re.findall(r'<h1\b[^>]*>(.*?)</h1>', body) == ['Sponsor WRRF']
    assert '<title>Sponsor WRRF' in html
    assert 'sponsor.css' in html
    crumbs = body[body.index('class="breadcrumb"'):body.index('</nav>')]
    assert 'href="/contact"' in crumbs and 'aria-current="page"' in crumbs
    # 'promise' (the sponsor commitments) is hidden until the Board adopts the draft Prospectus (verifier item M1)
    for anchor in ('ways', 'talk'):
        assert f'id="{anchor}"' in body, anchor


def test_contact_menu_points_here_and_the_contact_band_is_one_line_and_a_button(client):
    from app import content
    rows = [r for r in content.LISTS['layout_nav'] if r['label'] == 'Sponsor WRRF']
    assert len(rows) == 1 and rows[0]['url'] == URL and rows[0]['sub'] == 'on'
    body = main_html(_get(client, '/contact'))
    band = body[body.index('id="sponsor"'):body.index('</section>', body.index('id="sponsor"'))]
    assert len(re.findall(r'<p\b', band)) == 1 and len(re.findall(r'class="btn\b', band)) == 1
    assert 'href="/contact/sponsor"' in band
    assert 'contact-way' not in band and 'contact-taxid' not in band


def test_listed_in_sitemap_and_found_by_search(client):
    from app.routes.resources import PUBLIC_PATHS
    from app.search import KEY_PAGES, PAGE_TITLES, URL_SLUGS
    assert URL in PUBLIC_PATHS and PAGE_TITLES[URL] == 'Sponsor WRRF' and URL_SLUGS[URL] == 'sponsor'
    assert ('sponsor', URL) in KEY_PAGES
    assert f'{URL}</loc>' in client.get('/sitemap.xml').get_data(as_text=True)
    r = client.get('/search/suggest', query_string={'q': 'matching gifts'})
    assert URL in [x['url'].split('#')[0].split('?')[0].replace('http://localhost', '') for x in r.get_json()['results']]


# ------------------------------------------------------------------ hidden until ready
HIDDEN = {
    'sponsor_costs_show': ('id="funds"', '$20 to $60'),
    'sponsor_commitments_show': ('id="promise"', 'An impact report within 60 days'),
    'sponsor_levels_show': ('id="levels"', 'Proposed levels, pending Board approval'),
    'sponsor_why_show': ('id="why"', '83%'),
}


def test_hidden_sections_default_off_and_are_labelled_publish():
    from app import content
    for key in HIDDEN:
        b = content.BY_KEY[key]
        assert b['type'] == 'toggle' and b['value'] == 'off' and b['label'].startswith('Publish'), key


def test_visitors_never_see_proposed_values(client):
    body = main_html(_get(client))
    text = visible_text(body)
    for key, (anchor, sample) in HIDDEN.items():
        assert anchor not in body and sample not in text, key
    for word in ('Presenting', '$5,000', '$25 to $75', '$20 to $60', 'Brandeis', 'Preview for staff',
                 'within 60 days', 'Unsupervised access', 'agreed surfaces'):
        assert word not in text, word


def test_staff_preview_hidden_sections_with_a_note(app):
    admin = admin_client(app)
    body = main_html(_get(admin))
    for key, (anchor, sample) in HIDDEN.items():
        assert anchor in body, key
        section = body[body.index(anchor):body.index('</section>', body.index(anchor))]
        assert 'sponsor-preview' in section and sample in section, key
    assert 'Proposed levels, pending Board approval' in body


@pytest.mark.parametrize('key', sorted(HIDDEN))
def test_switching_a_toggle_on_publishes_that_section_only(app, key):
    admin = admin_client(app)
    save_block(admin, key, 'on', 'Contact')
    body = main_html(_get(app.test_client()))
    anchor, sample = HIDDEN[key]
    assert anchor in body and sample in visible_text(body)
    section = body[body.index(anchor):body.index('</section>', body.index(anchor))]
    assert 'sponsor-preview' not in section
    for other, (a, _s) in HIDDEN.items():
        if other != key:
            assert a not in body, other


def test_cost_tiles_carry_an_as_of_and_never_the_staff_source(app):
    admin = admin_client(app)
    save_block(admin, 'sponsor_costs_show', 'on', 'Contact')
    body = main_html(_get(app.test_client()))
    funds = body[body.index('id="funds"'):body.index('</section>', body.index('id="funds"'))]
    # three tiles: the team grant tile waits for the team grants switch (grants_show, off)
    assert len(re.findall(r'class="stat[ "]', funds)) == 3 and funds.count('as of August 2026') == 3
    assert 'Prospectus' not in funds and 'data-count-to' not in funds   # ranges never count up
    assert 'A team grant' not in funds and 'grants_show' not in funds


def test_team_grant_tile_and_level_wait_for_the_grants_switch(app):
    """Team grants are a proposal behind grants_show (owner): a tile or level about them shows only once it is on."""
    admin = admin_client(app)
    save_block(admin, 'sponsor_costs_show', 'on', 'Contact')
    save_block(admin, 'sponsor_levels_show', 'on', 'Contact')
    body = main_html(_get(app.test_client()))
    assert '$150 to $500' not in body and '>Team Grant<' not in body
    save_block(admin, 'grants_show', 'on', 'Resources')
    body = main_html(_get(app.test_client()))
    assert '$150 to $500' in body and '>Team Grant<' in body


def test_levels_table_stacks_on_phones_and_has_headers(app):
    admin = admin_client(app)
    save_block(admin, 'sponsor_levels_show', 'on', 'Contact')
    body = main_html(_get(app.test_client()))
    table = body[body.index('<table'):body.index('</table>')]
    # five rows: the Team Grant level waits for grants_show (test above)
    assert 'data-stack' in table and table.count('scope="col"') == 3 and table.count('scope="row"') == 5
    assert table.count('data-label=') == 15


# ------------------------------------------------------------------ single sources
def test_ein_comes_from_the_tax_id_block(app):
    from app import cms_store, content
    assert not any('57-1167186' in str(b['value']) for b in content.CONTENT_BLOCKS
                   if b['key'].startswith('sponsor_'))
    with app.app_context():
        cms_store.save_block('tax_id', '99-0000000', None)
    body = main_html(_get(app.test_client()))
    assert '99-0000000' in body and '57-1167186' not in body


def test_commitments_are_written_once(app):
    # hidden by default (draft Prospectus); once published they appear exactly once
    admin = admin_client(app)
    save_block(admin, 'sponsor_commitments_show', 'on', 'Contact')
    client = app.test_client()
    text = visible_text(main_html(_get(client)))
    for phrase in ('Your logo on agreed surfaces', 'An impact report within 60 days',
                   'Student, volunteer, or team contact data',
                   'Unsupervised access to minors without the same clearance every volunteer completes'):
        assert text.count(phrase) == 1, phrase
    # the Contact page links here instead of repeating them
    contact = visible_text(main_html(_get(client, '/contact')))
    assert 'agreed surfaces' not in contact and 'Unsupervised access' not in contact


def test_commitments_toggle_is_registered_and_drives_the_one_pager(app):
    """M1: the draft Prospectus commitments sit behind one switch, listed on the staff hidden-features panel and
    followed by the printable sponsor one-pager."""
    from app import content
    from app.hidden_features import KEYS
    b = content.BY_KEY['sponsor_commitments_show']
    assert b['type'] == 'toggle' and b['value'] == 'off' and b['page'] == 'Contact'
    assert b['label'] == 'Publish sponsor commitments (draft Prospectus, needs Board approval)'
    assert 'Board' in (b['hint'] or '') and 'one-pager' in (b['hint'] or '')
    assert 'sponsor_commitments_show' in KEYS
    for key in ('sponsor_get', 'sponsor_never', 'sponsor_promise_title'):   # the editable blocks stay
        assert key in content.BY_KEY, key
    admin = admin_client(app)
    save_block(admin, 'flyer_open', 'on', 'Volunteer')
    sheet = main_html(_get(app.test_client(), '/sponsor/one-pager'))
    assert 'within 60 days' not in sheet and 'Unsupervised access' not in sheet
    save_block(admin, 'sponsor_commitments_show', 'on', 'Contact')
    sheet = main_html(_get(app.test_client(), '/sponsor/one-pager'))
    assert 'within 60 days' in sheet and 'Unsupervised access' in sheet


# ------------------------------------------------------------------ no screening claim (verifier item B3)
# Owner (2026-11-11): all WRRF volunteers follow AB 506; adults already complete it for FIRST, so WRRF does NOT cover
# expenses or training. No sponsor, donate, or contact line may say gifts or sponsors pay for screening.
CLAIM = re.compile(r'screened adult|volunteer screening|background (?:screening|check)|live scan|fingerprint|'
                   r'(?:fund|funds|pay|pays|buy|buys|cover|covers)\b[^.]{0,60}\bscreen', re.I)
CLAIM_KEYS = ('sponsor_', 'donate_', 'contact_sponsor', 'meta_sponsor', 'meta_donate', 'onepager_', 'staff_donate')


def _strings(value):
    if isinstance(value, list):
        return [str(v) for row in value for k, v in row.items() if k not in ('source', 'feature_key')]
    return [str(value)]


def test_no_default_says_gifts_pay_for_screening():
    from app import content
    for b in content.CONTENT_BLOCKS:
        if b['key'].startswith(CLAIM_KEYS) and b['type'] != 'toggle':
            for s in _strings(b['value']):
                assert not CLAIM.search(s), (b['key'], s)
                if b['key'].startswith(('sponsor_', 'donate_', 'contact_sponsor')):
                    assert 'screen' not in s.lower(), (b['key'], s)
    # and the retired claims are superseded, so rows staff never reworded upgrade at boot
    for key in ('sponsor_summary', 'contact_sponsor_text', 'sponsor_funds', 'sponsor_ways', 'sponsor_never'):
        assert any(CLAIM.search(v) or 'screening' in v for v in content.SUPERSEDED[key]), key


def test_no_page_or_email_template_says_gifts_pay_for_screening(app):
    from app import cms_store
    admin = admin_client(app)
    for key in ('sponsor_costs_show', 'sponsor_commitments_show', 'sponsor_levels_show', 'sponsor_why_show',
                'donate_open', 'flyer_open', 'grants_show'):
        group = {'donate_open': 'Contact', 'flyer_open': 'Volunteer', 'grants_show': 'Resources'}.get(key, 'Contact')
        save_block(admin, key, 'on', group)
    with app.app_context():
        cms_store.save_block('donate_registry_confirmed', 'on', None)
    pages = ('/contact', URL, '/donate', '/sponsor/one-pager', '/contact?topic=sponsor')
    for c in (app.test_client(), admin):
        for path in pages:
            text = visible_text(main_html(_get(c, path)))
            assert not CLAIM.search(text), (path, CLAIM.search(text).group(0))
    for path in sorted((ROOT / 'app' / 'templates').rglob('*.*')):
        rel = path.relative_to(ROOT).as_posix()
        if 'email' in rel or 'mail' in path.name or rel.startswith(('app/templates/pages/sponsor', 'app/templates/pages/donate',
                                                                    'app/templates/pages/flyer-sponsor')):
            text = path.read_text(encoding='utf-8')
            assert not CLAIM.search(re.sub(r'\{#.*?#\}', '', text, flags=re.S)), rel


# ------------------------------------------------------------------ single source of the Registry lookup (L3)
def test_registry_lookup_is_written_once_and_used_on_donate(app):
    from app import cms_store, content
    assert 'donate_registry_url' not in content.BY_KEY
    rows = [r for r in content.LISTS['records_verify'] if 'Attorney General' in r['agency']]
    assert len(rows) == 1 and rows[0]['url'] == 'https://ca-rcf.evokeplatform.com/app/publicPortal/verification'
    every = ' '.join(str(b['value']) for b in content.CONTENT_BLOCKS)
    assert 'rct.doj.ca.gov' not in every and every.count('ca-rcf.evokeplatform.com') == 1
    admin = admin_client(app)
    save_block(admin, 'donate_open', 'on', 'Contact')
    with app.app_context():
        cms_store.save_block('donate_registry_confirmed', 'on', None)
    body = main_html(_get(app.test_client(), '/donate'))
    assert 'href="https://ca-rcf.evokeplatform.com/app/publicPortal/verification"' in body


def test_one_conversation_button(client):
    body = main_html(_get(client))
    assert body.count('href="/contact?topic=sponsor#message"') == 1
    assert 'mailto:' not in body   # addresses are proposals: the form is the dependable channel


def test_sponsor_logos_show_only_when_sponsors_exist(app):
    body = main_html(_get(app.test_client()))
    assert 'id="thanks"' not in body
    from app import db
    with app.app_context():
        db.run("INSERT INTO sponsors (name, kind, tier, section, url, active, sort, created_at) "
               "VALUES ('Acme Robotics', 'sponsor', '', 'general', '', 1, 1, '2026-11-01')")
    body = main_html(_get(app.test_client()))
    assert 'id="thanks"' in body and 'Acme Robotics' in body


def test_text_edits_show_on_the_page(app):
    admin = admin_client(app)
    save_block(admin, 'sponsor_summary', 'A new summary line.', 'Contact')
    assert 'A new summary line.' in main_html(_get(app.test_client()))


# ------------------------------------------------------------------ where a gift goes (quality pass, 2026-11-29)
def test_where_a_gift_goes_is_one_public_band_with_artwork(app):
    """The three things a gift pays for are said once, as icons beside brand artwork, right under the page head. The
    page head sentence no longer lists them, no row names a cost, and the band is editable."""
    body = main_html(_get(app.test_client()))
    assert body.index('id="uses"') < body.index('id="ways"')
    band = body[body.index('id="uses"'):body.index('</section>', body.index('id="uses"'))]
    assert re.findall(r'<strong>(.*?)</strong>', band) == ['The field', 'Insurance for school venues', 'Rides for students']
    assert band.count('class="icon-tile') == 3 and '/assets/img/art/card-10.svg' in band and '$' not in visible_text(band)
    head = visible_text(body[:body.index('id="uses"')])
    assert 'WRRF has no paid staff, so every gift goes to the events.' in head and 'rides for students' not in head.lower()
    from app import cms_store, content
    assert content.BY_KEY['sponsor_uses_image']['type'] == 'image' and 'sponsor_uses_image_alt' in content.BY_KEY
    assert any('rides for students' in v for v in content.SUPERSEDED['sponsor_summary'])    # the long sentence upgrades
    with app.app_context():
        cms_store.save_list('sponsor_uses', [{'icon': 'trophy', 'label': 'Awards'}], None)
    assert '<strong>Awards</strong>' in main_html(_get(app.test_client()))
    with app.app_context():
        cms_store.save_list('sponsor_uses', [], None)
    assert 'id="uses"' not in main_html(_get(app.test_client()))


def test_where_a_gift_goes_steps_aside_for_the_published_cost_tiles(app):
    """The hidden cost tiles name the same things with their costs: once they are published the band is not repeated."""
    admin = admin_client(app)
    save_block(admin, 'sponsor_costs_show', 'on', 'Contact')
    body = main_html(_get(app.test_client()))
    assert 'id="funds"' in body and 'id="uses"' not in body


def test_ways_to_give_are_compact_rows_where_one_card_fills_the_row():
    """Six tall centered cards made a long phone page. The row of cards is a query container: where two cards no
    longer fit, each way is a row with its icon beside the text. No viewport breakpoint lays the family out."""
    css = (ROOT / 'public/assets/css/pages/sponsor.css').read_text(encoding='utf-8')
    assert '.sponsor-ways-grid { container: sponsor-ways / inline-size; }' in css
    query = re.search(r'@container sponsor-ways \(width < calc\(64ch \+ 4 \* clamp\(18px, 1\.7vw, 30px\) \+ clamp\(14px, 1\.6vw, 28px\)\)\) \{(.*?)\n\}', css, re.S)
    assert query and 'grid-template-columns: auto minmax(0, 1fr)' in query.group(1)
    assert not re.search(r'@media[^{]*width[^{]*\{\s*\.sponsor-way(?![\w-])', css)


# ------------------------------------------------------------------ house rules
def test_word_budget_visuals_images_and_handlers(client):
    html = _get(client)
    assert word_count(html) < 350, word_count(html)
    assert visual_count(html) >= 2
    check_images(html)
    no_inline_handlers(html)


def test_headings_stay_in_order(app):
    for c in (app.test_client(), admin_client(app)):
        levels = [int(x) for x in re.findall(r'<h([1-6])\b', main_html(_get(c)))]
        prev = 1
        for lv in levels:
            assert lv <= prev + 1, levels
            prev = lv


def test_template_reads_only_declared_blocks():
    from page_support import undefined_blocks
    assert undefined_blocks('sponsor.html') == []


def test_files_pass_brand_and_copy_rules():
    from app.content import sponsor
    css = (ROOT / 'public/assets/css/pages/sponsor.css').read_text(encoding='utf-8')
    assert 'letter-spacing' not in css and not re.search(r'#[0-9a-fA-F]{3,8}\b', css) and not re.search(r'rgb\(\s*\d', css)
    for rel in ('app/templates/pages/sponsor.html', 'app/content/sponsor.py', 'app/routes/sponsor.py',
                'public/assets/css/pages/sponsor.css'):
        text = (ROOT / rel).read_text(encoding='utf-8')
        assert not re.search('[–—]|&mdash;|&ndash;', text), rel
        assert 'style="' not in text, rel
    texts = []
    for b in sponsor.BLOCKS:
        b = b if isinstance(b, dict) else dict(zip(('key', 'page', 'label', 'type', 'value'), b))
        if b['type'] == 'list':
            texts += [v for row in b['value'] for v in row.values()]
        else:
            texts.append(b['value'])
    for t in texts:
        # a list of three or more joined by "and" or "or" keeps the serial comma
        assert not re.search(r'\b\w+, [\w-]+(?: [\w-]+)? (?:and|or) \w+', t) or re.search(r', (?:and|or) ', t), t
        assert 'colour' not in t and 'organisation' not in t, t
    assert 'founded 2003' not in ' '.join(map(str, texts)).lower()
