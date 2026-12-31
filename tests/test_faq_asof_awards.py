"""Shared FAQ (hidden until published) and the as-of / source / checked-on fields on public figures and links.

(The per-year awards item was skipped in this package: another agent loads the verified CalGames archive.)
"""
from __future__ import annotations

import json
import re

import pytest

from cms_support import admin_client
from page_support import main_html, set_list, undefined_blocks, visible_text, word_count


def set_block(app, key: str, value: str) -> None:
    from app import content_store, db
    with app.app_context():
        db.run('UPDATE content_blocks SET value = ?, updated_at = ? WHERE key = ?', [value, db.now_iso(), key])
        content_store.invalidate()


def get(client, path: str) -> str:
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


BAND = 'faq-band'
SECRET = 'Internal ledger 2031 row 77'


# ------------------------------------------------------------------------------------------------- FAQ: content
def test_faq_content_is_defined_and_off_by_default():
    from app import content
    assert content.PROBLEMS == []
    assert content.DEFAULTS['faq_show'] == 'off'
    assert content.BY_KEY['faq_show']['type'] == 'toggle'
    assert content.BY_KEY['faq_items']['type'] == 'list'
    names = [f['name'] for f in content.SCHEMAS['faq_items']]
    assert names[:3] == ['question', 'answer', 'topics']
    assert content.SCHEMAS['faq_items'][1]['type'] == 'html'
    assert any(f['name'] == 'source' and f.get('staff_only') for f in content.SCHEMAS['faq_items'])


def test_default_answers_are_real_short_and_tagged():
    from app import content
    from app.routes.faq import TAGS, split_tags
    rows = content.LISTS['faq_items']
    assert len(rows) >= 8
    seen = set()
    for row in rows:
        assert row['question'].endswith('?'), row['question']
        text = re.sub(r'<[^>]+>', ' ', row['answer'])
        assert 5 <= len(text.split()) <= 60, row['question']          # the 60-words-per-block rule
        assert not re.search(r'(?i)\b(tbd|lorem|placeholder|todo|coming soon)\b', text), row['question']
        tags = split_tags(row['topics'])
        assert tags and set(tags) <= set(TAGS), row['topics']
        assert row['source'], f'every default answer names its source: {row["question"]}'
        assert row['question'] not in seen
        seen.add(row['question'])
    for tag in ('volunteer', 'calgames', 'conference'):
        assert any(tag in split_tags(r['topics']) for r in rows), tag
    # facts the owner fixed
    joined = ' '.join(r['answer'] for r in rows)
    assert 'AB 506' in joined and 'does not cover expenses or training' in joined
    assert 'planned to be free' in joined and 'to be confirmed' in joined


def test_tag_splitting_and_filtering(app):
    from app.routes.faq import matching_items, split_tags
    assert split_tags(' Volunteer, CalGames;conference  volunteer ') == ['volunteer', 'calgames', 'conference']
    assert split_tags('') == []
    set_list(app, 'faq_items', [
        {'question': 'A?', 'answer': '<p>One.</p>', 'topics': 'volunteer, general', 'show': 'on'},
        {'question': 'B?', 'answer': '<p>Two.</p>', 'topics': 'calgames', 'show': 'on'},
        {'question': 'C?', 'answer': '<p>Three.</p>', 'topics': 'volunteer', 'show': 'off'},          # a draft
        {'question': 'D?', 'answer': '', 'topics': 'volunteer', 'show': 'on'},                         # no answer
        {'question': 'E?', 'answer': '<p>Five.</p>', 'topics': 'Volunteer'},                          # old row: no show field
    ])
    with app.app_context():
        assert [r['question'] for r in matching_items('volunteer')] == ['A?', 'E?']
        assert [r['question'] for r in matching_items('GENERAL')] == ['A?']
        assert [r['question'] for r in matching_items('calgames')] == ['B?']
        assert matching_items('conference') == [] and matching_items('') == []


# ------------------------------------------------------------------------------------------------- FAQ: pages
def test_hidden_by_default_for_visitors(client):
    for path in ('/volunteer', '/calgames', '/conference'):
        html = get(client, path)
        assert BAND not in html, path
        assert 'faq-preview' not in html and 'faq.css' not in html, path
        assert 'Did not find your answer?' not in html, path


def test_volunteer_page_shows_the_band_when_published(app, client):
    set_block(app, 'faq_show', 'on')
    html = get(client, '/volunteer')
    body = main_html(html)
    assert body.count(BAND) == 1 and 'id="faq"' in body and body.count('id="faq"') == 1
    assert 'css/pages/faq.css' in html
    band = re.search(r'<section class="band band--fog faq-band".*?</section>', body, re.S).group(0)
    # Eight volunteer questions since "Does WRRF log my hours?" got an answer of its own (owner, 2026-11-13).
    assert band.count('<details class="accordion"') == 8
    assert 'Does WRRF log my hours?' in band
    assert 'What is AB 506?' in band and 'Is CalGames free to watch?' not in band
    assert 'data-accordion-group' in band and '<h2 id="faq-title">Quick Answers</h2>' in band
    assert 'href="/contact"' in band and 'Ask a question' in band
    assert 'faq-preview' not in band                                         # not a preview: it is published
    # the page's own older questions list steps aside, so the page never carries two #faq anchors
    assert body.count('vol-faq') == 0


def test_the_page_has_no_questions_of_its_own_while_the_shared_ones_are_off(client):
    body = main_html(get(client, '/volunteer'))
    assert 'vol-faq' not in body and 'Quick answers' not in body and '<details' not in body


def test_band_for_each_tag_through_the_macro(app):
    set_block(app, 'faq_show', 'on')
    tpl = '{% from "partials/faq.html" import faq_band with context %}{{ faq_band(tag) }}'
    from flask import render_template_string
    with app.test_request_context('/'):
        cg = render_template_string(tpl, tag='calgames')
        conf = render_template_string(tpl, tag='conference', band='white')
        assert cg.count('<details') == 4 and 'free to watch' in cg and 'Workshop Series' not in cg
        assert conf.count('<details') == 3 and 'admission' not in conf and 'Workshop Series' in conf and 'AB 506' not in conf
        assert render_template_string(tpl, tag='general') == ''                 # nothing tagged: nothing printed
        assert render_template_string(tpl, tag='nope') == ''
        titled = render_template_string('{% from "partials/faq.html" import faq_band with context %}'
                                        '{{ faq_band("conference", band="lavender", title="Before you come", lead="Short.") }}')
        assert 'band--lavender' in titled and '<h2 id="faq-title">Before you come</h2>' in titled and 'Short.' in titled


def test_macro_prints_nothing_while_off_even_with_matching_tags(app):
    from flask import render_template_string
    with app.test_request_context('/'):
        out = render_template_string('{% from "partials/faq.html" import faq_band with context %}{{ faq_band("volunteer") }}')
        assert out.strip() == ''


def test_answers_are_sanitised_and_questions_escaped(app, client):
    set_block(app, 'faq_show', 'on')
    set_list(app, 'faq_items', [{'question': 'Is <b>this</b> safe?', 'show': 'on', 'topics': 'volunteer',
                                 'answer': '<p>Yes.<script>alert(1)</script><img src=x onerror=alert(2)> '
                                           '<a href="javascript:alert(3)">x</a></p>'}])
    body = main_html(get(client, '/volunteer'))
    assert '<script' not in body and 'onerror' not in body and 'javascript:' not in body
    assert 'Is &lt;b&gt;this&lt;/b&gt; safe?' in body
    assert '<details class="accordion"' in body


def test_staff_preview_while_off_is_noindex_and_marked(app, client):
    staff = admin_client(app)
    r = staff.get('/volunteer')
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and BAND in html and 'faq-preview' in html and 'Preview, not published' in html
    assert 'noindex' in r.headers.get('X-Robots-Tag', '') and 'no-store' in r.headers.get('Cache-Control', '')   # staff pages always are
    v = client.get('/volunteer')
    assert BAND not in v.get_data(as_text=True) and 'noindex' not in v.headers.get('X-Robots-Tag', '')
    assert 'noindex' not in client.get('/volunteer').headers.get('X-Robots-Tag', '')


def test_published_band_is_not_a_preview_for_staff(app):
    set_block(app, 'faq_show', 'on')
    r = admin_client(app).get('/volunteer')
    html = r.get_data(as_text=True)
    assert BAND in html and 'faq-preview' not in html and 'Preview, not published' not in html


def test_band_uses_only_defined_content_blocks():
    from pathlib import Path
    from app import content
    text = (Path(__file__).resolve().parent.parent / 'app' / 'templates' / 'partials' / 'faq.html').read_text(encoding='utf-8')
    keys = set(re.findall(r'(?:blocks|lists)\.([a-z0-9_]+)', text))
    assert keys and not [k for k in keys if k not in content.BY_KEY]
    assert not undefined_blocks('volunteer.html', 'home.html', 'about.html', 'resources.html')


def test_band_adds_no_inline_script_or_handler(app):
    set_block(app, 'faq_show', 'on')
    from flask import render_template_string
    with app.test_request_context('/'):
        out = render_template_string('{% from "partials/faq.html" import faq_band with context %}{{ faq_band("conference") }}')
    assert '<script' not in out and not re.search(r'\son[a-z]+=', out) and 'style=' not in out


def test_faq_stylesheet_is_tokens_only():
    from pathlib import Path
    css = (Path(__file__).resolve().parent.parent / 'public' / 'assets' / 'css' / 'pages' / 'faq.css').read_text(encoding='utf-8')
    assert not re.search(r'#[0-9a-fA-F]{3,8}\b', css) and 'letter-spacing' not in css and 'font-family' not in css


# ------------------------------------------------------------------------------------------------- as of / source / checked on
STAT_LISTS = ('home_stats', 'about_stats', 'volunteer_stats')


def test_schemas_carry_the_new_optional_fields():
    from app import content
    for key in STAT_LISTS:
        fields = {f['name']: f for f in content.SCHEMAS[key]}
        assert fields['as_of']['type'] == 'text' and fields['as_of'].get('no_search')
        assert fields['source'].get('staff_only') is True
        assert list(fields)[:2] == ['number', 'label']                          # the old fields stay first
    fields = {f['name']: f for f in content.SCHEMAS['resources_links']}
    assert fields['checked_on']['type'] == 'text' and fields['checked_on'].get('no_search')
    assert fields['source'].get('staff_only') is True
    assert content.DEFAULTS['asof_label'] == 'as of' and content.DEFAULTS['checked_label']


def test_old_rows_without_the_new_fields_still_work(app, client):
    set_list(app, 'home_stats', [{'number': '2003', 'label': 'Incorporated', 'note': 'California 501(c)(3)'}])
    set_list(app, 'about_stats', [{'number': '100+', 'label': 'Volunteers', 'note': ''}])
    set_list(app, 'volunteer_stats', [{'number': '14', 'label': 'Roles to choose from'}])
    set_list(app, 'resources_links', [{'group': 'build', 'title': 'WPILib', 'text': 'Docs.', 'url': 'https://docs.wpilib.org/',
                                      'cta': 'Open'}])
    set_list(app, 'resources_costs', [{'number': '$350', 'label': 'Program', 'note': ''}])     # no as_of on the row
    from app.content_store import get_lists
    with app.app_context():
        row = get_lists()['home_stats'][0]
        assert row['as_of'] == '' and row['source'] == ''
    for path in ('/', '/about', '/volunteer', '/resources'):
        html = get(client, path)
        assert 'stat-asof' not in html and 'resources-card-checked' not in html and 'as of ' not in visible_text(main_html(html)).lower()


def test_defaults_show_no_as_of_line_except_the_dated_cost_tiles(client):
    for path in ('/', '/about', '/volunteer'):
        assert 'stat-asof' not in get(client, path)
    # The Resources cost tiles ship with an "as of" date by default (a price list changes every season).
    html = get(client, '/resources')
    assert html.count('stat-asof') == 4 and visible_text(main_html(html)).count('as of November 11, 2026') == 4


def test_as_of_shows_only_when_set_and_source_never(app, client):
    set_list(app, 'home_stats', [
        {'number': '2003', 'label': 'Incorporated', 'note': 'California 501(c)(3)', 'as_of': 'March 2026', 'source': SECRET},
        {'number': '2008', 'label': 'First CalGames', 'note': '', 'as_of': '', 'source': SECRET}])
    set_list(app, 'about_stats', [{'number': '100+', 'label': 'Volunteers', 'note': 'each year', 'as_of': 'June 2026', 'source': SECRET},
                                  {'number': '2', 'label': 'Annual events', 'note': '', 'as_of': '', 'source': SECRET}])
    set_list(app, 'volunteer_stats', [{'number': '14', 'label': 'Roles to choose from', 'as_of': 'May 2026', 'source': SECRET},
                                      {'number': '60 to 80', 'label': 'Volunteers at each CalGames', 'as_of': '', 'source': SECRET}])
    set_list(app, 'resources_links', [{'group': 'build', 'title': 'WPILib', 'text': 'Docs.', 'url': 'https://docs.wpilib.org/',
                                      'cta': 'Open', 'checked_on': 'October 2026', 'source': SECRET},
                                     {'group': 'build', 'title': 'Onshape', 'text': 'CAD.', 'url': 'https://www.onshape.com/',
                                      'cta': 'Open', 'checked_on': '', 'source': SECRET}])
    expect = {'/': ('as of March 2026', 1), '/about': ('as of June 2026', 1), '/volunteer': ('as of May 2026', 1),
              '/resources': ('Link checked October 2026', 1)}
    for path, (text, n) in expect.items():
        html = get(client, path)
        assert visible_text(html).count(text) == n, path
        assert SECRET not in html, path
    assert get(client, '/').count('stat-asof') == 1 and get(client, '/volunteer').count('stat-asof') == 1
    assert get(client, '/resources').count('resources-card-checked') == 1


def test_source_and_dates_stay_out_of_search_and_suggest(app, client):
    set_list(app, 'volunteer_stats', [{'number': '14', 'label': 'Roles to choose from', 'as_of': 'Quartz 2031', 'source': SECRET}])
    for q in ('ledger', 'Internal ledger 2031', 'Quartz'):
        html = get(client, f'/search?q={q.replace(" ", "+")}')
        assert SECRET not in html and 'Quartz 2031' not in html
        assert client.get(f'/search/suggest?q={q.replace(" ", "+")}').get_json()['results'] == []


def _editor_field(key, row, name, page):
    """One list field of the staff editor as it is printed: its label, its box, and the hint under the box."""
    label = f'<label for="f-l-{key}-{row}-{name}">'
    assert page.count(label) == 1, label
    return label + page.split(label, 1)[1].split('</div>', 1)[0]


def test_staff_can_see_and_save_the_new_fields_in_the_editor(app):
    from cms_support import post, text
    staff = admin_client(app)
    page = text(staff.get('/staff/content?group=volunteer'))
    schema = ('number', 'label', 'as_of', 'source')
    # The editor shows a long list label as a short label with the guidance as the hint under the box (staff-a-08), so
    # the check follows the words to where they are now: each field keeps its label, the hint says what the label's
    # note said, and the box points at the hint so a screen reader reads it with the field.
    fields = {name: _editor_field('volunteer_stats', 0, name, page) for name in schema}
    assert '<label for="f-l-volunteer_stats-0-as_of">As of</label>' in fields['as_of']
    assert ('<p class="field-hint" id="h-f-l-volunteer_stats-0-as_of">Optional date, for example March 2026; '
            'shown under the figure.</p>') in fields['as_of']
    assert '<label for="f-l-volunteer_stats-0-source">Source</label>' in fields['source']
    assert ('<p class="field-hint" id="h-f-l-volunteer_stats-0-source">Where this figure comes from. '
            'Staff only: never shown on the website.</p>') in fields['source']
    for name in ('as_of', 'source'):
        assert f'aria-describedby="h-f-l-volunteer_stats-0-{name}"' in fields[name], name
    assert 'As of (optional date' not in page and 'Source (staff only' not in page, 'the note is said once, by the hint'
    assert 'staff only' not in fields['source'].replace('Staff only: never shown on the website.', '').lower()
    data = {'_group': 'volunteer', '_action': 'save', 'l.volunteer_stats.present': '1', 'l.volunteer_stats._row.0': '1',
            'l.volunteer_stats.number': ['9'], 'l.volunteer_stats.label': ['Teams'],
            'l.volunteer_stats.as_of': ['July 2026'], 'l.volunteer_stats.source': [SECRET]}
    r = post(staff, '/staff/content', data, page='/staff/content')
    assert r.status_code == 302, text(r)[-800:]
    from app.content_store import get_lists
    with app.app_context():
        stored = get_lists()['volunteer_stats']
    assert [{k: row[k] for k in schema} for row in stored] == [
        {'number': '9', 'label': 'Teams', 'as_of': 'July 2026', 'source': SECRET}]


def test_stat_macro_asof_argument(app):
    from flask import render_template_string
    with app.test_request_context('/'):
        out = render_template_string('{% from "partials/ui.html" import stat %}{{ stat("12", "Teams", "note", asof="as of May 2026") }}'
                                     '{{ stat("13", "Others") }}')
    assert out.count('stat-asof') == 1 and 'as of May 2026' in out and out.count('class="stat"') == 2


def test_page_word_budget_is_unchanged_by_the_new_fields(client):
    for path in ('/volunteer', '/about', '/resources'):
        assert word_count(get(client, path)) < 900     # a loose guard: the optional lines add nothing by default


def test_the_faq_never_says_exhibition_matches_were_played_in_2026():
    from app import content
    row = next(r for r in content.LISTS['faq_items'] if r['question'] == 'Do eliminated teams keep playing?')
    assert row['answer'].startswith('<p>Not at CalGames 2026.') and 'to be confirmed' in row['answer']
