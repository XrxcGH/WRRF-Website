"""Guards for the fixes made after the two read-only verifiers checked the whole site (November 29, 2026).

Each test pins one finding so it cannot come back: wording that contradicted a standing rule, a search hint that found
nothing, countdown words, the staff dashboard's "Coming Up" list, and the motion and graphics leftovers.
"""
from __future__ import annotations

import re
from datetime import date

import pytest

from app import content
from clock_support import freeze_today
from page_support import visible_text


def _read(path: str) -> str:
    return open(path, encoding='utf-8').read()


def _main(client, path: str) -> str:
    html = client.get(path).get_data(as_text=True)
    return html[html.index('<main'):html.index('</main>')]


# ------------------------------------------------------------------------------------------------------- wording
def test_volunteer_page_never_says_wrrf_trains_volunteers(client):
    """Standing rule: WRRF does not cover volunteer screening, training, or expenses. The page head said
    "we train you first" one screen above the card that says WRRF does not cover training."""
    text = visible_text(_main(client, '/volunteer'))
    for wrong in ('we train you', 'We train you', 'WRRF trains', 'WRRF covers', 'WRRF pays'):
        assert wrong not in text, wrong
    assert content.DEFAULTS['volunteer_hero_summary'] in text
    assert text.count('WRRF does not cover expenses or training.') == 1
    assert 'Most roles need no robotics experience, and we train you first.' in content.SUPERSEDED['volunteer_hero_summary']


def test_search_examples_name_words_that_find_something(client):
    """The overlay suggested "bylaws" while the Records page is hidden, so following the hint found nothing."""
    for key in ('layout_search_placeholder', 'layout_search_placeholder_short'):
        hint = content.DEFAULTS[key]
        assert 'bylaws' not in hint.lower(), key
        for word in re.findall(r'[A-Za-z]+', hint.replace('Try', '').replace(' or ', ' ')):
            body = client.get('/search?q=' + word).get_data(as_text=True)
            assert 'class="search-result' in body, f'"{word}" in {key} finds nothing'


def test_one_wording_for_a_finished_countdown():
    done = [content.DEFAULTS[k] for k in ('home_next_countdown_done', 'calendar_next_done')]
    assert done == ['This event has wrapped up.'] * 2
    assert content.DEFAULTS['conference_status_done'] == 'This day has wrapped up.'
    assert content.DEFAULTS['calgames_status_done'] == 'This CalGames has wrapped up.'
    for key in ('home_next_countdown_done', 'calendar_next_done', 'conference_status_done', 'calgames_status_done'):
        assert any('has ended' in old for old in content.SUPERSEDED[key]), key


def test_countdown_uses_singular_units_for_one():
    js = _read('public/assets/js/main.js')
    assert content.DEFAULTS['layout_ui_countdown_units_one'] == 'day,hour,minute,second'
    assert "'countdownUnitsOne': blocks.layout_ui_countdown_units_one" in _read('app/templates/layout.html')
    assert "function unitWord(i, value) { return value === 1 && singles[i] ? singles[i] : labels[i]; }" in js
    assert "unitWord(0, parts[0])" in js and "unitWord(2, parts[2])" in js, 'the spoken summary follows the same rule'


def test_menu_and_links_name_what_they_open(client):
    nav = [r['label'] for r in content.LISTS['layout_nav']]
    assert 'Rules and Schedule' in nav and 'Rules and Team Packet' not in nav
    assert 'id="rules"' in _main(client, '/calgames') and 'Rules and Schedule' in visible_text(_main(client, '/calgames'))
    assert content.DEFAULTS['calgames_recap_archive_label'] == 'The full archive since 2008'      # two years were not held
    assert content.DEFAULTS['home_merch_text'] == 'Proceeds support our events.'                 # as the Merch page says
    topics = next(v for v in content.LISTS.values() if v and v[0].get('key') == 'general' and 'note' in v[0])
    assert 'registration changes' not in ' '.join(r['note'] for r in topics)        # no attendee registration exists


def test_fallback_error_text_matches_the_editable_blocks():
    from app.errors import DEFAULTS
    for code in (400, 403, 404, 405, 413, 429, 500):
        assert DEFAULTS[code] == (content.DEFAULTS[f'error_{code}_title'], content.DEFAULTS[f'error_{code}_text']), code


def test_hidden_faq_answers_are_current():
    rows = {r['question']: r['answer'] for r in content.LISTS['faq_items']}
    assert 'proposal deadline' not in rows['Who can lead a workshop?']
    assert 'Are there paid speakers or sales pitches?' not in rows and 'Who teaches the sessions?' in rows
    ab506 = rows['What is AB 506?']
    assert 'WRRF does not cover expenses or training.' in ab506 and 'so WRRF does not cover' not in ab506


# ------------------------------------------------------------------------------------------------- staff dashboard
def test_staff_dashboard_does_not_list_finished_events_as_coming_up(app, monkeypatch):
    """An event whose last day has passed is over on the public pages; the dashboard listed it under "Coming Up"
    and counted it as upcoming until staff marked it past."""
    from app import cms_store, db
    freeze_today(monkeypatch, date(2026, 11, 29))
    with app.app_context():
        counted = cms_store.dashboard_counts()['events_upcoming']
        open_rows = db.all("SELECT title FROM events WHERE status = 'upcoming' AND "
                           "(COALESCE(NULLIF(ends_on, ''), NULLIF(starts_on, '')) IS NULL "
                           " OR COALESCE(NULLIF(ends_on, ''), NULLIF(starts_on, '')) >= '2026-11-29')")
        stale = db.all("SELECT title FROM events WHERE status = 'upcoming' AND starts_on < '2026-11-29'")
    assert stale, 'the seed has Workshop Series days before November 29 that are still marked upcoming'
    assert counted == len(open_rows) and counted < len(open_rows) + len(stale)
    source = _read('app/routes/admin.py')
    assert "queries._LAST_DAY} >= ?" in source and 'queries._today()' in source


# ------------------------------------------------------------------------------------------ motion and graphics
def test_a_revealed_tile_fades_as_well_as_slides():
    """A page sheet's two-class hover transition (".about-stats > .stat") used to replace the reveal's transition
    list, so those tiles jumped to full opacity and then slid. The reveal rule now starts at html and outranks it."""
    css = _read('public/assets/css/styles.css')
    rule = re.search(r'^\s*html\.js \[data-reveal-state="in"\] \{([^}]*)\}', css, flags=re.M)
    assert rule and 'opacity var(--dur-enter)' in rule.group(1) and 'transform var(--dur-enter)' in rule.group(1)
    assert not re.search(r'^\s*\.js \[data-reveal-state="in"\] \{', css, flags=re.M)


@pytest.mark.parametrize('path, marker', [
    ('public/assets/css/pages/contact.css', '.contact-head-aside .media-frame { animation: media-float 9s'),
    ('app/templates/pages/search.html', "art('hero-search', 'art-bg art-bg--end search-head-art media--float')"),
    ('app/templates/errors/error.html', 'class="error-code media--float"'),
])
def test_every_page_head_picture_has_the_idle_float(path, marker):
    assert marker in _read(path)


def test_bands_of_words_open_with_a_graphic(client, monkeypatch):
    freeze_today(monkeypatch, date(2026, 11, 29))
    language = _main(client, '/contact')
    band = language[language.index('id="language"'):]
    assert 'data-stagger' in band[:400] and 'icon-tile--round' in band[:700]
    sessions = _main(client, '/conference/2025')
    closing = sessions[sessions.index('conference-next-band'):]
    assert closing.index('icon-tile') < closing.index('<h2 id="conference-2025-next-title">')


def test_no_has_test_on_body_in_public_page_sheets():
    """body:has(...) makes every node added anywhere restyle the whole page; the facts are published as classes."""
    for name in ('home', 'search'):
        assert 'body:has(' not in _read(f'public/assets/css/pages/{name}.css'), name
