"""About, Board and Interns: content, editability, empty states, word budget, visual elements, accessibility basics."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from cms_support import admin_client, post  # noqa: E402

PAGES = ['/about', '/board', '/interns']
ROOT = Path(__file__).resolve().parent.parent


def html_of(client, path):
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
    n += len(re.findall(r'class="[^"]*\b(?:stat|timeline|headshot|about-plate|about-avatar)\b', m))
    return n


def seed_people(app, interns=2):
    from app import db
    with app.app_context():
        for i in range(interns):
            db.run("INSERT INTO people (kind, name, role, bio, email, is_lead, sort, active) VALUES ('intern', ?, ?, ?, ?, ?, ?, 1)",
                   [f'Intern Person{i}', 'Events intern', 'Runs check-in.', f'secret{i}@example.test', 1 if i == 0 else 0, i])


# ------------------------------------------------------------------ basics
@pytest.mark.parametrize('path', PAGES)
def test_pages_render(client, path):
    html = html_of(client, path)
    assert '<h1>' in html and 'about.css' in html
    assert re.findall(r'<h1\b', html).__len__() == 1


@pytest.mark.parametrize('path', PAGES)
def test_breadcrumb_and_about_strip(client, path):
    html = html_of(client, path)
    assert 'class="breadcrumb"' in html
    assert 'about-subnav' in html
    assert 'aria-current="page"' in html
    if path != '/about':
        assert 'href="/about"' in html   # sub-pages link back to About


def test_strip_marks_the_current_page(client):
    html = html_of(client, '/board')
    assert re.search(r'href="/board" aria-current="page"', html)
    assert not re.search(r'href="/about" aria-current="page"', html)


def test_about_has_every_section(client):
    html = html_of(client, '/about')
    for anchor in ('mission', 'what-we-do', 'numbers', 'where-we-work', 'story', 'leadership', 'give', 'policies',
                   'code-of-conduct', 'non-discrimination'):
        assert f'id="{anchor}"' in html, anchor
    assert 'contribute in a meaningful way' in html   # the mission, in full, once
    assert html.count('contribute in a meaningful way') == 1
    for year in ('2000', '2003', '2008'):
        assert f'>{year}<' in html


def test_ein_is_not_retyped(app, client):
    # The nonprofit facts panel (#facts) shows the EIN once, from the Tax ID block; the mission band does not repeat it
    # by default (XS-09). The number is typed only in the Global block.
    body = main_of(html_of(client, '/about'))
    assert body.count('57-1167186') == 1 and body.index('57-1167186') > body.index('id="facts"')
    from app import cms_store
    with app.app_context():
        cms_store.save_block('about_mission_note', 'Western Region Robotics Forum, Inc. EIN {ein}.', None)
    html = main_of(html_of(app.test_client(), '/about'))
    assert html.count('57-1167186') == 2   # a staff note fills {ein} from the same Tax ID block


def test_stats_do_not_animate_a_zero_or_repeat_staff_facts(client):
    html = main_of(html_of(client, '/about'))
    assert 'Paid staff' not in html and 'data-count-to="0"' not in html
    assert 'Volunteers' in html and 'Participants' in html


def test_calls_to_action_are_not_repeated(client):
    html = main_of(html_of(client, '/about'))
    head = html.split('id="mission"')[0]
    assert 'Meet the board' not in head and 'Sponsor or partner' not in head   # AB-08: hero does not repeat the cards below
    # XS-12: one label for the one sponsorship destination, the same words as the navigation
    assert html.count('>Sponsor WRRF<') == 1 and html.count('Meet the board') == 1


def test_old_conduct_anchor_still_resolves(client):
    html = html_of(client, '/about')
    assert '<details class="accordion" id="code-of-conduct">' in html


# ------------------------------------------------------------------ editable through the CMS save path
def test_blocks_are_defined_for_staff():
    from app import content
    assert not [p for p in content.PROBLEMS if p.startswith('about')]   # other tests may add their own problems
    for key in ('about_title', 'about_summary', 'about_mission', 'about_story', 'about_do_cards', 'about_stats',
                'about_give', 'about_conduct_rules', 'board_title', 'board_cta_actions', 'interns_perks',
                'interns_empty_title', 'about_hero_image', 'about_hero_image_alt', 'board_hero_image', 'interns_hero_image'):
        assert key in content.BY_KEY, key
        assert content.BY_KEY[key]['page'] == 'About'


def test_about_blocks_use_known_types():
    from app import content
    mine = [b for b in content.CONTENT_BLOCKS if b['module'] == 'about']
    assert mine
    for b in mine:
        assert b['type'] in content.TYPES
        if b['type'] == 'list':
            assert b['schema']
        if b['type'] == 'image':
            assert b['key'] + '_alt' in content.BY_KEY, b['key']


def test_text_and_list_edits_show_on_the_page(app, client):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('about_summary', 'A new summary line.', None)
        cms_store.save_block('board_cta_title', 'Join us', None)
        cms_store.save_block('interns_note', 'A changed note.', None)
        cms_store.save_list('about_stats', [{'number': '9', 'label': 'Nines', 'note': ''}], None)
        cms_store.save_list('about_story', [{'year': '1999', 'title': 'Before', 'text': 'Earlier.', 'current': 'off'}], None)
    about = html_of(client, '/about')
    assert 'A new summary line.' in about and 'Nines' in about and '>1999<' in about
    assert 'Join us' in html_of(client, '/board')
    assert 'A changed note.' in html_of(client, '/interns')


def test_edit_through_the_staff_form(app):
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_group': 'About', '_action': 'save:about_title', 'b.about_title': 'Who we are <b>x</b>'},
             page='/staff/content?group=About')
    assert r.status_code == 302
    html = html_of(app.test_client(), '/about')
    assert 'Who we are &lt;b&gt;x&lt;/b&gt;' in html and '<b>x</b>' not in html


def test_toggles_hide_optional_bands(app, client):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('about_stats_show', 'off', None)
        cms_store.save_block('about_give_show', 'off', None)
    html = html_of(client, '/about')
    assert 'id="numbers"' not in html and 'id="give"' not in html


def test_empty_lists_render_nothing_not_empty_boxes(app, client):
    from app import cms_store
    with app.app_context():
        for key in ('about_do_cards', 'about_stats', 'about_story', 'about_give', 'about_reach_facts', 'about_head_actions',
                    'about_conduct_rules', 'about_subnav', 'interns_perks', 'interns_cta_actions', 'board_cta_actions'):
            cms_store.save_list(key, [], None)
    for path in PAGES:
        html = html_of(client, path)
        assert 'about-icon-cards"' not in html
        assert '<ol class="timeline' not in html
        assert 'about-subnav' not in html
        assert '<div class="btn-row"></div>' not in html


# ------------------------------------------------------------------ people: lists, leads, empty states
def test_board_shows_leads_first_and_emails(app, client):
    html = html_of(client, '/board')
    assert 'about-leads' in html and 'Mike Schmit' in html
    # role addresses are proposals: they show only once 'WRRF email addresses are live' is on (tests/test_emails_live.py)
    assert 'person-grid' in html and 'president@wrrf.org' not in html
    from app import cms_store
    with app.app_context():
        cms_store.save_block('emails_live', 'on', None)
    html = html_of(client, '/board')
    assert 'president@wrrf.org' in html
    assert html.index('Mike Schmit') < html.index('Alvin Cheng')   # the lead leads


def test_board_empty_state(app):
    from app import db
    with app.app_context():
        db.run("DELETE FROM people WHERE kind = 'board'")
        from app.content_store import invalidate
        invalidate()
    html = html_of(app.test_client(), '/board')
    assert 'The board roster is being updated.' in html
    assert 'class="person-grid' not in html and 'about-leads' not in html


def test_interns_empty_state_is_one_line_not_a_band(client):
    html = html_of(client, '/interns')
    # final quality pass: the one line says what the page will show, never what is missing
    assert 'New interns are introduced here as they join.' in html
    assert 'No interns are listed' not in html
    assert 'class="person-grid' not in html
    assert 'about-empty' not in html and 'id="interns"' not in html   # AB-02: no empty roster band under the hero
    assert 'What an intern gets' in html and 'Become an intern' in html
    # the perks band comes first after the page head and carries a picture beside the cards
    assert html.index('id="perks"') < html.index('id="apply"')
    assert 'about-perks-art' in html


def test_interns_roster_band_returns_when_people_exist(app):
    seed_people(app)
    html = html_of(app.test_client(), '/interns')
    assert html.index('id="interns"') < html.index('id="perks"')
    assert 'New interns are introduced here as they join.' not in html and 'about-roster-note' not in html


def test_interns_links_name_the_program_while_no_intern_is_listed(app, client):
    # final quality pass: with an empty roster "Meet the interns" promised people the Interns page does not show
    from app import content
    assert content.DEFAULTS['about_interns_card_link_empty'] == 'See the internship'
    leadership = main_of(html_of(client, '/about')).split('id="leadership"', 1)[1].split('</section>', 1)[0]
    assert '>See the internship</a>' in leadership and 'Meet the interns' not in leadership
    assert 'Meet the interns' not in html_of(client, '/board')        # the closing button names the program too
    assert {'label': 'See the internship', 'url': '/interns'} in content.LISTS['board_cta_actions']
    seed_people(app)
    leadership = main_of(html_of(app.test_client(), '/about')).split('id="leadership"', 1)[1].split('</section>', 1)[0]
    assert '>Meet the interns</a>' in leadership and 'See the internship' not in leadership


def test_interns_note_keeps_both_facts_and_leads_with_what_is_covered(client):
    from app import content
    note = content.DEFAULTS['interns_note']
    assert 'unpaid' in note and 'expenses are reimbursed' in note and note.index('reimbursed') < note.index('unpaid')
    assert 'volunteer' not in note.lower()      # WRRF does not cover volunteer expenses; this line is about interns only
    assert note in html_of(client, '/interns')


def test_youth_protection_row_opens_the_safety_page(client):
    html = main_of(html_of(client, '/about'))
    drafts = html[html.index('about-policy-drafts'):]
    assert '<a href="/safety">Youth Protection</a>' in drafts
    css = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')
    # a row whose name is a link is one hit area
    assert '.about-policy-name a::after { content: ""; position: absolute; inset: 0;' in css
    assert re.search(r'\.about-policy \{ position: relative;', css)


def test_a_blank_bio_shows_no_toggle(app):
    from app import db
    with app.app_context():
        db.run("UPDATE people SET bio = '   ' WHERE kind = 'board' AND is_lead = 0")
        from app.content_store import invalidate
        invalidate()
    grid = main_of(html_of(app.test_client(), '/board')).split('class="person-grid', 1)[1]
    assert '<details class="about-bio"' not in grid and 'Read bio' not in grid


def test_sections_that_start_below_the_fold_settle_in_like_their_neighbours(client):
    # the scroll reveal (main.js) picks section heads, tile rows and splits by itself; these blocks are none of those,
    # so they carry the hook themselves. The hooks only mark the block: with JavaScript off nothing is ever hidden.
    about = main_of(html_of(client, '/about'))
    assert '<div class="container container--narrow about-mission-inner" data-stagger>' in about
    assert '<h2 class="about-numbers-title" data-reveal-on-scroll>' in about
    assert '<div class="container container--narrow about-apply-inner" data-stagger>' in main_of(html_of(client, '/interns'))
    assert '<div class="about-leads" data-stagger>' in main_of(html_of(client, '/board'))
    js = (ROOT / 'public/assets/js/main.js').read_text(encoding='utf-8')
    assert "'[data-reveal-on-scroll]'" in js and "'[data-stagger] > *'" in js


def test_new_motion_is_transform_only_and_stops_under_reduced_motion():
    css = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')
    ring = next(line for line in css.splitlines() if line.startswith('@keyframes about-pin-ring'))
    assert set(re.findall(r'([a-z-]+):', ring)) == {'transform', 'opacity'}
    calm = css.split('@media (prefers-reduced-motion: reduce) {')[-1]
    assert '.about-plate-icon::after { animation: none; }' in calm
    for sel in ('.card:hover > .about-icon', '.about-stats > .stat:hover', '.about-people-card:hover .about-avatar',
                '.about-policy:has(a):hover .icon-tile'):
        assert sel in calm, sel
    # the idle ring runs only for visitors who have not asked for less motion
    assert re.search(r'@media \(prefers-reduced-motion: no-preference\) \{\s*\.about-plate-icon::after \{ animation: about-pin-ring', css)


def test_each_page_head_has_its_own_illustration(client):
    heads = {}
    for path in PAGES:
        m = re.search(r'src="[^"]*/art/(hero-[a-z]+)\.svg[^"]*"', main_of(html_of(client, path)))
        assert m, path
        heads[path] = m.group(1)
    assert len(set(heads.values())) == 3, heads   # AB-10
    assert heads['/interns'] != 'hero-volunteer'
    for name in set(heads.values()):
        assert (ROOT / 'public/assets/img/art' / (name + '.svg')).is_file()


def test_leadership_cards_adapt_to_their_own_width(client):
    html = main_of(html_of(client, '/about'))
    assert html.count('about-people-card-in') == 2
    # the empty interns card shows a small avatar stack of its own, not a single icon
    assert html.count('about-avatar--empty') == 3
    css = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')
    # AB-01: the card decides from its own width. The row threshold rose from 480px to 640px in the Fable 5.2 visual
    # pass (about-25): at 480px the Board text was squeezed to two lines beside five avatars on a 1280px screen.
    assert 'container-type: inline-size' in css and '@container (min-width: 640px)' in css


def test_responsive_rules_for_phones_and_bios():
    css = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')
    # AB-03: an open bio does not stretch its row. The mechanism changed in the Fable 5.2 visual pass (about-07): the
    # old :has() switch to top alignment made the neighbours snap to their own heights; the open bio is now out of
    # the flow (a sheet under its card), so the row keeps its equal height and nothing beside it moves.
    assert '.about-people .about-bio[open] .person-bio { position: absolute;' in css
    assert '.about-people:has(.about-bio[open]) { align-items' not in css
    assert 'grid-template-columns: 72px minmax(0, 1fr)' in css          # AB-03: compact person rows on phones
    assert re.search(r'\.about-subnav ul \{[^}]*overflow-x: auto', css)  # AB-05: one scrollable row
    assert '.about-give-tile .card-link { margin-block-start: auto; align-self: center' in css   # AB-04
    # AB-05: icon above the title in the narrowest rows. Was the viewport query (min-width: 380px) and (max-width:
    # 599.98px); tile rule R2 moved it to the row's own container (21.75rem, the 348px row of a 380px window), see
    # test_one_card_per_row_puts_the_icon_beside_the_text_by_container in tests/test_about_visual_pass.py
    assert 'min-width: 380px) and (max-width: 599.98px)' not in css
    assert '@container about-cards (min-width: 21.75rem)' in css


def test_interns_never_show_email(app):
    seed_people(app)
    html = html_of(app.test_client(), '/interns')
    assert 'Intern Person0' in html and 'Intern Person1' in html
    assert 'secret0@example.test' not in html and 'secret1@example.test' not in html
    assert 'mailto:secret' not in html
    assert 'class="person-grid' in html


def test_bio_is_expandable_not_dumped(client):
    html = html_of(client, '/board')
    assert '<details class="about-bio"' in html and 'Read bio' in html


def test_about_teasers_count_people(app):
    seed_people(app, 3)
    html = html_of(app.test_client(), '/about')
    assert '<strong class="about-count">7</strong>' in html and '<strong class="about-count">3</strong>' in html


def test_policy_documents_listed_when_public(app):
    from app import db
    with app.app_context():
        cat = db.scalar("SELECT id FROM doc_categories WHERE slug = 'governance'")
        db.run("INSERT INTO documents (category_id, title, stored_name, original_name, mime, size, visibility, uploaded_at, "
               "status, adopted_on) VALUES (?, 'Bylaws', 'x.pdf', 'bylaws.pdf', 'application/pdf', 1200, 'public', "
               "'2026-01-01', 'adopted', '2004-01-01')", [cat])
        db.run("INSERT INTO documents (category_id, title, stored_name, original_name, mime, size, visibility, uploaded_at) "
               "VALUES (?, 'Staff only memo', 'y.pdf', 'memo.pdf', 'application/pdf', 1200, 'staff', '2026-01-02')", [cat])
    html = html_of(app.test_client(), '/about')
    assert 'Bylaws' in html and 'Staff only memo' not in html
    assert 'Governing documents will appear here' not in html
    assert 'Open the library' in html and 'href="/documents"' in html      # the library exists now


def test_policy_band_without_documents_has_no_empty_box(client):
    html = html_of(client, '/about')
    assert 'Governing documents will appear here' not in html   # AB-10: no dashed empty box
    assert 'about-docs-empty' not in html
    assert 'Open the library' not in html and 'id="code-of-conduct"' in html   # no public file: no library link


# ------------------------------------------------------------------ the standard: words, visuals, a11y, code hygiene
@pytest.mark.parametrize('path', PAGES)
def test_word_budget_fresh_database(client, path):
    n = visible_words(html_of(client, path))
    assert n < 370, f'{path} has {n} visible words'


@pytest.mark.parametrize('path', PAGES)
def test_at_least_two_visual_elements(client, path):
    assert visuals(html_of(client, path)) >= 2


@pytest.mark.parametrize('path', PAGES)
def test_images_have_alt_and_hero_is_present(client, path):
    html = main_of(html_of(client, path))
    imgs = re.findall(r'<img\b[^>]*>', html)
    assert imgs, 'expected the page illustration'
    for tag in imgs:
        assert 'alt="' in tag, tag
        if 'media--art' in tag:
            assert 'alt=""' in tag   # decorative brand artwork


@pytest.mark.parametrize('path', PAGES)
def test_no_inline_handlers_or_scripts(client, path):
    html = html_of(client, path)
    assert not re.search(r'\son[a-z]+\s*=\s*["\']', html)
    assert 'javascript:' not in html.lower()


@pytest.mark.parametrize('path', PAGES)
def test_headings_stay_in_order(client, path):
    levels = [int(x) for x in re.findall(r'<h([1-6])\b', main_of(html_of(client, path)))]
    prev = 1
    for lv in levels:
        assert lv <= prev + 1, f'{path}: h{lv} after h{prev}'
        prev = lv


def test_uploaded_hero_replaces_artwork(app):
    from app import cms_store
    with app.app_context():
        cms_store.save_block('about_hero_image', '/assets/img/WRRF-Emblem-Color.svg', None)
        cms_store.save_block('about_hero_image_alt', 'Students at CalGames', None)
    html = html_of(app.test_client(), '/about')
    assert 'alt="Students at CalGames"' in html


def test_files_pass_brand_rules():
    css = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')
    assert 'letter-spacing' not in css
    assert not re.search(r'#[0-9a-fA-F]{3,8}\b', css)       # tokens only
    assert not re.search(r'rgb\(\s*\d', css)
    for rel in ('app/templates/pages/about.html', 'app/templates/pages/board.html', 'app/templates/pages/interns.html',
                'app/templates/pages/_about_parts.html', 'app/content/about.py'):
        text = (ROOT / rel).read_text(encoding='utf-8')
        assert not re.search('[–—]|&mdash;|&ndash;', text), rel
        assert 'style="' not in text, rel


def test_a_column_that_arrives_as_one_block_still_brings_its_rows_in_one_by_one():
    """main.js reveals a split column as one block and skips what is inside it. The story timeline and the intern perks
    sit in such a column, so the page sheet steps their rows in while the column settles: keyframes that run only while
    main.js marks the column as arriving, transform and opacity only, and only for visitors who have not asked for
    less motion. Nothing in the block hides anything by itself, so a jump, no JavaScript, or a stalled observer can
    never leave a row invisible."""
    css = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')
    motion = css.split('@media (prefers-reduced-motion: no-preference) {', 1)[1].split('@media (prefers-reduced-motion: reduce) {', 1)[0]
    motion = re.sub(r'/\*.*?\*/', '', motion, flags=re.S)
    assert '.js .about-story-text[data-reveal-state="in"] .timeline-item { animation: about-entry-in 500ms var(--ease-out) backwards; }' in motion
    assert '.js .about-story-text[data-reveal-state="in"] .about-timeline::before { transform-origin: top; animation: about-rail-in 700ms var(--ease-out) backwards; }' in motion
    assert '.js .about-perks [data-reveal-state="in"] .about-icon-card { animation: about-card-in 520ms var(--ease-out) backwards; }' in motion
    for selector, body in re.findall(r'([^{}]+)\{([^{}]*)\}', motion):
        selector = selector.strip()
        if selector in ('from', 'to') or selector.endswith('%'):
            for prop in re.findall(r'(?:^|;)\s*([a-z-]+):', body):
                assert prop in ('opacity', 'transform'), (selector, prop)     # a keyframe step: no layout property
            continue
        # a rule: it only starts an animation, and (apart from the idle pin ring) only while a reveal is arriving
        assert 'opacity' not in body and 'scaleY(0)' not in body, selector
        if selector != '.about-plate-icon::after':
            assert selector.startswith('.js ') and '[data-reveal-state="in"]' in selector, selector
        for prop in re.findall(r'(?:^|;)\s*([a-z-]+):', body):
            assert prop in ('animation', 'animation-delay', 'transform-origin'), (selector, prop)
    # every row has landed (delay + duration) before main.js clears the reveal state: the hold is read from main.js,
    # so a shorter hold there shows up here instead of as a row that snaps into place
    js = (ROOT / 'public/assets/js/main.js').read_text(encoding='utf-8')
    hold = re.search(r"node\.removeAttribute\('data-reveal-state'\);.{0,200}?\}, (\d+) \+ ", js, re.S)
    assert hold
    for name, duration in (('timeline-item', 500), ('about-icon-card', 520)):
        delays = [int(ms) for ms in re.findall(name + r':nth-child\([^)]*\) \{ animation-delay: (\d+)ms', motion)]
        assert delays and max(delays) + duration <= int(hold.group(1)), name
    assert 700 <= int(hold.group(1))                                           # the rail


def test_interns_closing_band_opens_with_a_decorative_plate(client):
    # text never stands alone: the "Become an intern" band pairs its words with a round icon plate (no new words)
    html = main_of(html_of(client, '/interns'))
    band = html[html.index('id="apply"'):]
    tile = '<span class="icon-tile icon-tile--white icon-tile--lg icon-tile--round about-apply-icon" aria-hidden="true">'
    assert tile in band and band.index(tile) < band.index('<h2 class="rule">')
    css = (ROOT / 'public/assets/css/pages/about.css').read_text(encoding='utf-8')
    assert '.about-apply:hover .about-apply-icon' in css.split('@media (prefers-reduced-motion: reduce) {')[-1]
