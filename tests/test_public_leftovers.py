"""Public pages, leftovers of the visual passes (owner, November 2026: "Fix any leftover issues"), pinned.

RC1-07  the CalGames archive figure label "First CalGames", set in capitals, read as the FIRST organization's name
RC1-08  on /calgames the chip row "Free in person, Free online" sat 16 to 18px from the heading and the sentence
Art     card-2 is the 2026 REBUILT field: only the 2026 recap shows it; the empty Board page shows an abstract card
Series  the Workshop Series pages never promise an attendee sign-up that is not posted, before, during, or after
Layout  the About timeline keeps its picture beside it on tablets; stacked phone buttons share one width; the
        archive filter bar fits one row at 1440px; the Conference hosting buttons keep one step under their text

Static checks read the page style sheets and templates; rendered checks use a fresh database through the test client.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from cms_support import admin_client, post  # noqa: E402
from clock_support import freeze_today  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PAGES_CSS = ROOT / 'public' / 'assets' / 'css' / 'pages'
FORM = 'https://docs.google.com/forms/d/e/1FAIpQLSff_flxV_uby4QFHxQHAOI3pMTqbE5UEfynbe6Uc1cDkqiEjA/viewform'


def css(name: str) -> str:
    return re.sub(r'/\*.*?\*/', '', (PAGES_CSS / name).read_text(encoding='utf-8'), flags=re.S)


def media_block(sheet: str, query: str) -> str:
    """Every rule inside the `@media (<query>) { ... }` blocks of a sheet, joined."""
    out = []
    for m in re.finditer(r'@media ' + re.escape(query) + r' \{', sheet):
        depth, i = 1, m.end()
        while depth and i < len(sheet):
            depth += {'{': 1, '}': -1}.get(sheet[i], 0)
            i += 1
        out.append(sheet[m.end():i - 1])
    assert out, f'no @media {query} block'
    return '\n'.join(out)


def main_of(client, path: str) -> str:
    r = client.get(path)
    assert r.status_code == 200, path
    return re.search(r'<main\b[^>]*>(.*?)</main>', r.get_data(as_text=True), re.S).group(1)


def at(app, when: str):
    app.config['WRRF_NOW'] = when
    return app.test_client()


# ----------------------------------------------------------------------------- RC1-07: the archive figure label
def test_archive_first_year_label_cannot_be_read_as_the_first_organization(client):
    from app import content
    from app.content import calgames
    assert content.DEFAULTS['calgames_archive_stat_first'] == 'CalGames on Record'
    assert 'First CalGames' in calgames.SUPERSEDED['calgames_archive_stat_first'], 'old databases follow'
    html = main_of(client, '/calgames/archive')
    labels = re.findall(r'<span class="stat-label">([^<]*)</span>', html)
    assert labels[0] == 'CalGames on Record' and not any(l.lower().startswith('first') for l in labels), labels
    # the same words as the Home figure, so the two pages agree
    assert any(r['label'] == 'CalGames on Record' for r in content.default_list('home_stats'))


def test_a_saved_old_archive_label_moves_to_the_new_one_and_staff_wording_stays(make_app):
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        get = lambda: db.scalar("SELECT value FROM content_blocks WHERE key = 'calgames_archive_stat_first'")
        db.run("UPDATE content_blocks SET value = 'First CalGames', updated_by = 1 WHERE key = 'calgames_archive_stat_first'")
        run_all(db.get_db())
        assert get() == 'CalGames on Record'
        db.run("UPDATE content_blocks SET value = 'Since', updated_by = 1 WHERE key = 'calgames_archive_stat_first'")
        run_all(db.get_db())
        assert get() == 'Since', 'a label staff reworded is kept'


# ----------------------------------------------------------------------------- RC1-08: the chip row on /calgames
def test_watch_chip_row_keeps_one_step_above_and_below():
    sheet = css('calgames.css')
    chips = re.search(r'\.calgames-watch-chips \{([^}]*)\}', sheet).group(1)
    assert 'margin: 0 0 var(--space-5)' in chips, 'one step (24px) between the chips and the sentence under them'
    assert 'gap: var(--space-3)' in chips, '12px between chips that stack'
    head = re.search(r'\.calgames-watch \.section-head:has\(\+ \.calgames-watch-chips\) \{([^}]*)\}', sheet)
    assert head and 'max(var(--space-5)' in head.group(1), 'the heading keeps at least 24px above the chips'


def test_watch_band_markup_matches_the_spacing_rules(client):
    html = main_of(client, '/calgames')
    band = re.search(r'<section class="[^"]*calgames-watch[^"]*" id="watch">.*?</section>', html, re.S).group(0)
    assert re.search(r'</header>\s*<p class="calgames-watch-chips">', band), 'the chip row follows the section head'
    assert band.index('calgames-watch-chips') < band.index('calgames-watch-text')


# ----------------------------------------------------------------------------- game art only where it belongs
def test_only_the_2026_recap_shows_the_2026_field_drawing(client):
    src = (ROOT / 'app/templates/pages/calgames-year.html').read_text(encoding='utf-8')
    assert "season_art = {2026: 'card-2'}" in src
    assert "season_art.get(year, 'card-7' if year % 2 else 'card-9')" in src
    assert "'card-2' if year % 2 == 0" not in src, 'an even year without its own drawing must not get the 2026 field'
    y26, y25 = main_of(client, '/calgames/2026'), main_of(client, '/calgames/2025')
    assert '/art/card-2.svg' in y26
    assert '/art/card-2.svg' not in y25 and '/art/card-7.svg' in y25
    for name in ('card-7', 'card-9'):
        assert (ROOT / 'public/assets/img/art' / f'{name}.svg').is_file()


def test_year_template_gives_other_years_an_abstract_card(app):
    """Render the picture slot of the shared recap template for years that have no drawing of their own."""
    slot = ("{% from 'partials/ui.html' import media with context %}{%- set season_art = {2026: 'card-2'} -%}"
            "{{ media('', season_art.get(year, 'card-7' if year % 2 else 'card-9'), frame='4x3 plate') }}")
    with app.test_request_context('/calgames'):
        from flask import render_template_string
        from app.content_store import get_blocks, get_lists
        ctx = {'blocks': get_blocks(), 'lists': get_lists()}
        got = {y: render_template_string(slot, year=y, **ctx) for y in (2022, 2023, 2024, 2026, 2028)}
    assert 'card-2.svg' in got[2026]
    for y in (2022, 2024, 2028):
        assert 'card-9.svg' in got[y] and 'card-2.svg' not in got[y], y
    assert 'card-7.svg' in got[2023]


def test_empty_board_page_shows_an_abstract_card_not_field_art(app):
    from app import db
    with app.app_context():
        db.run("DELETE FROM people WHERE kind = 'board'")
        from app.content_store import invalidate
        invalidate()
    html = main_of(app.test_client(), '/board')
    assert 'about-empty-art' in html and '/art/card-1.svg' in html
    for game_art in ('card-2', 'hero-calgames', 'motif-field', 'hero-archive'):
        assert f'/art/{game_art}.svg' not in html, game_art
    assert 'The board roster is being updated.' in html


# ----------------------------------------------------------------------------- Workshop Series: no promised sign-up
PROMISES = ('opens soon', 'sign-up opens', 'Sign-up opens', 'Attendee sign-up opens', 'registration opens soon',
            'Sign up to attend')
DATES = {'before': '2026-11-12T11:00:00-08:00', 'first day': '2026-11-21T11:00:00-08:00',
         'day after': '2026-12-07T11:00:00-08:00', 'later': '2026-12-20T11:00:00-08:00'}


def test_attend_default_is_a_plain_line_and_the_old_promise_is_retired():
    from app import content
    from app.content import conference
    # the line starts empty: the card offers the Calendar ("Save the date"), which is not a sign-up
    assert content.DEFAULTS['conference_attend_soon'] == ''
    assert content.DEFAULTS['conference_attend_date_label'] == 'Save the date'
    assert content.DEFAULTS['conference_attend_date_url'] == '/calendar'
    assert content.DEFAULTS['conference_attend_signup_url'] == '', 'no attendee link exists yet'
    assert 'Attendee sign-up opens soon' in conference.SUPERSEDED['conference_attend_soon']
    assert 'No attendee sign-up is posted.' in conference.SUPERSEDED['conference_attend_soon']


@pytest.mark.parametrize('when', list(DATES))
def test_no_page_promises_an_attendee_signup_on_any_date(app, when):
    client = at(app, DATES[when])
    for path in ('/conference', '/', '/calendar', '/calgames', '/conference/2025', '/conference/archive'):
        html = main_of(client, path)
        for phrase in PROMISES:
            assert phrase not in html, (when, path, phrase)


def test_attend_card_reads_plainly_before_and_during_and_is_gone_after(app):
    for when in ('before', 'first day'):
        html = main_of(at(app, DATES[when]), '/conference')
        attend = re.search(r'id="attend".*?</article>', html, re.S).group(0)
        # no sign-up and no promise of one: the only link saves the date on the Calendar
        assert re.findall(r'<a [^>]*href="([^"]*)"', attend) == ['/calendar'] and 'Save the date' in attend, when
        assert 'chip--soon' not in attend and FORM not in attend and 'conference-way-note' not in attend, when
        assert 'Admission is planned to be free; details to be confirmed.' in attend, when
    for when in ('day after', 'later'):
        html = main_of(at(app, DATES[when]), '/conference')
        assert 'conference-ways' not in html and 'Save the date' not in html, when
        assert 'The 2026 workshop days are over.' in html and 'All three days have been held.' in html, when


def test_volunteer_and_presenter_form_links_keep_working(app):
    before = main_of(at(app, DATES['before']), '/conference')
    assert f'href="{FORM}"' in re.search(r'id="present".*?</article>', before, re.S).group(0)
    assert f'href="{FORM}"' in re.search(r'id="volunteer".*?</article>', before, re.S).group(0)
    during = main_of(at(app, DATES['first day']), '/conference')
    assert f'href="{FORM}"' in re.search(r'id="volunteer".*?</article>', during, re.S).group(0)
    present = re.search(r'id="present".*?</article>', during, re.S).group(0)
    assert 'The call for workshop proposals is complete.' in present and FORM not in present
    after = main_of(at(app, DATES['later']), '/conference')
    assert FORM not in after, 'no sign-up link survives the series'


def test_staff_can_clear_the_line_or_post_a_real_signup(app, monkeypatch):
    freeze_today(monkeypatch)       # before the Workshop Series: its sign-up cards are on the page
    ac = admin_client(app)
    r = post(ac, '/staff/content', {'_action': 'save:conference_attend_soon', 'b.conference_attend_soon': ''},
             page='/staff/content')
    assert r.status_code == 302
    attend = re.search(r'id="attend".*?</article>', main_of(app.test_client(), '/conference'), re.S).group(0)
    assert 'conference-way-note' not in attend, 'an empty line prints nothing'
    r = post(ac, '/staff/content', {'_action': 'save:conference_attend_signup_url',
                                    'b.conference_attend_signup_url': 'https://example.org/attend'}, page='/staff/content')
    assert r.status_code == 302
    attend = re.search(r'id="attend".*?</article>', main_of(app.test_client(), '/conference'), re.S).group(0)
    assert 'href="https://example.org/attend"' in attend and 'Sign up to attend' in attend


def test_a_saved_old_promise_moves_to_the_plain_line(make_app):
    from app import db
    from app.migrations import run_all
    app = make_app()
    with app.app_context():
        db.run("UPDATE content_blocks SET value = 'Attendee sign-up opens soon', updated_by = 1 "
               "WHERE key = 'conference_attend_soon'")
        run_all(db.get_db())
        # the promise moves to the current default: an empty line (the card offers the Calendar instead)
        assert db.scalar("SELECT value FROM content_blocks WHERE key = 'conference_attend_soon'") == ''


def test_attend_note_stands_where_the_button_would():
    sheet = css('conference.css')
    note = re.search(r'\.conference-way-note \{([^}]*)\}', sheet).group(1)
    # the note sits in a card (a tile): it wraps greedily, so its balance rule is gone (tile rule R3)
    assert 'font-style: italic' in note and 'color: var(--slate)' in note and 'text-wrap' not in note
    # as tall as a button only where the three cards share a row; a phone card keeps no empty slot
    assert '@media (min-width: 600px) { .conference-way-note { min-block-size: 48px; } }' in sheet
    src = (ROOT / 'app/templates/pages/conference.html').read_text(encoding='utf-8')
    assert "chip(blocks.conference_attend_soon, 'soon'" not in src, 'never a "soon" chip: nothing is promised'


# ----------------------------------------------------------------------------- layout leftovers
def test_about_timeline_keeps_its_picture_beside_it_on_tablets():
    block = media_block(css('about.css'), '(min-width: 600px) and (max-width: 899.98px)')
    assert '.about-story-split { grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); align-items: center; }' in block


def test_stacked_phone_buttons_share_one_width_on_calgames_and_conference():
    cg = media_block(css('calgames.css'), '(max-width: 479.98px)')
    assert '.calgames-head .btn-row > .btn, .calgames-more-row > .btn { flex: 1 1 100%; justify-content: center; }' in cg
    cf = media_block(css('conference.css'), '(max-width: 479.98px)')
    assert ('.conference-head .btn-row > .btn, .conference-host-actions > .btn, .conference-next-actions > .btn '
            '{ flex: 1 1 100%; justify-content: center; }') in cf


def test_conference_hosting_buttons_keep_one_step_under_their_text():
    sheet = css('conference.css')
    assert '.conference-host > .conference-host-actions { margin-block-start: var(--space-3); }' in sheet
    host = re.search(r'\.conference-host \{([^}]*)\}', sheet).group(1)
    assert 'gap: var(--space-3)' in host, 'the 12px grid gap plus the 12px margin make one 24px step'


def test_archive_filter_bar_fits_one_row_at_1440():
    """At 1440px the bar is 1320px wide. The search box (21rem at least), the venue list (label, 8px, a 16rem list),
    the four decade chips, the count unit, and three 12px gaps must add up to less: the chips grew when they began
    to reserve room for their check mark, and the count dropped to a row of its own."""
    sheet = css('calgames.css')
    search = re.search(r'\.calgames-filter \.field--search \{([^}]*)\}', sheet).group(1)
    assert 'flex: 1 1 21rem' in search and 'min-width: min(100%, 21rem)' in search and 'max-width: 420px' in search
    meta = re.search(r'\.calgames-filter-meta \{([^}]*)\}', sheet).group(1)
    assert 'gap: var(--space-2)' in meta and 'margin-inline-start: auto' in meta
    count = re.search(r'\.calgames-filter-meta \.filter-count \{([^}]*)\}', sheet).group(1)
    assert 'min-inline-size: 6.5em' in count and 'white-space: nowrap' in count
    # the reset link still keeps its place while hidden, so switching a filter on moves nothing
    assert '.calgames-filter-reset[hidden] { display: inline-block !important; visibility: hidden; }' in sheet
