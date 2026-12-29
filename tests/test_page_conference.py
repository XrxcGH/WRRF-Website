"""WRRF Conference pages: overview (the WRRF Workshop Series 2026), 2025 sessions and past conferences.

Content comes from blocks (editable in the staff area), collections come from the database, empty lists render nothing,
and every page stays concise, visual and accessible. Workshop Series dates and deadlines: test_workshop_series.py.
Archive data: test_conference_archive_data.py.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from clock_support import freeze_today  # noqa: E402
from cms_support import admin_client, post  # noqa: E402


@pytest.fixture(autouse=True)
def _frozen_clock(monkeypatch):
    """Every test here runs on November 12, 2026 (the three Workshop Series days are upcoming and dated), so the
    file does not depend on the day it runs: the overview changes shape once a day is held and again after the last."""
    freeze_today(monkeypatch)


PAGES = ['/conference', '/conference/2025', '/conference/archive']
TEMPLATES = ('conference', 'conference-2025', 'conference-archive', '_conference_sessions')
ROOT = Path(__file__).resolve().parent.parent
SESSION_FIELDS = ('block', 'title', 'presenter', 'summary', 'topic', 'presenter_names', 'source', 'staff_note')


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
    body = re.sub(r'<span class="visually-hidden">.*?</span>', ' ', body, flags=re.S)
    body = re.sub(r'<[^>]+>', ' ', body)
    body = body.replace('&amp;', '&').replace('&rsquo;', '’')
    return len(re.findall(r"[\w'’$%+,.()-]+", body))


def visuals(html):
    m = main_of(html)
    n = len(re.findall(r'<img\b', m)) + len(re.findall(r'<svg\b', m))
    n += len(re.findall(r'class="[^"]*\b(?:stat|conference-date-tile|schedule|conference-year|conference-member)\b', m))
    return n


def list_form(key, rows, fields):
    data = {f'l.{key}.present': '1', **{f'l.{key}._row.{i}': '1' for i in range(len(rows))},
            **{f'l.{key}.{n}': [] for n in fields}}
    for row in rows:
        for n in fields:
            data[f'l.{key}.{n}'].append(row.get(n, ''))
    return data


@pytest.fixture
def ac(app):
    return admin_client(app)


def save_block(ac, key, value):
    r = post(ac, '/staff/content', {'_action': f'save:{key}', f'b.{key}': value}, page='/staff/content')
    assert r.status_code == 302, r.get_data(as_text=True)[:400]


def save_list(ac, key, rows, fields):
    r = post(ac, '/staff/content', {'_action': f'save:{key}', **list_form(key, rows, fields)}, page='/staff/content')
    assert r.status_code == 302, r.get_data(as_text=True)[:400]


def add_event(app, title, starts, ends=None, kind='conference', status='upcoming', location='', url=''):
    from app import db
    with app.app_context():
        db.run('INSERT INTO events (title, starts_on, ends_on, date_label, location, description, url, status, featured, sort, kind) '
               "VALUES (?,?,?,?,?,?,?,?,0,5,?)", [title, starts, ends or starts, '', location, '', url, status, kind])


# ------------------------------------------------------------------ basics
@pytest.mark.parametrize('path', PAGES)
def test_pages_render_with_one_h1_and_page_css(client, path):
    html = html_of(client, path)
    assert len(re.findall(r'<h1\b', html)) == 1
    assert 'css/pages/conference.css' in html
    assert 'class="breadcrumb"' in html and 'aria-current="page"' in html
    assert 'subbrand' in html          # the Conference sub-brand bar


def test_subbrand_anchors_exist(client):
    html = html_of(client, '/conference')
    for anchor in ('days', 'attend', 'present', 'volunteer', 'host', 'about', 'partner', 'hardware', 'software', 'business'):
        assert f'id="{anchor}"' in html, anchor
    bar = re.search(r'<nav class="subbrand-nav".*?</nav>', html, re.S).group(0)
    for target in ('/conference#attend', '/conference#present', '/conference#volunteer'):
        assert f'href="{target}"' in bar


def test_legacy_conference_paths_land_on_real_anchors(client):
    for old, anchor in (('/conference/attend', 'attend'), ('/conference/volunteer', 'volunteer'),
                        ('/conference/partner', 'partner'), ('/conference/about', 'about')):
        r = client.get(old)
        assert r.status_code == 301 and r.headers['Location'].endswith(f'/conference#{anchor}')
        assert f'id="{anchor}"' in html_of(client, '/conference')


def test_overview_is_the_workshop_series(client):
    html = main_of(html_of(client, '/conference'))
    assert '<h1>WRRF Workshop Series 2026</h1>' in html
    assert len(re.findall(r'class="card [^"]*conference-day\b', html)) == 3
    assert len(re.findall(r'class="card [^"]*conference-way"', html)) == 3
    assert 'mailto:' not in html                                 # the contact form is the dependable channel
    shown = re.sub(r'<[^>]+>', '', html)      # a place is two spans (venue, city) so it only breaks between them
    assert 'Maker Nexus, Sunnyvale' in shown and 'Prospect High School, Saratoga' in shown


def test_2025_page_lists_every_session_chunked_by_block(client):
    html = main_of(html_of(client, '/conference/2025'))
    assert len(re.findall(r'class="card card--compact conference-session"', html)) == 30
    assert 'data-block="session-1"' in html and 'data-topic="design-and-cad"' in html
    heads = re.findall(r'<h3 class="conference-block-head" id="conference-sessions-([^"]+)" data-filter-empty>', html)
    assert heads == ['session-1', 'session-2', 'lunch', 'session-3', 'session-4', 'session-5', 'session-6']
    assert '9:10 to 10:40 a.m.' in html                         # block time looked up from the schedule
    assert '<em>FIRST</em>' in html
    for anchor in ('schedule', 'sessions', 'committee'):
        assert f'id="{anchor}"' in html


def test_2025_filters_match_the_cards(client):
    html = main_of(html_of(client, '/conference/2025'))
    assert 'data-live-filter="#conference-sessions"' in html and 'id="conference-sessions"' in html
    assert 'data-filter-count="#conference-sessions"' in html and 'data-count-text="{shown} of {total} shown"' in html
    card_topics = set(re.findall(r'class="card card--compact conference-session" data-block="[^"]+" data-topic="([^"]+)"', html))
    chip_values = [v for v in re.findall(r'data-filter-value="([^"]*)"', html) if v]
    assert card_topics and card_topics == set(chip_values)
    assert re.search(r'data-filter-attr="topic"', html) and 'data-filter-attr="block"' not in html
    assert 'data-empty-text="' in html
    assert all(v == v.lower() and ' ' not in v for v in chip_values)


def test_filters_are_hidden_without_javascript_so_nothing_is_dead(client):
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'conference.css').read_text(encoding='utf-8')
    assert re.search(r'\.conference-filters\s*\{\s*display:\s*none', css)
    assert '.js .conference-filters' in css
    # a filtered list is flat (each card names its block); an unfiltered one is chunked under block headings
    assert '.conference-sessions:has(> .is-filtered-out) > .conference-block-head { display: none; }' in css


# ------------------------------------------------------------------ concise, visual, accessible
def test_word_budget_on_a_fresh_database(client):
    # the whole visible page, including the shared nine-word language-help line (partials/language-help.html)
    assert visible_words(html_of(client, '/conference')) <= 350


def test_session_archive_is_exempt_but_chunked(client):
    html = html_of(client, '/conference/2025')
    for p in re.findall(r'<div class="conference-session-summary">(.*?)</div>', html, re.S):
        assert len(re.sub(r'<[^>]+>', ' ', p).split()) <= 45


@pytest.mark.parametrize('path', PAGES)
def test_at_least_two_visual_elements(client, path):
    assert visuals(html_of(client, path)) >= 2


@pytest.mark.parametrize('path', PAGES)
def test_images_have_alt_and_art_is_decorative(client, path):
    html = main_of(html_of(client, path))
    for tag in re.findall(r'<img\b[^>]*>', html):
        assert re.search(r'\balt="', tag), tag
        if 'media--art' in tag:
            assert 'alt=""' in tag and 'aria-hidden="true"' in tag


@pytest.mark.parametrize('path', PAGES)
def test_no_inline_handlers_scripts_or_styles(client, path):
    html = main_of(html_of(client, path))
    assert not re.search(r'\son[a-z]+\s*=', html)
    assert '<script' not in html and 'javascript:' not in html
    assert ' style="' not in html


@pytest.mark.parametrize('path', PAGES)
def test_headings_do_not_skip_levels(client, path):
    levels = [int(n) for n in re.findall(r'<h([1-6])\b', main_of(html_of(client, path)))]
    assert levels[0] == 1
    for a, b in zip(levels, levels[1:]):
        assert b <= a + 1, (path, levels)


def test_templates_hold_no_hard_coded_copy():
    for name in TEMPLATES:
        src = (ROOT / 'app' / 'templates' / 'pages' / f'{name}.html').read_text(encoding='utf-8')
        src = re.sub(r'\{#.*?#\}', '', src, flags=re.S)
        src = re.sub(r'\{%.*?%\}|\{\{.*?\}\}', '', src, flags=re.S)
        text = re.sub(r'<[^>]+>', ' ', src)
        words = [w for w in re.findall(r"[A-Za-z]{3,}", text)]
        assert not words, (name, words[:10])


def test_page_css_follows_the_design_rules():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'conference.css').read_text(encoding='utf-8')
    assert 'letter-spacing' not in css
    assert not re.search(r'#[0-9a-fA-F]{3,8}\b', css)
    assert not re.search(r'rgb\(\s*\d', css)
    assert not re.search(r'\b(?:margin|padding)-(?:left|right)\b', css.replace('margin-inline', ''))
    assert not re.search(r'\bfont-family\b', css)


# ------------------------------------------------------------------ everything is editable
def test_content_defines_every_block_the_pages_read():
    from app import content
    for name in TEMPLATES:
        src = (ROOT / 'app' / 'templates' / 'pages' / f'{name}.html').read_text(encoding='utf-8')
        for key in set(re.findall(r'blocks\.([a-z0-9_]+)', src)):
            if key.startswith('layout_') or key.startswith('contact_'):
                continue
            assert key in content.BY_KEY, f'{name}: blocks.{key} is not an editable block'
        for key in set(re.findall(r'lists\.([a-z0-9_]+)', src)):
            assert key in content.BY_KEY and content.BY_KEY[key]['type'] == 'list', f'{name}: lists.{key}'
    assert content.PROBLEMS == []


def test_blocks_use_the_conference_group_and_prefixes():
    from app import content
    mine = [b for b in content.CONTENT_BLOCKS if b['module'] == 'conference']
    assert len(mine) > 100
    for b in mine:
        assert b['page'] == 'Conference'
        assert b['key'].startswith(('conference_', 'meta_conference_')), b['key']
        if b['type'] == 'image':
            assert f"{b['key']}_alt" in content.BY_KEY, b['key']
        if b['type'] == 'list':
            assert b['schema'], b['key']


def test_staff_only_fields_are_marked_and_say_so():
    from app import content
    for key in ('conference_2025_sessions', 'conference_archive_sessions', 'conference_archive_years',
                'conference_2025_committee', 'conference_series_days'):
        staff = [f for f in content.SCHEMAS[key] if f.get('staff_only')]
        assert staff, key
        for f in staff:
            assert 'staff only' in f['label'].lower() or 'staff only' in (f.get('hint') or '').lower(), (key, f['name'])


def test_text_block_edit_shows_on_the_page(ac, app):
    save_block(ac, 'conference_head_title', 'Fall Workshops')
    assert 'Fall Workshops' in html_of(app.test_client(), '/conference')


def test_html_block_edit_is_sanitised(ac, app):
    save_block(ac, 'conference_intro', '<p>Date set: <strong>March 6</strong><script>alert(1)</script></p>')
    html = main_of(html_of(app.test_client(), '/conference'))
    assert '<strong>March 6</strong>' in html and '<script' not in html


def test_toggle_shows_the_unconfirmed_years_note(ac, app):
    client = app.test_client()
    assert 'Records for some years are unconfirmed.' not in html_of(client, '/conference/archive')
    save_block(ac, 'conference_archive_gap_note_show', 'on')
    assert 'Records for some years are unconfirmed.' in html_of(client, '/conference/archive')


def test_list_edit_shows_on_the_page(ac, app):
    from app import content
    fields = [f['name'] for f in content.SCHEMAS['conference_series_days']]
    row = dict(content.LISTS['conference_series_days'][0], name='Robotics', venue='Gunn High School', city='Palo Alto')
    save_list(ac, 'conference_series_days', [row], fields)
    html = main_of(html_of(app.test_client(), '/conference'))
    assert 'Robotics Day' in html and 'Gunn High School, Palo Alto' in html and 'Software Day' not in html


def test_emptied_lists_render_nothing_not_an_empty_box(ac, app):
    from app import content
    client = app.test_client()
    for key in ('conference_stats', 'conference_series_days'):
        save_list(ac, key, [], [f['name'] for f in content.SCHEMAS[key]])
    html = main_of(html_of(client, '/conference'))
    for hook in ('conference-stats', 'conference-days', 'conference-day '):
        assert hook not in html, hook
    assert 'data-countdown' not in html
    for anchor in ('present', 'host', 'attend', 'volunteer'):     # the anchors the sub-brand bar needs stay
        assert f'id="{anchor}"' in html


def test_emptied_sessions_hide_the_filters(ac, app):
    save_list(ac, 'conference_2025_sessions', [], SESSION_FIELDS)
    save_list(ac, 'conference_2025_committee', [], ('group', 'detail', 'name_staff'))
    html = html_of(app.test_client(), '/conference/2025')
    assert 'card card--compact conference-session' not in html and 'id="conference-sessions"' not in html
    assert 'data-live-filter' not in html and 'id="committee"' not in html


def test_session_edit_reaches_the_card_and_the_filters(ac, app):
    rows = [{'block': 'Session 1', 'title': 'New Talk', 'presenter': 'FRC 100', 'summary': 'Short.', 'topic': 'Electronics'},
            {'block': 'Session 2', 'title': 'Other Talk', 'presenter': 'FRC 254', 'summary': 'Short.', 'topic': 'Outreach and community'}]
    save_list(ac, 'conference_2025_sessions', rows, SESSION_FIELDS)
    html = main_of(html_of(app.test_client(), '/conference/2025'))
    assert 'New Talk' in html and len(re.findall(r'conference-session"', html)) == 2
    assert 'data-filter-value="outreach-and-community"' in html and 'data-filter-value="electronics"' in html


def test_past_conference_event_adds_a_year_to_the_archive(app):
    add_event(app, 'WRRF Conference 2022', '2022-11-05', location='Gunn High School, Palo Alto', status='past')
    html = main_of(html_of(app.test_client(), '/conference/archive'))
    assert 'id="y2022"' in html and 'Gunn High School' in html


def test_conference_content_is_searchable_under_the_right_url(client):
    r = client.get('/search?q=Onshape')
    assert r.status_code == 200
    assert '/conference/2025' in r.get_data(as_text=True)
    body = client.get('/search?q=Maker+Nexus').get_data(as_text=True)
    assert 'href="/conference"' in body


def test_sitemap_lists_the_conference_pages(client):
    body = client.get('/sitemap.xml').get_data(as_text=True)
    for path in PAGES:
        assert path in body


def test_hero_image_slot_uses_brand_art_until_staff_add_a_picture(client):
    html = main_of(html_of(client, '/conference'))
    assert 'img/art/hero-conference.svg' in html
    archive = main_of(html_of(client, '/conference/archive'))
    # XS-03: the archive has its own art (sessions along the years), not the overview's or the calendar's
    assert 'img/art/hero-history.svg' in archive and 'hero-conference.svg' not in archive and 'hero-calendar' not in archive
    assert 'img/art/card-7.svg' in html and 'card-3.svg' not in html                       # About split: not About's picture


def test_json_round_trip_of_session_rows():
    from app import content
    rows = content.LISTS['conference_2025_sessions']
    assert len(rows) == 30
    blocks = {r['block'] for r in rows}
    sched = {r['title'] for r in content.LISTS['conference_2025_schedule']}
    assert blocks <= sched                       # every session names a block that has a time
    json.dumps(rows)


def test_staff_editor_shows_the_conference_group(ac):
    body = ''.join(ac.get(f'/staff/content?group=conference&sub={sub}').get_data(as_text=True)
                   for sub in ('overview', 'conference-2025', 'past-conferences'))
    for key in ('conference_head_title', 'conference_series_days', 'conference_present_form_url',
                'conference_volunteer_form_url', 'conference_attend_signup_url', 'conference_topics', 'conference_stats',
                'conference_2025_sessions', 'conference_2025_committee', 'conference_archive_years',
                'conference_archive_sessions', 'conference_hero_image'):
        assert f'id="block-{key}"' in body, key
    assert 'name="b.conference_hero_image_alt"' in body       # alt text is edited with its picture
    assert 'Presenter names (staff only)' in body


# ------------------------------------------------------------------ archive layout, counts, filters
def test_archive_tiles_are_rows_that_size_to_content():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'conference.css').read_text(encoding='utf-8')
    assert re.search(r'ol\.conference-years\s*\{[^}]*display:\s*grid', css)
    assert '.conference-year .card-link { grid-column: auto; justify-self: end; }' in css   # link at the end of the row from 1024 up


def test_countdown_card_sits_in_the_page_head(client):
    html = main_of(html_of(client, '/conference'))
    head = re.search(r'<section class="page-head.*?</section>', html, re.S).group(0)
    assert 'id="status"' in head and 'Next Workshop Day' in head
    assert head.count('<a class="btn') == 2                     # two hero buttons, no third in the card


def test_session_count_is_typed_once_and_excludes_the_lunch_qa(ac, app):
    client = app.test_client()
    over = main_of(html_of(client, '/conference'))
    sessions = main_of(html_of(client, '/conference/2025'))
    archive = main_of(html_of(client, '/conference/archive'))
    assert re.search(r'data-count-to="29"[^>]*>29<', over)
    assert re.search(r'data-count-to="29"[^>]*>29<', sessions)
    assert '29 sessions' in archive
    assert len(re.findall(r'class="card card--compact conference-session"', sessions)) == 30   # 29 plus the lunch Q&A
    assert 'plus a lunch Q&amp;A' in sessions
    # D5: the list count, the page, Home, Calendar, About and Resources all use the one computed count
    from app.data import conference_data as cd
    assert cd.SESSIONS_2025_COUNT == 29
    assert '29 sessions ran in six blocks, plus a lunch Q&amp;A' in sessions
    # the list filters and counts every card, the lunch Q&A included, so "AB 506" never reads "0 of 29 shown" while
    # the Q&A card is on screen (the 29-session figure above leaves the Q&A out; the live count is of cards)
    assert sessions.count('data-count-skip') == 0
    assert 'Sessions, plus a lunch Q&amp;A' in sessions and 'Sessions in 2025' in over
    assert re.search(r'data-count-to="29"[^>]*>29<', main_of(html_of(client, '/')))
    # the calendar was condensed and no longer carries the line; Home and About still read the one count
    assert '29 presentations and workshops' in main_of(html_of(client, '/about'))
    from app import content
    rows = [dict(r) for r in content.LISTS['conference_2025_sessions']]
    rows.append({'block': 'Session 6', 'title': 'Extra', 'presenter': 'X', 'summary': 'S', 'topic': 'Electronics'})
    save_list(ac, 'conference_2025_sessions', rows, SESSION_FIELDS)
    assert re.search(r'data-count-to="30"[^>]*>30<', main_of(html_of(client, '/conference')))
    assert '30 sessions' in main_of(html_of(client, '/conference/archive'))
    assert '30 sessions ran in six blocks' in main_of(html_of(client, '/conference/2025'))


def test_2025_facts_name_the_venue_and_where_to_check_in(client):
    html = main_of(html_of(client, '/conference/2025'))
    facts = re.search(r'<dl class="facts.*?</dl>', html, re.S).group(0)
    assert 'Notre Dame High School, San Jose' in facts and 'Manley Hall' in facts
    assert 'Learning Commons' not in facts                  # that detail belongs to 2023 only
    assert '<dt>Check-In</dt>' in facts and '<dt>Start</dt>' not in facts
    assert 'Learning Commons' not in html


def test_hero_countdown_card_does_not_overlap_the_artwork():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'conference.css').read_text(encoding='utf-8')
    rule = re.search(r'\.conference-status \{[^}]*\}', css, re.S).group(0)
    assert 'calc(-1' not in rule and 'margin-block-start: var(--space-4)' in rule
    assert 'calc(-1 * var(--space-6))' not in css


def test_filters_have_a_reset_and_chips_do_not_reflow():
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'conference.css').read_text(encoding='utf-8')
    assert '.conference-filters .chip-filter[aria-pressed="true"]::before { content: none' in css
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert 'data-filter-reset' in js and 'data-reset-text' in js
    assert "hasAttribute('data-filter-empty')" in js      # block headings rely on this to stay out of the count


@pytest.mark.parametrize('path, list_id', [('/conference/2025', 'conference-sessions'),
                                           ('/conference/archive', 'sessions-2023-list')])
def test_session_lists_offer_clear_filters(client, path, list_id):
    html = main_of(html_of(client, path))
    assert (f'<button type="button" class="btn btn--outline btn--sm conference-reset" data-filter-reset="#{list_id}" '
            'hidden>Clear filters</button>') in html
    assert 'data-reset-text="Clear filters"' in html


# ------------------------------------------------------------------ questions band and the live count
def _publish_questions(app):
    from app import content_store, db
    with app.app_context():
        db.run("UPDATE content_blocks SET value = 'on', updated_at = ? WHERE key = 'faq_show'", [db.now_iso()])
        content_store.invalidate()


def test_questions_band_is_the_last_band_and_hidden_until_published(app, client):
    assert 'faq-band' not in html_of(client, '/conference') and 'faq-band' not in html_of(client, '/calgames')
    _publish_questions(app)
    html = main_of(html_of(client, '/conference'))
    bands = re.findall(r'<section class="band[ "][^>]*>', html)
    assert 'faq-band' in bands[-1] and html.count('id="faq"') == 1
    assert 'Does the Workshop Series replace the Conference?' in html
    assert 'AB 506' not in re.search(r'<section class="band band--fog faq-band".*?</section>', html, re.S).group(0)


def test_calgames_questions_link_to_the_bands_instead_of_restating_them(app, client):
    _publish_questions(app)
    html = main_of(html_of(client, '/calgames'))
    band = re.search(r'<section class="band band--fog faq-band".*?</section>', html, re.S).group(0)
    assert band.count('<details') == 4 and 'Is CalGames free to watch?' in band
    assert 'href="/calgames#watch"' in band and 'href="/calgames#expect"' in band and 'href="/calgames#rules"' in band
    for restated in ('parking', 'YouTube', 'safety self-check', 'Planning Committee'):
        assert restated not in band, restated            # those facts live once, in their own bands


def test_lunch_qa_is_counted_like_every_other_session_card(client):
    html = main_of(html_of(client, '/conference/2025'))
    assert len(re.findall(r'class="card card--compact conference-session"', html)) == 30
    assert 'data-count-skip' not in html                 # nothing is filtered but left out of the live count
