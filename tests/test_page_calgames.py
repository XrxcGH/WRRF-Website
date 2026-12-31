"""CalGames sub-brand pages: /calgames, /calgames/2026, /calgames/2025, /calgames/archive.

Every page renders on a fresh database, carries the sub-brand anchors, stays inside the word budget, shows at least
two visual elements, reads its copy from content blocks that staff can edit through the CMS, and the archive (a
staff-edited list) drives the table, the timeline, the stats, the year pages, search and /calgames/YEAR links.
"""
from __future__ import annotations

import html as _html
import re
from pathlib import Path

import pytest

from cms_support import admin_client, post, text

ROOT = Path(__file__).resolve().parent.parent
PAGES = ['/calgames', '/calgames/2026', '/calgames/2025', '/calgames/archive']
TEMPLATES = ['calgames.html', 'calgames-year.html', 'calgames-2026.html', 'calgames-2025.html', 'calgames-archive.html',
             '_calgames_parts.html']


def main_html(body: str) -> str:
    m = re.search(r'<main\b.*?</main>', body, re.S)
    assert m, 'no <main>'
    return m.group(0)


def visible_words(body: str) -> list[str]:
    main = re.sub(r'<(script|style)\b.*?</\1>', ' ', main_html(body), flags=re.S)
    main = re.sub(r'<table\b.*?</table>', ' ', main, flags=re.S)   # the archive table is data, exempt from the budget
    main = re.sub(r'<span class="visually-hidden">.*?</span>', ' ', main, flags=re.S)
    return [w for w in _html.unescape(re.sub(r'<[^>]+>', ' ', main)).split() if re.search(r'\w', w)]


def list_form(key: str, fields: list[str], rows: list[dict]) -> dict:
    data = {f'l.{key}.present': '1', **{f'l.{key}._row.{i}': '1' for i in range(len(rows))}}
    for f in fields:
        data[f'l.{key}.{f}'] = [r.get(f, '') for r in rows]
    return data


@pytest.fixture
def ac(app):
    return admin_client(app)


# ------------------------------------------------------------------ rendering
@pytest.mark.parametrize('path', PAGES)
def test_pages_render_with_sub_brand_and_page_css(client, path):
    r = client.get(path)
    assert r.status_code == 200
    body = r.get_data(as_text=True)
    assert 'data-subbrand' in body and 'CalGames-Logo-Color.svg' in body
    assert '/assets/css/pages/calgames.css' in body
    assert body.count('<h1') == 1
    assert not re.search(r'>\s*(None|undefined)\s*<|\{\{|\{%', body)


def test_overview_has_every_sub_brand_anchor(client):
    from app.content_store import get_lists
    body = client.get('/calgames').get_data(as_text=True)
    for anchor in ('registration', 'rules', 'volunteering', 'about', 'info', 'expect', 'watch'):   # 'how' is off by default
        assert f'id="{anchor}"' in body, anchor
    with client.application.test_request_context('/'):
        bar = get_lists()['layout_nav_calgames']
    for link in bar:
        if link['url'].startswith('/calgames#'):
            assert f'id="{link["url"].split("#")[1]}"' in body


def test_page_css_exists_and_is_linked_only_once(client):
    css = ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css'
    assert css.is_file()
    text_ = css.read_text(encoding='utf-8')
    assert 'letter-spacing' not in text_
    assert not re.search(r'#[0-9a-fA-F]{3,8}\b', text_), 'use tokens, not colour literals'
    body = client.get('/calgames').get_data(as_text=True)
    assert body.count('css/pages/calgames.css') == 1


@pytest.mark.parametrize('path', PAGES)
def test_word_budget(client, path):
    words = visible_words(client.get(path).get_data(as_text=True))
    assert len(words) < 400, (path, len(words))
    if path == '/calgames':
        # was 396, then 330; the owner's CalGames facts (2026-11-11) added Coming to watch and What to expect in 2027,
        # and the shared language-help line counts too: about 350 words of page copy
        assert len(words) <= 380, len(words)


@pytest.mark.parametrize('path', PAGES)
def test_at_least_two_visual_elements_and_alt_text(client, path):
    main = main_html(client.get(path).get_data(as_text=True))
    visuals = (main.count('media--art') + main.count('class="media') + main.count('icon-tile')
               + main.count('class="stat') + main.count('calgames-year-num') + main.count('calgames-step-head'))
    assert visuals >= 2, path
    for img in re.findall(r'<img\b[^>]*>', main):
        assert 'alt=' in img, img
        if 'alt=""' in img:
            assert 'aria-hidden="true"' in img or 'media--art' in img, f'decorative image must be marked: {img}'


def test_no_inline_handlers_or_hard_coded_copy_in_templates():
    for name in TEMPLATES:
        t = (ROOT / 'app' / 'templates' / 'pages' / name).read_text(encoding='utf-8')
        assert not re.search(r'\son[a-z]+\s*=\s*["\']', t), name
        assert '<script' not in t, name
        # visible text between tags must come from blocks: strip Jinja, comments and tags, then look for words
        stripped = re.sub(r'\{#.*?#\}|\{%.*?%\}|\{\{.*?\}\}', ' ', t, flags=re.S)
        stripped = re.sub(r'<[^>]+>', ' ', stripped)
        leftovers = [w for w in stripped.split() if re.search(r'[A-Za-z]{2,}', w)]
        assert not leftovers, (name, leftovers[:10])


# ------------------------------------------------------------------ status card and events
def test_status_card_shows_next_event_without_dates(client):
    main = main_html(client.get('/calgames').get_data(as_text=True))
    assert 'CalGames 2027' in main and '2027 dates to be announced' in main
    assert 'data-countdown' not in main
    assert 'Woodside High School' in main          # the announcement block (what just happened)
    assert 'Opens once the dates and venue are set.' in main and 'Dates are set.' not in main
    assert 'Coming for 2027' not in main
    assert 'Coming soon' not in main and 'href="https://calgames.org/"' not in main   # it forwards to this site


def test_status_card_counts_down_once_the_event_has_dates(app, client):
    from app import db
    with app.app_context():
        db.run("UPDATE events SET starts_on = '2027-10-15', ends_on = '2027-10-17', date_label = '' "
               "WHERE title = 'CalGames 2027'")
    main = main_html(client.get('/calgames').get_data(as_text=True))
    assert 'data-countdown="2027-10-15T08:00:00-07:00"' in main and 'data-countdown-end="2027-10-17T18:00:00-07:00"' in main
    assert 'October 15 to 17, 2027' in main         # readable without JavaScript


def test_dated_next_event_replaces_the_stale_last_event_copy(app, client):
    """Setting the 2027 date in Staff, Events must not leave 'dates come here first' copy behind (CG-12)."""
    from app import db
    with app.app_context():
        db.run("UPDATE events SET starts_on = '2027-10-15', ends_on = '2027-10-17', date_label = '' "
               "WHERE title = 'CalGames 2027'")
    main = main_html(client.get('/calgames').get_data(as_text=True))
    assert 'was held October 16 to 18, 2026' not in main                      # hero: the last-event sentence is gone
    assert 'Opens once the dates and venue are set.' not in main              # registration: no 'waiting for dates'
    # it says dates are set and that the opening is still to be announced (the chip leads with what comes next: it
    # read "Not open yet" until the quality pass of 2026-11-29)
    assert 'Dates are set.' in main and 'Opening to be announced' in main and 'Not open yet' not in main
    assert 'In qualifying' in main and 'in 2026' not in main                  # no year-bound copy left in the figures


def test_status_card_without_any_calgames_event(app, client):
    from app import db
    with app.app_context():
        db.run("DELETE FROM events WHERE kind = 'calgames' OR title LIKE 'CalGames%'")
    main = main_html(client.get('/calgames').get_data(as_text=True))
    # the heading says what comes next ("Not announced yet" until the quality pass of 2026-11-29)
    assert 'Dates to be announced' in main and 'Not announced yet' not in main and 'data-countdown' not in main


# ------------------------------------------------------------------ editable through the CMS
def test_text_and_toggle_blocks_edit_through_the_cms(app, ac):
    post(ac, '/staff/content', {'_action': 'save:calgames_title', 'b.calgames_title': 'CalGames <b>edited</b>'},
         page='/staff/content?group=calgames')
    body = app.test_client().get('/calgames').get_data(as_text=True)
    assert 'CalGames &lt;b&gt;edited&lt;/b&gt;' in body
    # registration toggle plus form link: the chip flips and the button appears
    post(ac, '/staff/content', {'_action': 'save', 'b.calgames_registration_open.present': '1',
                                'b.calgames_registration_open': 'on',
                                'b.calgames_registration_url': 'https://forms.example/calgames'},
         page='/staff/content?group=calgames')
    main = main_html(app.test_client().get('/calgames').get_data(as_text=True))
    assert 'href="https://forms.example/calgames"' in main and 'Open now' in main
    assert 'Opening to be announced' not in main and 'Not open yet' not in main
    # optional bands switch off
    post(ac, '/staff/content', {'_action': 'save', 'b.calgames_show_glance.present': '1', 'b.calgames_show_how.present': '1'},
         page='/staff/content?group=calgames')
    main = main_html(app.test_client().get('/calgames').get_data(as_text=True))
    assert 'id="info"' not in main and 'id="how"' not in main


def test_list_blocks_edit_and_empty_lists_render_nothing(app, ac):
    fields = ['icon', 'title', 'url', 'note']
    rows = [{'icon': 'book', 'title': 'Rule changes 2027', 'url': '/documents/9/download', 'note': 'PDF'}]
    r = post(ac, '/staff/content', {'_action': 'save', **list_form('calgames_packet', fields, rows)},
             page='/staff/content?group=calgames')
    assert r.status_code == 302
    main = main_html(app.test_client().get('/calgames').get_data(as_text=True))
    # every document in the list is posted, so the pending chip is gone
    assert 'Rule changes 2027' in main and 'href="/documents/9/download"' in main and 'Coming for 2027' not in main
    assert 'Coming soon' not in main                      # every document is posted: no chip at all
    # an empty list leaves no empty box behind
    for key, fl in (('calgames_packet', fields), ('calgames_steps', ['icon', 'title', 'text', 'url', 'link_label']),
                    ('calgames_glance', ['number', 'label', 'note'])):
        post(ac, '/staff/content', {'_action': 'save', **list_form(key, fl, [])}, page='/staff/content?group=calgames')
    main = main_html(app.test_client().get('/calgames').get_data(as_text=True))
    for cls in ('calgames-docs', 'calgames-steps', 'calgames-glance'):
        assert f'class="{cls}' not in main and f' {cls}"' not in main, cls


def test_image_block_replaces_the_brand_artwork(app, ac):
    post(ac, '/staff/content', {'_action': 'save', 'b.calgames_hero_image': '/assets/img/social-avatar.png',
                                'b.calgames_hero_image_alt': 'Robots on the CalGames field'},
         page='/staff/content?group=calgames')
    main = main_html(app.test_client().get('/calgames').get_data(as_text=True))
    assert 'src="/assets/img/social-avatar.png"' in main and 'alt="Robots on the CalGames field"' in main
    assert 'img/art/hero-calgames.svg' not in main


# ------------------------------------------------------------------ archive list drives everything
from app.data.history import ARCHIVE_FIELDS  # noqa: E402  (every field of the archive list, staff only ones too)


def _archive_rows(app):
    from app.content_store import get_lists
    with app.test_request_context('/'):
        return [dict(r) for r in get_lists()['calgames_archive_years']]


def test_archive_table_timeline_and_stats_on_fresh_database(client):
    body = client.get('/calgames/archive').get_data(as_text=True)
    main = main_html(body)
    for y in range(2008, 2027):
        assert f'id="y{y}"' in main and f'href="#y{y}"' in main
    assert 'data-sort-table' in main and 'data-stack' in main and 'data-live-filter="#cg-years"' in main
    # the canceled years are the note under the events held (they were a "2 Canceled" figure of their own)
    assert 'data-count-to="2008"' in main and 'data-count-to="17"' in main and 'Every year but 2020 and 2024' in main
    assert main.index('id="y2026"') < main.index('id="y2008"')           # newest first in the table
    assert main.index('href="#y2008"') < main.index('href="#y2026"')     # oldest first in the season tiles
    assert main.count('class="calgames-row is-cancelled"') == 2 and main.count('class="calgames-row is-held"') == 17
    # every cell in a row carries its label for the stacked phone layout
    assert all('data-label=' in td for td in re.findall(r'<td\b[^>]*>', main))
    # every year held opens a details panel; a canceled year shows its note instead
    assert main.count('<details class="calgames-more">') == 17
    # the date range is one no-wrap run inside the planned-dates sentence (it never ends on a stranded "2024.")
    assert 'Canceled due to COVID-19' in main and 'Planned for <span class="nowrap">October 11 to 13, 2024</span>' in main


def test_staff_add_a_year_without_code(app, ac):
    rows = _archive_rows(app)
    rows.insert(0, {'year': '2027', 'status': '', 'dates': 'October 15 to 17, 2027', 'venue': 'Venue to be named',
                    'notes': 'Zyxcal notes', 'page': ''})
    r = post(ac, '/staff/content', {'_action': 'save', **list_form('calgames_archive_years', ARCHIVE_FIELDS, rows)},
             page='/staff/content?group=calgames')
    assert r.status_code == 302
    c = app.test_client()
    main = main_html(c.get('/calgames/archive').get_data(as_text=True))
    assert 'id="y2027"' in main and 'Zyxcal notes' in main and 'data-count-to="18"' in main
    r = c.get('/calgames/2027')
    assert r.status_code == 301 and r.headers['Location'].endswith('/calgames/archive#y2027')
    assert '/calgames/archive' in c.get('/search?q=zyxcal').get_data(as_text=True)


def test_year_pages_read_dates_from_the_archive(app, ac):
    main = main_html(app.test_client().get('/calgames/2026').get_data(as_text=True))
    assert 'October 16 to 18, 2026' in main and 'Woodside High School' in main
    assert 'thebluealliance.com/event/2026cacg' in main and 'Rebuilt' in main
    assert 'calgames-year-num' in main and '/calgames/2025' in main
    rows = [r for r in _archive_rows(app)]
    for r in rows:
        if r['year'] == '2026':
            r['dates'] = 'October 16 to 18, 2026 (edited)'
    post(ac, '/staff/content', {'_action': 'save', **list_form('calgames_archive_years', ARCHIVE_FIELDS, rows)},
         page='/staff/content?group=calgames')
    assert '(edited)' in app.test_client().get('/calgames/2026').get_data(as_text=True)
    # a removed row leaves the recap page working, without facts or results
    rows = [r for r in rows if r['year'] != '2025']
    post(ac, '/staff/content', {'_action': 'save', **list_form('calgames_archive_years', ARCHIVE_FIELDS, rows)},
         page='/staff/content?group=calgames')
    r = app.test_client().get('/calgames/2025')
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and 'October 3 to 5, 2025' not in body and 'Harker Robotics' not in body


def test_empty_archive_list_shows_a_compact_state(app, ac):
    post(ac, '/staff/content', {'_action': 'save', **list_form('calgames_archive_years', ARCHIVE_FIELDS, [])},
         page='/staff/content?group=calgames')
    c = app.test_client()
    main = main_html(c.get('/calgames/archive').get_data(as_text=True))
    assert 'The archive is being rebuilt.' in main and '<table' not in main and 'calgames-leader' not in main
    assert c.get('/calgames').status_code == 200 and 'id="history"' not in main_html(c.get('/calgames').get_data(as_text=True))
    assert c.get('/calgames/2026').status_code == 200


def test_history_normalises_staff_rows():
    from app.data.history import normalise_calgames, summary
    rows = normalise_calgames([{'year': '2027 '}, {'year': 'x'}, {'year': '2026', 'status': 'Cancelled'}, {'year': '2026'},
                               {'year': '2010', 'status': 'HELD'}, {'year': '2009', 'status': 'canceled'}])
    assert [r['year'] for r in rows] == [2027, 2026, 2010, 2009]
    assert rows[1]['status'] == 'cancelled' and rows[2]['status'] == 'held' and rows[0]['status'] == ''
    assert rows[3]['status'] == 'cancelled'
    s = summary(rows)
    assert s['first'] == 2009 and s['held'] == 2 and s['cancelled_years'] == [2009, 2026]


def test_year_photos_show_only_when_uploaded(app, monkeypatch):
    c = app.test_client()
    assert 'class="gallery"' not in c.get('/calgames/2026').get_data(as_text=True)
    from app import cms_store
    monkeypatch.setattr(cms_store, 'get_gallery', lambda section=None, limit=None: [
        {'image': '/media/a.jpg', 'alt': 'Alliance on the field', 'caption': 'Finals', 'taken_on': '2026-10-18'},
        {'image': '/media/b.jpg', 'alt': 'Old photo', 'caption': '', 'taken_on': '2025-10-04'}])
    main = main_html(c.get('/calgames/2026').get_data(as_text=True))
    assert 'class="gallery"' in main and 'alt="Alliance on the field"' in main and 'Old photo' not in main


# ------------------------------------------------------------------ archive: figures, headings, links
def test_archive_stat_tiles_use_the_site_treatment():
    """CG-01 and XS-11: the figures are the site's stat tiles, centred and capped, never shrunk to their numerals."""
    t = (ROOT / 'app' / 'templates' / 'pages' / 'calgames-archive.html').read_text(encoding='utf-8')
    assert 'class="grid grid--min-sm stats stats--tiles calgames-archive-stats"' in t and 'grid--center' not in t
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8')
    block = re.search(r'\.calgames-archive-stats \{[^}]*\}', css).group(0)
    assert 'max-width' in block and 'margin-inline: auto' in block


def test_archive_heading_outline_and_recap_links(client):
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    assert main.index('<h2 class="visually-hidden">CalGames Year by Year') < main.index('id="cg-years"')
    assert main.index('<h2 class="visually-hidden">Results Elsewhere') < main.index('calgames-link-card')
    assert main.index('id="cg-years"') < main.index('Most CalGames Wins')
    assert not re.search(r'<h2 class="card-title"', main) and re.search(r'<h3 class="card-title"><a', main)
    # years with a recap page link it from the year and from their details panel
    assert main.count('href="/calgames/2026"') == 2 and main.count('href="/calgames/2025"') == 2
    # panel headings sit under the page's h2 (h3), so the outline stays in order
    assert '<h3 class="calgames-alliance-title">' in main and '<h4' not in main


def test_archive_game_badge_has_one_insertion_point():
    """Every game name renders through one macro in _calgames_parts.html, which places the game badge (partials/game.html)."""
    parts = (ROOT / 'app' / 'templates' / 'pages' / '_calgames_parts.html').read_text(encoding='utf-8')
    assert parts.count('game_badge(e.year') == 1 and 'from "partials/game.html" import game_badge' in parts
    for name in ('calgames-archive.html', 'calgames-year.html'):
        t = (ROOT / 'app' / 'templates' / 'pages' / name).read_text(encoding='utf-8')
        assert 'cg.game(' in t and 'e.game|first_em' not in t and 'row.game|first_em' not in t, name


# ------------------------------------------------------------------ overview: no duplicated history, steps all link down
def test_overview_history_is_two_recaps_and_the_archive_without_the_archive_stats(client):
    main = main_html(client.get('/calgames').get_data(as_text=True))
    assert 'data-count-to="2008"' not in main and 'First CalGames' not in main     # the figures live on the archive page
    hist = main.split('id="history"')[1]
    assert hist.count('class="card card--compact calgames-recap"') == 3 and 'href="/calgames/archive"' in hist


def test_every_step_links_down_the_page(app, client):
    from app import db
    with app.app_context():   # the steps band is off by default (the CalGames bar carries the same links)
        db.run("UPDATE content_blocks SET value = 'on' WHERE key = 'calgames_show_how'")
    main = main_html(client.get('/calgames').get_data(as_text=True))
    steps = re.findall(r'<li class="calgames-step">.*?</li>', main, re.S)
    assert len(steps) == 4
    for st in steps:
        target = re.search(r'class="link-arrow calgames-step-link" href="#([a-z-]+)"', st)
        assert target and f'id="{target.group(1)}"' in main, st


def test_good_to_know_is_one_strip_with_h3_titles(client):
    main = main_html(client.get('/calgames').get_data(as_text=True))
    strip = main.split('class="calgames-notes-strip"')[1].split('</section>')[0]
    assert strip.count('<h3 class="calgames-note-title">') == 2 and '<h2' not in strip and 'id="first-notice"' in strip
    assert 'calgames-roles' not in main


# ------------------------------------------------------------------ year recaps
@pytest.mark.parametrize('year, edition', [(2026, 17), (2025, 16)])
def test_recap_has_figures_from_the_archive_a_picture_slot_and_no_photo_promise(client, year, edition):
    body = client.get(f'/calgames/{year}').get_data(as_text=True)
    main = main_html(body)
    assert f'data-count-to="{edition}"' in main and 'data-count-to="3"' in main      # events held to date, days
    assert 'calgames-recap-media' in main and 'media--art' in main                    # slot renders brand art until a photo exists
    assert 'photos' not in re.search(r'<meta name="description" content="([^"]*)"', body).group(1)
    assert main.count('calgames-more-card') == 0 and main.count('class="btn') >= 2    # "More CalGames" is a line of links


def test_recap_art_variants_differ_and_the_year_has_a_night_plate(client):
    a = client.get('/calgames/2026').get_data(as_text=True)
    b = client.get('/calgames/2025').get_data(as_text=True)
    assert 'calgames-year-plate--flip' in b and 'calgames-year-plate--flip' not in a
    assert 'card-2' in a and 'card-7' in b
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8')
    num = re.search(r'\.calgames-year-num \{[^}]*\}', css, re.S).group(0)
    assert 'background: rgb(var(--night-rgb)' in num     # A11Y-08: gold on Night, never gold on the field artwork


def test_recap_summary_leads_with_a_fact(client):
    body = client.get('/calgames/2026').get_data(as_text=True)
    assert 'Thank you' not in body and 'Woodside High School' in main_html(body)


def test_recap_staff_figures_and_picture_edit_through_the_cms(app, ac):
    rows = [{'number': '38', 'label': 'Teams', 'note': 'On the field'}]
    post(ac, '/staff/content', {'_action': 'save', **list_form('calgames_2026_stats', ['number', 'label', 'note'], rows),
                                'b.calgames_2026_photo': '/assets/img/social-avatar.png', 'b.calgames_2026_photo_alt': 'The finals'},
         page='/staff/content?group=calgames')
    main = main_html(app.test_client().get('/calgames/2026').get_data(as_text=True))
    assert 'data-count-to="38"' in main and 'On the field' in main
    assert 'src="/assets/img/social-avatar.png"' in main and 'alt="The finals"' in main


def test_sub_brand_bar_marks_the_recaps_tab_on_every_year_page(client):
    for path in ('/calgames/2026', '/calgames/2025'):
        body = client.get(path).get_data(as_text=True)
        assert re.search(r'<a href="/calgames/2026" aria-current="page">Recaps</a>', body), path
    assert 'aria-current="page">Recaps' not in client.get('/calgames/archive').get_data(as_text=True)


def test_history_helpers():
    from app.data.history import archive_rows, event_days, gap_ranges, normalise_calgames, recap_figures, table_rows
    h = normalise_calgames(archive_rows())
    rows = table_rows(h)
    assert [r['row']['year'] for r in rows if not r['group']] == list(range(2026, 2007, -1))   # every year has details
    assert gap_ranges(h) == []
    assert table_rows(normalise_calgames([{'year': 2010}, {'year': 2011, 'dates': 'x'}, {'year': 2012}]))[0]['group'] is False
    assert recap_figures(h, 2026) == {'days': 3, 'edition': 17} and recap_figures(h, 2024)['days'] is None
    assert recap_figures(h, 2025) == {'days': 3, 'edition': 16}
    assert event_days({'dates': 'October 30 to November 1, 2022'}) == 3 and event_days({'dates': 'September 7, 2025'}) is None
    assert event_days({'dates': 'Planned for October 11 to 13, 2024', 'status': 'cancelled'}) is None


def test_recap_results_come_from_the_archive_row(client):
    main = main_html(client.get('/calgames/2025').get_data(as_text=True))
    assert 'href="https://www.thebluealliance.com/event/2025cacg"' in main
    assert 'href="https://frc-events.firstinspires.org/2025/CAWOO"' in main
    assert 'Winning Alliance' in main and 'Harker Robotics' in main and 'System Design Award' in main
    main = main_html(client.get('/calgames/2026').get_data(as_text=True))
    assert 'frc-events' not in main and 'Woodside High School and Team 100 The Wildhats' in main
    from app import content
    assert 'calgames_2026_results_url' not in content.BY_KEY and 'calgames_2025_results_url' not in content.BY_KEY


# ------------------------------------------------------------------ content definitions
def test_content_module_is_clean_and_every_block_is_used():
    from app import content
    assert not [p for p in content.PROBLEMS if p.startswith('calgames')]
    tpl = ' '.join((ROOT / 'app' / 'templates' / 'pages' / n).read_text(encoding='utf-8') for n in TEMPLATES)
    keys = [b['key'] for b in content.CONTENT_BLOCKS if b['module'] == 'calgames']
    assert len(keys) > 60
    unused = []
    for k in keys:
        if k.startswith('meta_') or k.endswith('_alt') or k == 'calgames_archive_years':
            continue
        if re.match(r'calgames_20\d\d_', k):       # read as blocks[p ~ '_suffix'] in calgames-year.html
            if f"'_{k.split('_', 2)[2]}'" not in tpl:
                unused.append(k)
            continue
        if k not in tpl:
            unused.append(k)
    assert not unused, unused
    for b in content.CONTENT_BLOCKS:
        if b['module'] == 'calgames':
            assert b['page'] == 'CalGames'
            assert b['key'].startswith(('calgames', 'meta_calgames'))


# ------------------------------------------------------------------ polish: counts, sorting, tiles, canceled rows, panel, recaps
def _plain(fragment: str) -> str:
    return ' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def test_team_counts_are_worked_out_from_the_archive_and_stated_once(client):
    from app import content
    from app.data.history import CALGAMES, team_counts
    held = sorted(int(e['teams']) for e in CALGAMES if e['teams'])
    t = team_counts()
    assert (t['low'], t['high'], t['first']) == (held[0], held[-1], 2008) and held[0] <= t['typical'] <= held[-1]
    assert (t['low'], t['typical'], t['high']) == (29, 36, 41)
    glance = {r['label']: r for r in content.default_list('calgames_glance')}
    assert glance['Teams']['number'] == '36' and glance['Teams']['note'] == 'Typical season; 29 to 41 since 2008'
    assert {r['label']: r['number'] for r in content.default_list('home_stats')}['Teams at CalGames'] == '36'
    assert team_counts([{'status': 'held', 'teams': '30', 'year': 2000}, {'status': 'held', 'teams': '40', 'year': 2001}])['typical'] == 35
    assert team_counts([])['typical'] == ''
    for path in ('/', '/calgames'):
        main = main_html(client.get(path).get_data(as_text=True))
        assert 'data-count-to="36"' in main and 'data-count-to="40"' not in main and 'full field' not in main, path


def test_sort_script_puts_blank_values_last_in_both_directions():
    js = (ROOT / 'public' / 'assets' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert 'a.v === null || b.v === null' in js and 'blanks last' in js
    assert '-Infinity' not in js[js.index("feature('sort-table'"):js.index('Tables that stack into cards')]


def test_season_tiles_fit_their_game_names(client):
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8')
    assert re.search(r'ol\.calgames-seasons \{[^}]*repeat\(auto-fill, minmax\(9\.75rem', css)
    # a game name inside a season tile wraps greedily (tile rule R3): the balance this line pinned broke
    # "Destination: Deep Space" early at 13 widths
    assert not re.search(r'\.calgames-game-name \{[^}]*text-wrap', css)
    assert not re.search(r'text-wrap(?:-style)?:\s*(?:balance|pretty)', re.sub(r'/\*.*?\*/', '', css, flags=re.S))
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    assert 'Destination: Deep Space' in main           # one unbroken name: nothing inserted before the colon


def test_canceled_years_are_one_calm_cell_with_the_plain_facts(client):
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    for year in (2020, 2024):
        row = re.search(rf'<tr id="y{year}".*?</tr>', main, re.S).group(0)
        assert row.count('<td') == 1 and 'colspan="7"' in row and 'calgames-cancel-cell' in row and 'data-sort-value=""' in row
    r24 = _plain(re.search(r'<tr id="y2024".*?</tr>', main, re.S).group(0)).replace(' .', '.')
    assert r24.endswith('Canceled after the original venue became unavailable and no replacement could be found. '
                        'Planned for October 11 to 13, 2024.')
    assert 'Pittsburg' not in r24 and 'registered' not in r24


def test_details_panel_keeps_alliances_beside_awards_and_roles_on_one_line(client):
    main = main_html(client.get('/calgames/archive').get_data(as_text=True))
    panel = re.search(r'<tr id="y2026".*?</tr>', main, re.S).group(0)
    assert re.search(r'<div class="calgames-more-main">\s*<div class="calgames-alliances">.*?calgames-awards-wrap.*?calgames-awards--panel', panel, re.S)
    css = (ROOT / 'public' / 'assets' / 'css' / 'pages' / 'calgames.css').read_text(encoding='utf-8')
    assert re.search(r'\.calgames-team-role \{[^}]*white-space: nowrap', css)
    assert re.search(r'\.calgames-teams > li \{[^}]*flex-wrap: nowrap', css)
    assert re.search(r'calgames-more-main:has\(> \.calgames-awards-wrap\) \{ grid-template-columns: minmax\(0, 1\.15fr\) minmax\(0, 1fr\)', css)


@pytest.mark.parametrize('year', [2026, 2025])
def test_recaps_show_the_address_playoff_format_and_semifinalists_of_the_archive_row(client, year):
    from app.data.history import CALGAMES, find
    row = find(CALGAMES, year)
    main = main_html(client.get(f'/calgames/{year}').get_data(as_text=True))
    facts = _plain(re.search(r'<dl class="facts calgames-recap-facts">.*?</dl>', main, re.S).group(0))
    assert row['address'] in facts and row['format'] in facts
    assert 'Address' in facts and 'Playoff Format' in facts
    if row['semi_groups']:
        # one card per semifinal alliance (fluid tile row: every alliance is a tile, so the rows are equal at every
        # width); each card is headed Semifinalists and names its alliance, and together they list every team
        semis = re.findall(r'<article class="[^"]*calgames-recap-alliance--semis">.*?</article>', main, re.S)
        assert len(semis) == len(row['semi_groups']), 'one semifinalists card per group'
        for card, g in zip(semis, row['semi_groups']):
            t = _plain(card)
            assert 'Semifinalists' in t and (not g.get('group') or g['group'] in t)
            assert all(x['team'] in t for x in g['teams'])
    else:
        assert 'calgames-recap-alliance--semis' not in main
