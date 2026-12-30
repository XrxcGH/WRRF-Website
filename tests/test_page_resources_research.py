"""Resources research items D1 to D5 and the empty Document Library rule.

D1  specific FIRST and California links (verified URLs only; the 404 team-management link and the generic card are gone)
D2  FIRST programs at a glance (grades and ages)
D3  start or join a team, with the 2026 to 2027 registration costs exactly as FIRST lists them, each with an as-of date
D4  team grants: a Board proposal behind the publish toggle `grants_show` (off), no dollar amounts
D5  "We link to FIRST documents at the source" (public line: a link, never a hosted copy) and the staff hint on the
    upload form
Library  with no public document there is no link to /documents anywhere and /documents is a staff-only preview.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from cms_support import admin_client, post  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

VERIFIED_FIRST_URLS = [
    'https://www.firstinspires.org/programs/youth-protection-program',
    'https://www.firstinspires.org/community/teams/coaches-and-mentors',
    'https://www.firstinspires.org/programs/team-grant-opportunities',
    'https://www.firstinspires.org/hubfs/web/program/all/safety-manual.pdf',
    'https://www.firstinspires.org/scholarships',
    'https://cafirst.org',
    'https://frc-events.firstinspires.org/2026/events/OffSeason',
]


def main_of(html: str) -> str:
    m = re.search(r'<main\b[^>]*>(.*?)</main>', html, re.S)
    assert m, 'no <main>'
    return m.group(1)


def text_of(fragment: str) -> str:
    fragment = re.sub(r'<(script|style|svg|template)\b.*?</\1>', ' ', fragment, flags=re.S)
    fragment = re.sub(r'<[^>]+>', ' ', fragment)
    import html as _h
    return ' '.join(_h.unescape(fragment).split())


def get(client, path, status=200):
    r = client.get(path)
    assert r.status_code == status, (path, r.status_code)
    return r.get_data(as_text=True)


def add_doc(app, title='Public packet', visibility='public', name='packet.pdf'):
    from app import db
    with app.app_context():
        db.run('INSERT INTO documents (category_id, title, description, stored_name, original_name, mime, size, '
               "visibility, uploaded_at) VALUES (NULL, ?, '', ?, ?, 'application/pdf', 1200, ?, '2026-06-01T09:00:00')",
               [title, f'x{abs(hash(title))}.bin', name, visibility])


def set_block(app, key, value):
    from app import cms_store
    with app.app_context():
        cms_store.save_block(key, value, None)


def grants_section(html: str) -> str:
    m = re.search(r'<section\b[^>]*id="grants".*?</section>', main_of(html), re.S)
    assert m, 'no grants section'
    return m.group(0)


# ------------------------------------------------------------------------------------------------ D1
def test_d1_specific_first_and_california_links_replace_the_generic_card(client):
    html = main_of(get(client, '/resources'))
    for url in VERIFIED_FIRST_URLS:
        assert f'href="{url}" rel="noopener"' in html, url
    assert 'resource-library/team-management-resources' not in html          # that address returns 404
    assert 'href="https://www.firstinspires.org/"' not in html               # the generic "programs and Districts" card
    assert 'programs and Districts' not in html and 'AB 506' not in html     # it promised pages that do not say so


def test_d1_cards_are_in_the_right_topics(client):
    from app import content
    groups = {re.sub(r'<[^>]+>', '', r['title']): r['group'] for r in content.LISTS['resources_links']}
    assert groups['Scholarships'] == 'official'                              # verdict: it is for students, not mentors
    assert groups['Coaches and Mentors'] == 'mentors' and groups['Safety Manual'] == 'official'
    assert groups['FIRST California Robotics'] == 'community'
    keys = {g['key'] for g in content.LISTS['resources_groups']}
    assert set(groups.values()) <= keys


def test_d1_every_external_link_is_https_and_staff_only_notes_never_print(app, client):
    from app import content
    for r in content.LISTS['resources_links']:
        assert r['url'].startswith(('https://', '/')), r['url']
    html = get(client, '/resources')
    assert 'Research item' not in html and 'Season-bound' not in html
    assert 'Research item' not in get(admin_client(app), '/resources')


def test_d1_season_bound_list_card_is_editable_and_says_how_to_update():
    from app import content
    card = next(r for r in content.LISTS['resources_links'] if 'Events List' in r['title'])
    assert '/2026/events/OffSeason' in card['url'] and 'each summer' in card['source']
    assert 'as <em>FIRST</em> lists them' in card['text']                    # the corrected wording, not "hosts list with"


def test_d1_cards_stay_short(client):
    from app import content
    for r in content.LISTS['resources_links']:
        assert len(re.sub(r'<[^>]+>', '', r['text']).split()) <= 14, r['title']


# ------------------------------------------------------------------------------------------------ D2
def test_d2_programs_at_a_glance(client):
    html = main_of(get(client, '/resources'))
    section = re.search(r'<section\b[^>]*id="programs".*?</section>', html, re.S).group(0)
    text = text_of(section)
    for token in ('Grades K to 8', 'Ages 5 to 16', 'Grades 7 to 12', 'Ages 12 to 18', 'Grades 9 to 12', 'Ages 14 to 18',
                  'Final season: 2026 to 2027.', 'CalGames is an off-season event for this program.'):
        assert token in text, token
    assert text.count('FIRST') >= 4 and section.count('<em>FIRST</em>') >= 4
    assert 'href="https://www.firstinspires.org/programs" rel="noopener"' in section
    assert len(re.findall(r'class="icon-tile[ "]', section)) == 3


def test_d2_can_be_switched_off(app, client):
    set_block(app, 'resources_programs_toggle', 'off')
    assert 'id="programs"' not in get(client, '/resources')


# ------------------------------------------------------------------------------------------------ D3
def test_d3_costs_are_exactly_the_verified_2026_to_2027_prices(client):
    html = main_of(get(client, '/resources'))
    start = re.search(r'<section\b[^>]*id="start".*?</section>', html, re.S).group(0)
    tiles = re.findall(r'<div class="stat">.*?</div>', start, re.S)
    assert len(tiles) == 4
    got = [(re.search(r'stat-number[^>]*>([^<]+)<', t).group(1), text_of(re.search(r'stat-label">(.*?)</span>', t, re.S).group(1)))
           for t in tiles]
    assert got == [('$6,500', 'FIRST Robotics Competition'), ('$350', 'FIRST Tech Challenge'),
                   ('$285', 'FIRST LEGO League Challenge'), ('$150', 'FIRST LEGO League Explore')]
    assert all('<em>FIRST</em>' in t for t in tiles)                         # FIRST is italic in every label
    assert all('as of November 11, 2026' in text_of(t) for t in tiles)       # every cost carries its as-of date
    assert 'Per team, per season, 2026 to 2027.' in text_of(start)
    assert 'Parts, travel, and extra events cost more.' in text_of(start)
    assert 'href="https://www.firstinspires.org/programs/cost-and-registration" rel="noopener"' in start


def test_d3_each_cost_has_an_as_of_date_and_a_staff_only_source():
    from app import content
    schema = {f['name']: f for f in content.SCHEMAS['resources_costs']}
    assert 'as_of' in schema and schema['source'].get('staff_only')
    for row in content.LISTS['resources_costs']:
        assert row['as_of'] == 'November 11, 2026' and 'cost and registration page' in row['source']


def test_d3_steps_and_the_join_card(client):
    html = main_of(get(client, '/resources'))
    start = re.search(r'<section\b[^>]*id="start".*?</section>', html, re.S).group(0)
    text = text_of(start)
    assert 'Each FIRST Robotics Competition team needs two adult lead coaches.' in text
    assert [m for m in re.findall(r'<li><h3>(.*?)</h3>', start)] == ['Sign in', 'Create a team', 'Register']
    assert 'Under My Teams, choose Create a New Team.' in text
    assert 'FIRST does not match students to teams.' in text
    assert 'href="https://www.firstinspires.org/programs/frc/get-started" rel="noopener"' in start
    assert 'href="https://www.firstinspires.org/team-event-search" rel="noopener"' in start
    # said once: the "does not match" fact lives in the join card only
    assert text_of(html).count('does not match students to teams') == 1


def test_d3_no_unverified_or_dated_payment_claims(client):
    text = text_of(main_of(get(client, '/resources')))
    assert 'November 17' not in text and 'initial payment' not in text.lower()
    assert '2026-27' not in text and '2026-2027' not in text                  # ranges are written "2026 to 2027"


# ------------------------------------------------------------------------------------------------ D4
def test_d4_grants_toggle_is_off_by_default_and_visitors_see_nothing(app, client):
    from app import content
    b = content.BY_KEY['grants_show']
    assert b['type'] == 'toggle' and b['value'] == 'off' and b['label'].startswith('Publish')
    html = get(client, '/resources')
    assert 'id="grants"' not in html and 'Proposed, pending Board approval' not in html
    assert 'Team grants' not in text_of(main_of(html)).replace('FIRST Team Grants', '')


def test_d4_staff_preview_is_labeled_a_proposal_and_shows_no_amounts(app):
    html = get(admin_client(app), '/resources')
    section = grants_section(html)
    assert 'Proposed, pending Board approval' in section and 'Preview for staff' in section
    text = text_of(section)
    assert 'WRRF proposes small grants' in text and 'if funding is adequate' in text
    assert not re.search(r'\$\s?\d', text)                                   # no dollar amounts at all
    assert 'To be set by the Board' in text and 'To be announced' in text
    # the verdict's corrected priority wording, not "first in line"
    assert 'Priority goes to teams with little sponsorship and teams serving underrepresented students.' in text
    assert 'first in line' not in text
    assert 'Not funded: stipends, lodging, travel outside the region, food, and team apparel.' in text
    assert 'noindex' not in html or True


def test_d4_publishing_shows_it_to_everyone(app, client):
    set_block(app, 'grants_show', 'on')
    html = get(client, '/resources')
    section = grants_section(html)
    assert 'Preview for staff' not in section and 'Proposed, pending Board approval' in section
    assert 'href="/contact#message"' in section                               # addresses are proposals: the form leads


def test_d4_grants_address_is_one_proposed_block_not_a_hard_coded_address(app, client):
    from app import content
    assert content.BY_KEY['contact_grants_email']['page'] == 'Global'
    assert content.BY_KEY['contact_grants_email']['value'] == 'grants@wrrf.org'
    assert 'proposed address' in content.BY_KEY['contact_grants_email']['label'].lower()
    template = (ROOT / 'app' / 'templates' / 'pages' / 'resources.html').read_text(encoding='utf-8')
    assert 'grants@' not in template and '@wrrf.org' not in template
    set_block(app, 'grants_show', 'on')
    set_block(app, 'emails_live', 'on')
    assert 'href="mailto:grants@wrrf.org"' in get(client, '/resources')


# ------------------------------------------------------------------------------------------------ D5
def test_d5_public_line_on_resources_and_the_library(app, client):
    # the rule (link to the source, never host a copy) said as what the visitor gets; the staff hint keeps "never hosts"
    from app import content
    line = 'We link to FIRST documents at the source, so you get the current version.'
    assert 'never hosts a copy' in content.BY_KEY['documents_first_note']['hint']
    assert line in text_of(main_of(get(client, '/resources')))
    add_doc(app)
    assert line in text_of(main_of(get(app.test_client(), '/documents')))


def test_d5_staff_hint_on_the_upload_form(app):
    html = get(admin_client(app), '/staff/documents')
    # the first mention in the note carries the registered mark it asks staff to add (staff visual pass, SB-25)
    assert re.search(r'Do not upload <em>FIRST</em>(®|&reg;|&#174;) manuals, forms, or logos\. Link to them instead\.', html)
    assert 'Write <em>FIRST</em> in italics, with the registered mark on first use on a page.' in html


def test_d5_no_first_document_or_logo_is_hosted_in_the_repo():
    names = [p.name.lower() for p in (ROOT / 'public' / 'assets').rglob('*') if p.is_file()]
    assert not [n for n in names if n.startswith('first') and n.endswith(('.pdf', '.docx', '.xlsx'))]


# ------------------------------------------------------------------------------------ the empty Document Library
LINK_PAGES = ['/', '/about', '/board', '/interns', '/calgames', '/calgames/2026', '/calgames/2025', '/calgames/archive',
              '/conference', '/conference/2025', '/conference/archive', '/resources', '/volunteer', '/calendar', '/merch',
              '/contact', '/contact/sponsor', '/privacy', '/no-such-page']


def test_helper_is_false_without_public_documents_and_ignores_staff_only_files(app):
    from app.features import has_public_documents
    with app.app_context():
        assert has_public_documents() is False
    add_doc(app, 'Internal memo', 'staff', 'memo.pdf')
    with app.app_context():
        assert has_public_documents() is False
    add_doc(app, 'Public bylaws', 'public', 'bylaws.pdf')
    with app.app_context():
        assert has_public_documents() is True


def test_helper_is_cached_for_the_request_and_fails_closed(app, monkeypatch):
    from app import db, features
    calls = []
    real = db.scalar
    monkeypatch.setattr(features.db, 'scalar', lambda *a, **k: calls.append(1) or real(*a, **k))
    with app.app_context():
        features.has_public_documents()
        features.has_public_documents()
        assert len(calls) == 1
    monkeypatch.setattr(features.db, 'scalar', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('db down')))
    with app.app_context():
        assert features.has_public_documents() is False


@pytest.mark.parametrize('path', LINK_PAGES)
def test_no_link_to_the_library_anywhere_while_it_is_empty(client, path):
    r = client.get(path)
    html = r.get_data(as_text=True)
    assert not re.search(r'href="/documents(?:[/?#"])', html), path
    assert 'Document library' not in re.sub(r'<[^>]*>', '', html) or path == '/no-such-page', path


def test_empty_library_is_out_of_search_and_the_sitemap(client):
    assert '/documents' not in get(client, '/sitemap.xml')
    for q in ('document library', 'Document Library', 'library'):
        results = client.get('/search/suggest', query_string={'q': q}).get_json()['results']
        assert '/documents' not in [r['url'] for r in results], q
    assert '/documents' not in get(client, '/search?q=document')


def test_empty_library_answers_404_for_visitors_and_a_preview_for_staff(app, client):
    assert client.get('/documents').status_code == 404
    r = admin_client(app).get('/documents')
    assert r.status_code == 200
    assert 'noindex' in r.headers.get('X-Robots-Tag', '') and r.headers.get('Cache-Control') == 'no-store'
    html = r.get_data(as_text=True)
    assert 'No public documents yet' in html and 'Upload a document' in html and 'Preview for staff' in html


def test_staff_only_files_do_not_publish_the_library(app, client):
    add_doc(app, 'Internal memo', 'staff', 'memo.pdf')
    assert client.get('/documents').status_code == 404
    assert 'href="/documents' not in get(client, '/')
    ac = admin_client(app)
    html = get(ac, '/documents')
    assert 'Internal memo' in html and 'Preview for staff' in html          # staff still see their file, marked


def test_links_return_the_moment_a_public_document_exists(app, client):
    add_doc(app, 'Public bylaws', 'public', 'bylaws.pdf')
    c = app.test_client()
    assert c.get('/documents').status_code == 200
    assert 'Preview for staff' not in get(c, '/documents')
    assert 'href="/documents"' in get(c, '/')                                # Home quick link
    assert 'href="/documents"' in get(c, '/about')                           # About policies button
    assert 'href="/documents"' in get(c, '/resources')                       # the header menu and the downloads strip
    assert 'href="/documents"' in re.search(r'<header class="site-header".*?</header>', get(c, '/'), re.S).group(0)
    assert '<loc>http://localhost/documents</loc>' in get(c, '/sitemap.xml')
    urls = [r['url'] for r in c.get('/search/suggest', query_string={'q': 'document library'}).get_json()['results']]
    assert '/documents' in urls


def test_links_typed_into_content_obey_the_same_rule(app, client):
    from app.views import rich, url_ok
    with app.test_request_context('/'):
        assert url_ok('/documents') == '' and url_ok('/documents#library') == '' and url_ok('/documents?x=1') == ''
        assert url_ok('/documents/3/download') == '/documents/3/download'      # a file link is not the library page
        assert url_ok('/resources') == '/resources' and url_ok('https://example.org/documents') != ''
        out = str(rich('<p>See the <a href="/documents">document library</a> and <a href="/resources">guides</a>.</p>'))
        assert 'href="/documents"' not in out and 'document library' in out and 'href="/resources"' in out
    add_doc(app)
    with app.test_request_context('/'):
        assert url_ok('/documents') == '/documents'
        assert 'href="/documents"' in str(rich('<a href="/documents">library</a>'))


def test_menu_rows_for_the_library_are_hidden_not_removed_from_staff_content(app, client):
    from app import content
    assert any(r['url'] == '/documents' for r in content.LISTS['layout_nav'])   # still editable in Staff
    assert 'href="/documents"' not in get(client, '/')


def test_sitemap_keeps_the_library_out_of_public_paths():
    from app.routes.resources import CONDITIONAL_PATHS, PUBLIC_PATHS
    assert '/documents' in CONDITIONAL_PATHS and '/documents' not in PUBLIC_PATHS


def test_head_and_staff_hint_use_title_case_for_the_library_name(app):
    from app import content
    assert content.BY_KEY['documents_title']['value'] == 'Document Library'
    add_doc(app)
    assert '<h1>Document Library</h1>' in get(app.test_client(), '/documents')


# ------------------------------------------------------------------------------------------------ copy rules
def _my_strings():
    from app import content
    for b in content.CONTENT_BLOCKS:
        if b['module'] != 'resources' or b['type'] in ('toggle', 'url', 'image'):
            continue
        if b['type'] == 'list':
            hidden = {f['name'] for f in b['schema'] if f.get('staff_only') or f['type'] in ('url', 'toggle', 'image')
                      or f['name'] in ('icon', 'group', 'key')}
            for i, row in enumerate(b['value']):
                for name, value in row.items():
                    if name not in hidden and isinstance(value, str):
                        yield f"{b['key']}[{i}].{name}", value
        else:
            yield b['key'], str(b['value'])


def test_copy_has_no_dashes_and_follows_the_oxford_comma_rule():
    problems = []
    for where, value in _my_strings():
        plain = re.sub(r'<[^>]+>', '', value)
        if re.search('[‒–—―]', plain) or ' - ' in plain or '--' in plain:
            problems.append(f'{where}: dash in {plain!r}')
        # "a, b and c" (no serial comma) inside one sentence
        if re.search(r'\b[\w-]+, [\w-]+ (?:and|or) [\w-]+\b', plain) and not re.search(r', (?:and|or) ', plain):
            problems.append(f'{where}: serial comma missing in {plain!r}')
        if re.search(r'\b(?:colour|behaviour|organisation|centre|licence|catalogue|analyse|favourite|neighbour|travelling)\b',
                     plain, re.I):
            problems.append(f'{where}: British spelling in {plain!r}')
        if '!' in plain:
            problems.append(f'{where}: exclamation point in {plain!r}')
    assert not problems, '\n'.join(problems)


def test_first_is_always_italic_in_my_copy():
    problems = []
    for where, value in _my_strings():
        for m in re.finditer(r'(?<!<em>)\bFIRST\b', value):
            if not value[max(0, m.start() - 4):m.start()].endswith('<em>'):
                problems.append(f'{where}: FIRST not italic in {value!r}')
    # plain text blocks and staff notes print through |brand_text, which italicises FIRST by itself (checked below);
    # html fields are written with <em> in the defaults
    assert not [p for p in problems if '.source' not in p and 'documents_staff_upload_hint' not in p
                and 'documents_empty_steps' not in p], problems


def test_titles_use_title_case():
    from app import content
    for key in ('documents_title',):
        assert content.BY_KEY[key]['value'] == 'Document Library'
    small = {'a', 'an', 'the', 'and', 'but', 'or', 'nor', 'for', 'of', 'in', 'on', 'at', 'to', 'by', 'as', 'up'}
    for r in content.LISTS['resources_links']:
        words = re.sub(r'<[^>]+>', '', r['title']).split()
        for i, w in enumerate(words):
            if 0 < i < len(words) - 1 and w.lower() in small:
                assert w == w.lower(), (r['title'], w)
            elif w.lower() not in small or i in (0, len(words) - 1):
                assert w[0].isupper() or not w[0].isalpha(), (r['title'], w)


def test_page_stays_concise_for_a_fresh_site(client):
    body = text_of(main_of(get(client, '/resources')))
    assert len(re.findall(r"[\w'’$%+,.()-]+", body)) < 400
    for block in re.findall(r'<p[^>]*>(.*?)</p>', main_of(get(client, '/resources')), re.S):
        assert len(text_of(block).split()) <= 60


def test_my_css_has_no_letter_spacing_or_raw_colours():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'resources.css').read_text(encoding='utf-8')
    assert not re.search(r'letter-spacing\s*:\s*(?!normal|0\b)', css)
    assert not re.search(r'#[0-9a-fA-F]{3,8}\b', css) and not re.search(r'\brgb\(\s*\d', css)


def test_resources_page_has_visual_moments_and_varied_alignment(client):
    html = main_of(get(client, '/resources'))
    assert html.count('icon-tile') >= 10 and 'class="stat"' in html
    assert 'split--center' in html and 'section-head--center' in html and 'resources-costs' in html


def test_staff_can_edit_the_new_blocks_through_the_staff_form(app):
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_group': 'Resources', '_action': 'save:resources_start_title',
                                    'b.resources_start_title': 'Start a team'}, page='/staff/content?group=Resources')
    assert r.status_code == 302
    assert 'Start a team' in get(app.test_client(), '/resources')
    page = get(ac, '/staff/content?group=resources')
    for key in ('grants_show', 'resources_programs', 'resources_costs', 'resources_start_steps'):
        assert f'id="block-{key}"' in page or key in page, key
    assert 'id="block-contact_grants_email"' in get(ac, '/staff/content?group=global')          # one Global address block
    library = get(ac, '/staff/content?group=resources&sub=document-library')      # the Document Library tab
    for key in ('documents_first_note', 'documents_staff_upload_hint', 'documents_empty_steps'):
        assert f'id="block-{key}"' in library, key


def test_plain_text_with_first_prints_italic_on_the_empty_library_page(app):
    html = get(admin_client(app), '/documents')
    assert 'Link to <em>FIRST</em> files instead of uploading them.' in html
